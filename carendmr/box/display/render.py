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
    if status.network == "YSF":
        return f"YSF · Raum {status.room}" if status.room else "YSF"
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


HOTLIST_Y, HOTLIST_H = 182, 84
BAND_Y = HOTLIST_Y + HOTLIST_H + 10


def hotlist_zones(width: int = WIDTH, height: int = HEIGHT) -> list[tuple[int, Box]]:
    """Antippbare Felder der Hotlist-Plätze 1–4 als (Platz, Rechteck)."""
    pad, gap = 24, 12
    w = (width - 2 * pad - 3 * gap) // 4
    return [(slot, Box(pad + (slot - 1) * (w + gap), HOTLIST_Y, w, HOTLIST_H, PANEL))
            for slot in range(1, 5)]


def zone_at(x: float, y: float, width: int = WIDTH, height: int = HEIGHT) -> int | None:
    """Platz 1–4 unter dem Fingerpunkt (Bildschirm-Pixel) oder None."""
    for slot, zone in hotlist_zones(width, height):
        if zone.x <= x < zone.x + zone.w and zone.y <= y < zone.y + zone.h:
            return slot
    return None


def _short_ago(text: str) -> str:
    return (text.replace(" Sekunden", " s").replace(" Minuten", " Min.")
            .replace(" Stunden", " Std."))


def layout(status: DisplayStatus, width: int = WIDTH, height: int = HEIGHT) -> list:
    """Liste aus Box/Text in Zeichenreihenfolge."""
    ops: list = [Box(0, 0, width, height, BACKGROUND)]
    pad = 24

    # --- Kopfzeile
    ops.append(Box(0, 0, width, 64, PANEL))
    badge = PURPLE if status.network in ("FM", "YSF") else BLUE
    ops.append(Box(pad, 10, 96, 44, badge))
    ops.append(Text(pad + 48, 32, status.network, 30, TEXT, True, "mm"))
    state, color = _state_text(status)
    ops.append(Text(pad + 120, 14, state, 30, color, True))
    right = status.clock
    if status.ip:
        right = f"{status.ip}   {status.clock}"
    ops.append(Text(width - pad, 14, right, 30, MUTED_TEXT, False, "ra"))

    # --- Talkgroup
    y = 70
    if status.talkgroup is None:
        ops.append(Text(pad, y, "Keine Talkgroup", 56, MUTED_TEXT, True))
    else:
        prefix = "YSF" if status.network == "YSF" else "TG"
        ops.append(Text(pad, y, f"{prefix} {status.talkgroup}", 60, TEXT, True))
        if status.talkgroup_name:
            ops.append(Text(pad, y + 68, status.talkgroup_name[:40], 34, TEXT))
    ops.append(Text(width - pad, y + 20, _call_type_text(status), 28, MUTED_TEXT, False, "ra"))

    # --- Hotlist-Plätze 1–4 (antippen = wie Taste Platz 1–4)
    for zone_slot, zone in hotlist_zones(width, height):
        slot = next((h for h in status.hotlist if h.slot == zone_slot), None)
        active = slot is not None and slot.active
        ops.append(Box(zone.x, zone.y, zone.w, zone.h, BLUE if active else PANEL))
        ops.append(Text(zone.x + 10, zone.y + 6, str(zone_slot), 22, MUTED_TEXT if not active else TEXT, True))
        if slot is None or slot.talkgroup is None:
            ops.append(Text(zone.x + zone.w // 2, zone.y + zone.h // 2, "frei", 26, MUTED_TEXT, False, "mm"))
            continue
        ops.append(Text(zone.x + 40, zone.y + 6, str(slot.talkgroup), 32, TEXT, True))
        if slot.name:
            ops.append(Text(zone.x + 10, zone.y + 46, slot.name[:15], 24, TEXT))

    # --- Band „wer spricht“
    band_y, band_h = BAND_Y, 124
    if status.transmitting:
        ops.append(Box(0, band_y, width, band_h, RED))
        ops.append(Text(width // 2, band_y + band_h // 2, "SENDEN", 88, TEXT, True, "mm"))
    elif status.speaker is not None:
        sp = status.speaker
        ops.append(Box(0, band_y, width, band_h, GREEN))
        ops.append(Text(pad, band_y + 6, sp.callsign, 68, TEXT, True))
        if sp.name:
            ops.append(Text(width - pad, band_y + 18, sp.name[:22], 46, TEXT, False, "ra"))
        details = [part for part in (
            sp.city,
            sp.country,
            f"TG {sp.talkgroup}" if sp.talkgroup is not None else "",
            _duration(sp.seconds) if sp.seconds else "",
        ) if part]
        if details:
            ops.append(Text(pad, band_y + 84, " · ".join(details), 28, TEXT))
    else:
        ops.append(Box(0, band_y, width, band_h, PANEL))
        ops.append(Text(width // 2, band_y + band_h // 2, "Ruhe – niemand spricht",
                        40, MUTED_TEXT, False, "mm"))

    # --- Zuletzt gehört (links)
    list_y = band_y + band_h + 10
    list_right = 740
    ops.append(Text(pad, list_y, "Zuletzt gehört", 24, MUTED_TEXT, True))
    if not status.recent:
        ops.append(Text(pad, list_y + 36, "noch niemand", 28, MUTED_TEXT))
    for index, heard in enumerate(status.recent[:3]):
        row_y = list_y + 34 + index * 44
        label = heard.callsign.replace("DMR-ID ", "ID ")[:10]
        ops.append(Text(pad, row_y, label, 30, TEXT, True))
        who = " · ".join(p for p in (heard.name, heard.city) if p)
        if who:
            ops.append(Text(pad + 190, row_y + 2, who[:27], 26, TEXT))
        tail = " · ".join(p for p in (
            f"TG {heard.talkgroup}" if heard.talkgroup not in (None, status.talkgroup) else "",
            _short_ago(heard.ago)) if p)
        if tail:
            ops.append(Text(list_right, row_y + 4, tail, 24, MUTED_TEXT, False, "ra"))

    # --- Lautstärke, AGC, Stumm (rechts)
    vx = 770
    ops.append(Text(vx, list_y + 2, "Lautstärke", 22, MUTED_TEXT, True))
    level, levels = status.volume_level, max(1, status.volume_levels)
    ops.append(Text(width - pad, list_y - 2, f"{level}/{levels}", 28, TEXT, True, "ra"))
    bar_w = (width - pad - vx) // levels
    for step in range(levels):
        filled = step < level and not status.muted
        h = 14 + step * 5
        ops.append(Box(vx + step * bar_w, list_y + 100 - h, bar_w - 5, h,
                       GREEN if filled else BAR_OFF))
    agc_color = GREEN if status.agc else BAR_OFF
    ops.append(Box(vx, list_y + 110, 116, 40, agc_color))
    ops.append(Text(vx + 58, list_y + 130, "AGC an" if status.agc else "AGC aus", 22, TEXT, True, "mm"))
    if status.muted:
        ops.append(Box(width - pad - 110, list_y + 110, 110, 40, RED))
        ops.append(Text(width - pad - 55, list_y + 130, "STUMM", 22, TEXT, True, "mm"))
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
