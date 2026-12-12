"""Funktionskatalog von DigiFunk (Qt-frei).

Touch, Tastatur und Bedienfeld lösen dieselben Aktionen aus. Welche Aktion auf
welcher Taste liegt, regelt ``bindings``.
"""
from __future__ import annotations

from enum import Enum


class Action(str, Enum):
    NONE = "none"
    PTT = "ptt"
    VOLUME_UP = "volume_up"
    VOLUME_DOWN = "volume_down"
    MUTE = "mute"
    NEXT_FAVORITE = "next_favorite"
    PREVIOUS_FAVORITE = "previous_favorite"
    HOTLIST_1 = "hotlist_1"
    HOTLIST_2 = "hotlist_2"
    HOTLIST_3 = "hotlist_3"
    HOTLIST_4 = "hotlist_4"
    ENTER_TALKGROUP = "enter_talkgroup"
    NETWORK = "network"
    WHO_WAS_THAT = "who_was_that"
    INFO = "info"
    MENU = "menu"
    BACK = "back"
    RECORD = "record"
    VOICE = "voice"
    LOG_QSO = "log_qso"
    CALL_BACK = "call_back"
    REPLAY = "replay"
    SCAN = "scan"
    MAIN_TAB = "main_tab"
    # Gehäuse-Tasten (0.2.1.314)
    AGC = "agc"                       # AGC ein/aus
    BUDDY = "buddy"                   # sprechende Station → Funkfreunde (ohne Melden)
    NETWORK_DMR = "network_dmr"       # direkt ins DMR-Netz (kein Umschalten)
    NETWORK_YSF = "network_ysf"       # direkt ins YSF-Netz
    QSO_MODE = "qso_mode"             # QSO-Modus für die sprechende Station (0.2.1.322)
    STATION = "station"               # Station wechseln (Konzept E7, 0.2.1.329)
    # Menü-Kacheln als Taste (0.2.1.314): wie im Menü antippen, „Zurück“ → Hauptansicht
    PAGE_FAVORITES = "page_favorites"
    PAGE_LOGBOOK = "page_logbook"
    PAGE_ROUNDS = "page_rounds"
    PAGE_FRIENDS = "page_friends"
    PAGE_WATCH = "page_watch"
    PAGE_RECORDINGS = "page_recordings"
    PAGE_ACTIVITY = "page_activity"
    PAGE_SETTINGS = "page_settings"
    PAGE_SOUND = "page_sound"
    PAGE_ASSIST = "page_assist"
    PAGE_DISPLAY = "page_display"
    PAGE_UPDATES = "page_updates"
    PAGE_SETUP = "page_setup"
    PAGE_OPERATION = "page_operation"
    PAGE_KEYS = "page_keys"
    PAGE_SYSTEM = "page_system"


HOTLIST_ACTIONS = (Action.HOTLIST_1, Action.HOTLIST_2, Action.HOTLIST_3, Action.HOTLIST_4)

# Aktion → Menü-Kachel (Schlüssel wie ``window.MENU_TILES``/``SETTINGS_TILES``)
PAGE_ACTIONS: dict[Action, str] = {action: action.value[len("page_"):]
                                   for action in Action if action.value.startswith("page_")}

# PTT liegt fest auf Mikrofon, Gehäuse-PTT, Bildschirm und Leertaste und ist
# deshalb nicht frei belegbar (gegen Aussperren, Konzept „Frei belegbare Tasten“).
ASSIGNABLE_ACTIONS = tuple(action for action in Action if action is not Action.PTT)

LABELS: dict[Action, dict[str, str]] = {
    Action.NONE: {"de": "keine Funktion", "en": "no function"},
    Action.PTT: {"de": "Senden", "en": "Transmit"},
    Action.VOLUME_UP: {"de": "lauter", "en": "volume up"},
    Action.VOLUME_DOWN: {"de": "leiser", "en": "volume down"},
    Action.MUTE: {"de": "stumm", "en": "mute"},
    Action.NEXT_FAVORITE: {"de": "nächster Favorit", "en": "next favorite"},
    Action.PREVIOUS_FAVORITE: {"de": "voriger Favorit", "en": "previous favorite"},
    Action.HOTLIST_1: {"de": "FAV 1", "en": "FAV 1"},
    Action.HOTLIST_2: {"de": "FAV 2", "en": "FAV 2"},
    Action.HOTLIST_3: {"de": "FAV 3", "en": "FAV 3"},
    Action.HOTLIST_4: {"de": "FAV 4", "en": "FAV 4"},
    Action.ENTER_TALKGROUP: {"de": "Talkgroup eingeben", "en": "enter talkgroup"},
    Action.NETWORK: {"de": "Netz wechseln", "en": "change network"},
    Action.WHO_WAS_THAT: {"de": "Wer war das?", "en": "who was that?"},
    Action.INFO: {"de": "Info", "en": "info"},
    Action.MENU: {"de": "Menü", "en": "menu"},
    Action.BACK: {"de": "zurück", "en": "back"},
    Action.RECORD: {"de": "Aufnahme", "en": "record"},
    Action.VOICE: {"de": "Sprachbefehl", "en": "voice command"},
    Action.LOG_QSO: {"de": "QSO loggen", "en": "log QSO"},
    Action.CALL_BACK: {"de": "Rückruf (privat)", "en": "call back (private)"},
    Action.REPLAY: {"de": "Nochmal hören", "en": "play again"},
    Action.SCAN: {"de": "Scanner ein/aus", "en": "scanner on/off"},
    Action.MAIN_TAB: {"de": "Zuletzt gehört / Spektrum", "en": "recent / spectrum"},
    Action.AGC: {"de": "AGC ein/aus", "en": "AGC on/off"},
    Action.BUDDY: {"de": "Station zu Funkfreunden", "en": "station to radio friends"},
    Action.NETWORK_DMR: {"de": "auf DMR", "en": "to DMR"},
    Action.NETWORK_YSF: {"de": "auf YSF", "en": "to YSF"},
    Action.QSO_MODE: {"de": "QSO-Modus", "en": "QSO mode"},
    Action.STATION: {"de": "Station wechseln", "en": "change station"},
}

_PAGE_NAMES = {
    "favorites": ("Meine Gruppen", "My groups"), "logbook": ("Logbuch", "Logbook"),
    "rounds": ("Runden", "Nets"), "friends": ("Funkfreunde", "Radio friends"),
    "watch": ("Ausguck", "Lookout"), "recordings": ("Aufnahmen", "Recordings"),
    "activity": ("Aktivität", "Activity"), "settings": ("Einstellungen", "Settings"),
    "sound": ("Klang", "Sound"), "assist": ("Sprachhilfe", "Voice help"),
    "display": ("Anzeige", "Display"), "updates": ("Updates", "Updates"),
    "setup": ("Einrichtung", "Setup"), "operation": ("Funkbetrieb", "Operation"),
    "keys": ("Tasten", "Buttons"), "system": ("System", "System"),
}
for _action, _tile in PAGE_ACTIONS.items():
    _de, _en = _PAGE_NAMES[_tile]
    LABELS[_action] = {"de": f"Seite: {_de}", "en": f"Page: {_en}"}


def label(action: Action, language: str = "de") -> str:
    texts = LABELS.get(action, {})
    return texts.get(language) or texts.get("de") or action.value


def parse_action(value: object) -> Action | None:
    """Text aus einer Datei → Aktion; Unbekanntes ergibt None (nicht abstürzen)."""
    try:
        return Action(str(value))
    except ValueError:
        return None
