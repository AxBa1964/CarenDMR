"""Sprachassistent von DigiFunk: Befehle und Quittung (Qt-frei, Wunsch 06.12.2026).

Erkannter Text → Befehl → Ausführung am Funk → Quittungstext. Ohne Audio und
ohne Erkennungs-Bibliothek, voll testbar. Die Befehlsauswertung der Box
(``box/voice/commands.py``) wird nur benutzt, nicht geändert; DigiFunk ergänzt:

- **Weckwort „Hey Digi“:** Vosk schreibt es ohne festen Wortschatz als „heidi“
  (Test mit gesprochenen Sätzen: alle 9 Weckwort-Sätze erkannt, keiner von 10
  Gegenproben wie „Hallo Dieter“, „Digitalfunk macht Spaß“). Mit festem Wortschatz
  dagegen wurde fast jeder Satz zu „hey digi“ – darum wird das Weckwort frei gesucht
  und erst der Befehl mit festem Wortschatz erkannt.
- **Lautstärke in Prozent:** „Lautstärke achtzig“ = 80 %; Zahlen bis zehn zählen
  zehnfach („Lautstärke acht“ = 80 %), außer mit „Prozent“ („acht Prozent“ = 8 %).
- **„A G C ein/aus“** neben „Automatik ein/aus“, **„Favorit eins … vier“** = FAV 1–4.
"""
from __future__ import annotations

from dataclasses import dataclass

from carendmr.box.voice import commands as box
from carendmr.box.voice.commands import Command
from carendmr.digifunk.actions import HOTLIST_ACTIONS
from carendmr.digifunk.i18n import tr

FEEDBACK_MODES = ("display", "speech", "both")

# Weckwort: wie Vosk „Hey Digi“ ohne festen Wortschatz schreibt.
WAKE_SINGLE = ("heidi",)
WAKE_FIRST = ("hey", "hei", "hi", "he")
WAKE_SECOND = ("digi", "didi")
WAKE_MIN_CONFIDENCE = 0.6
WAKE_PHRASE = "hey digi"

TENS_PHRASES = ("zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig",
                "neunzig", "hundert", "zweihundert", "und")
COMMAND_PHRASES = (
    "talk group", "t g", "gruppe",
    "lautstärke", "prozent", "lauter", "leiser",
    "favorit", "platz",
    "papagei",
    "wo bin ich", "status", "wer war das",
    "stumm", "empfang an", "ton an",
    "a g c", "automatik", "ein", "an", "aus",
    "hilfe", "abbrechen",
    "q s o", "loggen", "logbuch",
    "ruf", "rufe", "anrufen", "rückruf", "ruf zurück", "zurück",
)
LOG_QSO = "log_qso"            # DigiFunk-eigener Befehl „QSO loggen“ (0.2.1.242)
LOG_WORDS = ("loggen", "logbuch")
# Rückruf per Sprache (0.2.1.246)
CALL_STATION = "call_station"   # „ruf Delta Oscar vier …“ / „ruf zwei sechs zwei …“ → Wert: Rufzeichen/ID
CALL_LAST = "call_last"         # „Rückruf“ / „ruf zurück“ → zuletzt gehörte Station
RETURN = "return_previous"      # „zurück“ → Kanal vor dem Rückruf
CALL_WORDS = ("ruf", "rufe", "anrufen")

VOLUME_MAX = 200


def vocabulary(favorite_names: list[str] | None = None) -> list[str]:
    """Fester Wortschatz für den Befehl (nach dem Weckwort bzw. nach der Sprechtaste)."""
    from carendmr.digifunk.spelling import VOCABULARY as LETTERS

    phrases = [WAKE_PHRASE, *COMMAND_PHRASES, *box.DIGIT_PHRASES, *TENS_PHRASES, *LETTERS,
               *box.favorite_phrases(favorite_names or [])]
    return list(dict.fromkeys(phrases))


def _words(text: str) -> list[str]:
    return box.normalize(text)


