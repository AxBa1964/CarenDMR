"""Touchscreen über USB lesen (Linux evdev, ohne Zusatzpaket).

Der Touch des Displays meldet sich als Eingabegerät ``/dev/input/eventN``. Hier
wird es in ``/proc/bus/input/devices`` gesucht (Gerät mit absoluten X/Y-Achsen),
die Achsenbereiche werden per ioctl gelesen und jeder Fingerdruck als Tipp in
Bildschirm-Pixeln gemeldet. Der Box-Benutzer braucht die Gruppe ``input``.
"""
from __future__ import annotations

import logging
import struct
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.box.keypad")

EV_SYN, EV_KEY, EV_ABS = 0x00, 0x01, 0x03
SYN_REPORT = 0
ABS_X, ABS_Y = 0x00, 0x01
ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 0x35, 0x36
BTN_LEFT, BTN_TOUCH = 0x110, 0x14A
EVENT_FORMAT = "llHHi"           # struct input_event (timeval, type, code, value)
EVENT_SIZE = struct.calcsize(EVENT_FORMAT)
TAP_DEBOUNCE_SECONDS = 0.4


@dataclass(frozen=True)
class AxisRange:
    minimum: int
    maximum: int

    def scale(self, value: int, pixels: int) -> float:
        span = self.maximum - self.minimum
        if span <= 0:
            return float(value)
        return (value - self.minimum) * (pixels - 1) / span


def find_touch_device(devices_text: str) -> str | None:
    """Sucht im Inhalt von /proc/bus/input/devices das Touch-Gerät (``eventN``).

    Genommen wird ein Gerät mit absoluten X- und Y-Achsen; eins mit „touch“ im
    Namen hat Vorrang.
    """
    candidates: list[tuple[bool, str]] = []
    for block in devices_text.split("\n\n"):
        name, handler, abs_bits = "", "", 0
        for line in block.splitlines():
            if line.startswith("N: Name="):
                name = line.split("=", 1)[1].strip().strip('"')
            elif line.startswith("H: Handlers="):
                handler = next((h for h in line.split("=", 1)[1].split()
                                if h.startswith("event")), "")
            elif line.startswith("B: ABS="):
                words = line.split("=", 1)[1].split()
                try:
                    abs_bits = int(words[-1], 16) if words else 0
                except ValueError:
                    abs_bits = 0
        if handler and abs_bits & 0b11 == 0b11:
            candidates.append(("touch" in name.lower(), handler))
    if not candidates:
        return None
    candidates.sort(key=lambda item: not item[0])
    return candidates[0][1]


def _ioc_read_abs(axis: int) -> int:
    size = struct.calcsize("6i")
    return (2 << 30) | (size << 16) | (ord("E") << 8) | (0x40 + axis)


def read_axis_range(handle, axis: int) -> AxisRange | None:
    import fcntl

    try:
        data = fcntl.ioctl(handle, _ioc_read_abs(axis), bytes(struct.calcsize("6i")))
    except OSError:
        return None
    _value, minimum, maximum, *_rest = struct.unpack("6i", data)
    return AxisRange(minimum, maximum) if maximum > minimum else None


class TapDecoder:
    """Setzt evdev-Ereignisse zu Tipps (x, y in Bildschirm-Pixeln) zusammen."""

    def __init__(self, x_range: AxisRange, y_range: AxisRange, width: int, height: int,
                 on_tap: Callable[[float, float], None], *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._xr, self._yr = x_range, y_range
        self._w, self._h = width, height
        self._on_tap = on_tap
        self._clock = clock
        self._x: int | None = None
        self._y: int | None = None
        self._down = False
        self._pending = False
        self._last_tap = -1e9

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
            elif value == 0:
                self._down = False
        elif ev_type == EV_SYN and code == SYN_REPORT:
            if self._pending and self._x is not None and self._y is not None:
                self._pending = False
                now = self._clock()
                if now - self._last_tap < TAP_DEBOUNCE_SECONDS:
                    return
                self._last_tap = now
                self._on_tap(self._xr.scale(self._x, self._w), self._yr.scale(self._y, self._h))


class TouchReader:
    """Liest das Touch-Gerät in einem eigenen Thread; meldet Tipps an ``on_tap``."""

    def __init__(self, width: int, height: int, on_tap: Callable[[float, float], None], *,
                 devices_file: Path = Path("/proc/bus/input/devices"),
                 input_dir: Path = Path("/dev/input")) -> None:
        self._width, self._height = width, height
        self._on_tap = on_tap
        self._devices_file = Path(devices_file)
        self._input_dir = Path(input_dir)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="CarenDMR-Touch", daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._stop.set()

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
            self._stop.wait(5.0)

    def _read_once(self) -> None:
        import select

        text = self._devices_file.read_text(encoding="utf-8", errors="replace")
        handler = find_touch_device(text)
        if handler is None:
            raise RuntimeError("kein Touch-Gerät gefunden")
        path = self._input_dir / handler
        with open(path, "rb", buffering=0) as handle:
            x_range = (read_axis_range(handle, ABS_MT_POSITION_X)
                       or read_axis_range(handle, ABS_X) or AxisRange(0, self._width - 1))
            y_range = (read_axis_range(handle, ABS_MT_POSITION_Y)
                       or read_axis_range(handle, ABS_Y) or AxisRange(0, self._height - 1))
            _log.info("Touch: %s, X %s–%s, Y %s–%s", path, x_range.minimum, x_range.maximum,
                      y_range.minimum, y_range.maximum)
            decoder = TapDecoder(x_range, y_range, self._width, self._height, self._on_tap)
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
