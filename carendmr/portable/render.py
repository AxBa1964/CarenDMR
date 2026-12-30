"""Bildaufbau des DigiFunkPortable (480 × 320 quer, Touch-Knöpfe; seit 0.2.1.413).

``layout`` ist reine Logik (Rechtecke und Texte, ohne Pillow testbar), ``zones``
liefert die antippbaren Felder als (Tastenname, Rechteck). Die Tastennamen sind
die der Box (``carendmr/box/keypad/controller.py``), damit dieselben Gesten gelten.

Aufteilung (von oben, Gerät quer in der portablen Box, Axel 24.12.2026):
- Kopfzeile: Netz, Verbindungszustand, Uhrzeit, Menü
- Talkgroup groß mit Name, Rufart, Lautstärke
- Band „wer spricht“
- Hotlist 1–4 nebeneinander
- unten „TG eingeben“ und „Zuletzt gehört“ (seit 0.2.1.420 ohne PTT-Feld: gesendet wird mit
  der Sprechtaste am Handmikro, Axel 25.12.)

Seit 0.2.1.419 (Axel 25.12.) sind − + und Stumm nicht mehr auf dem Bildschirm (dafür gibt es
die Tasten neben dem Display, Ausschalten steht im Menü). Beim Blättern mit ◀/▶ zeigt das Band
blau den geblätterten Favoriten; OK oder Tippen aufs Band verbindet.

Das Bild wird immer quer gezeichnet. Das Display bleibt im Overlay hochkant (``rotate=0``,
320 × 480); ``to_panel`` dreht das Bild um 90° oder 270° (``rotation`` in
``portable.local.json``), passend dazu dreht ``screen_point`` die Touch-Punkte.
"""
from __future__ import annotations

from dataclasses import replace

from dataclasses import dataclass

from carendmr.box.display.render import (
    BACKGROUND, BLUE, GREEN, MUTED_TEXT, PANEL, PURPLE, RED, TEXT, YELLOW, Box, Text,
    _call_type_text, _font, _state_text,
)
from carendmr.box.display.status import DisplayStatus
from carendmr.box.keypad.controller import FAV

WIDTH, HEIGHT = 480, 320          # quer (portable Box, Axel 24.12.2026)
PANEL_W, PANEL_H = 320, 480       # das Display selbst (Overlay rotate=0)
ROTATIONS = (90, 270)
PAD, GAP = 6, 6
HEADER_H = 34
INNER_W = WIDTH - 2 * PAD
TG_Y = HEADER_H + 4
BAND_Y, BAND_H = 124, 54
HOT_Y, HOT_H = BAND_Y + BAND_H + GAP, 58          # 4 Plätze nebeneinander
CTRL_Y = HOT_Y + HOT_H + GAP
CTRL_H = HEIGHT - PAD - CTRL_Y

# Nur Zeichen, die auch Pillows Ersatzschrift kennt (ohne DejaVu kamen „−“ und „◯“ als Kästchen, 18.12.).
MENU_ZONE = Box(WIDTH - PAD - 70, 3, 70, HEADER_H - 6, BLUE)
# Trefferfläche von „Menü“ größer als gezeichnet: rechte Kopfzeile bis 12 px darunter (0.2.1.433)
MENU_HIT = Box(WIDTH - PAD - 90, 0, 90 + PAD, HEADER_H + 12, BLUE)

ENTRY_KEY, HEARD_KEY = "open:entry", "open:heard"     # Seiten statt Controller-Tasten
MUTE_KEY = "do:mute"                                  # Stumm-Feld dazwischen (0.2.1.434)
CONTROL_LABELS = {ENTRY_KEY: "TG eingeben", HEARD_KEY: "Zuletzt gehört"}
MUTE_W = 60
ENTRY_W = (INNER_W - MUTE_W - 2 * GAP) // 2


@dataclass(frozen=True)
class Icon:
    """Lautsprecher-Symbol (0.2.1.434); ``crossed`` = stumm (durchgestrichen)."""
    x: int
    y: int
    crossed: bool
    color: tuple


@dataclass(frozen=True)
class Photo:
    """Bild der QSO-Seite (0.2.1.441): ``key`` = Rufzeichen im Bildspeicher von ``qso``."""
    x: int
    y: int
    w: int
    h: int
    key: str


