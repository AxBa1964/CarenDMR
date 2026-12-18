"""Bildaufbau des DigiFunkPortable (320 × 480 hochkant, Touch-Knöpfe).

``layout`` ist reine Logik (Rechtecke und Texte, ohne Pillow testbar), ``zones``
liefert die antippbaren Felder als (Tastenname, Rechteck). Die Tastennamen sind
die der Box (``carendmr/box/keypad/controller.py``), damit dieselben Gesten gelten.

Aufteilung (von oben, wie ein Handy gehalten):
- Kopfzeile: Netz, Verbindungszustand, Uhrzeit
- Talkgroup groß mit Name, Rufart, Lautstärke
- Band „wer spricht“
- Hotlist 1–4 (2 × 2), Knöpfe − + ◯
- unten großer PTT-Knopf (halten = senden)
"""
from __future__ import annotations

from carendmr.box.display.render import (
    BACKGROUND, BLUE, GREEN, MUTED_TEXT, PANEL, PURPLE, RED, TEXT, Box, Text,
    _call_type_text, _font, _state_text,
)
from carendmr.box.display.status import DisplayStatus
from carendmr.box.keypad.controller import FAV, LOUDER, POWER, PTT, QUIETER

WIDTH, HEIGHT = 320, 480          # hochkant, wie ein Handy (Wunsch Axel 18.12.)
PAD, GAP = 6, 6
HEADER_H = 34
INNER_W = WIDTH - 2 * PAD
TG_Y = HEADER_H + 4
BAND_Y, BAND_H = 124, 60
HOT_Y, HOT_H = BAND_Y + BAND_H + GAP, 56          # 2 × 2 Plätze
CTRL_Y = HOT_Y + 2 * HOT_H + GAP * 2
CTRL_H = 60
PTT_Y = CTRL_Y + CTRL_H + GAP
PTT_H = HEIGHT - PAD - PTT_Y

# Nur Zeichen, die auch Pillows Ersatzschrift kennt (ohne DejaVu kamen „−“ und „◯“ als Kästchen, 18.12.).
MENU_ZONE = Box(WIDTH - PAD - 70, 3, 70, HEADER_H - 6, BLUE)

CONTROL_LABELS = {QUIETER: "-", LOUDER: "+", POWER: "Stumm"}


def _row(keys, y: int, h: int) -> list[tuple[str, Box]]:
    w = (INNER_W - GAP * (len(keys) - 1)) // len(keys)
    return [(key, Box(PAD + i * (w + GAP), y, w, h, PANEL)) for i, key in enumerate(keys)]


def zones(width: int = WIDTH, height: int = HEIGHT) -> list[tuple[str, Box]]:
    """Antippbare Felder (Tastenname, Rechteck) für 320 × 480 hochkant."""
    result = _row(FAV[:2], HOT_Y, HOT_H) + _row(FAV[2:], HOT_Y + HOT_H + GAP, HOT_H)
    result += _row((QUIETER, LOUDER, POWER), CTRL_Y, CTRL_H)
    result.append((PTT, Box(PAD, PTT_Y, INNER_W, PTT_H, PANEL)))
    return result


def key_at(x: float, y: float, width: int = WIDTH, height: int = HEIGHT) -> str | None:
    """Tastenname unter dem Fingerpunkt (Bildschirm-Pixel) oder None."""
    for key, zone in zones(width, height):
        if zone.x <= x < zone.x + zone.w and zone.y <= y < zone.y + zone.h:
            return key
    return None


