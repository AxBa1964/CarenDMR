"""Tasten des DigiFunkPortable: kurz, lang und zusammen drücken (0.2.1.444, Axel 26.12.2026).

Das Portable hat nur 9 Tasten (F1–F4, +, −, ◀, OK, ▶). Damit mehr Funktionen darauf passen,
erkennt ``KeyGestures`` je Taste drei Arten:

- **kurz** – wirkt beim Loslassen (wie bisher; F1–F4 frei belegbar über ``key_actions``),
- **lang** – ``LONG_SECONDS`` halten, wirkt sofort beim Erreichen der Zeit (F1–F4, OK, ◀, ▶),
- **zusammen** – zwei Tasten innerhalb ``COMBO_WINDOW`` drücken (+ und −, ◀ und ▶, F1 und F4,
  F2 und F3). Beide Drücke sind damit verbraucht: kein kurzer, kein langer Druck.

Fest (nicht umbelegbar, Axel): + / − kurz (Lautstärke), OK kurz (Menü/bestätigen) und doppelt
(Funkseite, ``PortableUi``), ◀ / ▶ kurz (blättern), PTT (eigener Eingang, nie hier).

Belegung von lang und zusammen in ``portable.local.json`` unter ``key_gestures``
(z. B. ``{"OK:lang": "record", "LEFT+RIGHT": "net"}``); kurz bleibt in ``key_actions``.
Die Erkennung ist reine Logik mit Uhr von außen (``press``/``release``/``tick``), damit sie ohne
GPIO testbar ist; im Gerät tickt ``KeyRouter`` sie alle 50 ms.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

LONG_SECONDS = 0.8           # so lange halten = lang
COMBO_WINDOW = 0.4           # zweite Taste so schnell nach der ersten = zusammen

PHYSICAL = ("F1", "F2", "F3", "F4", "PLUS", "MINUS", "LEFT", "OK", "RIGHT")
F_KEYS = ("F1", "F2", "F3", "F4")
LONG_KEYS = ("F1", "F2", "F3", "F4", "OK", "LEFT", "RIGHT")
COMBOS = {"PLUS+MINUS": ("PLUS", "MINUS"), "LEFT+RIGHT": ("LEFT", "RIGHT"),
          "F1+F4": ("F1", "F4"), "F2+F3": ("F2", "F3")}
LONG_SUFFIX = ":lang"

# Funktionen für lang/zusammen (und F1–F4 kurz). Nur Latin-1 in den Beschriftungen (Ersatzschrift).
FUNCTIONS = ("fav1", "fav2", "fav3", "fav4", "save", "mute", "agc", "record", "qso", "recall", "net",
             "reflector", "room", "favs", "heard", "entry", "friends", "sound", "settings", "announce",
             "screen", "night", "none")
FUNCTION_LABELS = {
    "fav1": "Platz 1", "fav2": "Platz 2", "fav3": "Platz 3", "fav4": "Platz 4",
    "save": "Platz speichern", "mute": "Stumm", "agc": "AGC an/aus", "record": "Aufnahme",
    "qso": "QSO-Maske", "recall": "Rückruf letzte", "net": "DMR/YSF", "reflector": "YSF-Reflektor",
    "room": "YSF-Raum", "favs": "Favoriten", "heard": "Zuletzt gehört", "entry": "TG eingeben",
    "friends": "Funkfreunde", "sound": "Klang", "settings": "Einstellungen", "announce": "Ansagen-Stufe",
    "screen": "Display aus", "night": "Nachts dunkel", "none": "nichts",
}
# „Platz speichern“ nur als langer Druck von F1–F4 (speichert auf den Platz dieser Taste)
LONG_ONLY = frozenset({"save"})

DEFAULT_GESTURES = {
    "F1:lang": "save", "F2:lang": "save", "F3:lang": "save", "F4:lang": "save",
    "OK:lang": "record", "LEFT:lang": "heard", "RIGHT:lang": "favs",
    "PLUS+MINUS": "agc", "LEFT+RIGHT": "net", "F1+F4": "qso", "F2+F3": "none",
}
GESTURE_NAMES = tuple(DEFAULT_GESTURES)


def gesture_choices(name: str) -> tuple[str, ...]:
    """Wählbare Funktionen für einen Schlüssel (``F1:lang`` …, ``PLUS+MINUS`` …)."""
    if name.endswith(LONG_SUFFIX) and name[:-len(LONG_SUFFIX)] in F_KEYS:
        return FUNCTIONS
    return tuple(f for f in FUNCTIONS if f not in LONG_ONLY)


def clean_gestures(raw) -> dict:
    """Gespeicherte Belegung prüfen; Unbekanntes fällt auf die Vorgabe zurück."""
    result = dict(DEFAULT_GESTURES)
    if isinstance(raw, dict):
        for name in GESTURE_NAMES:
            value = str(raw.get(name, result[name])).strip().lower()
            if value in gesture_choices(name):
                result[name] = value
    return result


@dataclass
class _Press:
    at: float
    consumed: bool = False


class KeyGestures:
    """Erkennt kurz/lang/zusammen und meldet sie über drei Rückrufe.

    ``on_short(taste)``, ``on_long(taste)``, ``on_combo(name)``; ``bindings()`` liefert die aktuelle
    Belegung (für „lang/zusammen = nichts“ wirkt der Druck sofort als kurz beim Loslassen)."""

    def __init__(self, on_short: Callable[[str], None], on_long: Callable[[str], None],
                 on_combo: Callable[[str], None], bindings: Callable[[], dict]) -> None:
        self._on_short, self._on_long, self._on_combo = on_short, on_long, on_combo
        self._bindings = bindings
        self._held: dict[str, _Press] = {}

    def held(self) -> tuple[str, ...]:
        return tuple(self._held)

    def press(self, key: str, now: float) -> None:
        bindings = self._bindings()
        for name, (a, b) in COMBOS.items():
            if key not in (a, b) or bindings.get(name, "none") == "none":
                continue
            other = self._held.get(b if key == a else a)
            if other is not None and not other.consumed and now - other.at <= COMBO_WINDOW:
                other.consumed = True
                self._held[key] = _Press(now, consumed=True)
                self._on_combo(name)
                return
        self._held[key] = _Press(now)

    def release(self, key: str, now: float) -> None:
        state = self._held.pop(key, None)
        if state is None or state.consumed:
            return
        self._on_short(key)

    def tick(self, now: float) -> None:
        bindings = self._bindings()
        for key, state in list(self._held.items()):
            if state.consumed or key not in LONG_KEYS:
                continue
            if bindings.get(key + LONG_SUFFIX, "none") == "none":
                continue
            if now - state.at >= LONG_SECONDS:
                state.consumed = True
                self._on_long(key)