def has_wake_word(words: list[tuple[str, float]] | list[str]) -> bool:
    """Weckwort in einer frei erkannten Wortfolge? Wörter mit Sicherheit (Wort, 0…1)."""
    items = [(w, 1.0) if isinstance(w, str) else (str(w[0]), float(w[1])) for w in words]
    for index, (word, conf) in enumerate(items):
        if conf < WAKE_MIN_CONFIDENCE:
            continue
        if word in WAKE_SINGLE:
            return True
        if word in WAKE_FIRST and index + 1 < len(items):
            nxt, nconf = items[index + 1]
            if nxt in WAKE_SECOND and nconf >= WAKE_MIN_CONFIDENCE:
                return True
    return False


# Weckwort am Pi (Sprachtest 06.12.2026, Elektret-Mikrofon): Vosk schrieb „Hey Digi“
# fast nie als „heidi“, sondern als „hey d“, „hey d g“, „hey die g“, „hey digital“,
# „hey digi“ (unsicher) oder „handy“. Darum großzügig als **Kandidat** erkennen;
# bestätigt wird erst durch die Befehlserkennung mit festem Wortschatz (0.2.1.237).
CANDIDATE_FIRST = ("hey", "hei", "hi", "hai", "he", "herr")   # „he/herr“: Pi-Test 0.2.1.237
CANDIDATE_SECOND = ("d", "de", "di", "die", "digi", "didi", "diggi", "dicki", "dick", "dicke")
CANDIDATE_SINGLE = ("handy", "heidi")
NOT_WAKE = ("du", "dir", "dich", "das", "der", "den", "dem", "da", "doch")


def wake_candidate(words: list[tuple[str, float]] | list[str]) -> bool:
    """Klingt der Satz nach „Hey Digi“? Großzügig – bestätigt wird danach.

    - „hey/hei/hi/he/herr“ + d-, g- oder i-Anlaut oder ein kurzes Wort („hey d“,
      „hey die g“, „hey digital“, „hey idee“, „hey g“, „herr d“; 0.2.1.237/238)
    - „handy“, „heidi“
    - nur kurze Silben wie „a d“, „d“ (0.2.1.238) – zählt nur als „Hey Digi“ allein,
      wenn die Befehlserkennung „digi“ findet
    Nicht: „hey du …“, „hey die Diagnose …“ (nach „die“ ein langes Wort).
    """
    items = [w if isinstance(w, str) else str(w[0]) for w in words]
    if has_wake_word(words):
        return True
    if items and len(items) <= 3 and all(len(w) <= 2 for w in items) and set(items) & {"d", "g"}:
        return True
    for index, word in enumerate(items):
        if word in CANDIDATE_SINGLE or word.startswith("heidi"):
            return True
        if word not in CANDIDATE_FIRST or index + 1 >= len(items):
            continue
        nxt = items[index + 1]
        after = items[index + 2] if index + 2 < len(items) else ""
        if nxt in NOT_WAKE:
            continue
        if nxt == "die" and len(after) > 2:
            continue                       # „hey, die Diagnose …“
        if nxt in CANDIDATE_SECOND or nxt[:1] in ("d", "g", "i") or len(nxt) <= 2:
            return True
    return False


def normalize_words(text: str) -> list[str]:
    return _words(text)


def has_wake_phrase(text: str) -> bool:
    """Befehlserkennung hörte „hey digi“ (beide Wörter hintereinander) – beim Empfang
    nötig, ein „digi“ allein entsteht dort zu leicht aus dem Funk (Probe 06.12., 0.2.1.239)."""
    words = _words(text)
    return any(a in WAKE_FIRST and b == "digi" for a, b in zip(words, words[1:]))


def only_wake_word(text: str) -> bool:
    """Befehlserkennung ergab nur „hey digi“ (nichts sonst) – „Hey Digi“ allein."""
    words = _words(text)
    return "digi" in words and not strip_wake_word(text)


def strip_wake_word(text: str) -> str:
    """„hey digi lautstärke achtzig“ → „lautstärke achtzig“."""
    words = _words(text)
    while words and words[0] in WAKE_FIRST + WAKE_SECOND + WAKE_SINGLE:
        words.pop(0)
    return " ".join(words)


