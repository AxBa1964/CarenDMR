"""0.2.1.209: Spracherkennung nach dem ersten Pi-Test nachgeschärft.

Befund am Pi: „talk group neun neun neun null“ wurde zweimal zu „… null eins“,
zweimal zu „to uk neun neun neun null“ (Wörter aus einem Favoritennamen), „TG“
fehlte. In der Cloud am echten Modell zusätzlich: „wide“ (World-wide) statt
„zwei“, letztes Wort ohne Stille danach verloren.
"""
from __future__ import annotations

import numpy as np

from carendmr.box.keypad.config import load_keypad_config
from carendmr.box.voice import commands as vc
from carendmr.box.voice.recognizer import (
    DEFAULT_MIN_CONFIDENCE, LEAD_SILENCE, TAIL_SILENCE, VoskRecognizer, to_pcm16, trim_tail,
)
from carendmr.box.voice.service import VoiceCommandService

FAVS = [("World-wide", "91"), ("Papagei", "9990"), ("Deutschland", "262"),
        ("Talk to UK", "235"), ("Niedersachsen/Bremen", "2623")]


def test_ziffernfolge_ohne_befehlswort():
    c = vc.parse_command("to uk neun neun neun null", FAVS)
    assert (c.kind, c.value) == (vc.TALKGROUP, "9990")
    assert vc.parse_command("eins", FAVS) is None          # eine Ziffer allein reicht nicht


def test_tg_gesprochen():
    for text in ("t g neun neun neun null", "tee gee neun neun neun null"):
        c = vc.parse_command(text, FAVS)
        assert (c.kind, c.value) == (vc.TALKGROUP, "9990")
    assert "t g" in vc.vocabulary([])


def test_teiltreffer_favorit():
    c = vc.parse_command("war wide eins", FAVS)
    assert (c.kind, c.value) == (vc.FAVORITE, "91")
    # nicht eindeutig → kein Treffer
    assert vc.parse_command("nord", [("Nord A", "1"), ("Nord B", "2")]) is None


def test_kurze_und_befehlswoerter_nicht_im_wortschatz():
    phrases = vc.vocabulary([n for n, _ in FAVS])
    words = {w for p in phrases for w in p.split()}
    assert "to" not in words and "uk" not in words
    assert "world wide" in phrases
    assert "talk" not in phrases                 # „talk“ nur als Teil von „talk group“


class _TwoPass:
    """1. Durchgang (mit Namen): „wide“ statt „zwei“; 2. Durchgang (ohne): richtig."""

    def __init__(self):
        self.vocabs = []

    def recognize(self, pcm16, vocabulary=None):
        self.vocabs.append(list(vocabulary or []))
        if "world wide" in self.vocabs[-1]:
            return "gruppe zwei sechs wide drei"
        return "gruppe zwei sechs zwei drei"


def test_zweiter_durchgang_ohne_favoritennamen():
    rec = _TwoPass()
    service = VoiceCommandService(lambda *_: None, rec, favorites=lambda: FAVS)
    command, text = service.recognize(np.full(16_000, 0.05, dtype="float32"))
    assert (command.kind, command.value) == (vc.TALKGROUP, "2623")
    assert len(rec.vocabs) == 2 and "world wide" not in rec.vocabs[1]


def test_kein_zweiter_durchgang_ohne_zahl():
    class Rec:
        calls = 0

        def recognize(self, pcm16, vocabulary=None):
            Rec.calls += 1
            return "deutschland"
    service = VoiceCommandService(lambda *_: None, Rec(), favorites=lambda: FAVS)
    command, _ = service.recognize(np.full(16_000, 0.05, dtype="float32"))
    assert (command.kind, command.value, Rec.calls) == (vc.FAVORITE, "262", 1)


def test_unsichere_woerter_am_ende_verworfen(tmp_path):
    model = tmp_path / "m"
    (model / "am").mkdir(parents=True)
    (model / "conf").mkdir()

    class FakeRec:
        def __init__(self, *a):
            pass

        def SetWords(self, flag):
            pass

        def AcceptWaveform(self, data):
            return False

        def FinalResult(self):
            return ('{"text": "talk group neun neun neun null eins", "result": ['
                    '{"word": "talk", "conf": 0.40}, {"word": "group", "conf": 1.0},'
                    '{"word": "neun", "conf": 1.0}, {"word": "neun", "conf": 1.0},'
                    '{"word": "neun", "conf": 1.0}, {"word": "null", "conf": 0.83},'
                    '{"word": "eins", "conf": 0.30}]}')

    class FakeVosk:
        Model = staticmethod(lambda path: object())
        KaldiRecognizer = FakeRec

        @staticmethod
        def SetLogLevel(level):
            pass

    rec = VoskRecognizer(model, vosk_module=FakeVosk)
    # unsicheres „talk“ am Anfang bleibt, nur das Ende wird gekürzt
    assert rec.recognize(b"\0\0" * 1600, ["x"]) == "talk group neun neun neun null"
    assert rec.last_words[-1] == ("eins", 0.30, False)
    assert DEFAULT_MIN_CONFIDENCE == 0.45


def test_stille_angefuegt_und_leises_ende_abgeschnitten():
    voice = np.full(16_000, 0.3, dtype="float32")
    noise = np.full(32_000, 0.005, dtype="float32")
    trimmed = trim_tail(np.concatenate([voice, noise]))
    assert 16_000 <= trimmed.size <= 16_000 + 0.25 * 16_000 + 320
    pcm = np.frombuffer(to_pcm16(voice), dtype="<i2")
    assert pcm.size == int(LEAD_SILENCE * 16_000) + int(TAIL_SILENCE * 16_000) + 16_000
    assert not pcm[:int(LEAD_SILENCE * 16_000)].any() and not pcm[-int(TAIL_SILENCE * 16_000):].any()


def test_config_min_sicherheit(tmp_path):
    assert load_keypad_config(tmp_path).voice.min_confidence == 0.45
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        '{"sprache": {"min_sicherheit": 0.7}}', encoding="utf-8")
    assert load_keypad_config(tmp_path).voice.min_confidence == 0.7
