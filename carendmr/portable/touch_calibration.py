"""Touch am Display kalibrieren (0.2.1.433, Axel 26.12.2026).

Axel musste unterhalb der Knöpfe tippen, am stärksten beim schmalen „Menü“ oben. Die Vorgabewerte
stammen noch von der Hochkant-Messung am Zero. Hier tippt man fünf Kreuze an (vier nahe den Ecken,
eins in der Mitte); aus den Rohwerten des Touch-Chips wird die Kalibrierung neu gerechnet
(lineare Ausgleichsrechnung je Achse, Tausch der Achsen wird mitgeprüft, Spiegeln steckt im
Vorzeichen: ``x_min`` darf größer als ``x_max`` sein).

Sicherheitsnetz: Die neuen Werte gelten erst zur Probe. Wird das grüne Feld nicht binnen
``PROBE_SECONDS`` getroffen, kommen die alten Werte zurück – eine verunglückte Kalibrierung sperrt
das Display also nie aus. Gespeichert wird in ``config/portable.local.json`` (Abschnitt ``touch``).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Callable

from carendmr.box.display.render import Box

from .config import CONFIG_FILE, TouchCalibration
from .render import HEIGHT, PANEL_H, PANEL_W, WIDTH, screen_point

_log = logging.getLogger("carendmr.portable")

TARGETS = ((40, 60), (WIDTH - 40, 60), (WIDTH - 40, HEIGHT - 40), (40, HEIGHT - 40), (WIDTH // 2, HEIGHT // 2))
PROBE_BOX = Box(WIDTH // 2 - 90, HEIGHT // 2 - 40, 180, 80, (0, 0, 0))
PROBE_SECONDS = 15.0
MAX_ERROR_PX = 25.0           # größere Abweichung → „ungenau, bitte nochmal“
MIN_SPAN = 500                # Rohwert-Spanne je Achse mindestens (sonst falsch getippt)


def panel_point(x: float, y: float, rotation: int) -> tuple[float, float]:
    """Punkt im Querbild → Punkt auf dem hochkant eingestellten Display (Umkehrung von screen_point)."""
    if rotation == 270:
        return HEIGHT - 1 - y, x
    return y, WIDTH - 1 - x


def _line_fit(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """y = c0 + c1·x (kleinste Quadrate)."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return my, 0.0
    c1 = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - c1 * mx, c1


def fit_calibration(samples: list[tuple[int, int]], rotation: int,
                    targets=TARGETS) -> tuple[TouchCalibration | None, float]:
    """(Kalibrierung, größte Abweichung in Pixeln) aus den Rohwerten je Kreuz; None = unbrauchbar."""
    if len(samples) != len(targets):
        return None, float("inf")
    panel = [panel_point(x, y, rotation) for x, y in targets]
    best: tuple[TouchCalibration | None, float] = (None, float("inf"))
    for swap in (True, False):
        first = [float(ry if swap else rx) for rx, ry in samples]
        second = [float(rx if swap else ry) for rx, ry in samples]
        cx0, cx1 = _line_fit([p[0] for p in panel], first)
        cy0, cy1 = _line_fit([p[1] for p in panel], second)
        x_min, x_max = round(cx0), round(cx0 + cx1 * (PANEL_W - 1))
        y_min, y_max = round(cy0), round(cy0 + cy1 * (PANEL_H - 1))
        if abs(x_max - x_min) < MIN_SPAN or abs(y_max - y_min) < MIN_SPAN:
            continue
        cal = TouchCalibration(x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max,
                               swap_xy=swap, invert_x=False, invert_y=False)
        error = max(_distance(cal, raw, target, rotation) for raw, target in zip(samples, targets))
        if error < best[1]:
            best = (cal, error)
    return best


def _distance(cal: TouchCalibration, raw: tuple[int, int], target: tuple[int, int], rotation: int) -> float:
    px, py = cal.to_pixels(raw[0], raw[1], PANEL_W, PANEL_H)
    x, y = screen_point(px, py, rotation)
    return ((x - target[0]) ** 2 + (y - target[1]) ** 2) ** 0.5