def _digifunk_text(text: str) -> str:
    """DigiFunk-Wörter auf die Wörter der Box-Auswertung abbilden."""
    words = _words(strip_wake_word(text))
    joined = f" {' '.join(words)} "
    joined = joined.replace(" a g c ", " agc ").replace(" ton an ", " empfang an ")
    joined = joined.replace(" favorit ", " platz ")
    return " ".join(joined.split())


def parse(text: str, favorites: list[tuple[str, str]] | None = None) -> Command | None:
    """Erkannter Text → Befehl (Box-``Command``) oder None.

    Lautstärke kommt hier als Prozent zurück (``VOLUME_LEVEL``, Wert „80“).
    """
    words = _digifunk_text(text)
    if not words:
        return None
    if any(word in words.split() for word in LOG_WORDS):
        return Command(LOG_QSO, "", text)
    call = _parse_call(words.split(), text)
    if call is not None:
        return call if call.value or call.kind != CALL_STATION else None   # nie als TG deuten
    percent_said = "prozent" in words.split()
    command = box.parse_command(" ".join(w for w in words.split() if w != "prozent"), favorites)
    if command is None:
        return None
    if command.kind == box.VOLUME_LEVEL:
        value = int(command.value)
        # „Lautstärke acht“ = 80 % (Stufen wie bei der Box); „acht Prozent“ = 8 %.
        percent = value * 10 if value <= 10 and not percent_said else value
        return Command(command.kind, str(max(0, min(VOLUME_MAX, percent))), command.text)
    if command.kind == box.AGC_TOGGLE:
        return None     # nur mit „ein“/„aus“: ein Fehlauslöser soll die AGC nicht umschalten
    if command.kind == box.TALKGROUP and len(command.value) == 1:
        return None     # eine einzelne Ziffer ist keine Talkgroup
    return command


def _parse_call(words: list[str], text: str) -> Command | None:
    """Rückruf-Befehle; None, wenn keiner gemeint ist."""
    from carendmr.digifunk.spelling import spelled_station

    if "rückruf" in words or (any(w in words for w in CALL_WORDS) and "zurück" in words):
        return Command(CALL_LAST, "", text)
    for index, word in enumerate(words):
        if word in CALL_WORDS:
            station = spelled_station(words[index + 1:])
            # Rufzeichen braucht Buchstabe und Ziffer, eine DMR-ID mindestens 6 Ziffern.
            if station.isdigit() and len(station) >= 6:
                return Command(CALL_STATION, station, text)
            if any(c.isalpha() for c in station) and any(c.isdigit() for c in station) \
                    and 3 <= len(station) <= 10:
                return Command(CALL_STATION, station, text)
            return Command(CALL_STATION, "", text)      # „ruf …“ ohne gültige Station
    if words == ["zurück"]:
        return Command(RETURN, "", text)
    return None


@dataclass(frozen=True)
class Outcome:
    """Ergebnis eines Sprachbefehls: Quittungstext und ob er etwas verändert hat."""

    text: str
    done: bool = True


def help_text(language: str) -> str:
    return tr("voice.help", language)


