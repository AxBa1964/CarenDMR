"""Einstellungen des DigiFunkPortable (``config/portable.local.json``).

Fehlt die Datei oder ist sie kaputt, gelten die Vorgaben. Gemessen am ersten
Gerät (18.12.2026) quer (``rotate=270``, Vorgabe des Overlays): Touch ADS7846/XPT2046
roh oben links ≈ (290, 240), unten rechts ≈ (3860, 3710). Das Gerät wird hochkant
gehalten (``dtoverlay=piscreen,speed=16000000,rotate=0`` → 320 × 480). Der Touch dreht
nicht mit; gemessen hochkant (18.12., ``--portable-touch-test``): oben links roh
(356, 304), oben rechts (338, 3658), unten rechts (3765, 3698) → Bildschirm-X = Roh-Y,
Bildschirm-Y = Roh-X, nichts gespiegelt.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, replace
from pathlib import Path

CONFIG_FILE = "portable.local.json"

# Freie Pins neben dem Display (piscreen belegt SPI0 mit CE0/CE1 = GPIO7/8,
# GPIO17 Touch-Interrupt, GPIO22 Beleuchtung, GPIO24 DC, GPIO25 Reset).
DISPLAY_GPIOS = frozenset({7, 8, 9, 10, 11, 17, 22, 24, 25})
DEFAULT_PTT_GPIO = 4            # Pin 7

_log = logging.getLogger("carendmr.portable")


@dataclass(frozen=True)
class TouchCalibration:
    # Nach dem Tausch: Bildschirm-X aus Roh-Y, Bildschirm-Y aus Roh-X (hochkant).
    x_min: int = 240
    x_max: int = 3710
    y_min: int = 290
    y_max: int = 3860
    swap_xy: bool = True
    invert_x: bool = False
    invert_y: bool = False

    def to_pixels(self, raw_x: int, raw_y: int, width: int, height: int) -> tuple[float, float]:
        """Rohwerte des Touch-Chips → Bildschirm-Pixel (auf den Rand begrenzt)."""
        if self.swap_xy:
            raw_x, raw_y = raw_y, raw_x
        fx = _fraction(raw_x, self.x_min, self.x_max)
        fy = _fraction(raw_y, self.y_min, self.y_max)
        if self.invert_x:
            fx = 1.0 - fx
        if self.invert_y:
            fy = 1.0 - fy
        return fx * (width - 1), fy * (height - 1)


def _fraction(value: int, low: int, high: int) -> float:
    if high == low:
        return 0.0
    return min(1.0, max(0.0, (value - low) / (high - low)))


def find_display_framebuffer(graphics: Path = Path("/sys/class/graphics")) -> str:
    """Framebuffer des 3,5"-Displays suchen (Name enthält „ili9486“).

    Die Nummer wechselt je nach Treiber (am 18.12.2026 erst ``fb1``, nach
    dem Hochkant-Neustart ``fb0``). Ohne Treffer der erste."""
    try:
        entries = sorted(graphics.glob("fb[0-9]*"))
    except OSError:
        entries = []
    for entry in entries:
        try:
            name = (entry / "name").read_text(encoding="ascii", errors="ignore").lower()
        except OSError:
            continue
        if "ili9486" in name:
            return f"/dev/{entry.name}"
    return f"/dev/{entries[0].name}" if entries else "/dev/fb0"


@dataclass(frozen=True)
class PortableConfig:
    framebuffer: str = ""           # leer = automatisch suchen (find_display_framebuffer)
    ptt_gpio: int = DEFAULT_PTT_GPIO
    touch: TouchCalibration = field(default_factory=TouchCalibration)
    announcements: bool = False     # Sprachansagen (Vorgabe aus, 0.2.1.400) – sonst nur Töne

    @property
    def device(self) -> Path:
        return Path(self.framebuffer or find_display_framebuffer())

    @property
    def sysfs(self) -> Path:
        """``/dev/fb0`` → ``/sys/class/graphics/fb0``."""
        return Path("/sys/class/graphics") / self.device.name


def _int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_portable_config(project_root: Path) -> PortableConfig:
    path = Path(project_root) / "config" / CONFIG_FILE
    config = PortableConfig()
    if not path.is_file():
        return config
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        _log.warning("%s nicht lesbar (%s) – Vorgaben gelten", path.name, error)
        return config
    if not isinstance(data, dict):
        return config
    framebuffer = str(data.get("framebuffer") or config.framebuffer)
    ptt = _int(data.get("ptt_gpio"), config.ptt_gpio)
    if ptt in DISPLAY_GPIOS or not 2 <= ptt <= 27:
        _log.warning("ptt_gpio %s ist vom Display belegt oder ungültig – GPIO%s gilt",
                     ptt, DEFAULT_PTT_GPIO)
        ptt = DEFAULT_PTT_GPIO
    touch = config.touch
    raw = data.get("touch")
    if isinstance(raw, dict):
        touch = replace(
            touch,
            x_min=_int(raw.get("x_min"), touch.x_min), x_max=_int(raw.get("x_max"), touch.x_max),
            y_min=_int(raw.get("y_min"), touch.y_min), y_max=_int(raw.get("y_max"), touch.y_max),
            swap_xy=bool(raw.get("swap_xy", touch.swap_xy)),
            invert_x=bool(raw.get("invert_x", touch.invert_x)),
            invert_y=bool(raw.get("invert_y", touch.invert_y)),
        )
    announcements = data.get("announcements", config.announcements) is True
    return PortableConfig(framebuffer=framebuffer, ptt_gpio=ptt, touch=touch,
                          announcements=announcements)
