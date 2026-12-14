"""Hintergrund-Thread der Statusanzeige.

Zeichnet nur neu, wenn sich etwas geändert hat, spätestens aber alle
``REFRESH_SECONDS`` (falls die Konsole etwas über das Bild geschrieben hat).
Ist kein HDMI-Bildschirm angeschlossen, Pillow nicht installiert oder der
Framebuffer nicht beschreibbar, bleibt die Anzeige still aus – der Funk ist
davon nie betroffen. ``CARENDMR_BOX_DISPLAY=0`` schaltet sie ab.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Callable

from .status import DisplayStatus

_log = logging.getLogger("carendmr.box.keypad")

POLL_SECONDS = 0.3
REFRESH_SECONDS = 10.0
NO_SCREEN_SECONDS = 5.0


class StatusDisplay:
    def __init__(
        self,
        collect: Callable[[], DisplayStatus],
        *,
        framebuffer_factory: Callable[[], object] | None = None,
        connected: Callable[[], bool] | None = None,
        render: Callable[[DisplayStatus, int, int], object] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        from . import framebuffer as fb_module

        self._collect = collect
        self._fb_factory = framebuffer_factory or fb_module.Framebuffer
        self._connected = connected or fb_module.hdmi_connected
        if render is None:
            from .render import render_image as render
        self._render = render
        self._clock = clock
        self._fb = None
        self._last: DisplayStatus | None = None
        self._last_draw = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._error_logged = False

    def step(self) -> bool:
        """Ein Durchgang: True, wenn gezeichnet wurde."""
        if not self._connected():
            self._fb = None
            self._last = None
            return False
        if self._fb is None:
            self._fb = self._fb_factory()
            _log.info("Statusanzeige: Bildschirm %sx%s, %s Bit",
                      getattr(self._fb, "width", "?"), getattr(self._fb, "height", "?"),
                      getattr(self._fb, "bits_per_pixel", "?"))
        status = self._collect()
        now = self._clock()
        if status == self._last and now - self._last_draw < REFRESH_SECONDS:
            return False
        image = self._render(status, self._fb.width, self._fb.height)
        self._fb.show(image)
        self._last, self._last_draw = status, now
        return True

    def _run(self) -> None:
        while not self._stop.is_set():
            wait = POLL_SECONDS
            try:
                if not self.step() and self._fb is None:
                    wait = NO_SCREEN_SECONDS
                self._error_logged = False
            except Exception as error:
                if not self._error_logged:
                    _log.warning("Statusanzeige: %s", error)
                    self._error_logged = True
                self._fb = None
                wait = NO_SCREEN_SECONDS
            self._stop.wait(wait)

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="CarenDMR-Anzeige",
                                            daemon=True)
            self._thread.start()

    def close(self, message: str = "") -> None:
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join(timeout=2.0)
        if message and self._fb is not None:
            try:
                from .render import render_message

                self._fb.show(render_message(message, self._fb.width, self._fb.height))
            except Exception:
                pass


def make_tap_handler(feed: Callable[[str, bool, float], None], *,
                     clock: Callable[[], float] = time.monotonic,
                     width: int | None = None, height: int | None = None):
    """Tipp auf einen Hotlist-Platz → wie ein kurzer Druck auf Taste Platz 1–4."""
    from .render import HEIGHT, WIDTH, zone_at

    def on_tap(x: float, y: float) -> None:
        slot = zone_at(x, y, width or WIDTH, height or HEIGHT)
        _log.info("Touch: Tipp bei x=%.0f y=%.0f → %s", x, y,
                  f"Platz {slot}" if slot else "kein Feld")
        if slot is None:
            return
        key = f"fav{slot}"
        now = clock()
        feed(key, True, now)
        feed(key, False, now + 0.05)
    return on_tap


def start_status_display(project_root, actions, controller=None, *,
                         framebuffer_factory: Callable[[], object] | None = None,
                         connected: Callable[[], bool] | None = None,
                         touch: bool = True) -> Callable[[str], None]:
    """Startet Anzeige (und Touch, wenn ``controller``); gibt eine Stopp-Funktion zurück.

    ``framebuffer_factory``/``connected``/``touch`` ersetzen den HDMI-Bildschirm
    (PC-Simulator, 0.2.1.362); ohne Angabe gilt der Framebuffer des Pi."""
    if os.environ.get("CARENDMR_BOX_DISPLAY", "").strip() == "0":
        _log.info("Statusanzeige abgeschaltet (CARENDMR_BOX_DISPLAY=0)")
        return lambda message="": None
    try:
        import PIL  # noqa: F401
    except ImportError:
        _log.info("Statusanzeige aus: Pillow fehlt (.venv/bin/pip install -r requirements-box.txt)")
        return lambda message="": None

    from carendmr.box.keypad.status_info import box_status
    from carendmr.box.talkgroup_names import TalkgroupNames

    from .status import collect_status

    names = TalkgroupNames(project_root)
    cache = {"ip": "", "ip_at": -1e9, "fav_at": -1e9}

    def ip_address() -> str:
        # IP nur alle 60 s neu ermitteln (ruft ein Kommando auf).
        now = time.monotonic()
        if now - cache["ip_at"] > 60.0:
            cache["ip"] = box_status().ip_address or ""
            cache["ip_at"] = now
        return cache["ip"]

    def collect() -> DisplayStatus:
        # Hotlist alle 10 s aus der Datei lesen (Änderungen in der Web-Verwaltung).
        now = time.monotonic()
        reload = now - cache["fav_at"] > 10.0
        if reload:
            cache["fav_at"] = now
        return collect_status(actions, talkgroup_name=names.cached, ip_address=ip_address,
                              reload_hotlist=reload)

    display = StatusDisplay(collect, framebuffer_factory=framebuffer_factory, connected=connected)
    display.start()

    with_touch = touch
    touch = None
    if (with_touch and controller is not None
            and os.environ.get("CARENDMR_BOX_TOUCH", "").strip() != "0"):
        from .render import HEIGHT, WIDTH
        from .touch import TouchReader

        touch = TouchReader(WIDTH, HEIGHT, make_tap_handler(controller.feed))
        touch.start()

    def stop(message: str = "") -> None:
        if touch is not None:
            touch.close()
        display.close(message)
    return stop