def save_touch(project_root: Path, cal: TouchCalibration) -> None:
    """Abschnitt ``touch`` in ``portable.local.json`` ersetzen, alles andere bleibt."""
    path = Path(project_root) / "config" / CONFIG_FILE
    data: dict = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            data = loaded if isinstance(loaded, dict) else {}
        except (OSError, ValueError):
            data = {}
    data["touch"] = {"x_min": cal.x_min, "x_max": cal.x_max, "y_min": cal.y_min, "y_max": cal.y_max,
                     "swap_xy": cal.swap_xy, "invert_x": cal.invert_x, "invert_y": cal.invert_y}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


class TouchCalibrator:
    """Ablauf der Kalibrierseite: Kreuze → Probe → gespeichert (bzw. alte Werte zurück)."""

    def __init__(self, project_root: Path, current: TouchCalibration, rotation: int, *,
                 apply: Callable[[TouchCalibration], None] | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._root = Path(project_root)
        self.current = current
        self._rotation = rotation
        self._apply = apply or (lambda cal: None)
        self._clock = clock
        self._lock = threading.Lock()
        self._last_raw: tuple[int, int] | None = None
        self._old = current
        self.phase = "idle"          # idle / points / probe / done
        self.samples: list[tuple[int, int]] = []
        self.message = ""
        self._deadline = 0.0

    def set_apply(self, apply: Callable[[TouchCalibration], None]) -> None:
        self._apply = apply

    def raw(self, raw_x: int, raw_y: int) -> None:
        """Rohwerte des Touch-Chips (kommen vor jedem Druck, vom Touch-Leser)."""
        self._last_raw = (int(raw_x), int(raw_y))

    # ----------------------------------------------------------- Ablauf
    def start(self) -> None:
        with self._lock:
            self.phase, self.samples, self.message = "points", [], ""
            self._last_raw = None

    def target(self) -> tuple[int, int] | None:
        return TARGETS[len(self.samples)] if self.phase == "points" and len(self.samples) < len(TARGETS) else None

    def tick(self) -> None:
        """Probe abgelaufen → alte Werte zurück, von vorn."""
        if self.phase == "probe" and self._clock() >= self._deadline:
            self._revert("Probe nicht getroffen - alte Werte zurück. Bitte nochmal.")

    def press(self, x: float, y: float) -> None:
        with self._lock:
            self.tick()
            if self.phase == "points":
                raw = self._last_raw
                self._last_raw = None
                if raw is None:
                    return
                self.samples.append(raw)
                self.message = ""
                if len(self.samples) == len(TARGETS):
                    self._finish_points()
            elif self.phase == "probe":
                if PROBE_BOX.x <= x < PROBE_BOX.x + PROBE_BOX.w and PROBE_BOX.y <= y < PROBE_BOX.y + PROBE_BOX.h:
                    save_touch(self._root, self.current)
                    self.phase, self.message = "done", "Gespeichert."
                    _log.info("Touch kalibriert und gespeichert: %s", self.current)

    def _finish_points(self) -> None:
        cal, error = fit_calibration(self.samples, self._rotation)
        _log.info("Touch-Kalibrierung: Rohwerte %s → %s (Abweichung %.0f px)", self.samples, cal, error)
        if cal is None or error > MAX_ERROR_PX:
            self.phase, self.samples = "points", []
            self.message = "Ungenau getippt - bitte nochmal."
            return
        self._old = self.current
        self.current = cal
        self._apply(cal)
        self.phase, self._deadline = "probe", self._clock() + PROBE_SECONDS
        self.message = f"Abweichung {error:.0f} Pixel"

    def _revert(self, message: str) -> None:
        self.current = self._old
        self._apply(self._old)
        self.phase, self.samples, self.message = "points", [], message
        _log.info("Touch-Kalibrierung: %s", message)

    def cancel(self) -> None:
        """Seite verlassen: eine laufende Probe wird zurückgenommen."""
        with self._lock:
            if self.phase == "probe":
                self._revert("Abgebrochen - alte Werte zurück.")
            self.phase = "idle"

    def seconds_left(self) -> int:
        return max(0, int(self._deadline - self._clock() + 0.99)) if self.phase == "probe" else 0


__all__ = ["PROBE_BOX", "TARGETS", "TouchCalibrator", "fit_calibration", "panel_point", "save_touch"]