QSO_ZONE = Box(WIDTH - PAD - 84, BAND_Y + 6, 78, BAND_H - 12, GREEN)   # „QSO“ im grünen Band
# Netz-Schild links oben: antippen = DMR/YSF wechseln (0.2.1.445); REC = laufende Aufnahme
NET_ZONE = Box(PAD, 4, 50, HEADER_H - 8, BLUE)
NET_HIT = Box(0, 0, PAD + 56, HEADER_H + 6, BLUE)
REC_ZONE = Box(WIDTH - PAD - 70 - 226, 4, 76, HEADER_H - 8, RED)
QSO_GREEN = (20, 90, 40)


def draw_icon(draw, icon: Icon) -> None:
    cx, cy, c = icon.x - 6, icon.y, icon.color
    draw.rectangle([cx - 14, cy - 7, cx - 6, cy + 7], fill=c)
    draw.polygon([(cx - 6, cy - 7), (cx + 6, cy - 17), (cx + 6, cy + 17), (cx - 6, cy + 7)], fill=c)
    if icon.crossed:
        draw.line([(cx + 11, cy - 8), (cx + 25, cy + 8)], fill=c, width=4)
        draw.line([(cx + 11, cy + 8), (cx + 25, cy - 8)], fill=c, width=4)
    else:
        draw.arc([cx + 2, cy - 12, cx + 18, cy + 12], -50, 50, fill=c, width=3)
        draw.arc([cx - 2, cy - 20, cx + 26, cy + 20], -50, 50, fill=c, width=3)
BROWSE_KEY = "browse"                                 # Band beim Blättern: Tippen = verbinden
BROWSE_ZONE = Box(PAD, BAND_Y, INNER_W, BAND_H, BLUE)
INTERNET_COLORS = {"WLAN": GREEN, "LTE": TEXT, "offline": RED}   # Kopfzeile (0.2.1.421)
BAR_EMPTY = (62, 70, 84)          # LTE-Balken leer (0.2.1.448)
BAR_W, BAR_GAP, BARS_W = 3, 1, 15  # vier Balken: 4 × 3 px + 3 × 1 px


def _row(keys, y: int, h: int) -> list[tuple[str, Box]]:
    w = (INNER_W - GAP * (len(keys) - 1)) // len(keys)
    return [(key, Box(PAD + i * (w + GAP), y, w, h, PANEL)) for i, key in enumerate(keys)]


def zones(width: int = WIDTH, height: int = HEIGHT) -> list[tuple[str, Box]]:
    """Antippbare Felder (Tastenname, Rechteck) für 480 × 320 quer."""
    result = _row(FAV, HOT_Y, HOT_H)
    result.append((ENTRY_KEY, Box(PAD, CTRL_Y, ENTRY_W, CTRL_H, PANEL)))
    result.append((MUTE_KEY, Box(PAD + ENTRY_W + GAP, CTRL_Y, MUTE_W, CTRL_H, PANEL)))
    right = PAD + ENTRY_W + MUTE_W + 2 * GAP
    result.append((HEARD_KEY, Box(right, CTRL_Y, PAD + INNER_W - right, CTRL_H, PANEL)))
    return result


def to_panel(image, rotation: int = 90, width: int = PANEL_W, height: int = PANEL_H):
    """Quer gezeichnetes Bild für das hochkant eingestellte Display drehen.

    Ist der Framebuffer selbst quer (Overlay mit rotate=90/270), bleibt das Bild ungedreht."""
    if width >= height or image.size[0] < image.size[1]:
        return image
    return image.rotate(270 if rotation == 270 else 90, expand=True)


def screen_point(px: float, py: float, rotation: int = 90) -> tuple[float, float]:
    """Punkt auf dem hochkant eingestellten Display (320 × 480) → Punkt im Querbild (480 × 320).

    Umkehrung von ``to_panel`` (Pillow dreht gegen den Uhrzeigersinn)."""
    if rotation == 270:
        return py, HEIGHT - 1 - px
    return WIDTH - 1 - py, px


def short_version() -> str:
    """Kurze Versionsnummer für die Kopfzeile: nur die letzte Zahl, z. B. „v434“ (Axel 26.12.2026)."""
    try:
        from carendmr.version import __version__
    except Exception:
        return ""
    return "v" + str(__version__).rsplit(".", 1)[-1]


