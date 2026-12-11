"""Frei belegbare Tasten des Bedienfelds (Qt-frei).

Jede Taste hat einen Platz für „kurz“ und einen für „lang“. Gespeichert wird in
``config/digifunk_tasten.local.json``; Menü am Gerät und später die
Web-Verwaltung schreiben dieselbe Datei. Unbekannte Einträge werden beim Laden
ignoriert. Drehregler und PTT sind fest und stehen hier nicht drin.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, parse_action

BINDINGS_FILE = "digifunk_tasten.local.json"
PRESSES = ("short", "long")
# Entwurf 04.12.2026: links 2 Tasten, rechts 6 (3 links und 3 rechts vom Regler);
# dazu UP/DOWN am Handmikrofon (MU/MD, frei belegbar seit 0.2.1.225).
# Gehäuse mit L-Tastenfeld (0.2.1.312): 22 Tasten an den Expandern, zuerst genannt.
CASE_BUTTONS = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "MUTE", "REC",
                "TG_PREV", "TG_NEXT", "VOL_DOWN", "VOL_UP", "SAVE", "BUDDY",
                "DMR", "YSF", "FN", "FUNC", "AGC")
DESK_BUTTONS = ("L1", "L2", "R1", "R2", "R3", "R4", "R5", "R6", "MU", "MD")
BUTTONS = CASE_BUTTONS + DESK_BUTTONS

_NONE = {"short": Action.NONE, "long": Action.NONE}
DEFAULT_BINDINGS: dict[str, dict[str, Action]] = {
    # Gehäuse: Aufdruck = Funktion; F1–F4 wie die Tastatur (FAV 1–4).
    "F1": {"short": Action.HOTLIST_1, "long": Action.NONE},
    "F2": {"short": Action.HOTLIST_2, "long": Action.NONE},
    "F3": {"short": Action.HOTLIST_3, "long": Action.NONE},
    "F4": {"short": Action.HOTLIST_4, "long": Action.NONE},
    "F5": {"short": Action.INFO, "long": Action.NONE},
    "F6": {"short": Action.WHO_WAS_THAT, "long": Action.NONE},
    "F7": {"short": Action.ENTER_TALKGROUP, "long": Action.NONE},
    "F8": {"short": Action.LOG_QSO, "long": Action.NONE},
    "F9": {"short": Action.REPLAY, "long": Action.NONE},
    "MUTE": {"short": Action.MUTE, "long": Action.NONE},
    "REC": {"short": Action.RECORD, "long": Action.NONE},
    "TG_PREV": {"short": Action.PREVIOUS_FAVORITE, "long": Action.NONE},
    "TG_NEXT": {"short": Action.NEXT_FAVORITE, "long": Action.NONE},
    "VOL_DOWN": {"short": Action.VOLUME_DOWN, "long": Action.NONE},
    "VOL_UP": {"short": Action.VOLUME_UP, "long": Action.NONE},
    # Axel 11.12.2026 (0.2.1.314): Diskette = QSO loggen, Herz = Funkfreund, DMR/YSF direkt, AGC ein/aus
    "SAVE": {"short": Action.LOG_QSO, "long": Action.NONE},
    "BUDDY": {"short": Action.BUDDY, "long": Action.NONE},
    "DMR": {"short": Action.NETWORK_DMR, "long": Action.NONE},
    "YSF": {"short": Action.NETWORK_YSF, "long": Action.NONE},
    "AGC": {"short": Action.AGC, "long": Action.NONE},
    # FN/FUNC: noch offen
    "FN": dict(_NONE), "FUNC": dict(_NONE),
    # Tischaufbau (GPIO)
    "L1": {"short": Action.MENU, "long": Action.BACK},
    "L2": {"short": Action.INFO, "long": Action.WHO_WAS_THAT},
    "R1": {"short": Action.HOTLIST_1, "long": Action.NONE},
    "R2": {"short": Action.HOTLIST_2, "long": Action.NONE},
    "R3": {"short": Action.HOTLIST_3, "long": Action.NONE},
    "R4": {"short": Action.HOTLIST_4, "long": Action.NONE},
    "R5": {"short": Action.VOLUME_UP, "long": Action.MUTE},
    "R6": {"short": Action.VOLUME_DOWN, "long": Action.ENTER_TALKGROUP},
    "MU": {"short": Action.NEXT_FAVORITE, "long": Action.NETWORK},     # lang = Netz (0.2.1.298)
    "MD": {"short": Action.PREVIOUS_FAVORITE, "long": Action.NONE},
}

_log = logging.getLogger("carendmr.digifunk")


class KeyBindings:
    def __init__(self, project_root: Path) -> None:
        self.path = Path(project_root) / "config" / BINDINGS_FILE
        self._bindings = self._defaults()
        self.load()

    @staticmethod
    def _defaults() -> dict[str, dict[str, Action]]:
        return {button: dict(presses) for button, presses in DEFAULT_BINDINGS.items()}

    def load(self) -> None:
        self._bindings = self._defaults()
        if not self.path.is_file():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            _log.warning("Tastenbelegung nicht lesbar, Vorgabe gilt: %s", error)
            return
        if not isinstance(raw, dict):
            return
        for button, presses in raw.items():
            if button not in BUTTONS or not isinstance(presses, dict):
                continue
            for press, value in presses.items():
                action = parse_action(value)
                if press in PRESSES and action in ASSIGNABLE_ACTIONS:
                    self._bindings[button][press] = action

    def save(self) -> None:
        payload = {button: {press: action.value for press, action in presses.items()}
                   for button, presses in self._bindings.items()}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def action_for(self, button: str, press: str = "short") -> Action:
        return self._bindings.get(button, {}).get(press, Action.NONE)

    def assign(self, button: str, press: str, action: Action) -> None:
        if button not in BUTTONS:
            raise ValueError(f"Unbekannte Taste: {button}")
        if press not in PRESSES:
            raise ValueError(f"Unbekannte Druckart: {press}")
        if action not in ASSIGNABLE_ACTIONS:
            raise ValueError(f"Nicht belegbar: {action.value}")
        self._bindings[button][press] = action
        self.save()

    def reset(self) -> None:
        """Werkseinstellung."""
        self._bindings = self._defaults()
        self.save()

    def as_dict(self) -> dict[str, dict[str, Action]]:
        return {button: dict(presses) for button, presses in self._bindings.items()}
