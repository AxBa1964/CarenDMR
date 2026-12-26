"""Sicherung und Tastenbild fürs DigiFunk Studio am DigiFunkPortable (0.2.1.441, Axel 26.12.2026).

- ``PortableBackup``: dieselben Pakete wie beim DigiFunk (Ordner ``Pakete``, JSON), aber mit den Dateien
  des Portable. Gesichert werden Favoriten und Hotlist, ``portable.local.json`` (Klang, Betrieb, Tasten …),
  ``audio_send.local.json`` (Mikrofon), Funkfreunde und Sperrliste. **Nicht** gesichert: Station
  (``brandmeister.local.json``, sonst bekäme das Portable die Kennung des DigiFunk) und der QRZ-Schlüssel.
  Ein DigiFunk-Paket lässt sich laden (Favoriten); Funkrunden gibt es am Portable nicht.
- ``KeysApi``: die 9 Fronttasten. F1–F4 frei belegbar wie am Gerät (Einstellungen → Tasten), die übrigen
  fünf sind fest (Lautstärke, Favorit vor/zurück, OK).
"""
from __future__ import annotations

import logging
from pathlib import Path

from carendmr.digifunk.packages import PackageService

from .config import CONFIG_FILE, DEFAULT_KEY_ACTIONS
from .operation_settings import F_CHOICES, F_KEYS, F_LABELS

_log = logging.getLogger("carendmr.portable")

BACKUP_FILES = (CONFIG_FILE, "audio_send.local.json", "digifunk_funkfreunde.local.json",
                "digifunk_sperrliste.local.json")
BACKUP_LABELS = {CONFIG_FILE: "Einstellungen und Tasten", "audio_send.local.json": "Mikrofon",
                 "digifunk_funkfreunde.local.json": "Funkfreunde", "digifunk_sperrliste.local.json": "Sperrliste"}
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
FIXED = {"PLUS": "lauter", "MINUS": "leiser", "LEFT": "voriger Favorit", "RIGHT": "nächster Favorit",
         "OK": "verbinden bzw. Menü"}
NAMES = {"PLUS": "+", "MINUS": "−", "LEFT": "◀", "RIGHT": "▶", "OK": "OK"}


class KeysApi:
    """Tastenbild im Studio; ändert dieselbe Belegung wie Einstellungen → Tasten am Gerät."""

    journal_areas = ("settings",)

    def __init__(self, keys) -> None:
        self.keys = keys                         # operation_settings.KeyAssignment

    def describe(self) -> dict:
        current = self.keys.current()
        buttons = []
        for row in FRONT:
            for key in row:
                if key in FIXED:
                    buttons.append({"id": key, "name": NAMES[key], "fixed": FIXED[key],
                                    "short": {"action": "fixed", "label": FIXED[key]},
                                    "long": {"action": "none", "label": ""}})
                    continue
                action = current.get(key, "none")
                buttons.append({"id": key, "name": key, "fixed": None,
                                "short": {"action": action, "label": F_LABELS.get(action, action)},
                                "long": {"action": "none", "label": ""}})
        return {"front": "portable", "rows": [list(r) for r in FRONT], "buttons": buttons, "presses": ["short"],
                "actions": [{"value": c, "label": F_LABELS.get(c, c)} for c in F_CHOICES], "knob_reverse": None}

    def assign(self, button: str, value: str) -> str:
        if button not in F_KEYS:
            raise ValueError("Diese Taste ist fest belegt." if button in FIXED else "Diese Taste gibt es hier nicht.")
        if value not in F_CHOICES:
            raise ValueError("Unbekannte Funktion.")
        self.keys.set(button, value)
        return f"Taste {button}: {F_LABELS.get(value, value)}"

    def reset(self) -> str:
        for key in F_KEYS:
            self.keys.set(key, DEFAULT_KEY_ACTIONS[key])
        return "Tasten F1–F4 auf Werkseinstellung"
