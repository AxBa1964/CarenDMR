"""Einstellungen des DigiFunkPortable (``config/portable.local.json``).

Fehlt die Datei oder ist sie kaputt, gelten die Vorgaben. Gemessen am ersten
Gerät (18.12.2026) quer (``rotate=270``, Vorgabe des Overlays): Touch ADS7846/XPT2046
roh oben links ≈ (290, 240), unten rechts ≈ (3860, 3710). Das Gerät wird hochkant
gehalten (``dtoverlay=piscreen,speed=16000000,rotate=0`` → 320 × 480). Der Touch dreht
nicht mit; gemessen hochkant (18.12., ``--portable-touch-test``): oben links roh
(356, 304), oben rechts (338, 3658), unten rechts (3765, 3698) → Bildschirm-X = Roh-Y,
Bildschirm-Y = Roh-X, nichts gespiegelt.

Seit 0.2.1.413 (portable Box, Axel 24.12.2026) wird quer gezeichnet: das Overlay bleibt bei
``rotate=0``, ``rotation`` (90 oder 270) dreht Bild und Touch in der Software. Dazu 9 Tasten
an GPIO (``key_gpios``) mit änderbarer Belegung (``key_actions``).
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
UART_GPIOS = frozenset({14, 15})   # LTE (Pin 8/10)
DEFAULT_ROTATION = 270          # 0.2.1.414: Foto Axel 24.12. (Konsole lief von unten nach oben)

# Die 9 Tasten der Front (F1 F2 F3 / F4 + − / ◀ OK ▶), Lötplan
# docs/portable/hardware/ZUSAMMENBAU_ENTWURF3.md: Pin 29, 31, 32, 33, 35, 36, 37, 38, 40.
KEY_NAMES = ("F1", "F2", "F3", "F4", "PLUS", "MINUS", "LEFT", "OK", "RIGHT")
DEFAULT_KEY_GPIOS = {"F1": 5, "F2": 6, "F3": 12, "F4": 13, "PLUS": 19, "MINUS": 16,
                     "LEFT": 26, "OK": 20, "RIGHT": 21}
# Was eine Taste tut. fav1–4: kurz Platz wählen, lang speichern; louder/quieter: Lautstärke;
# mute: kurz stumm, 3 s halten = aus; ptt: senden; prev/next: durch die
# Favoriten blättern (verbunden wird erst mit menu/OK, 0.2.1.419);
# menu: Menü auf/zurück; none: nichts.
KEY_ACTIONS = ("fav1", "fav2", "fav3", "fav4", "louder", "quieter", "mute", "ptt",
               "prev", "next", "menu", "none",
               "favs", "heard", "entry", "settings",      # Seiten öffnen (0.2.1.426, Tasten F1–F4)
               # 0.2.1.444: weitere Funktionen für F1–F4 kurz (wie lang/zusammen, ``keymap.FUNCTIONS``)
               "agc", "record", "qso", "recall", "net", "reflector", "room", "friends", "sound",
               "announce", "screen", "night")
DEFAULT_KEY_ACTIONS = {"F1": "fav1", "F2": "fav2", "F3": "fav3", "F4": "fav4",
                       "PLUS": "louder", "MINUS": "quieter", "LEFT": "prev", "OK": "menu",
                       "RIGHT": "next"}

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
    announce_level: str = "aus"     # aus / wesentlich / alles (0.2.1.425); fehlt → aus „announcements“
    rotation: int = DEFAULT_ROTATION   # Querbild um 90° oder 270° aufs Display drehen (0.2.1.413)
    key_gpios: dict = field(default_factory=lambda: dict(DEFAULT_KEY_GPIOS))
    key_actions: dict = field(default_factory=lambda: dict(DEFAULT_KEY_ACTIONS))
    key_gestures: dict = field(default_factory=dict)     # lang/zusammen (0.2.1.444, ``keymap``)
    tones: str = "leise"            # Töne beim Senden/Verbinden: leise, laut, aus (0.2.1.419)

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
    announce_level = str(data.get("announce_level", "")).strip().lower()
    if announce_level not in ("aus", "wesentlich", "alles"):
        announce_level = "alles" if announcements else "aus"
    rotation = _int(data.get("rotation"), DEFAULT_ROTATION)
    if rotation not in (90, 270):
        _log.warning("rotation %s ungültig (90 oder 270) – %s gilt", rotation, DEFAULT_ROTATION)
        rotation = DEFAULT_ROTATION
    tones = str(data.get("tones", config.tones)).strip().lower()
    if tones not in ("leise", "laut", "aus"):
        _log.warning("tones %s unbekannt (leise, laut, aus) – leise gilt", tones)
        tones = "leise"
    return PortableConfig(framebuffer=framebuffer, ptt_gpio=ptt, touch=touch,
                          announcements=announcements, announce_level=announce_level,
                          rotation=rotation, tones=tones,
                          key_gpios=_key_gpios(data.get("key_gpios"), ptt),
                          key_actions=_key_actions(data.get("key_actions")),
                          key_gestures=_key_gestures(data.get("key_gestures")))


def _key_gpios(raw, ptt: int) -> dict:
    """Eigene Pins je Taste; belegte, doppelte oder ungültige Pins fallen auf die Vorgabe zurück."""
    result = dict(DEFAULT_KEY_GPIOS)
    if isinstance(raw, dict):
        for name in KEY_NAMES:
            if name in raw:
                result[name] = _int(raw.get(name), -1)
    used: set[int] = set()
    for name in KEY_NAMES:
        pin = result[name]
        bad = (not 2 <= pin <= 27 or pin in DISPLAY_GPIOS or pin in UART_GPIOS or pin == ptt
               or pin in used)
        if bad:
            _log.warning("key_gpios %s=%s ist belegt oder ungültig – Taste aus", name, pin)
            del result[name]
            continue
        used.add(pin)
    return result


def _key_actions(raw) -> dict:
    result = dict(DEFAULT_KEY_ACTIONS)
    if isinstance(raw, dict):
        for name in KEY_NAMES:
            action = str(raw.get(name, result[name])).strip().lower()
            if action in KEY_ACTIONS:
                result[name] = action
            else:
                _log.warning("key_actions %s=%s unbekannt – %s gilt", name, action, result[name])
    return result


def _key_gestures(raw) -> dict:
    from .keymap import clean_gestures

    return clean_gestures(raw)


def set_rotation(project_root: Path, rotation: int | None = None) -> int:
    """Drehung in ``portable.local.json`` setzen (ohne Angabe: 90 ↔ 270 umschalten).

    Andere Einträge der Datei bleiben erhalten. Gibt die neue Drehung zurück."""
    path = Path(project_root) / "config" / CONFIG_FILE
    data: dict = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, ValueError):
            data = {}
    if rotation is None:
        rotation = 270 if _int(data.get("rotation"), DEFAULT_ROTATION) == 90 else 90
    if rotation not in (90, 270):
        raise ValueError("Drehung muss 90 oder 270 sein")
    data["rotation"] = rotation
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rotation
