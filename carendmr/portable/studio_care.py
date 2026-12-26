"""Sicherung und Tastenbild fürs DigiFunk Studio am DigiFunkPortable (0.2.1.441, Axel 26.12.2026).

- ``PortableBackup``: dieselben Pakete wie beim DigiFunk (Ordner ``Pakete``, JSON), aber mit den Dateien
  des Portable. Gesichert werden Favoriten und Hotlist, ``portable.local.json`` (Klang, Betrieb, Tasten …),
  ``audio_send.local.json`` (Mikrofon), Funkfreunde und Sperrliste. **Nicht** gesichert: Station
  (``brandmeister.local.json``, sonst bekäme das Portable die Kennung des DigiFunk) und der QRZ-Schlüssel.
  Ein DigiFunk-Paket lässt sich laden (Favoriten); Funkrunden gibt es am Portable nicht.
- ``KeysApi``: die 9 Fronttasten mit kurz, lang und „zusammen drücken“ wie am Gerät (Einstellungen →
  Tasten); fest sind + / − kurz, ◀ / ▶ kurz, OK kurz (und + / − lang).
"""
from __future__ import annotations

import logging
from pathlib import Path

from carendmr.digifunk.packages import PackageService

from .config import CONFIG_FILE

_log = logging.getLogger("carendmr.portable")

BACKUP_FILES = (CONFIG_FILE, "audio_send.local.json", "digifunk_funkfreunde.local.json",
                "digifunk_sperrliste.local.json", "box_ysf_favorites.local.json")
BACKUP_LABELS = {CONFIG_FILE: "Einstellungen und Tasten", "audio_send.local.json": "Mikrofon",
                 "digifunk_funkfreunde.local.json": "Funkfreunde", "digifunk_sperrliste.local.json": "Sperrliste",
                 "box_ysf_favorites.local.json": "YSF-Gruppen"}
NO_ROUNDS = "Funkrunden"


class _NoRounds:
    """Funkrunden gibt es am Portable nicht – Pakete vom DigiFunk laden trotzdem (ohne Runden)."""

    def load(self):
        return []

    def replace_all(self, rounds) -> None:
        pass


class PortableBackup(PackageService):
    device_files = BACKUP_FILES
    file_labels = BACKUP_LABELS
    settings_file = CONFIG_FILE
    include_station = False

    def __init__(self, project_root: Path, favorites) -> None:
        super().__init__(project_root, favorites, _NoRounds(), media_roots=())

    def _content(self, name: str) -> dict:
        data = super()._content(name)
        data.pop("rounds", None)
        data["device"] = "portable"
        return data

    def preview(self, info) -> dict:
        result = super().preview(info)
        result.pop("rounds", None)
        result["parts"] = [p for p in result.get("parts", []) if p != NO_ROUNDS]
        result["settings_changed"] = []          # Schlüssel des Portable stehen nicht im DigiFunk-Katalog
        return result

    def apply(self, info) -> list[str]:
        return [part for part in super().apply(info) if part != NO_ROUNDS]


# ---------------------------------------------------------------- Tasten
FRONT = (("F1", "F2", "F3"), ("F4", "PLUS", "MINUS"), ("LEFT", "OK", "RIGHT"))   # von vorn, Zusammenbau Entwurf 3
NAMES = {"PLUS": "+", "MINUS": "−", "LEFT": "◀", "RIGHT": "▶", "OK": "OK"}
PRESSES = ("short", "long")
COMBO_NAMES = {"PLUS+MINUS": "+ und −", "LEFT+RIGHT": "◀ und ▶", "F1+F4": "F1 und F4", "F2+F3": "F2 und F3"}


class KeysApi:
    """Tastenbild im Studio (0.2.1.441, kurz/lang/zusammen seit 0.2.1.446): dieselbe Belegung wie
    Einstellungen → Tasten am Gerät (``operation_settings.KeyAssignment``, Listen in ``keymap``)."""

    journal_areas = ("settings",)

    def __init__(self, keys) -> None:
        self.keys = keys                         # operation_settings.KeyAssignment

    def _label(self, value: str) -> str:
        from .operation_settings import function_label

        return function_label(value)

    def _slot(self, key: str, press: str) -> dict:
        from .operation_settings import FIXED_SHORT

        value, fixed = self.keys.key_binding(key, press)
        if fixed:
            text = FIXED_SHORT.get(key, "") if press == "short" else ""
            return {"action": "fixed" if text else "none", "label": text or "–", "fixed": True, "choices": []}
        name = key if press == "short" else key + ":lang" if press == "long" else key
        return {"action": value, "label": self._label(value), "fixed": False,
                "choices": [{"value": c, "label": self._label(c)} for c in self.keys.choices(name)]}

    def describe(self) -> dict:
        from .keymap import COMBOS

        buttons = []
        for row in FRONT:
            for key in row:
                slots = {press: self._slot(key, press) for press in PRESSES}
                fixed = " · ".join(s["label"] for s in slots.values() if s["fixed"] and s["action"] == "fixed")
                all_fixed = all(s["fixed"] for s in slots.values())
                buttons.append({"id": key, "name": NAMES.get(key, key), "fixed": fixed if all_fixed else None,
                                **slots})
        combos = [{"id": name, "name": COMBO_NAMES.get(name, name), **self._slot(name, "combo")} for name in COMBOS]
        return {"front": "portable", "rows": [list(r) for r in FRONT], "buttons": buttons, "presses": list(PRESSES),
                "combos": combos, "actions": [], "knob_reverse": None}

    def assign(self, button: str, value: str, press: str = "short") -> str:
        from .keymap import COMBOS

        if press == "combo" and button in COMBOS:
            name, shown = button, COMBO_NAMES.get(button, button)
        elif press in PRESSES and button in {k for row in FRONT for k in row}:
            _value, fixed = self.keys.key_binding(button, press)
            if fixed:
                raise ValueError("Diese Taste ist hier fest belegt.")
            name = button if press == "short" else button + ":lang"
            shown = f"{NAMES.get(button, button)} {'kurz' if press == 'short' else 'lang'}"
        else:
            raise ValueError("Diese Taste gibt es hier nicht.")
        self.keys.set_key(name, value)
        return f"Taste {shown}: {self._label(value)}"

    def reset(self) -> str:
        self.keys.reset()
        return "Tasten auf Werkseinstellung (kurz, lang und zusammen)"
