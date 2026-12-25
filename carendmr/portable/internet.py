"""Internet des DigiFunkPortable: WLAN oder LTE (0.2.1.421, Axel 25.12.2026).

Prinzip (Axel): Ist ein gespeichertes WLAN da, läuft alles darüber. Fällt es weg, übernimmt LTE.
Kommt das WLAN zurück, geht es wieder darüber.

Die Umschaltung macht das System selbst, nicht dieses Programm
(``packaging/install_portable_internet.sh``): LTE läuft als Dienst ``carendmr-lte`` (pppd über
``/dev/serial0``) ständig mit und trägt seinen Internetweg mit Metrik 900 ein, WLAN hat bei
NetworkManager Metrik 600 und damit Vorrang. Fällt das WLAN weg, verschwindet dessen Weg und
der LTE-Weg bleibt übrig.

Dieses Modul schaut nur nach (``ip route get``), welcher Weg gerade gilt, zeigt ihn oben in der
Anzeige („WLAN“, „LTE“, „offline“) und verbindet DMR neu, sobald der Weg wechselt. Das ist nötig,
weil der UDP-Kanal zu BrandMeister an die Absenderadresse des alten Wegs gebunden bleibt.
"""
from __future__ import annotations

import logging
import re
import subprocess
import threading
import time
from typing import Callable, Sequence

_log = logging.getLogger("carendmr.portable")

PROBE_ADDRESS = "9.9.9.9"     # nur für die Wegsuche im Kernel, es wird nichts gesendet
POLL_SECONDS = 5.0
WLAN, LTE, OFFLINE = "WLAN", "LTE", "offline"

_DEV = re.compile(r"\bdev\s+(\S+)")

Runner = Callable[[Sequence[str]], tuple[int, str]]


def _default_runner(args: Sequence[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return result.returncode, result.stdout


def path_of_device(device: str) -> str:
    """Schnittstelle → Anzeige: ppp*/wwan* = LTE, wlan* = WLAN, sonst der Name (z. B. eth0)."""
    if not device:
        return OFFLINE
    if device.startswith(("ppp", "wwan")):
        return LTE
    if device.startswith("wlan"):
        return WLAN
    return device


def active_path(runner: Runner | None = None) -> str:
    """Weg, über den das Internet gerade läuft: „WLAN“, „LTE“ oder „offline“."""
    code, out = (runner or _default_runner)(["ip", "-o", "route", "get", PROBE_ADDRESS])
    if code != 0:
        return OFFLINE
    match = _DEV.search(out)
    return path_of_device(match.group(1) if match else "")


class InternetWatch:
    """Prüft alle paar Sekunden den Weg; bei einem Wechsel wird DMR neu verbunden."""

    def __init__(self, on_change: Callable[[str, str], None] | None = None, *,
                 probe: Callable[[], str] = active_path, interval: float = POLL_SECONDS,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._on_change = on_change
        self._probe = probe
        self._interval = interval
        self._sleep = sleep
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.path = ""            # noch nicht geprüft

    def check(self) -> str:
        """Einmal prüfen (auch für Tests); meldet einen Wechsel zwischen zwei echten Wegen."""
        try:
            new = self._probe()
        except Exception:
            new = OFFLINE
        old, self.path = self.path, new
        if old and old != new:
            _log.info("Internet: %s → %s", old, new)
            if new != OFFLINE and self._on_change is not None:
                try:
                    self._on_change(old, new)
                except Exception as error:
                    _log.warning("Neu verbinden nach Wegwechsel fehlgeschlagen: %s", error)
        return new

    def start(self) -> None:
        if self._thread is not None:
            return
        self.check()
        _log.info("Internet: %s", self.path)
        self._thread = threading.Thread(target=self._loop, name="portable-internet", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._stop.wait(self._interval)
            if not self._stop.is_set():
                self.check()

    def close(self) -> None:
        self._stop.set()


def reconnect_dmr(actions) -> Callable[[str, str], None]:
    """Neu verbinden, aber nie mitten im Senden (dann holt es der Verbindungswächter nach)."""

    def run(_old: str, _new: str) -> None:
        operation = getattr(actions, "operation", None)
        if operation is None or getattr(operation, "transmitting", False):
            return
        reconnect = getattr(operation, "reconnect", None)
        if callable(reconnect):
            threading.Thread(target=reconnect, name="portable-reconnect", daemon=True).start()

    return run
