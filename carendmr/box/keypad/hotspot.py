"""Einrichtungs-Hotspot per Tastengriff (Info + großer Kreis zusammen, 0.2.1.189).

Erster Griff: Die Box öffnet den Hotspot „CarenDMR-Setup“ mit der Setup-Seite
(wie beim WLAN-Onboarding nach dem Start) – auch wenn schon ein WLAN verbunden
ist, z. B. um die Box an einem neuen Ort einzurichten. Zweiter Griff, solange der
Hotspot läuft: abbrechen; die Box geht zurück ins bekannte WLAN.

Während des Hotspots ist die Funkverbindung unterbrochen. Die Web-Verwaltung
(Port 8080) wird so lange beendet, weil die Setup-Seite denselben Port nutzt,
danach wieder gestartet, und die Box verbindet die Talkgroup neu.
"""
from __future__ import annotations

import logging
import threading
from typing import Callable

_log = logging.getLogger("carendmr.box.keypad")

START_TEXT = ("WLAN-Einrichtung. Ich öffne den Einrichtungs-Hotspot. Die Funkverbindung "
              "ist so lange unterbrochen. Zum Abbrechen Info und Kreis noch einmal zusammen drücken.")
CANCEL_TEXT = "WLAN-Einrichtung wird abgebrochen."
FAILED_TEXT = "Der Einrichtungs-Hotspot konnte nicht gestartet werden."


class KeypadHotspot:
    def __init__(
        self,
        project_root,
        *,
        announce: Callable[[str], None],
        wifi=None,
        run_onboarding=None,
        before: Callable[[], None] | None = None,
        after: Callable[[], None] | None = None,
        background: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self._root = project_root
        self._announce = announce
        self._wifi = wifi
        self._run = run_onboarding
        self._before = before
        self._after = after
        self._background = background or (
            lambda f: threading.Thread(target=f, name="CarenDMR-Hotspot", daemon=True).start())
        self._lock = threading.Lock()
        self._done: threading.Event | None = None
        self._cancelled = False

    @property
    def active(self) -> bool:
        return self._done is not None

    def toggle(self) -> None:
        with self._lock:
            if self._done is not None:
                self._cancelled = True
                self._announce(CANCEL_TEXT)
                self._done.set()
                return
            self._done = threading.Event()
            self._cancelled = False
            done = self._done
        self._announce(START_TEXT)
        self._background(lambda: self._session(done))

    def _wifi_manager(self):
        if self._wifi is None:
            from carendmr.box.wifi import WifiManager

            self._wifi = WifiManager()
        return self._wifi

    def _session(self, done: threading.Event) -> None:
        wifi = self._wifi_manager()
        run = self._run
        if run is None:
            from carendmr.box.onboarding import run_box_onboarding as run
        try:
            if self._before is not None:
                self._before()
            started = run(self._root, wifi=wifi, announce=self._announce,
                          out=lambda m: _log.info("Hotspot: %s", m),
                          wait=False, force=True, done=done)
            if not started:
                self._announce(FAILED_TEXT)
            elif self._cancelled:
                try:
                    wifi.stop_hotspot()
                except Exception as error:
                    _log.warning("Hotspot beenden fehlgeschlagen: %s", error)
                self._announce("Hotspot beendet. Die Box verbindet sich wieder mit dem bekannten WLAN.")
        except Exception as error:
            _log.exception("WLAN-Einrichtung fehlgeschlagen")
            self._announce(f"WLAN-Einrichtung fehlgeschlagen: {error}")
        finally:
            with self._lock:
                self._done = None
            if self._after is not None:
                try:
                    self._after()
                except Exception as error:
                    _log.warning("Nach dem Hotspot: %s", error)
