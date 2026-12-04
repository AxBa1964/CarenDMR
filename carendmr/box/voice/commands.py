"""Sprachbefehle der Box: erkannter Text → Befehl (0.2.1.208).

Rein textbasiert, ohne Audio und ohne Erkennungs-Bibliothek – voll testbar.
Die Erkennung (``recognizer.py``) liefert Kleinbuchstaben-Text, z. B.
„talkgroup zwei sechs zwei“; ``parse_command`` macht daraus
``Command(TALKGROUP, "262")``.

Befehle (Beispiele):
- „Talk Group zwei sechs zwei“, „Gruppe neun neun neun null“, nur „zwei sechs zwei“
- „Lautstärke sieben“, „lauter“, „leiser“
- „Platz drei“
- „Papagei“ (Talkgroup 9990) oder der Name eines Favoriten („Deutschland“)
- „Wo bin ich“, „Status“, „Wer war das“, „Wiederholen“
- „Stumm“, „Empfang an“
- „Automatik an“ / „Automatik aus“ (AGC), „Automatik“ allein = umschalten
- „Funknetz wechseln“ / „umschalten“
- „Hilfe“, „Abbrechen“

Senden, Herunterfahren, Neustart, Löschen und WLAN-Einrichtung gibt es bewusst
nicht per Sprache.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .numbers import DIGITS, is_number_word, words_to_digits

TALKGROUP = "talkgroup"
FAVORITE = "favorite"
VOLUME_LEVEL = "volume_level"
LOUDER = "louder"
QUIETER = "quieter"
HOTLIST = "hotlist"
WHERE = "where_am_i"
STATUS = "full_status"
WHO = "who_was_that"
REPEAT = "repeat"
MUTE = "mute"
UNMUTE = "unmute"
AGC_ON = "agc_on"
AGC_OFF = "agc_off"
AGC_TOGGLE = "agc_toggle"
NETWORK = "switch_network"
HELP = "help"
CANCEL = "cancel"

PARROT_TALKGROUP = "9990"

# Wörter, die „Talkgroup“ bedeuten (für die Auswertung). „talk group“ wird zu
# „talkgroup“ zusammengezogen; das Modell liefert manchmal nur „group“.
TALKGROUP_WORDS = ("talkgroup", "talkgruppe", "talk", "group", "gruppe", "sprechgruppe", "tg")

# Wortschatz der Erkennung als **Phrasen** (0.2.1.208, am Modell
# vosk-model-small-de-0.15 mit gesprochenen Testsätzen geprüft):
# - Vosk erkennt Folgen dieser Phrasen; ganze Phrasen („wo bin ich“) sind
#   deutlich treffsicherer als Einzelwörter.
# - Kein „netz“: Vosk liefert auch Teile einer Phrase einzeln, und „netz“ wurde
#   statt „sechs“ erkannt. Netzwechsel heißt deshalb „Funknetz wechseln“/„umschalten“.
# - Nur Einzelziffern (plus „zwo“, „zehn“), keine zusammengesetzten Zahlwörter
#   und kein „ein/eine“ – das verwechselte „zwei sechs zwei“ mit „eine zwei“.
DIGIT_PHRASES: tuple[str, ...] = (
    "null", "eins", "zwei", "zwo", "drei", "vier", "fünf", "sechs", "sieben", "acht",
    "neun", "zehn")
COMMAND_PHRASES: tuple[str, ...] = (
    "talk group", "gruppe",
    "lautstärke", "lauter", "leiser",
    "platz",
    "papagei",
    "wo bin ich", "status", "wer war das", "wiederholen",
    "stumm", "empfang an",
    "automatik an", "automatik aus",
    "funknetz wechseln", "umschalten",
    "hilfe", "abbrechen",
)

HELP_TEXT = (
    "Sprachbefehle: Talk Group und die Ziffern einzeln, zum Beispiel Talk Group zwei sechs zwei. "
    "Lautstärke und eine Zahl von eins bis zehn, lauter, leiser. Platz eins bis vier. "
    "Papagei oder der Name eines Favoriten. Wo bin ich, Status, wer war das, wiederholen. "
    "Stumm, Empfang an. Automatik an oder aus. Funknetz wechseln. Abbrechen.")


@dataclass(frozen=True)
class Command:
    kind: str
    value: str = ""
    text: str = ""          # erkannter Originaltext (für Protokoll/Ansage)


def normalize(text: str) -> list[str]:
    text = text.lower().replace("talk group", "talkgroup").replace("talk gruppe", "talkgruppe")
    text = text.replace("[unk]", " ")
    return [w for w in re.split(r"[^0-9a-zäöüß]+", text) if w]


def _name_tokens(name: str) -> list[str]:
    return [w for w in normalize(name) if not w.isdigit()]


def favorite_phrases(names: list[str]) -> list[str]:
    """Favoritennamen als Phrasen („Niedersachsen/Bremen“ → „niedersachsen bremen“)."""
    phrases = []
    for name in names:
        tokens = _name_tokens(name)
        if tokens:
            phrases.append(" ".join(tokens))
    return phrases


def vocabulary(favorite_names: list[str] | None = None) -> list[str]:
    """Fester Wortschatz der Erkennung: Befehls-Phrasen, Ziffern, Favoritennamen."""
    phrases = list(COMMAND_PHRASES) + list(DIGIT_PHRASES) + favorite_phrases(favorite_names or [])
    return list(dict.fromkeys(phrases))


def _numbers_after(words: list[str], index: int) -> str:
    tail: list[str] = []
    for word in words[index + 1:]:
        if is_number_word(word):
            tail.append(word)
        elif tail:
            break
    return words_to_digits(tail)


def _match_favorite(words: list[str], favorites: list[tuple[str, str]]) -> str:
    """Name eines Favoriten im Text → seine Talkgroup (längster Treffer gewinnt)."""
    best, best_len = "", 0
    present = set(words)
    for name, talkgroup in favorites:
        tokens = _name_tokens(name)
        if tokens and all(t in present for t in tokens) and len(tokens) > best_len:
            best, best_len = str(talkgroup), len(tokens)
    return best


def parse_command(text: str, favorites: list[tuple[str, str]] | None = None) -> Command | None:
    """Erkannter Text → ``Command`` oder ``None`` (nicht verstanden).

    ``favorites``: Liste ``(Name, Talkgroup)`` des aktiven Netzes.
    """
    words = normalize(text)
    if not words:
        return None
    raw = " ".join(words)
    present = set(words)

    def cmd(kind: str, value: str = "") -> Command:
        return Command(kind, value, raw)

    if "abbrechen" in present:
        return cmd(CANCEL)
    if present & {"hilfe", "befehle"}:
        return cmd(HELP)

    # Lautstärke mit Zahl, sonst lauter/leiser
    if "lautstärke" in present:
        digits = _numbers_after(words, words.index("lautstärke"))
        if digits:
            return cmd(VOLUME_LEVEL, str(int(digits)))
    if "lauter" in present:
        return cmd(LOUDER)
    if "leiser" in present:
        return cmd(QUIETER)

    for key in ("platz", "taste"):
        if key in present:
            digits = _numbers_after(words, words.index(key))
            if digits and 1 <= int(digits) <= 4:
                return cmd(HOTLIST, str(int(digits)))
            return None

    for key in TALKGROUP_WORDS:
        if key in present:
            digits = _numbers_after(words, words.index(key))
            if digits and int(digits) > 0:
                return cmd(TALKGROUP, str(int(digits)))
            break

    if "papagei" in present:
        return cmd(TALKGROUP, PARROT_TALKGROUP)

    if present & {"automatik", "regelung", "agc"}:
        if "aus" in present:
            return cmd(AGC_OFF)
        if present & {"an", "ein"}:
            return cmd(AGC_ON)
        return cmd(AGC_TOGGLE)
    if "stumm" in present:
        return cmd(MUTE)
    if present & {"empfang", "ton"} and present & {"an", "ein"}:
        return cmd(UNMUTE)
    if present & {"funknetz", "umschalten"} or {"netz", "wechseln"} <= present:
        return cmd(NETWORK)
    if {"wo", "bin"} <= present or {"bin", "ich"} <= present:
        return cmd(WHERE)
    if "status" in present:
        return cmd(STATUS)
    if "wer" in present and present & {"war", "spricht", "das"}:
        return cmd(WHO)
    if present & {"wiederholen", "nochmal"}:
        return cmd(REPEAT)

    talkgroup = _match_favorite(words, favorites or [])
    if talkgroup:
        return cmd(FAVORITE, talkgroup)

    # Nur Zahlwörter gesprochen → als Talkgroup lesen („zwei sechs zwei“).
    if all(is_number_word(w) for w in words):
        digits = words_to_digits(words)
        if digits and int(digits) > 0:
            return cmd(TALKGROUP, str(int(digits)))
    return None


__all__ = [
    "Command", "parse_command", "vocabulary", "HELP_TEXT", "DIGITS",
    "TALKGROUP", "FAVORITE", "VOLUME_LEVEL", "LOUDER", "QUIETER", "HOTLIST", "WHERE",
    "STATUS", "WHO", "REPEAT", "MUTE", "UNMUTE", "AGC_ON", "AGC_OFF", "AGC_TOGGLE", "NETWORK", "HELP",
    "CANCEL",
]