def key_at(x: float, y: float, width: int = WIDTH, height: int = HEIGHT) -> str | None:
    """Tastenname unter dem Fingerpunkt (Bildschirm-Pixel) oder None."""
    for key, zone in zones(width, height):
        if zone.x <= x < zone.x + zone.w and zone.y <= y < zone.y + zone.h:
            return key
    return None


LINK_COLORS = {"green": GREEN, "yellow": (240, 192, 64), "red": RED, "grey": MUTED_TEXT}


MIN_TEXT_SIZE = 11
_width_cache: dict = {}


def text_width(text: str, size: int, bold: bool) -> float:
    key = (text, size, bold)
    if key not in _width_cache:
        if len(_width_cache) > 4000:
            _width_cache.clear()
        _width_cache[key] = _font(size, bold).getlength(text)
    return _width_cache[key]


def text_room(op, boxes) -> float:
    """Platz für einen Text: im kleinsten Knopf/Feld, das ihn umgibt, sonst bis zum Bildrand."""
    inside = [b for b in boxes if b.w < WIDTH - 1 and b.h < HEIGHT - 1
              and b.x <= op.x <= b.x + b.w and b.y <= op.y <= b.y + b.h]
    box = min(inside, key=lambda b: b.w * b.h) if inside else None
    left, right = (box.x + 3, box.x + box.w - 3) if box else (1, WIDTH - 1)
    kind = (op.anchor or "la")[0]
    if kind == "m":
        return 2 * min(op.x - left, right - op.x)
    if kind == "r":
        return op.x - left
    return right - op.x


def fit_texts(ops: list) -> list:
    """Kein Text läuft aus Knopf oder Bildrand (Axel 26.12., 0.2.1.447): erst kleiner,
    höchstens bis 60 % bzw. 11 Punkt, dann hinten gekürzt mit „..“."""
    out: list = []
    boxes: list = []
    for op in ops:
        if isinstance(op, Box):
            boxes.append(op)
        elif isinstance(op, Text) and op.text:
            room = text_room(op, boxes)
            if text_width(op.text, op.size, op.bold) > room:
                size, text = op.size, op.text
                floor = max(MIN_TEXT_SIZE, int(op.size * 0.6))
                while size > floor and text_width(text, size, op.bold) > room:
                    size -= 1
                while len(text) > 1 and text_width(text, size, op.bold) > room:
                    text = text[:-3].rstrip() + ".." if len(text) > 3 else text[:-1]
                op = replace(op, text=text, size=size)
        out.append(op)
    return out


