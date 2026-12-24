"""Weitere Seiten des DigiFunkPortable: Menü, Favoriten, TG-Eingabe, Zuletzt gehört.

Reine Logik wie ``render.layout``: ``page_layout(view)`` liefert Box/Text, ``page_zones(view)``
die antippbaren Felder als (Aktion, Rechteck). Aktionen sind Texte, z. B. ``"back"``,
``"open:favs"``, ``"row:2"``, ``"up"``, ``"digit:7"``, ``"del"``, ``"ok"``.
Nur Zeichen aus Latin-1 (Pillows Ersatzschrift ohne DejaVu kennt nicht mehr).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from carendmr.box.display.render import (
    BACKGROUND, BLUE, GREEN, MUTED_TEXT, PANEL, TEXT, Box, Text,
)

from .render import GAP, HEADER_H, HEIGHT, INNER_W, PAD, WIDTH

MAIN, MENU, FAVS, ENTRY, HEARD = "main", "menu", "favs", "entry", "heard"
TITLES = {MENU: "Menü", FAVS: "Favoriten", ENTRY: "TG eingeben", HEARD: "Zuletzt gehört"}
MENU_ITEMS = ((FAVS, "Favoriten"), (ENTRY, "TG eingeben"), (HEARD, "Zuletzt gehört"),
              (MAIN, "Zurück"))
ANNOUNCE_ACTION = "toggle:announce"     # Menüknopf „Ansagen: Ein/Aus“ (0.2.1.400)
ROWS_PER_PAGE = 5                # quer 480 × 320 (0.2.1.413)
MAX_DIGITS = 7
BACK_ZONE = Box(WIDTH - PAD - 80, 3, 80, HEADER_H - 6, BLUE)
LIST_Y = HEADER_H + GAP
ROW_H = 46
SCROLL_W = 84                    # Auf/Ab als Spalte rechts neben der Liste
LIST_W = INNER_W - SCROLL_W - GAP
ENTRY_FIELD_H = 56
MENU_COLUMNS = 2
KEYPAD = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("del", "0", "ok"))
KEY_LABELS = {"del": "<-", "ok": "OK"}


@dataclass(frozen=True)
class Row:
    title: str
    detail: str = ""
    active: bool = False


@dataclass(frozen=True)
class UiView:
    page: str = MAIN
    offset: int = 0
    digits: str = ""
    rows: tuple[Row, ...] = field(default_factory=tuple)
    total: int = 0                   # Einträge insgesamt (Blättern)
    announce: bool = False           # Sprachansagen eingeschaltet (Menüknopf)


def _grid(keys_rows, top: int, bottom: int, left: int = PAD, width: int = INNER_W):
    rows = len(keys_rows)
    h = (bottom - top - GAP * (rows - 1)) // rows
    result = []
    for r, keys in enumerate(keys_rows):
        w = (width - GAP * (len(keys) - 1)) // len(keys)
        for c, key in enumerate(keys):
            result.append((key, Box(left + c * (w + GAP), top + r * (h + GAP), w, h, PANEL)))
    return result


def menu_actions() -> list[str]:
    """Menüknöpfe in Lesereihenfolge (F1–F4 wählen die ersten vier, 0.2.1.413)."""
    keys = [f"open:{page}" for page, _ in MENU_ITEMS]
    keys.insert(len(keys) - 1, ANNOUNCE_ACTION)       # vor „Zurück“
    return keys


def page_zones(view: UiView) -> list[tuple[str, Box]]:
    zones: list[tuple[str, Box]] = [("back", BACK_ZONE)]
    if view.page == MENU:
        keys = menu_actions()
        rows = [keys[i:i + MENU_COLUMNS] for i in range(0, len(keys), MENU_COLUMNS)]
        zones += [(key, box) for key, box in _grid(rows, LIST_Y, HEIGHT - PAD)]
    elif view.page in (FAVS, HEARD):
        for index in range(len(view.rows)):
            zones.append((f"row:{view.offset + index}",
                          Box(PAD, LIST_Y + index * (ROW_H + GAP), LIST_W, ROW_H, PANEL)))
        zones += _grid((("up",), ("down",)), LIST_Y, HEIGHT - PAD, WIDTH - PAD - SCROLL_W, SCROLL_W)
    elif view.page == ENTRY:
        zones += [(key if key in KEY_LABELS else f"digit:{key}", box)
                  for key, box in _grid(KEYPAD, LIST_Y + ENTRY_FIELD_H + GAP, HEIGHT - PAD)]
    return [(action, box) for action, box in zones if box is not None]


def announce_label(enabled: bool) -> str:
    return "Ansagen: Ein" if enabled else "Ansagen: Aus"


def action_at(view: UiView, x: float, y: float) -> str | None:
    for action, box in page_zones(view):
        if box.x <= x < box.x + box.w and box.y <= y < box.y + box.h:
            return action
    return None


def page_layout(view: UiView, clock: str = "") -> list:
    ops: list = [Box(0, 0, WIDTH, HEIGHT, BACKGROUND), Box(0, 0, WIDTH, HEADER_H, PANEL)]
    ops.append(Text(PAD, 8, TITLES.get(view.page, ""), 17, TEXT, True))
    ops.append(Text(BACK_ZONE.x - 8, 8, clock, 16, MUTED_TEXT, False, "ra"))
    zones = page_zones(view)
    for action, box in zones:
        if action == "back":
            ops.append(Box(box.x, box.y, box.w, box.h, BLUE))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, "Zurück", 15, TEXT, True, "mm"))
        elif action.startswith("open:"):
            label = dict(MENU_ITEMS)[action.split(":", 1)[1]]
            ops.append(Box(box.x, box.y, box.w, box.h, PANEL))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, label, 24, TEXT, True, "mm"))
        elif action == ANNOUNCE_ACTION:
            ops.append(Box(box.x, box.y, box.w, box.h, GREEN if view.announce else PANEL))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2,
                            announce_label(view.announce), 24, TEXT, True, "mm"))
        elif action.startswith("row:"):
            row = view.rows[int(action.split(":", 1)[1]) - view.offset]
            ops.append(Box(box.x, box.y, box.w, box.h, GREEN if row.active else PANEL))
            ops.append(Text(box.x + 8, box.y + 3, row.title[:28], 19, TEXT, True))
            if row.detail:
                ops.append(Text(box.x + 8, box.y + 27, row.detail[:44], 14, TEXT))
        elif action in ("up", "down"):
            enabled = (view.offset > 0) if action == "up" else (view.offset + ROWS_PER_PAGE < view.total)
            ops.append(Box(box.x, box.y, box.w, box.h, PANEL))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, "Auf" if action == "up" else "Ab",
                            24, TEXT if enabled else MUTED_TEXT, True, "mm"))
        else:                                   # Ziffernblock
            label = KEY_LABELS.get(action, action.split(":", 1)[-1])
            color = GREEN if action == "ok" else PANEL
            ops.append(Box(box.x, box.y, box.w, box.h, color))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, label, 30, TEXT, True, "mm"))
    if view.page in (FAVS, HEARD) and not view.rows:
        text = "Keine Favoriten" if view.page == FAVS else "Noch niemand gehört"
        ops.append(Text(PAD + LIST_W // 2, LIST_Y + 60, text, 20, MUTED_TEXT, False, "mm"))
    if view.page == ENTRY:
        ops.append(Box(PAD, LIST_Y, INNER_W, ENTRY_FIELD_H, PANEL))
        shown = f"TG {view.digits}" if view.digits else "Nummer eingeben"
        ops.append(Text(WIDTH // 2, LIST_Y + ENTRY_FIELD_H // 2, shown, 30 if view.digits else 20,
                        TEXT if view.digits else MUTED_TEXT, True, "mm"))
    return ops