def execute(command: Command | None, radio, language: str = "de") -> Outcome:
    """Befehl am Funk ausführen. ``radio`` ist ein ``DigiFunkRadio``."""
    if command is None:
        return Outcome(tr("voice.not_understood", language), done=False)
    kind, value = command.kind, command.value
    if kind == box.CANCEL:
        return Outcome(tr("voice.cancelled", language), done=False)
    if kind == box.HELP:
        return Outcome(help_text(language), done=False)
    if kind == box.VOLUME_LEVEL:
        percent = radio.set_volume(int(value))
        return Outcome(tr("voice.volume", language, value=percent))
    if kind in (box.LOUDER, box.QUIETER):
        percent = radio.change_volume(10 if kind == box.LOUDER else -10)
        return Outcome(tr("voice.volume", language, value=percent))
    if kind in (box.TALKGROUP, box.FAVORITE):
        radio.select_talkgroup(int(value))
        return Outcome(tr("voice.talkgroup", language, talkgroup=int(value)))
    if kind == box.HOTLIST:
        index = int(value) - 1
        slot = radio.hotlist()[index] if 0 <= index < len(HOTLIST_ACTIONS) else None
        if slot is None:
            return Outcome(tr("voice.fav_empty", language, number=value), done=False)
        radio.select(slot)
        return Outcome(tr("voice.fav", language, number=value, channel=slot.label()))
    if kind in (box.MUTE, box.UNMUTE):
        muted = kind == box.MUTE
        radio.backend.set_muted(muted)
        return Outcome(tr("voice.muted" if muted else "voice.unmuted", language))
    if kind in (box.AGC_ON, box.AGC_OFF, box.AGC_TOGGLE):
        audio = radio.audio_controls()
        if audio is None:
            return Outcome(tr("not_available", language), done=False)
        enabled = (kind == box.AGC_ON) if kind != box.AGC_TOGGLE else not audio.agc_enabled()
        audio.set_agc_enabled(enabled)
        return Outcome(tr("voice.agc_on" if enabled else "voice.agc_off", language))
    if kind in (box.WHERE, box.STATUS):
        channel = radio.channel
        if channel is None:
            return Outcome(tr("voice.no_channel", language), done=False)
        return Outcome(tr("voice.where", language, channel=channel.label()), done=False)
    if kind == LOG_QSO:
        from carendmr.digifunk.logbook import LogbookError

        logbook = radio.logbook()
        if logbook is None:
            return Outcome(tr("log.not_available", language), done=False)
        try:
            result = logbook.log_last()
        except LogbookError as error:
            return Outcome(str(error), done=False)
        return Outcome(tr("log.logged", language, call=result.callsign))
    if kind in (CALL_STATION, CALL_LAST):
        return _execute_call(kind, value, radio, language)
    if kind == RETURN:
        from carendmr.digifunk.radio import back_label

        channel = radio.return_to_previous()
        if channel is None:
            return Outcome(tr("voice.no_return", language), done=False)
        return Outcome(tr("cb.returned", language, channel=back_label(channel)))
    if kind == box.WHO:
        status = radio.status()
        heard = status.current or (status.recent[0] if status.recent else None)
        if heard is None:
            return Outcome(tr("nobody_heard", language), done=False)
        name = " ".join(part for part in (heard.name, heard.city) if part)
        return Outcome(f"{heard.callsign} {name}".strip(), done=False)
    return Outcome(tr("not_available", language), done=False)


def _execute_call(kind: str, value: str, radio, language: str) -> Outcome:
    """Privatruf per Sprache – ohne Rückfrage, gesendet wird erst mit PTT."""
    from carendmr.digifunk.callback import CallbackError, find_stations
    from carendmr.digifunk.radio import back_label

    logbook = radio.logbook()
    if logbook is None:
        return Outcome(tr("log.not_available", language), done=False)
    heard_ids = [s.source_id for s in logbook.stations()]
    if kind == CALL_LAST:
        if not heard_ids:
            return Outcome(tr("nobody_heard", language), done=False)
        summary = logbook.stations()[0]
        dmr_id, callsign, timeslot = summary.source_id, summary.callsign, summary.last_timeslot
    else:
        try:
            contacts = find_stations(logbook.root, value)
        except CallbackError as error:
            return Outcome(str(error), done=False)
        # Mehrere DMR-IDs: die zuletzt gehörte nehmen, sonst die erste.
        contact = min(contacts, key=lambda c: heard_ids.index(c.dmr_id) if c.dmr_id in heard_ids
                      else len(heard_ids) + contacts.index(c))
        dmr_id, callsign, timeslot = contact.dmr_id, contact.callsign, 2
    channel = radio.call_private(dmr_id, callsign, timeslot)
    return Outcome(tr("voice.calling", language, call=channel.name or dmr_id,
                      back=back_label(radio.return_channel)))


def spoken(text: str) -> str:
    """Quittung für die Sprachausgabe: „TG 91“ → „Talkgroup 9 1“, „%“ → „Prozent“."""
    from carendmr.digifunk.spelling import spell_for_speech

    out = spell_for_speech(text)       # Rufzeichen buchstabiert (0.2.1.246)
    out = out.replace("%", " Prozent").replace("TG ", "Talkgroup ").replace("FAV ", "Favorit ")
    words = []
    for word in out.split():
        words.append(" ".join(word) if word.isdigit() and len(word) > 3 else word)
    return " ".join(words)
