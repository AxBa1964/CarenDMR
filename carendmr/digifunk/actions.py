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


HOTLIST_ACTIONS = (Action.HOTLIST_1, Action.HOTLIST_2, Action.HOTLIST_3, Action.HOTLIST_4)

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
}


def label(action: Action, language: str = "de") -> str:
    texts = LABELS.get(action, {})
    return texts.get(language) or texts.get("de") or action.value


def parse_action(value: object) -> Action | None:
    """Text aus einer Datei → Aktion; Unbekanntes ergibt None (nicht abstürzen)."""
    try:
        return Action(str(value))
    except ValueError:
        return None
