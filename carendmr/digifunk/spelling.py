"""Rufzeichen buchstabieren (Qt-frei, 0.2.1.246).

Sprachbefehl „Hey Digi, ruf Delta Oscar vier Alpha Delta Kilo“: Buchstaben nach
dem internationalen Buchstabieralphabet (ICAO, im Amateurfunk üblich) oder nach der
alten deutschen Buchstabiertafel („Dora Otto vier Anton Dora Kaufmann“), Ziffern als
Zahlwörter. Für die Sprachausgabe wird ein Rufzeichen umgekehrt wieder buchstabiert.
"""
from __future__ import annotations

import re

from carendmr.box.voice.numbers import DIGITS

ICAO: dict[str, str] = {
    "alpha": "A", "alfa": "A", "bravo": "B", "charlie": "C", "delta": "D", "echo": "E",
    "foxtrot": "F", "golf": "G", "hotel": "H", "india": "I", "juliett": "J", "juliet": "J",
    "kilo": "K", "lima": "L", "mike": "M", "november": "N", "oscar": "O", "papa": "P",
    "quebec": "Q", "romeo": "R", "sierra": "S", "tango": "T", "uniform": "U", "victor": "V",
    "whiskey": "W", "whisky": "W", "xray": "X", "yankee": "Y", "zulu": "Z",
}
GERMAN: dict[str, str] = {
    "anton": "A", "berta": "B", "cäsar": "C", "dora": "D", "emil": "E", "friedrich": "F",
    "gustav": "G", "heinrich": "H", "ida": "I", "julius": "J", "kaufmann": "K", "ludwig": "L",
    "martha": "M", "nordpol": "N", "otto": "O", "paula": "P", "quelle": "Q", "richard": "R",
    "samuel": "S", "siegfried": "S", "theodor": "T", "ulrich": "U", "viktor": "V", "wilhelm": "W",
    "xanthippe": "X", "ypsilon": "Y", "zeppelin": "Z", "zacharias": "Z",
}
LETTER_WORDS: dict[str, str] = {**ICAO, **GERMAN}
SPOKEN_ICAO: dict[str, str] = {
    "A": "Alpha", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo", "F": "Foxtrot",
    "G": "Golf", "H": "Hotel", "I": "India", "J": "Juliett", "K": "Kilo", "L": "Lima", "M": "Mike",
    "N": "November", "O": "Oscar", "P": "Papa", "Q": "Quebec", "R": "Romeo", "S": "Sierra",
    "T": "Tango", "U": "Uniform", "V": "Victor", "W": "Whiskey", "X": "X-Ray", "Y": "Yankee",
    "Z": "Zulu",
}
# Fester Wortschatz der Erkennung: nur ICAO („x ray“ schreibt Vosk getrennt). Die deutsche
# Tafel versteht die Auswertung zwar, sie bleibt aber aus dem Wortschatz – jedes Wort mehr
# erhöht die Gefahr von Verwechslungen bei den übrigen Befehlen.
VOCABULARY: tuple[str, ...] = tuple(w for w in ICAO if w not in ("xray", "alfa", "juliet", "whisky")) + ("x ray",)
CALLSIGN_LIKE = re.compile(r"^(?=.*\d)(?=.*[A-Z])[A-Z0-9]{4,8}$")


def spelled_station(words: list[str]) -> str:
    """Buchstabierte Wörter → „DO4ADK“ oder Ziffern → DMR-ID; hört beim ersten fremden Wort auf.

    Einzelne Buchstaben („d o vier …“) gelten auch – so schreibt Vosk sie manchmal.
    """
    out: list[str] = []
    index = 0
    while index < len(words):
        word = words[index].lower()
        if word == "x" and index + 1 < len(words) and words[index + 1].lower() == "ray":
            out.append("X")
            index += 2
            continue
        if word in LETTER_WORDS:
            out.append(LETTER_WORDS[word])
        elif word in DIGITS and word not in ("ein", "eine"):
            out.append(str(DIGITS[word]))
        elif word.isdigit():
            out.append(word)
        elif len(word) == 1 and word.isalpha():
            out.append(word.upper())
        elif out:
            break
        index += 1
    return "".join(out)


def spell_for_speech(text: str) -> str:
    """„DO4ADK Anna“ → „Delta Oscar 4 Alpha Delta Kilo Anna“ (für die Sprachausgabe)."""
    words = []
    for word in text.split():
        bare = word.strip(".,:;!?")
        if CALLSIGN_LIKE.match(bare):
            spelled = " ".join(SPOKEN_ICAO.get(c, c) for c in bare)
            words.append(word.replace(bare, spelled))
        else:
            words.append(word)
    return " ".join(words)
