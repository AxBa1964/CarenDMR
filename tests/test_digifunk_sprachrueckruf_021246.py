"""DigiFunk – Rückruf per Sprache: „ruf Delta Oscar vier …“, „Rückruf“, „zurück“ (0.2.1.246)."""
from __future__ import annotations

from carendmr.digifunk import voice
from carendmr.digifunk.radio import Channel
from carendmr.digifunk.spelling import spell_for_speech, spelled_station
from tests.test_digifunk_core import make_radio
from tests.test_digifunk_logbuch_021240 import heard, make_logbook
from tests.test_digifunk_rueckruf_021245 import contacts_db


def test_spelled_station():
    assert spelled_station("delta oscar vier alpha delta kilo".split()) == "DO4ADK"
    assert spelled_station("dora otto vier anton dora kaufmann".split()) == "DO4ADK"
    assert spelled_station("d o vier a d k".split()) == "DO4ADK"
    assert spelled_station("x ray zwo".split()) == "X2"
    assert spelled_station("zwei sechs zwei eins zwei drei vier".split()) == "2621234"
    assert spelled_station("delta kilo sieben echo echo bitte".split()) == "DK7EE"   # hört beim fremden Wort auf
    assert spelled_station(["bitte"]) == ""


def test_spell_for_speech():
    assert spell_for_speech("Privatruf DO4ADK.") == "Privatruf Delta Oscar 4 Alpha Delta Kilo."
    assert spell_for_speech("TG 262 Anna") == "TG 262 Anna"                 # Zahl allein bleibt
    assert "Delta Kilo 7 Echo Echo" in voice.spoken("DK7EE Axel")


def test_parse_call_commands():
    cmd = voice.parse("hey digi ruf delta oscar vier alpha delta kilo")
    assert (cmd.kind, cmd.value) == (voice.CALL_STATION, "DO4ADK")
    cmd = voice.parse("rufe zwei sechs zwei eins zwei drei vier")
    assert (cmd.kind, cmd.value) == (voice.CALL_STATION, "2621234")
    assert voice.parse("rückruf").kind == voice.CALL_LAST
    assert voice.parse("ruf zurück").kind == voice.CALL_LAST
    assert voice.parse("zurück").kind == voice.RETURN
    assert voice.parse("ruf delta") is None                  # zu kurz / ohne Ziffer
    assert voice.parse("ruf zwei sechs") is None             # keine DMR-ID
    for word in ("ruf", "rückruf", "zurück", "delta", "x ray"):
        assert word in voice.vocabulary()
    assert "dora" not in voice.vocabulary()                   # deutsche Tafel nicht im Wortschatz


class Radio:
    """DigiFunkRadio mit Logbuch."""

    def __new__(cls, book):
        radio, backend = make_radio()
        radio.logbook = lambda: book
        radio.select(Channel(262, "Deutschland"))
        return radio


def test_execute_call_by_callsign_prefers_heard_id(tmp_path):
    contacts_db(tmp_path, [(2621234, "DO4ADK", "Anna", "Kiel"), (262123401, "DO4ADK", "Anna", "Kiel")])
    book, history = make_logbook(tmp_path)
    radio = Radio(book)
    outcome = voice.execute(voice.parse("ruf delta oscar vier alpha delta kilo"), radio)
    assert radio.channel == Channel(2621234, "DO4ADK", 2, "private")       # ohne Historie: erste ID
    assert outcome.text == "Privatruf DO4ADK. Senden mit PTT, zurück zu 262 Deutschland mit „zurück“."
    heard(history, 262123401, "DO4ADK")                                       # Hotspot-ID zuletzt gehört
    voice.execute(voice.parse("ruf delta oscar vier alpha delta kilo"), radio)
    assert radio.channel.talkgroup == 262123401
    back = voice.execute(voice.parse("zurück"), radio)
    assert radio.channel.talkgroup == 262 and back.text == "Zurück auf 262 Deutschland."
    assert not voice.execute(voice.parse("zurück"), radio).done            # nichts mehr zurück


def test_execute_call_errors_and_last(tmp_path):
    book, history = make_logbook(tmp_path)
    radio = Radio(book)
    assert voice.execute(voice.parse("rückruf"), radio).text == "noch niemand gehört"
    out = voice.execute(voice.parse("ruf delta oscar vier alpha delta kilo"), radio)
    assert "Keine Kontaktdaten" in out.text and not out.done
    out = voice.execute(voice.parse("ruf drei eins null eins zwei drei vier"), radio)
    assert radio.channel == Channel(3101234, "3101234", 2, "private")       # unbekannte ID geht
    heard(history)
    voice.execute(voice.parse("rückruf"), radio)
    assert radio.channel.talkgroup == 2621234
    assert radio.return_channel.talkgroup == 262                              # Rückweg zum Anfang
    radio.logbook = lambda: None
    assert voice.execute(voice.parse("rückruf"), radio).text == "Logbuch nicht verfügbar."
