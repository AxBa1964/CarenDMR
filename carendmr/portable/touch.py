"""Touch des DigiFunkPortable: Drücken UND Loslassen, kalibriert.

Die Box meldet nur Tipps; hier braucht es Halten (PTT, ◯ 3 s = Herunterfahren).
``PressDecoder`` setzt evdev-Ereignisse zu „gedrückt bei (x, y)“ und „losgelassen“
zusammen, ``TouchKeys`` macht daraus Tastendrücke für den Box-Controller
(``feed(name, pressed, now)``). Gerätesuche und Ereignisformat kommen aus
``carendmr/box/display/touch.py``.
"""
from __future__ import annotations

import logging
import struct
import threading
import time
from pathlib import Path
from typing import Callable

from carendmr.box.display.touch import (
    ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_X, ABS_Y, BTN_LEFT, BTN_TOUCH, EV_ABS, EV_KEY,
    EV_SYN, EVENT_FORMAT, EVENT_SIZE, SYN_REPORT, find_touch_device,
)

from .config import TouchCalibration
from .render import PANEL_H, PANEL_W, key_at, screen_point

_log = logging.getLogger("carendmr.portable")


class PressDecoder:
    """evdev → ``on_press(x, y)`` beim Aufsetzen, ``on_release()`` beim Abheben.

    Die Kalibrierung gilt für das hochkant eingestellte Display (320 × 480); ``rotation``
    rechnet den Punkt ins Querbild um (wie ``render.to_panel``)."""

    def __init__(self, calibration: TouchCalibration, on_press: Callable[[float, float], None],
                 on_release: Callable[[], None], *, width: int = PANEL_W, height: int = PANEL_H,
                 rotation: int = 90,
                 on_raw: Callable[[int, int], None] | None = None) -> None:
        self._cal = calibration
        self._rotation = rotation
        self._on_raw = on_raw
        self._on_press, self._on_release = on_press, on_release
        self._w, self._h = width, height
        self._x: int | None = None
        self._y: int | None = None
        self._down = False
        self._pending = False

    def feed(self, ev_type: int, code: int, value: int) -> None:
        if ev_type == EV_ABS:
            if code in (ABS_X, ABS_MT_POSITION_X):
                self._x = value
            elif code in (ABS_Y, ABS_MT_POSITION_Y):
                self._y = value
        elif ev_type == EV_KEY and code in (BTN_TOUCH, BTN_LEFT):
            if value == 1 and not self._down:
                self._down = True
                self._pending = True
            elif value == 0 and self._down:
                self._down = False
                self._pending = False
                self._on_release()
        elif ev_type == EV_SYN and code == SYN_REPORT:
            if self._pending and self._x is not None and self._y is not None:
                self._pending = False
                if self._on_raw is not None:
                    self._on_raw(self._x, self._y)
                x, y = self._cal.to_pixels(self._x, self._y, self._w, self._h)
                self._on_press(*screen_point(x, y, self._rotation))


class TouchKeys:
    """Fingerdruck auf ein Feld = Taste gedrückt, Abheben = Taste losgelassen."""

    def __init__(self, feed: Callable[[str, bool, float], None], *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._feed = feed
        self._clock = clock
        self._held: str | None = None

    def press(self, x: float, y: float) -> None:
        key = key_at(x, y)
        _log.info("Touch: x=%.0f y=%.0f → %s", x, y, key or "kein Feld")
        if key is None:
            return
        if self._held is not None:          # verpasstes Abheben nachholen
            self.release()
        self._held = key
        self._feed(key, True, self._clock())

    def release(self) -> None:
        key, self._held = self._held, None
        if key is not None:
            self._feed(key, False, self._clock())


class PortableTouchReader:
    """Liest das Touch-Gerät in einem eigenen Thread (wie die Box, mit Halten)."""

    def __init__(self, calibration: TouchCalibration,
                 feed: Callable[[str, bool, float], None] | None = None, *,
                 target=None,
                 devices_file: Path = Path("/proc/bus/input/devices"),
                 input_dir: Path = Path("/dev/input"),
                 rotation: int = 90,
                 on_raw: Callable[[int, int], None] | None = None) -> None:
        """``target`` (mit ``press(x, y)``/``release()``, z. B. ``PortableUi``) oder ``feed``."""
        self._cal = calibration
        self._rotation = rotation
        self._on_raw = on_raw
        self.keys = target if target is not None else TouchKeys(feed)
        self._devices_file, self._input_dir = Path(devices_file), Path(input_dir)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._decoder: PressDecoder | None = None

    def set_calibration(self, calibration: TouchCalibration) -> None:
        """Neue Kalibrierung sofort anwenden (Touch kalibrieren, 0.2.1.433)."""
        self._cal = calibration
        if self._decoder is not None:
            self._decoder._cal = calibration
        _log.info("Touch: neue Kalibrierung %s", calibration)

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="Portable-Touch", daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self.keys.release()

    def _run(self) -> None:
        logged = False
        while not self._stop.is_set():
            try:
                self._read_once()
                logged = False
            except Exception as error:
                if not logged:
                    _log.info("Touch nicht verfügbar: %s", error)
                    logged = True
                self.keys.release()      # nie mit gedrückter PTT hängen bleiben
            self._stop.wait(5.0)

    def _read_once(self) -> None:
        import select

        text = self._devices_file.read_text(encoding="utf-8", errors="replace")
        handler = find_touch_device(text)
        if handler is None:
            raise RuntimeError("kein Touch-Gerät gefunden")
        path = self._input_dir / handler
        _log.info("Touch: %s, Kalibrierung %s", path, self._cal)
        decoder = PressDecoder(self._cal, self.keys.press, self.keys.release,
                               rotation=self._rotation, on_raw=self._on_raw)
        self._decoder = decoder
        with open(path, "rb", buffering=0) as handle:
            while not self._stop.is_set():
                ready, _, _ = select.select([handle], [], [], 0.5)
                if not ready:
                    continue
                data = handle.read(EVENT_SIZE * 32)
                if not data:
                    raise RuntimeError("Touch-Gerät getrennt")
                for offset in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
                    _s, _us, ev_type, code, value = struct.unpack_from(EVENT_FORMAT, data, offset)
                    decoder.feed(ev_type, code, value)
