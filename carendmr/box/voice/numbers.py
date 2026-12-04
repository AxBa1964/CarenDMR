"""Deutsche Zahlwörter → Zahlen (für Sprachbefehle der Box, 0.2.1.208).

Zwei Sprechweisen werden verstanden:

- **Ziffer für Ziffer:** „zwei sechs zwei“ → ``"262"`` (empfohlen, am robustesten).
- **Als Zahl:** „zweihundertzweiundsechzig“ → ``"262"``, auch getrennt geschrieben
  („zwei hundert zwei und sechzig“), wie es eine Spracherkennung ausgeben kann.

Gemischte Folgen wie „neunundneunzig neunzig“ werden aneinandergehängt
(``"9990"``), so wie man Talkgroups oft spricht.
"""
from __future__ import annotations

DIGITS: dict[str, int] = {
    "null": 0, "eins": 1, "ein": 1, "eine": 1, "zwei": 2, "zwo": 2, "drei": 3,
    "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9,
}
_TEENS: dict[str, int] = {
    "zehn": 10, "elf": 11, "zwölf": 12, "dreizehn": 13, "vierzehn": 14,
    "fünfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19,
}
_TENS: dict[str, int] = {
    "zwanzig": 20, "dreißig": 30, "vierzig": 40, "fünfzig": 50,
    "sechzig": 60, "siebzig": 70, "achtzig": 80, "neunzig": 90,
}
# Wörter, die nur innerhalb einer Zahl vorkommen.
_GLUE = ("hundert", "tausend", "million", "millionen", "und")

# Alle Wörter, die zu einer Zahl gehören können (für den Wortschatz der Erkennung).
NUMBER_WORDS: tuple[str, ...] = tuple(dict.fromkeys(
    list(DIGITS) + list(_TEENS) + list(_TENS) + list(_GLUE)))


def _normalize(word: str) -> str:
    return word.strip().lower().replace("dreissig", "dreißig")


def _below_hundred(text: str) -> int | None:
    if not text:
        return None
    if text in DIGITS:
        return DIGITS[text]
    if text in _TEENS:
        return _TEENS[text]
    if text in _TENS:
        return _TENS[text]
    if "und" in text:
        unit, _, tens = text.partition("und")
        unit = "ein" if unit == "eins" else unit
        if unit in DIGITS and tens in _TENS and DIGITS[unit] > 0:
            return DIGITS[unit] + _TENS[tens]
    return None


def _below_thousand(text: str) -> int | None:
    if not text:
        return None
    if "hundert" in text:
        head, _, rest = text.partition("hundert")
        hundreds = 1 if head in ("", "ein", "eins", "eine") else DIGITS.get(head)
        if hundreds is None or hundreds == 0:
            return None
        if not rest:
            return hundreds * 100
        tail = _below_hundred(rest.removeprefix("und") or rest)
        return None if tail is None else hundreds * 100 + tail
    return _below_hundred(text)


def _below_million(text: str) -> int | None:
    if "tausend" in text:
        head, _, rest = text.partition("tausend")
        thousands = 1 if head in ("", "ein", "eins", "eine") else _below_thousand(head)
        if not thousands:
            return None
        if not rest:
            return thousands * 1000
        tail = _below_thousand(rest.removeprefix("und") or rest)
        return None if tail is None else thousands * 1000 + tail
    return _below_thousand(text)


def word_to_number(text: str) -> int | None:
    """Ein (zusammengesetztes) Zahlwort → Zahl, sonst ``None``.

    Getrennt geschriebene Teile werden vorher zusammengezogen
    („zwei hundert zwei und sechzig“ → „zweihundertzweiundsechzig“).
    """
    joined = "".join(_normalize(part) for part in text.split())
    if not joined:
        return None
    if joined.isdigit():
        return int(joined)
    for word in ("millionen", "million"):
        if word in joined:
            head, _, rest = joined.partition(word)
            millions = 1 if head in ("", "ein", "eins", "eine") else _below_thousand(head)
            if not millions:
                return None
            if not rest:
                return millions * 1_000_000
            tail = _below_million(rest)
            return None if tail is None else millions * 1_000_000 + tail
    return _below_million(joined)


def is_number_word(word: str) -> bool:
    word = _normalize(word)
    return word.isdigit() or word in _GLUE or word_to_number(word) is not None


def words_to_digits(words: list[str]) -> str:
    """Folge gesprochener Zahlwörter → Ziffernfolge (``""``, wenn keine Zahl).

    - nur Einzelziffern („zwei sechs zwei“) → aneinandergehängt: ``"262"``
    - sonst als eine Zahl gelesen („zweihundert zweiundsechzig“) → ``"262"``
    - sonst jedes Wort für sich und aneinandergehängt („neunundneunzig neunzig“ → ``"9990"``)
    """
    words = [_normalize(w) for w in words if w.strip()]
    if not words:
        return ""
    if all(w in DIGITS or w.isdigit() for w in words):
        return "".join(str(DIGITS[w]) if w in DIGITS else w for w in words)
    whole = word_to_number(" ".join(words))
    if whole is not None:
        return str(whole)
    parts: list[str] = []
    for word in words:
        if word == "und":
            continue
        value = word_to_number(word)
        if value is None:
            return ""
        parts.append(str(value))
    return "".join(parts)
