"""Weitere Seiten des DigiFunkPortable: Menü, Favoriten, TG-Eingabe, Zuletzt gehört.

Reine Logik wie ``render.layout``: ``page_layout(view)`` liefert Box/Text, ``page_zones(view)``
die antippbaren Felder als (Aktion, Rechteck). Aktionen sind Texte, z. B. ``"back"``,
``"open:favs"``, ``"row:2"``, ``"up"``, ``"digit:7"``, ``"del"``, ``"ok"``.
Nur Zeichen aus Latin-1 (Pillows Ersatzschrift ohne DejaVu kennt nicht mehr).

Seit 0.2.1.419 (Axel 25.12.2026): Menü mit „Einstellungen“ und „Ausschalten“ (zweimal tippen,
fährt sauber herunter wie früher Stumm 3 s); „Ansagen“ ist auf die Einstellungsseite gewandert.

Seit 0.2.1.422: „Einstellungen“ ist ein Untermenü mit Klang (die bisherigen Zeilen), Verbindung
(WLAN/LTE) und System (Version, Update suchen/einspielen, Neustart). Infoseiten zeigen Zeilen
(``view.lines``) und darunter Knöpfe (``view.buttons``, Aktion ``do:…``).

Seit 0.2.1.430 (Axel 25.12.2026): Nach „Ausschalten“, Neustart oder Update zeigt die Seite
``NOTICE`` sofort groß, was passiert („Gerät fährt herunter – bitte warten“). Sie hat keine
Felder; Tippen und Tasten bewirken dann nichts mehr.

Seit 0.2.1.440: Einstellungen → Studio (DigiFunk Studio im Browser ein/aus, Adresse) und ``STUDIO_QR``
mit QR-Code und sechsstelligem Code zum Anmelden (``view.qr``: Zeilen aus „1“/„0“).

Seit 0.2.1.431: WLAN-Seiten bei ausgeschaltetem Funk („Nur LTE“) mit Hinweis und Knopf
``WIFI_ON_ACTION`` („WLAN einschalten“); Fehler erscheinen vollständig als rotes Band unten
(``view.toast``, zwei Zeilen, ein Tipp blendet es aus).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from carendmr.box.display.render import (
    BACKGROUND, BLUE, GREEN, MUTED_TEXT, PANEL, RED, TEXT, Box, Text,
)

from .render import GAP, HEADER_H, HEIGHT, INNER_W, PAD, WIDTH

MAIN, MENU, FAVS, ENTRY, HEARD, SETTINGS = "main", "menu", "favs", "entry", "heard", "settings"
SOUND, NET, SYSTEM = "sound", "net", "system"          # Untermenü Einstellungen (0.2.1.422)
WIFI, WIFI_SCAN, WIFI_PROFILE, WIFI_KIND, KEYBOARD = "wifi", "wifiscan", "wifiprofile", "wifikind", "keyboard"
LTE = "lte"                                             # Internet-Modus und LTE-Zustand (0.2.1.424)
LTE_CHECK = "ltecheck"                                  # Ergebnis „LTE prüfen“ (0.2.1.448)
OPERATION, KEYS = "operation", "keys"                   # Betrieb, Tasten F1–F4 (0.2.1.426)
NOTICE = "notice"                                       # Meldung beim Ausschalten/Neustart (0.2.1.430)
TOUCHCAL = "touchcal"                                   # Touch kalibrieren (0.2.1.433)
# 0.2.1.439 (Abgleich DigiFunk): Mikrofon, Station (Standort, QRZ.com, Funkfreunde, Sperrliste),
# Listen Funkfreunde/Sperrliste/Rückruf-Auswahl, Seite einer Station, Rückruf über die Tastatur.
MIC, STATION_SET = "mic", "stationset"
FRIENDS, BLOCKS, PICK = "friends", "blocks", "pick"
STATION, FRIEND = "station", "friend"
STUDIO, STUDIO_QR = "studio", "studioqr"                # DigiFunk Studio im Browser (0.2.1.440)
CALLBACK = "callback"                                   # öffnet die Tastatur für das Rufzeichen
QSO = "qso"                                             # QSO-Maske mit QRZ-Bild (0.2.1.441)
QSO_END_ACTION = "do:qso_end"
QSO_PHOTO = (PAD + 2, 40, 120, 150)                     # x, y, w, h des Bildes
QSO_LABEL_X, QSO_VALUE_X, QSO_LINE_H = PAD + 134, PAD + 232, 25
CALLIN = "callin"                                       # Ruf-Hinweis: „… ruft dich privat“ Ja/Nein (0.2.1.443)
# 0.2.1.445: YSF (Reflektor suchen, Raum wählen), Netz wechseln, Aufnahme, großes QSO-Bild
YSF_HOSTS, YSF_ROOMS = "ysfhosts", "ysfrooms"
YSF_SEARCH, YSF_ROOM = "ysfrefl", "ysfroom"             # Menü: öffnet Tastatur bzw. Raumliste
NET_SWITCH_ACTION = "do:netswitch"
REC_ACTION = "do:rec"
QSO_PHOTO_ACTION = "do:qso_photo"
QSO_BIG = (PAD, HEADER_H + GAP, 262, 320 - HEADER_H - GAP - PAD)   # Bild groß (x, y, w, h)
SETTING_PAGES = (SOUND, OPERATION, KEYS, MIC, STATION_SET)   # Zeilen mit − + bzw. einem Knopf
LIST_PAGES = (FAVS, HEARD, WIFI, WIFI_SCAN, FRIENDS, BLOCKS, PICK, YSF_HOSTS, YSF_ROOMS)   # Liste mit Auf/Ab rechts
INFO_PAGES = (NET, SYSTEM, WIFI_PROFILE, WIFI_KIND, LTE, LTE_CHECK, STATION, FRIEND, STUDIO, CALLIN)   # Zeilen oben, Knöpfe darunter
NEW_ACTION = "do:new"                   # „Neu“ rechts neben Funkfreunde/Sperrliste
TITLES = {MENU: "Menü", FAVS: "Favoriten", ENTRY: "TG eingeben", HEARD: "Zuletzt gehört",
          SETTINGS: "Einstellungen", SOUND: "Klang", NET: "Verbindung", SYSTEM: "System",
          WIFI: "WLAN", WIFI_SCAN: "WLAN suchen", WIFI_PROFILE: "WLAN-Netz", WIFI_KIND: "Netz speichern als",
          KEYBOARD: "Kennwort", LTE: "LTE und Internet", LTE_CHECK: "LTE prüfen", TOUCHCAL: "Touch kalibrieren", OPERATION: "Betrieb", KEYS: "Tasten F1-F4",
          MIC: "Mikrofon", STATION_SET: "Station", FRIENDS: "Funkfreunde", BLOCKS: "Sperrliste", PICK: "Rückruf an",
          STATION: "Station", FRIEND: "Funkfreund", CALLIN: "Anruf",
          STUDIO: "Studio (Browser)", STUDIO_QR: "Studio koppeln", QSO: "QSO",
          YSF_HOSTS: "YSF-Reflektor", YSF_ROOMS: "YSF-Raum"}
# 0.2.1.432 (Axel 26.12.2026): Klang und Verbindung stehen direkt im Menü, „TG eingeben“ und
# „Zuletzt gehört“ nur noch auf der Funkseite (waren doppelt). In den Einstellungen bleibt der Rest.
SETTINGS_ITEMS = ((SYSTEM, "System"), (OPERATION, "Betrieb"), (MIC, "Mikrofon"), (STATION_SET, "Station"),
                  (KEYS, "Tasten"), (TOUCHCAL, "Touch"), (STUDIO, "Studio"))
PARENT = {MENU: MAIN, SETTINGS: MENU, TOUCHCAL: SETTINGS, SOUND: MENU, NET: MENU, SYSTEM: SETTINGS, ENTRY: MAIN, HEARD: MAIN,
          WIFI: NET, WIFI_SCAN: WIFI, WIFI_PROFILE: WIFI, KEYBOARD: WIFI_SCAN, WIFI_KIND: WIFI_SCAN, LTE: NET, LTE_CHECK: LTE, OPERATION: SETTINGS, KEYS: SETTINGS,
          MIC: SETTINGS, STATION_SET: SETTINGS, FRIENDS: MENU, BLOCKS: STATION_SET, PICK: MENU, STATION: HEARD,
          FRIEND: FRIENDS, STUDIO: SETTINGS, STUDIO_QR: STUDIO, QSO: MAIN, CALLIN: MAIN,
          YSF_HOSTS: MENU, YSF_ROOMS: MENU}
MENU_ITEMS = ((FAVS, "Favoriten"), (SOUND, "Klang"), (NET, "Verbindung"),
              (SETTINGS, "Einstellungen"), (CALLBACK, "Rückruf"), (FRIENDS, "Funkfreunde"), (MAIN, "Zurück"))
PAGE_NAMES = {ENTRY: "TG eingeben", HEARD: "Zuletzt gehört"}       # nur noch auf der Funkseite
# Im YSF-Betrieb statt Rückruf/Funkfreunde (nur DMR): Reflektor suchen und Raum wählen (0.2.1.445)
YSF_MENU_SWAP = {CALLBACK: YSF_SEARCH, FRIENDS: YSF_ROOM}
PAGE_LABELS = {**PAGE_NAMES, **dict(MENU_ITEMS), **dict(SETTINGS_ITEMS), MENU: "Zurück", WIFI: "WLAN ...", LTE: "LTE ...",
               YSF_SEARCH: "Reflektor", YSF_ROOM: "Raum"}
WIFI_SCAN_ACTION = "do:wifi_scan"       # dritter Knopf in der Spalte rechts der WLAN-Listen
WIFI_ON_ACTION = "do:wifi_on"           # „WLAN einschalten“ bei „Nur LTE“ (0.2.1.431)
WIFI_ON_BOX = Box(PAD, HEADER_H + GAP + 70, INNER_W - 84 - GAP, 70, GREEN)
TOAST_H = 58
TOAST_SIZE = 16

# Bildschirmtastatur fürs WLAN-Kennwort (0.2.1.423): 4 Reihen à 10 Zeichen, unten Umschalten,
# Sonderzeichen, Leerzeichen, Löschen, OK. Nur Latin-1 (Ersatzschrift).
KB_ROWS = {
    "abc": ("1234567890", "qwertzuiop", "asdfghjkl-", "yxcvbnm._@"),
    "ABC": ("1234567890", "QWERTZUIOP", "ASDFGHJKL-", "YXCVBNM._@"),
    "sym": ('!"#$%&/()=', "?+*~'<>|\\;", ":,-_[]{}^°", "§µ²³`´äöüß"),
}
KB_BOTTOM = (("kb:shift", 2), ("kb:sym", 2), ("kb:space", 3), ("kb:del", 2), ("kb:ok", 1))
KB_GAP = 4
KB_FIELD_H = 40
MAX_PASSWORD = 63
INFO_LINE_H = 34
INFO_LABEL_W = 150
ANNOUNCE_ACTION = "toggle:announce"     # Ansagen ein/aus (seit 0.2.1.419 in den Einstellungen)
SHUTDOWN_ACTION = "shutdown"            # Menüknopf „Ausschalten“ (zweimal tippen)
SETTING_ROW_H = 40               # 0.2.1.426: 6 Zeilen (Klang mit Mikrofontest)
SETTING_LABEL_W = 170
STEP_W = 70
ROWS_PER_PAGE = 5                # quer 480 × 320 (0.2.1.413)
MAX_DIGITS = 7
BACK_ZONE = Box(WIDTH - PAD - 80, 3, 80, HEADER_H - 6, BLUE)
# Trefferfläche von „Zurück“ größer als gezeichnet: ganze Kopfzeile rechts bis zum Inhalt (0.2.1.433)
BACK_HIT = Box(WIDTH - PAD - 100, 0, 100 + PAD, HEADER_H + GAP, BLUE)
LIST_Y = HEADER_H + GAP
ROW_H = 46
SCROLL_W = 84                    # Auf/Ab als Spalte rechts neben der Liste
LIST_W = INNER_W - SCROLL_W - GAP
ENTRY_FIELD_H = 56
MENU_COLUMNS = 2
KEYPAD = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("del", "0", "ok"))
KEY_LABELS = {"del": "<-", "ok": "OK"}

# Meldungen beim Beenden (0.2.1.430): Überschrift, darunter Hinweiszeilen. Nur Latin-1.
NOTICES = {
    "shutdown": ("Gerät fährt herunter", ("Bitte warten.", "",
                                          "Erst ausschalten, wenn der",
                                          "Doppelton kommt und das",
                                          "Bild ganz grün wird.")),
    # Ganz am Ende, Karte nur noch lesbar (0.2.1.447, Bild liegt fertig in config/ausschalten)
    "off": ("Jetzt ausschalten", ("Daten sind gesichert.", "",
                                  "Schalter jetzt ausschalten.")),
    "restart": ("Programm startet neu", ("Bitte warten,", "das dauert etwa 20 Sekunden.")),
    "reboot": ("Gerät startet neu", ("Bitte warten,", "das dauert etwa eine Minute.", "",
                                     "Nicht ausschalten.")),
    "update": ("Update installiert", ("Programm startet neu.", "Bitte warten,",
                                      "das dauert etwa 20 Sekunden.")),
}
NOTICE_COLORS = {"off": GREEN, "shutdown": RED, "reboot": BLUE, "restart": BLUE, "update": GREEN}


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
    announce: bool = False           # Sprachansagen eingeschaltet
    browse: tuple | None = None      # (TG, Name) beim Blättern auf der Betriebsseite
    settings: tuple = ()             # (Schlüssel, Wert, hervorgehoben) je Einstellungszeile
    confirm_shutdown: bool = False   # „Ausschalten“ einmal getippt – nochmal = aus
    internet: str = ""               # „WLAN“, „LTE“, „offline“ oder leer (0.2.1.421)
    lines: tuple = ()                # Infoseiten: (Beschriftung, Wert) je Zeile (0.2.1.422)
    message: str = ""                # WLAN: letzter Stand („Suche Netze ...“) in der Kopfzeile
    title: str = ""                  # Überschrift statt TITLES (Tastatur: Rückruf, Standort …, 0.2.1.439)
    placeholder: str = ""            # Tastatur: Hinweis im leeren Feld
    friend: str = ""                 # Funkseite: „Funkfreund … auf TG …“ (0.2.1.439)
    link: tuple | None = None        # Funkseite: Verbindungsampel (Farbe, „42 ms“)
    night: bool = False              # Nachts dunkel
    text: str = ""                   # Tastatur: bisher getippt
    kb_mode: str = "abc"             # Tastatur: abc / ABC / sym
    dark: bool = False               # Display aus (Betrieb → Display aus, 0.2.1.426)
    buttons: tuple = ()              # Infoseiten: (Aktion, Beschriftung, aktiv) je Knopf
    notice: str = ""                 # Seite NOTICE: Schlüssel aus NOTICES (0.2.1.430)
    wifi_off: bool = False           # WLAN-Seiten: Funk aus („Nur LTE“, 0.2.1.431)
    toast: str = ""                  # Fehlerhinweis vollständig unten auf der Seite
    calib: tuple = ()                # Touch kalibrieren: (Phase, Schritt, Anzahl, Ziel, Meldung, Sekunden)
    qr: tuple = ()                   # Studio koppeln: QR-Code als Zeilen aus „1“/„0“ (0.2.1.440)
    photo: str = ""                  # QSO: Rufzeichen mit fertigem Bild, „loading“, „none“, „off“
    note: str = ""                   # QSO: Ergebnis der letzten Aktion („QSO … geloggt“)
    setting_rows: tuple = ()         # Einstellungszeilen, wenn sie wechseln (Tasten: Ansicht, 0.2.1.445)
    rec: str = ""                    # laufende Aufnahme „12:34“ (rot in der Kopfzeile, 0.2.1.445)
    rec_confirm: bool = False        # REC einmal getippt – nochmal = Aufnahme beenden
    lte_bars: tuple | None = None    # (0–4, live) LTE-Empfang neben „LTE“ (0.2.1.448)
    photo_big: bool = False          # QSO: Bild groß (antippen = klein, 0.2.1.445)
    ysf: bool = False                # Menü: YSF aktiv (Reflektor/Raum statt Rückruf/Funkfreunde)


def _grid(keys_rows, top: int, bottom: int, left: int = PAD, width: int = INNER_W):
    rows = len(keys_rows)
    h = (bottom - top - GAP * (rows - 1)) // rows
    result = []
    for r, keys in enumerate(keys_rows):
        w = (width - GAP * (len(keys) - 1)) // len(keys)
        for c, key in enumerate(keys):
            result.append((key, Box(left + c * (w + GAP), top + r * (h + GAP), w, h, PANEL)))
    return result


def menu_actions(ysf: bool = False) -> list[str]:
    """Menüknöpfe in Lesereihenfolge (F1–F4 wählen die ersten vier, 0.2.1.413).

    Seit 0.2.1.445: „DMR/YSF“ (Netz wechseln) vor „Ausschalten“; im YSF-Betrieb Reflektor und
    Raum statt Rückruf und Funkfreunde."""
    keys = [f"open:{YSF_MENU_SWAP.get(page, page) if ysf else page}" for page, _ in MENU_ITEMS]
    keys.insert(len(keys) - 1, NET_SWITCH_ACTION)
    keys.insert(len(keys) - 1, SHUTDOWN_ACTION)       # vor „Zurück“
    return keys


def settings_actions() -> list[str]:
    """Kacheln im Untermenü Einstellungen (System, Betrieb, Tasten; F1–F3), danach „Zurück“."""
    return [f"open:{page}" for page, _ in SETTINGS_ITEMS] + [f"open:{MENU}"]


def button_zones(view: UiView) -> list[tuple[str, Box]]:
    """Knöpfe einer Infoseite: zwei Spalten unter den Zeilen bis zum unteren Rand."""
    if not view.buttons:
        return []
    keys = [button[0] for button in view.buttons]
    per_row = 3 if view.page == LTE else 2           # LTE: 4 Modi + „LTE prüfen“ in 2 Reihen (0.2.1.448)
    rows = [keys[i:i + per_row] for i in range(0, len(keys), per_row)]
    top = LIST_Y + len(view.lines) * INFO_LINE_H + GAP
    return _grid(rows, top, HEIGHT - PAD)


def qso_button_zones(view: UiView) -> list[tuple[str, Box]]:
    """QSO-Seite: erste Reihe drei Knöpfe, zweite Reihe Sperren und breit „QSO beenden“."""
    keys = [button[0] for button in view.buttons]
    if not keys:
        return []
    top = QSO_PHOTO[1] + QSO_PHOTO[3] + GAP + 6
    height = (HEIGHT - PAD - top - GAP) // 2
    first, second = keys[:3], keys[3:]
    result = []
    width = (INNER_W - GAP * (len(first) - 1)) // max(1, len(first))
    for index, key in enumerate(first):
        result.append((key, Box(PAD + index * (width + GAP), top, width, height, PANEL)))
    if second:
        y = top + height + GAP
        x = PAD
        for index, key in enumerate(second):
            w = width if index < len(second) - 1 else PAD + INNER_W - x
            result.append((key, Box(x, y, w, height, PANEL)))
            x += w + GAP
    return result


def keyboard_zones(mode: str = "abc") -> list[tuple[str, Box]]:
    rows = KB_ROWS.get(mode, KB_ROWS["abc"])
    top = LIST_Y + KB_FIELD_H + GAP
    height = (HEIGHT - PAD - top - KB_GAP * len(rows)) // (len(rows) + 1)
    width = (INNER_W - KB_GAP * 9) // 10
    result = []
    for r, chars in enumerate(rows):
        y = top + r * (height + KB_GAP)
        for c, char in enumerate(chars):
            result.append((f"ch:{char}", Box(PAD + c * (width + KB_GAP), y, width, height, PANEL)))
    y = top + len(rows) * (height + KB_GAP)
    units = sum(u for _a, u in KB_BOTTOM)
    unit = (INNER_W - KB_GAP * (len(KB_BOTTOM) - 1)) / units
    x = float(PAD)
    for action, u in KB_BOTTOM:
        w = int(unit * u)
        result.append((action, Box(int(x), y, w, height, PANEL)))
        x += unit * u + KB_GAP
    return result


def keyboard_label(action: str, mode: str) -> str:
    if action.startswith("ch:"):
        return action[3:]
    return {"kb:shift": "abc" if mode == "ABC" else "ABC", "kb:sym": "abc" if mode == "sym" else "#+=",
            "kb:space": "Leer", "kb:del": "<-", "kb:ok": "OK"}.get(action, "")


def page_rows(page: str = SOUND) -> tuple:
    """(Schlüssel, Beschriftung, Art) der Zeilen einer Einstellungsseite."""
    if page == OPERATION:
        from .operation_settings import ROWS
    elif page == KEYS:
        from .operation_settings import KEY_ROWS as ROWS
    elif page == MIC:
        from .settings import MIC_ROWS as ROWS
    elif page == STATION_SET:
        from .stations import ROWS
    else:
        from .settings import ROWS
    return ROWS


def setting_row_h(count: int) -> int:
    """Zeilenhöhe: 40 px, bei mehr Zeilen (Klang hat seit 0.2.1.434 sieben) so, dass alle passen."""
    room = HEIGHT - PAD - LIST_Y - GAP * (max(1, count) - 1)
    return min(SETTING_ROW_H, room // max(1, count))


def setting_zones(page: str = SOUND, rows: tuple | None = None) -> list[tuple[str, Box]]:
    """Einstellungszeilen: bei Mikrofon/Lautstärke − und +, sonst ein Knopf über den Rest."""
    ROWS = rows or page_rows(page)
    result = []
    left = PAD + SETTING_LABEL_W
    rest = WIDTH - PAD - left
    row_h = setting_row_h(len(ROWS))
    for index, (key, _label, kind) in enumerate(ROWS):
        y = LIST_Y + index * (row_h + GAP)
        if kind == "step":
            result.append((f"set:{key}:-1", Box(left, y, STEP_W, row_h, PANEL)))
            result.append((f"set:{key}:+1", Box(WIDTH - PAD - STEP_W, y, STEP_W, row_h, PANEL)))
        else:
            result.append((f"set:{key}", Box(left, y, rest, row_h, PANEL)))
    return result


def page_zones(view: UiView) -> list[tuple[str, Box]]:
    if view.page in (NOTICE, TOUCHCAL):
        return []                       # Meldung beim Beenden / Kalibrieren: eigene Behandlung
    if view.page == STUDIO_QR:
        return [("back", BACK_HIT)]
    zones: list[tuple[str, Box]] = [("back", BACK_ZONE)]
    if view.page == MENU:
        keys = menu_actions(view.ysf)
        columns = 3 if len(keys) > 8 else MENU_COLUMNS         # 0.2.1.445: 9 Knöpfe → 3 × 3
        rows = [keys[i:i + columns] for i in range(0, len(keys), columns)]
        zones += [(key, box) for key, box in _grid(rows, LIST_Y, HEIGHT - PAD)]
    elif view.page in LIST_PAGES:
        if view.wifi_off:
            zones.append((WIFI_ON_ACTION, WIFI_ON_BOX))
        for index in range(len(view.rows)):
            zones.append((f"row:{view.offset + index}",
                          Box(PAD, LIST_Y + index * (ROW_H + GAP), LIST_W, ROW_H, PANEL)))
        if view.page in (FRIENDS, BLOCKS):
            column = (("up",), ("down",), (NEW_ACTION,))
        elif view.page in (WIFI, WIFI_SCAN):
            column = (("up",), ("down",), (WIFI_SCAN_ACTION,))
        else:
            column = (("up",), ("down",))
        zones += _grid(column, LIST_Y, HEIGHT - PAD, WIDTH - PAD - SCROLL_W, SCROLL_W)
    elif view.page == KEYBOARD:
        zones += keyboard_zones(view.kb_mode)
    elif view.page == SETTINGS:
        keys = settings_actions()
        rows = [keys[i:i + MENU_COLUMNS] for i in range(0, len(keys), MENU_COLUMNS)]
        zones += [(key, box) for key, box in _grid(rows, LIST_Y, HEIGHT - PAD)]
    elif view.page in SETTING_PAGES:
        zones += setting_zones(view.page, view.setting_rows or None)
    elif view.page in INFO_PAGES:
        zones += button_zones(view)
    elif view.page == QSO:
        if view.photo_big:
            zones.append((QSO_PHOTO_ACTION, Box(*QSO_BIG, PANEL)))
        else:
            zones.append((QSO_PHOTO_ACTION, Box(*QSO_PHOTO, PANEL)))
            zones += qso_button_zones(view)
    elif view.page == ENTRY:
        zones += [(key if key in KEY_LABELS else f"digit:{key}", box)
                  for key, box in _grid(KEYPAD, LIST_Y + ENTRY_FIELD_H + GAP, HEIGHT - PAD)]
    return [(action, box) for action, box in zones if box is not None]


def announce_label(enabled: bool) -> str:
    return "Ansagen: Ein" if enabled else "Ansagen: Aus"


def action_at(view: UiView, x: float, y: float) -> str | None:
    zones = page_zones(view)
    if zones and zones[0][0] == "back" and BACK_HIT.x <= x and y < BACK_HIT.y + BACK_HIT.h:
        return "back"                   # größere Trefferfläche oben rechts (0.2.1.433)
    for action, box in zones:
        if box.x <= x < box.x + box.w and box.y <= y < box.y + box.h:
            return action
    return None


def notice_layout(kind: str) -> list:
    """Ganze Seite mit großer Überschrift auf farbigem Band und Hinweiszeilen darunter."""
    title, hints = NOTICES.get(kind, NOTICES["shutdown"])
    band_h = 96
    color = NOTICE_COLORS.get(kind, RED)
    ops: list = [Box(0, 0, WIDTH, HEIGHT, color if kind == "off" else BACKGROUND),   # „off“: ganz grün
                 Box(0, 0, WIDTH, band_h, color),
                 Text(WIDTH // 2, band_h // 2, title, 34, TEXT, True, "mm")]
    y = band_h + 34
    for line in hints:
        if line:
            ops.append(Text(WIDTH // 2, y, line, 24, TEXT, True, "mm"))
        y += 40
    return ops


def touchcal_layout(view: UiView) -> list:
    """Kalibrierseite: Kreuz zum Antippen, Probe-Feld oder Ergebnis (0.2.1.433)."""
    from .touch_calibration import PROBE_BOX

    phase, step, total, target, message, seconds = view.calib or ("points", 0, 5, None, "", 0)
    ops: list = [Box(0, 0, WIDTH, HEIGHT, BACKGROUND)]
    if phase == "probe":
        ops.append(Text(WIDTH // 2, 50, "Probe: das grüne Feld antippen", 20, TEXT, True, "mm"))
        ops.append(Text(WIDTH // 2, 80, f"sonst alte Werte in {seconds} s", 16, MUTED_TEXT, True, "mm"))
        ops.append(Box(PROBE_BOX.x, PROBE_BOX.y, PROBE_BOX.w, PROBE_BOX.h, GREEN))
        ops.append(Text(WIDTH // 2, HEIGHT // 2, "Hier tippen", 24, TEXT, True, "mm"))
        if message:
            ops.append(Text(WIDTH // 2, HEIGHT - 50, message, 16, MUTED_TEXT, True, "mm"))
        return ops
    if phase == "done":
        ops.append(Text(WIDTH // 2, HEIGHT // 2 - 30, "Touch kalibriert und gespeichert", 22, TEXT, True, "mm"))
        ops.append(Text(WIDTH // 2, HEIGHT // 2 + 20, "Tippen oder OK = zurück", 18, MUTED_TEXT, True, "mm"))
        return ops
    ops.append(Text(WIDTH // 2, 115, f"Kreuz genau antippen ({step + 1}/{total})", 20, TEXT, True, "mm"))
    ops.append(Text(WIDTH // 2, 225, message or "Taste OK = abbrechen", 16,
                    RED if message else MUTED_TEXT, True, "mm"))
    if target is not None:
        x, y = target
        ops.append(Box(x - 18, y - 1, 37, 3, RED))
        ops.append(Box(x - 1, y - 18, 3, 37, RED))
        ops.append(Box(x - 3, y - 3, 7, 7, TEXT))
    return ops


QR_DARK, QR_LIGHT = (0, 0, 0), (255, 255, 255)
QR_SIZE = 236                                    # Kantenlänge des QR-Felds (rechts bleibt Platz für den Code)


def qr_ops(rows: tuple, x: int, y: int, size: int = QR_SIZE) -> list:
    """QR-Code als Kästchen: weißes Feld, schwarze Läufe je Zeile (wenige Zeichenbefehle)."""
    if not rows:
        return []
    count = len(rows)
    scale = max(1, size // count)
    side = scale * count
    ops: list = [Box(x, y, side, side, QR_LIGHT)]
    for r, row in enumerate(rows):
        c = 0
        while c < count:
            if row[c] == "1":
                start = c
                while c < count and row[c] == "1":
                    c += 1
                ops.append(Box(x + start * scale, y + r * scale, (c - start) * scale, scale, QR_DARK))
            else:
                c += 1
    return ops


def studio_qr_layout(view: UiView, clock: str = "") -> list:
    """Seite „Studio koppeln“: QR-Code links, rechts Code (groß), Adresse und Restzeit."""
    ops: list = [Box(0, 0, WIDTH, HEIGHT, BACKGROUND), Box(0, 0, WIDTH, HEADER_H, PANEL)]
    ops.append(Text(PAD, 8, TITLES[STUDIO_QR], 17, TEXT, True))
    ops.append(Text(BACK_ZONE.x - 8, 8, clock, 16, MUTED_TEXT, False, "ra"))
    ops.append(Box(BACK_ZONE.x, BACK_ZONE.y, BACK_ZONE.w, BACK_ZONE.h, BLUE))
    ops.append(Text(BACK_ZONE.x + BACK_ZONE.w // 2, BACK_ZONE.y + BACK_ZONE.h // 2, "Zurück", 15, TEXT, True, "mm"))
    top = HEADER_H + GAP
    ops += qr_ops(view.qr, PAD, top)
    left = PAD + (QR_SIZE if view.qr else 0) + 3 * GAP
    values = dict(view.lines)
    code = values.get("Code", "")
    if code:
        ops.append(Text(left, top + 6, "Code", 16, MUTED_TEXT, True))
        ops.append(Text(left, top + 28, code, 34, GREEN, True))
        ops.append(Text(left, top + 76, values.get("Noch", ""), 15, MUTED_TEXT, False))
    else:
        ops.append(Text(left, top + 28, "Kein Code", 24, TEXT, True))
    ops.append(Text(left, top + 120, "Im Browser:", 15, MUTED_TEXT, True))
    host, _sep, port = values.get("Adresse", "").rpartition(":")
    for index, part in enumerate((host or port, f"Port {port}" if host else "", values.get("IP", ""))):
        if part:
            ops.append(Text(left, top + 142 + index * 22, part, 15, TEXT, True))
    if not view.qr:
        ops.append(Text(left, top + 220, "QR braucht segno", 14, MUTED_TEXT, False))
    return ops


def page_layout(view: UiView, clock: str = "") -> list:
    """Seite als Box/Text-Liste; Texte passen in ihre Knöpfe (``fit_texts``, 0.2.1.447)."""
    from .render import fit_texts

    return fit_texts(_page_layout(view, clock))


def _page_layout(view: UiView, clock: str = "") -> list:
    if view.page == STUDIO_QR:
        return studio_qr_layout(view, clock)
    if view.page == NOTICE:
        return notice_layout(view.notice)
    if view.page == TOUCHCAL:
        return touchcal_layout(view)
    ops: list = [Box(0, 0, WIDTH, HEIGHT, BACKGROUND), Box(0, 0, WIDTH, HEADER_H, PANEL)]
    ops.append(Text(PAD, 8, view.title or TITLES.get(view.page, ""), 17, TEXT, True))
    if view.message:
        title = view.title or TITLES.get(view.page, "")
        ops.append(Text(PAD + 12 * len(title) + 14, 11, view.message[:30 - len(title)], 13, MUTED_TEXT, False))
    ops.append(Text(BACK_ZONE.x - 8, 8, clock, 16, MUTED_TEXT, False, "ra"))
    if view.rec:
        ops += rec_ops(view, REC_BOX)
    zones = page_zones(view)
    for action, box in zones:
        if action == "back":
            ops.append(Box(box.x, box.y, box.w, box.h, BLUE))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, "Zurück", 15, TEXT, True, "mm"))
        elif action.startswith("open:"):
            label = PAGE_LABELS[action.split(":", 1)[1]]
            ops.append(Box(box.x, box.y, box.w, box.h, PANEL))
            size = 20 if box.w < 200 else 24
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, label, size, TEXT, True, "mm"))
        elif action == SHUTDOWN_ACTION:
            ops.append(Box(box.x, box.y, box.w, box.h, RED))
            label = "Nochmal = aus" if view.confirm_shutdown else "Ausschalten"
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, label, 20 if box.w < 200 else 24,
                            TEXT, True, "mm"))
        elif action == NEW_ACTION:
            ops.append(Box(box.x, box.y, box.w, box.h, BLUE))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, "Neu", 18, TEXT, True, "mm"))
        elif action == WIFI_SCAN_ACTION and view.page in (WIFI, WIFI_SCAN):
            ops.append(Box(box.x, box.y, box.w, box.h, BLUE))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2,
                            "Neu" if view.page == WIFI_SCAN else "Suchen", 18, TEXT, True, "mm"))
        elif action.startswith("ch:") or action.startswith("kb:"):
            ops.append(Box(box.x, box.y, box.w, box.h, GREEN if action == "kb:ok" else PANEL))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, keyboard_label(action, view.kb_mode),
                            20, TEXT, True, "mm"))
        elif action == QSO_PHOTO_ACTION:
            continue                            # das Bild selbst ist das Feld (qso_info_ops)
        elif action.startswith("do:"):
            button = next((b for b in view.buttons if b[0] == action), (action, "", False))
            label, on = button[1], button[2]
            current = len(button) > 3 and bool(button[3])          # gewählter Modus (0.2.1.424)
            color = RED if current and action == REC_ACTION else GREEN if current \
                else RED if action in ("do:reboot", "do:wifi_remove", "do:fr_remove") \
                else BLUE if action in (QSO_END_ACTION, NET_SWITCH_ACTION) else PANEL
            ops.append(Box(box.x, box.y, box.w, box.h, color))
            ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, label, 20,
                            TEXT if on else MUTED_TEXT, True, "mm"))
        elif action.startswith("set:"):
            parts = action.split(":")
            values = {key: (text, on) for key, text, on in view.settings}
            text, on = values.get(parts[1], ("", False))
            if len(parts) == 3:
                ops.append(Box(box.x, box.y, box.w, box.h, PANEL))
                ops.append(Text(box.x + box.w // 2, box.y + box.h // 2,
                                "-" if parts[2] == "-1" else "+", 30, TEXT, True, "mm"))
                if parts[2] == "-1":            # Wert zwischen − und +
                    mid = (box.x + box.w + WIDTH - PAD - STEP_W) // 2
                    ops.append(Text(mid, box.y + box.h // 2, text, 22, TEXT, True, "mm"))
            else:
                ops.append(Box(box.x, box.y, box.w, box.h, GREEN if on else PANEL))
                ops.append(Text(box.x + box.w // 2, box.y + box.h // 2, text, 22, TEXT, True, "mm"))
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
    if view.wifi_off and view.page in LIST_PAGES:
        ops.append(Text(PAD + LIST_W // 2, LIST_Y + 30, "WLAN ist aus (Nur LTE)", 20, TEXT, True, "mm"))
        ops.append(Box(WIFI_ON_BOX.x, WIFI_ON_BOX.y, WIFI_ON_BOX.w, WIFI_ON_BOX.h, GREEN))
        ops.append(Text(WIFI_ON_BOX.x + WIFI_ON_BOX.w // 2, WIFI_ON_BOX.y + WIFI_ON_BOX.h // 2,
                        "WLAN einschalten", 24, TEXT, True, "mm"))
    elif view.page in LIST_PAGES and not view.rows:
        text = {FAVS: "Keine Favoriten", HEARD: "Noch niemand gehört", WIFI: "Kein Netz gespeichert",
                WIFI_SCAN: "Noch kein Netz gefunden", FRIENDS: "Noch keine Funkfreunde",
                BLOCKS: "Niemand gesperrt", PICK: "Nichts gefunden", YSF_HOSTS: "Nichts gefunden",
                YSF_ROOMS: "Keine Räume"}[view.page]
        ops.append(Text(PAD + LIST_W // 2, LIST_Y + 60, text, 20, MUTED_TEXT, False, "mm"))
    if view.page == KEYBOARD:
        ops.append(Box(PAD, LIST_Y, INNER_W, KB_FIELD_H, PANEL))
        shown = (view.text[-32:] + "_") if view.text else (view.placeholder or "Kennwort eingeben")
        ops.append(Text(PAD + 8, LIST_Y + KB_FIELD_H // 2, shown, 20 if view.text else 17,
                        TEXT if view.text else MUTED_TEXT, True, "lm"))
    if view.page in INFO_PAGES:
        for index, (label, value) in enumerate(view.lines):
            y = LIST_Y + index * INFO_LINE_H + INFO_LINE_H // 2
            ops.append(Text(PAD + 4, y, label, 17, MUTED_TEXT, True, "lm"))
            ops.append(Text(PAD + INFO_LABEL_W, y, str(value)[:30], 18, TEXT, True, "lm"))
    if view.page == QSO:
        ops += qso_info_ops(view)
    if view.page in SETTING_PAGES:
        rows = view.setting_rows or page_rows(view.page)
        row_h = setting_row_h(len(rows))
        for index, (_key, label, _kind) in enumerate(rows):
            y = LIST_Y + index * (row_h + GAP)
            ops.append(Text(PAD + 4, y + row_h // 2, label, 18, TEXT, True, "lm"))
    if view.page == ENTRY:
        ops.append(Box(PAD, LIST_Y, INNER_W, ENTRY_FIELD_H, PANEL))
        shown = f"TG {view.digits}" if view.digits else "Nummer eingeben"
        ops.append(Text(WIDTH // 2, LIST_Y + ENTRY_FIELD_H // 2, shown, 30 if view.digits else 20,
                        TEXT if view.digits else MUTED_TEXT, True, "mm"))
    if view.toast:
        ops += toast_ops(view.toast)
    return ops


REC_BOX = Box(BACK_ZONE.x - 8 - 52 - 80, 4, 76, HEADER_H - 8, RED)    # „REC 12:34“ auf den Seiten


def rec_ops(view: UiView, box: Box) -> list:
    """Laufende Aufnahme: rotes Feld „REC 12:34“ (zweimal antippen = beenden)."""
    label = "Stopp?" if view.rec_confirm else f"REC {view.rec}"
    return [Box(box.x, box.y, box.w, box.h, RED),
            Text(box.x + box.w // 2, box.y + box.h // 2, label, 13, TEXT, True, "mm")]


def qso_big_ops(view: UiView) -> list:
    """Bild groß links, rechts Rufzeichen und Name, darunter der Hinweis (0.2.1.445)."""
    from .render import Photo

    x, y, w, h = QSO_BIG
    ops: list = [Box(x, y, w, h, PANEL)]
    if view.photo.startswith("big:"):
        ops.append(Photo(x, y, w, h, view.photo))
    else:
        ops.append(Text(x + w // 2, y + h // 2, "kein Bild", 18, MUTED_TEXT, False, "mm"))
    values = dict(view.lines)
    left = x + w + 2 * GAP
    call = view.title.replace("QSO mit ", "")
    ops.append(Text(left, y + 6, call[:10], 24, TEXT, True))
    name = str(values.get("Name", "") or "")
    for index, part in enumerate((name[:16], name[16:32])):
        if part and part != "-":
            ops.append(Text(left, y + 44 + index * 22, part, 16, TEXT, True))
    qth = str(values.get("QTH", "") or "")
    if qth and qth != "-":
        ops.append(Text(left, y + 96, qth[:16], 15, MUTED_TEXT, False))
    ops.append(Text(left, y + h - 40, "Bild antippen", 14, MUTED_TEXT, False))
    ops.append(Text(left, y + h - 20, "= wieder klein", 14, MUTED_TEXT, False))
    return ops


def qso_info_ops(view: UiView) -> list:
    """Bild links (``render`` setzt es an ``QSO_PHOTO``), Angaben rechts daneben."""
    from .render import Photo

    if view.photo_big:
        return qso_big_ops(view)
    x, y, w, h = QSO_PHOTO
    ops: list = [Box(x, y, w, h, PANEL)]
    if view.photo in ("", "off", "none", "loading"):
        text = {"loading": "lädt ...", "off": "kein QRZ", "none": "kein Bild"}.get(view.photo, "")
        ops.append(Text(x + w // 2, y + h // 2, text, 16, MUTED_TEXT, False, "mm"))
    else:
        ops.append(Photo(x, y, w, h, view.photo))
    shown = view.lines[:5] if view.note else view.lines[:6]
    for index, (label, value) in enumerate(shown):
        line_y = y + 4 + index * QSO_LINE_H
        ops.append(Text(QSO_LABEL_X, line_y, label, 14, MUTED_TEXT, False))
        ops.append(Text(QSO_VALUE_X, line_y - 2, str(value)[:20], 16, TEXT, True))
    if view.note:                       # Meldung statt der letzten Zeile
        band_y = y + 5 * QSO_LINE_H + 2
        ops.append(Box(QSO_LABEL_X - 4, band_y, WIDTH - PAD - QSO_LABEL_X + 4, h - 5 * QSO_LINE_H - 2, PANEL))
        ops.append(Text(QSO_LABEL_X, band_y + (h - 5 * QSO_LINE_H - 2) // 2, view.note[:38], 13, TEXT, True, "lm"))
    return ops


def wrap_text(text: str, size: int = TOAST_SIZE, width: int = INNER_W - 16, lines: int = 2) -> list[str]:
    """Text in höchstens ``lines`` Zeilen umbrechen, die in ``width`` Pixel passen."""
    from .render import _font

    font = _font(size, True)
    result: list[str] = []
    current = ""
    for word in str(text).split():
        trial = f"{current} {word}".strip()
        if font.getlength(trial) <= width or not current:
            current = trial
        else:
            result.append(current)
            current = word
    if current:
        result.append(current)
    if len(result) > lines:
        result = result[:lines]
        while result[-1] and font.getlength(result[-1] + " ...") > width:
            result[-1] = result[-1][:-1]
        result[-1] += " ..."
    return result


def toast_ops(text: str) -> list:
    """Rotes Band unten mit dem vollständigen Hinweis (0.2.1.431)."""
    top = HEIGHT - PAD - TOAST_H
    ops: list = [Box(PAD, top, INNER_W, TOAST_H, RED)]
    rows = wrap_text(text)
    step = TOAST_H // (len(rows) + 1)
    for index, row in enumerate(rows):
        ops.append(Text(WIDTH // 2, top + step * (index + 1), row, TOAST_SIZE, TEXT, True, "mm"))
    return ops
