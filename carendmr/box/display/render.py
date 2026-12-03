"""Bildaufbau der Statusanzeige (1024 × 600, große Schrift, dunkler Grund).

``layout`` ist reine Logik (Rechtecke und Texte) und ohne Pillow testbar;
``render_image`` zeichnet das Ergebnis mit Pillow in ein RGB-Bild.

Aufteilung (von oben):
- Kopfzeile: Netz (DMR/FM), Verbindungszustand, Uhrzeit
- Talkgroup groß mit Name und Rufart
- Band „wer spricht“: grün bei Empfang, rot beim eigenen Senden, grau in Ruhe
- unten links die letzten Rufer, unten rechts Lautstärke, AGC, Stumm
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .status import DisplayStatus

WIDTH, HEIGHT = 1024, 600

BACKGROUND = (12, 16, 24)
PANEL = (30, 36, 48)
TEXT = (235, 238, 242)
MUTED_TEXT = (150, 158, 170)
GREEN = (22, 120, 60)
RED = (180, 30, 30)
YELLOW = (230, 180, 40)
BLUE = (30, 90, 180)
PURPLE = (120, 60, 160)
BAR_OFF = (60, 66, 80)


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int
    color: tuple[int, int, int]


@dataclass(frozen=True)
class Text:
    x: int
    y: int
    text: str
    size: int
    color: tuple[int, int, int] = TEXT
    bold: bool = False
    anchor: str = "la"   # Pillow-Anker: la = links oben, ra = rechts oben


def _call_type_text(status: DisplayStatus) -> str:
    if status.network == "FM":
        return "FM-Funknetz · nur Empfang"
    art = "Privatruf" if status.call_type == "private" else "Gruppenruf"
    slot = f" · Zeitschlitz {status.timeslot}" if status.timeslot else ""
    return art + slot


def _state_text(status: DisplayStatus) -> tuple[str, tuple[int, int, int]]:
    if status.transmitting:
        return "sendet", (255, 120, 120)
    if status.ready:
        return "verbunden", (90, 210, 120)
    if status.talkgroup is None:
        return "nicht verbunden", YELLOW
    return "verbinde …", YELLOW


def _duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds} s"
    return f"{seconds // 60}:{seconds % 60:02d} min"


def layout(status: DisplayStatus, width: int = WIDTH, height: int = HEIGHT) -> list:
    """Liste aus Box/Text in Zeichenreihenfolge."""
    ops: list = [Box(0, 0, width, height, BACKGROUND)]
    pad = 24

    # --- Kopfzeile
    ops.append(Box(0, 0, width, 64, PANEL))
    badge = PURPLE if status.network == "FM" else BLUE
    ops.append(Box(pad, 10, 96, 44, badge))
    ops.append(Text(pad + 48, 32, status.network, 30, TEXT, True, "mm"))
    state, color = _state_text(status)
    ops.append(Text(pad + 120, 14, state, 30, color, True))
    right = status.clock
    if status.ip:
        right = f"{status.ip}   {status.clock}"
    ops.append(Text(width - pad, 14, right, 30, MUTED_TEXT, False, "ra"))

    # --- Talkgroup
    y = 74
    if status.talkgroup is None:
        ops.append(Text(pad, y, "Keine Talkgroup", 64, MUTED_TEXT, True))
    else:
        ops.append(Text(pad, y, f"TG {status.talkgroup}", 72, TEXT, True))
        if status.talkgroup_name:
            ops.append(Text(pad, y + 84, status.talkgroup_name[:36], 40, TEXT))
    ops.append(Text(width - pad, y + 28, _call_type_text(status), 28, MUTED_TEXT, False, "ra"))

    # --- Band „wer spricht“
    band_y, band_h = 210, 150
    if status.transmitting:
        ops.append(Box(0, band_y, width, band_h, RED))
        ops.append(Text(width // 2, band_y + band_h // 2, "SENDEN", 96, TEXT, True, "mm"))
    elif status.speaker is not None:
        sp = status.speaker
        ops.append(Box(0, band_y, width, band_h, GREEN))
        ops.append(Text(pad, band_y + 12, sp.callsign, 80, TEXT, True))
        if sp.name:
            ops.append(Text(width - pad, band_y + 30, sp.name, 52, TEXT, False, "ra"))
        details = [part for part in (
            sp.country,
            f"TG {sp.talkgroup}" if sp.talkgroup is not None else "",
            _duration(sp.seconds) if sp.seconds else "",
        ) if part]
        if details:
            ops.append(Text(pad, band_y + 108, " · ".join(details), 30, TEXT))
    else:
        ops.append(Box(0, band_y, width, band_h, PANEL))
        ops.append(Text(width // 2, band_y + band_h // 2, "Ruhe – niemand spricht",
                        44, MUTED_TEXT, False, "mm"))

    # --- Zuletzt gehört (links)
    list_y = band_y + band_h + 16
    ops.append(Text(pad, list_y, "Zuletzt gehört", 26, MUTED_TEXT, True))
    if not status.recent:
        ops.append(Text(pad, list_y + 40, "noch niemand", 30, MUTED_TEXT))
    for index, heard in enumerate(status.recent[:4]):
        row_y = list_y + 38 + index * 46
        label = heard.callsign.replace("DMR-ID ", "ID ")[:10]
        ops.append(Text(pad, row_y, label, 32, TEXT, True))
        if heard.name:
            ops.append(Text(pad + 200, row_y + 2, heard.name[:14], 30, TEXT))
        tail = " · ".join(p for p in (
            f"TG {heard.talkgroup}" if heard.talkgroup is not None else "", heard.ago) if p)
        if tail:
            ops.append(Text(660, row_y + 4, tail, 26, MUTED_TEXT, False, "ra"))

    # --- Lautstärke, AGC, Stumm (rechts)
    vx = 700
    ops.append(Text(vx, list_y, "Lautstärke", 26, MUTED_TEXT, True))
    level, levels = status.volume_level, max(1, status.volume_levels)
    ops.append(Text(width - pad, list_y - 6, f"{level}/{levels}", 40, TEXT, True, "ra"))
    bar_w = (width - pad - vx) // levels
    for step in range(levels):
        filled = step < level and not status.muted
        h = 20 + step * 6
        ops.append(Box(vx + step * bar_w, list_y + 110 - h, bar_w - 6, h,
                       GREEN if filled else BAR_OFF))
    ops.append(Text(vx, list_y + 128, f"AGC {'an' if status.agc else 'aus'}", 30, TEXT))
    if status.muted:
        ops.append(Box(width - pad - 150, list_y + 124, 150, 44, RED))
        ops.append(Text(width - pad - 75, list_y + 146, "STUMM", 30, TEXT, True, "mm"))
    return ops


# ------------------------------------------------------------------ Pillow
FONT_DIRS = (
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("C:/Windows/Fonts"),
)
FONT_FILES = {False: ("DejaVuSans.ttf", "arial.ttf"), True: ("DejaVuSans-Bold.ttf", "arialbd.ttf")}

_font_cache: dict = {}


def _font(size: int, bold: bool):
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    from PIL import ImageFont

    font = None
    for folder in FONT_DIRS:
        for name in FONT_FILES[bold]:
            path = folder / name
            if path.is_file():
                try:
                    font = ImageFont.truetype(str(path), size)
                    break
                except OSError:
                    continue
        if font is not None:
            break
    if font is None:
        try:
            font = ImageFont.load_default(size)   # Pillow ≥ 10.1 (eingebaute Schrift)
        except TypeError:
            font = ImageFont.load_default()
    _font_cache[key] = font
    return font


def render_image(status: DisplayStatus, width: int = WIDTH, height: int = HEIGHT):
    """Zeichnet den Status in ein Pillow-RGB-Bild."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    for op in layout(status, width, height):
        if isinstance(op, Box):
            draw.rectangle([op.x, op.y, op.x + op.w - 1, op.y + op.h - 1], fill=op.color)
        else:
            draw.text((op.x, op.y), op.text, fill=op.color,
                      font=_font(op.size, op.bold), anchor=op.anchor)
    return image


def render_message(text: str, width: int = WIDTH, height: int = HEIGHT):
    """Einfaches Bild mit einer Zeile (z. B. beim Beenden der Box)."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (width, height), BACKGROUND)
    ImageDraw.Draw(image).text((width // 2, height // 2), text, fill=MUTED_TEXT,
                               font=_font(44, False), anchor="mm")
    return image