def layout(status: DisplayStatus, width: int = WIDTH, height: int = HEIGHT) -> list:
    """Liste aus Box/Text in Zeichenreihenfolge."""
    ops: list = [Box(0, 0, WIDTH, HEIGHT, BACKGROUND)]
    zone = dict(zones())
    mid = WIDTH // 2

    # --- Kopfzeile
    ops.append(Box(0, 0, WIDTH, HEADER_H, PANEL))
    badge = PURPLE if status.network in ("FM", "YSF") else BLUE
    ops.append(Box(PAD, 4, 50, HEADER_H - 8, badge))
    ops.append(Text(PAD + 25, HEADER_H // 2, status.network, 15, TEXT, True, "mm"))
    state, color = _state_text(status)
    ops.append(Text(PAD + 58, 9, state.replace("…", "..."), 14, color, True))
    menu = MENU_ZONE
    ops.append(Text(menu.x - 8, 8, status.clock, 16, MUTED_TEXT, False, "ra"))
    ops.append(Box(menu.x, menu.y, menu.w, menu.h, BLUE))
    ops.append(Text(menu.x + menu.w // 2, menu.y + menu.h // 2, "Menü", 15, TEXT, True, "mm"))

    # --- Talkgroup
    if status.talkgroup is None:
        ops.append(Text(PAD, TG_Y + 4, "Keine Talkgroup", 26, MUTED_TEXT, True))
    else:
        prefix = "YSF" if status.network == "YSF" else "TG"
        ops.append(Text(PAD, TG_Y, f"{prefix} {status.talkgroup}", 34, TEXT, True))
        if status.talkgroup_name:
            ops.append(Text(PAD, TG_Y + 42, status.talkgroup_name[:24], 20, TEXT))
    vol = "stumm" if status.muted else f"Lautst. {status.volume_level}/{max(1, status.volume_levels)}"
    ops.append(Text(PAD, TG_Y + 68, _call_type_text(status)[:28], 13, MUTED_TEXT))
    ops.append(Text(WIDTH - PAD, TG_Y + 68, vol, 13, MUTED_TEXT, False, "ra"))

    # --- Band „wer spricht“
    if status.transmitting:
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, RED))
        ops.append(Text(mid, BAND_Y + BAND_H // 2, "SENDEN", 32, TEXT, True, "mm"))
    elif status.speaker is not None:
        sp = status.speaker
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, GREEN))
        ops.append(Text(PAD + 6, BAND_Y + 4, sp.callsign[:12], 26, TEXT, True))
        detail = " · ".join(p for p in (sp.name, sp.city) if p)
        if detail:
            ops.append(Text(PAD + 6, BAND_Y + 36, detail[:30], 15, TEXT))
    else:
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, PANEL))
        last = status.recent[0].callsign if status.recent else ""
        text = f"Ruhe · zuletzt {last}" if last else "Ruhe - niemand spricht"
        ops.append(Text(mid, BAND_Y + BAND_H // 2, text[:30], 16, MUTED_TEXT, False, "mm"))

    # --- Hotlist 1–4 (2 × 2)
    for index, key in enumerate(FAV, start=1):
        box = zone[key]
        slot = next((h for h in status.hotlist if h.slot == index), None)
        active = slot is not None and slot.active
        ops.append(Box(box.x, box.y, box.w, box.h, BLUE if active else PANEL))
        ops.append(Text(box.x + 5, box.y + 3, str(index), 13, TEXT if active else MUTED_TEXT, True))
        if slot is None or slot.talkgroup is None:
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, "frei", 16, MUTED_TEXT, False, "mm"))
            continue
        ops.append(Text(box.x + box.w // 2, box.y + 19, str(slot.talkgroup)[:7], 20, TEXT, True, "mm"))
        if slot.name:
            ops.append(Text(box.x + box.w // 2, box.y + 42, slot.name[:16], 14, TEXT, False, "mm"))

    # --- Knöpfe − + ◯
    for key, label in CONTROL_LABELS.items():
        box = zone[key]
        color = RED if key == POWER and status.muted else PANEL
        ops.append(Box(box.x, box.y, box.w, box.h, color))
        size = 18 if key == POWER else 34
        ops.append(Text(box.x + box.w // 2, box.y + box.h // 2 - 7, label, size, TEXT, True, "mm"))
        if key == POWER:
            ops.append(Text(box.x + box.w // 2, box.y + box.h - 10, "3 s halten = aus", 11,
                            MUTED_TEXT, False, "mm"))

    # --- PTT (unten, ganze Breite)
    box = zone[PTT]
    ops.append(Box(box.x, box.y, box.w, box.h, RED if status.transmitting else (90, 30, 30)))
    ops.append(Text(mid, box.y + box.h // 2 - 10, "PTT", 34, TEXT, True, "mm"))
    ops.append(Text(mid, box.y + box.h // 2 + 22,
                    "sendet" if status.transmitting else "halten = senden", 14, TEXT, False, "mm"))
    return ops


def render_image(status, width: int = WIDTH, height: int = HEIGHT):
    """Zeichnet in ein Pillow-RGB-Bild (320 × 480; der Framebuffer skaliert sonst).

    ``status`` ist ein ``DisplayStatus`` (Betriebsseite) oder ein Paar
    ``(DisplayStatus, UiView)`` – dann zeigt eine andere Seite ihr eigenes Bild."""
    from PIL import Image, ImageDraw

    ops = None
    if isinstance(status, tuple):
        status, view = status
        if view.page != "main":
            from .pages import page_layout

            ops = page_layout(view, status.clock)
    if ops is None:
        ops = layout(status)
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    for op in ops:
        if isinstance(op, Box):
            draw.rectangle([op.x, op.y, op.x + op.w - 1, op.y + op.h - 1], fill=op.color)
        else:
            draw.text((op.x, op.y), op.text, fill=op.color,
                      font=_font(op.size, op.bold), anchor=op.anchor)
    return image


def render_message(text: str, width: int = WIDTH, height: int = HEIGHT):
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    ImageDraw.Draw(image).text((WIDTH // 2, HEIGHT // 2), text, fill=MUTED_TEXT,
                               font=_font(22, False), anchor="mm")
    return image