def layout(status: DisplayStatus, width: int = WIDTH, height: int = HEIGHT,
           browse: tuple | None = None, internet: str = "", friend: str = "",
           link: tuple[str, str] | None = None, rec: str = "", rec_confirm: bool = False,
           lte_bars: tuple | None = None) -> list:
    """Liste aus Box/Text in Zeichenreihenfolge.

    ``browse`` = (Talkgroup, Name) des gerade geblätterten Favoriten oder None.
    ``internet`` = „WLAN“, „LTE“ oder „offline“ (links neben der Uhr, 0.2.1.421).
    ``friend`` = Meldung „Funkfreund … auf TG …“ (Band, antippen = hin), ``link`` = (Farbe, „42 ms“)
    der Verbindungsampel (0.2.1.439). ``lte_bars`` = (0–4, live): Empfangsbalken hinter „LTE“, grau = Wert
    der letzten Einwahl bzw. von „LTE prüfen“, farbig = live über USB (0.2.1.448)."""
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
    bars = lte_bars if internet == "LTE" else None
    if internet:
        right = menu.x - 62 - (BARS_W + 4 if bars is not None else 0)
        ops.append(Text(right, 10, internet, 13, INTERNET_COLORS.get(internet, MUTED_TEXT), True, "ra"))
    if bars is not None:                                  # Empfang wie beim Handy (0.2.1.448)
        level, live = int(bars[0]), bool(bars[1])
        fill = (GREEN if level >= 3 else YELLOW if level == 2 else RED) if live else MUTED_TEXT
        x0 = menu.x - 62 - BARS_W
        for index in range(4):
            h = 4 + 3 * index
            ops.append(Box(x0 + index * (BAR_W + BAR_GAP), 23 - h, BAR_W, h,
                           fill if index < level else BAR_EMPTY))
    ops.append(Text(menu.x - 124, 11, short_version(), 12, MUTED_TEXT, False, "ra"))   # 0.2.1.434
    if rec:                                               # laufende Aufnahme (0.2.1.445)
        r = REC_ZONE
        ops.append(Box(r.x, r.y, r.w, r.h, RED))
        ops.append(Text(r.x + r.w // 2, r.y + r.h // 2, "Stopp?" if rec_confirm else f"REC {rec}",
                        13, TEXT, True, "mm"))
    elif link is not None:                                # Verbindungsampel (0.2.1.439)
        color, text = link
        ops.append(Box(menu.x - 222, 12, 10, 10, LINK_COLORS.get(color, MUTED_TEXT)))
        if text:
            ops.append(Text(menu.x - 208, 11, text, 12, MUTED_TEXT, False))
    ops.append(Box(menu.x, menu.y, menu.w, menu.h, BLUE))
    ops.append(Text(menu.x + menu.w // 2, menu.y + menu.h // 2, "Menü", 15, TEXT, True, "mm"))

    # --- Talkgroup
    if status.talkgroup is None:
        ops.append(Text(PAD, TG_Y + 4, "Keine Talkgroup", 26, MUTED_TEXT, True))
    else:
        prefix = "YSF" if status.network == "YSF" else "TG"
        ops.append(Text(PAD, TG_Y, f"{prefix} {status.talkgroup}", 34, TEXT, True))
        if status.talkgroup_name:
            ops.append(Text(PAD, TG_Y + 42, status.talkgroup_name[:36], 20, TEXT))
    vol = "stumm" if status.muted else f"Lautst. {status.volume_level}/{max(1, status.volume_levels)}"
    ops.append(Text(PAD, TG_Y + 68, _call_type_text(status)[:44], 13, MUTED_TEXT))
    ops.append(Text(WIDTH - PAD, TG_Y + 68, vol, 13, MUTED_TEXT, False, "ra"))

    # --- Band „wer spricht“ (beim Blättern: geblätterter Favorit)
    if browse is not None and not status.transmitting:
        tg, name = browse
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, BLUE))
        prefix = "YSF" if status.network == "YSF" else "TG"
        title = f"Blättern: {prefix} {tg}" + (f" {name}" if name else "")
        ops.append(Text(PAD + 6, BAND_Y + 3, title[:34], 22, TEXT, True))
        ops.append(Text(PAD + 6, BAND_Y + 33, "OK = verbinden · ◀ ▶ weiter · nach 8 s zurück"
                        .replace("◀", "<").replace("▶", ">"), 14, TEXT))
    elif status.transmitting:
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, RED))
        ops.append(Text(mid, BAND_Y + BAND_H // 2, "SENDEN", 32, TEXT, True, "mm"))
    elif status.speaker is not None:
        sp = status.speaker
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, GREEN))
        ops.append(Text(PAD + 6, BAND_Y + 3, sp.callsign[:12], 26, TEXT, True))
        detail = " · ".join(p for p in (sp.name, sp.city) if p)
        if detail:
            ops.append(Text(PAD + 6, BAND_Y + 33, detail[:36], 15, TEXT))
        q = QSO_ZONE                                      # Knopf „QSO“ rechts (0.2.1.441)
        ops.append(Box(q.x, q.y, q.w, q.h, TEXT))
        ops.append(Box(q.x + 2, q.y + 2, q.w - 4, q.h - 4, QSO_GREEN))
        ops.append(Text(q.x + q.w // 2, q.y + q.h // 2, "QSO", 22, TEXT, True, "mm"))
    elif friend:                                          # Funkfreund aktiv (0.2.1.439)
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, PURPLE))
        ops.append(Text(PAD + 6, BAND_Y + 3, friend[:38], 18, TEXT, True))
        ops.append(Text(PAD + 6, BAND_Y + 33, "antippen = auf diese TG wechseln", 14, TEXT))
    else:
        ops.append(Box(PAD, BAND_Y, INNER_W, BAND_H, PANEL))
        last = status.recent[0].callsign if status.recent else ""
        text = f"Ruhe · zuletzt {last}" if last else "Ruhe - niemand spricht"
        ops.append(Text(mid, BAND_Y + BAND_H // 2, text[:44], 16, MUTED_TEXT, False, "mm"))

    # --- Hotlist 1–4 (nebeneinander)
    for index, key in enumerate(FAV, start=1):
        box = zone[key]
        slot = next((h for h in status.hotlist if h.slot == index), None)
        active = slot is not None and slot.active
        ops.append(Box(box.x, box.y, box.w, box.h, BLUE if active else PANEL))
        ops.append(Text(box.x + 5, box.y + 3, str(index), 13, TEXT if active else MUTED_TEXT, True))
        if slot is None or slot.talkgroup is None:
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, "frei", 16, MUTED_TEXT, False, "mm"))
            continue
        ops.append(Text(box.x + box.w // 2, box.y + 20, str(slot.talkgroup)[:7], 20, TEXT, True, "mm"))
        if slot.name:
            ops.append(Text(box.x + box.w // 2, box.y + 43, slot.name[:13], 14, TEXT, False, "mm"))

    # --- TG eingeben, Zuletzt gehört
    for key, label in CONTROL_LABELS.items():
        box = zone[key]
        ops.append(Box(box.x, box.y, box.w, box.h, PANEL))
        ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, label, 20, TEXT, True, "mm"))
    box = zone[MUTE_KEY]                                  # Stumm: rot und durchgestrichen
    ops.append(Box(box.x, box.y, box.w, box.h, RED if status.muted else PANEL))
    ops.append(Icon(box.x + box.w // 2, box.y + box.h // 2, bool(status.muted), TEXT))

    return fit_texts(ops)


def render_image(status, width: int = WIDTH, height: int = HEIGHT):
    """Zeichnet in ein Pillow-RGB-Bild (480 × 320 quer; fürs Display danach ``to_panel``).

    ``status`` ist ein ``DisplayStatus`` (Betriebsseite) oder ein Paar
    ``(DisplayStatus, UiView)`` – dann zeigt eine andere Seite ihr eigenes Bild."""
    from PIL import Image, ImageDraw

    ops = None
    browse = None
    internet = ""
    friend, link, night = "", None, False
    rec, rec_confirm = "", False
    lte_bars = None
    if isinstance(status, tuple):
        status, view = status
        if (getattr(view, "dark", False) and view.page != "notice"
                and status.speaker is None and not status.transmitting):
            return Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))     # Display aus (0.2.1.426)
        if view.page != "main":
            from .pages import page_layout

            ops = page_layout(view, status.clock)
        browse = view.browse
        internet = view.internet
        friend, link = getattr(view, "friend", ""), getattr(view, "link", None)
        rec, rec_confirm = getattr(view, "rec", ""), bool(getattr(view, "rec_confirm", False))
        lte_bars = getattr(view, "lte_bars", None)
        night = bool(getattr(view, "night", False)) and view.page != "notice"
    if ops is None:
        ops = layout(status, browse=browse, internet=internet, friend=friend, link=link, rec=rec,
                     rec_confirm=rec_confirm, lte_bars=lte_bars)
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    for op in ops:
        if isinstance(op, Box):
            draw.rectangle([op.x, op.y, op.x + op.w - 1, op.y + op.h - 1], fill=op.color)
        elif isinstance(op, Icon):
            draw_icon(draw, op)
        elif isinstance(op, Photo):
            from .qso import thumbnail

            picture = thumbnail(op.key)
            if picture is not None:
                image.paste(picture, (op.x + (op.w - picture.width) // 2, op.y + (op.h - picture.height) // 2))
        else:
            draw.text((op.x, op.y), op.text, fill=op.color,
                      font=_font(op.size, op.bold), anchor=op.anchor)
    if night:                                             # Nachts dunkel (0.2.1.439)
        from .operation_settings import NIGHT_DIM

        image = image.point(lambda value: int(value * NIGHT_DIM))
    return image


def render_notice(kind: str):
    """Meldung beim Beenden als Bild (0.2.1.430), z. B. „Gerät fährt herunter“."""
    from .pages import NOTICE, UiView

    return render_image((DisplayStatus(), UiView(NOTICE, notice=kind)))


def render_message(text: str, width: int = WIDTH, height: int = HEIGHT):
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    ImageDraw.Draw(image).text((WIDTH // 2, HEIGHT // 2), text, fill=MUTED_TEXT,
                               font=_font(22, False), anchor="mm")
    return image
