"""0.2.1.208: Spracherkennung der Box – ◀ + ▶ halten, Befehl sprechen, loslassen.

Alles ohne Audio, ohne GPIO und ohne Vosk (Fakes). Die erkannten Texte in
``test_parse_wie_vosk_erkannt`` stammen aus einem echten Lauf von
vosk-model-small-de-0.15 mit dem festen Wortschatz (espeak-ng als Sprecher).
"""
from __future__ import annotations

import threading

import numpy as np
import pytest

from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import VOICE_NOT_UNDERSTOOD, VOICE_NOTHING, BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.keypad.config import load_keypad_config
from carendmr.box.keypad.controller import NEXT, PREV, VOICE, KeypadController
from carendmr.box.keypad.gestures import Gesture, GestureRecognizer, KeyConfig
from carendmr.box.voice import commands as vc
from carendmr.box.voice.numbers import word_to_number, words_to_digits
from carendmr.box.voice.recognizer import (
    RecognizerUnavailable, VoskRecognizer, check_model_dir, resolve_model_path, to_pcm16,
)
from carendmr.box.voice.service import VoiceCommandService

FAVS = [("Deutschland", "262"), ("Weltweit", "91"), ("Niedersachsen/Bremen", "2623")]


# ------------------------------------------------------------------ Zahlwörter
@pytest.mark.parametrize("words, digits", [
    (["zwei", "sechs", "zwei"], "262"),
    (["neun", "neun", "neun", "null"], "9990"),
    (["zwo", "drei"], "23"),
    (["zweihundertzweiundsechzig"], "262"),
    (["zwei", "hundert", "zwei", "und", "sechzig"], "262"),
    (["neunundneunzig", "neunzig"], "9990"),
    (["einundneunzig"], "91"),
    (["zehn"], "10"),
    (["zweitausendsechshundertdreiundzwanzig"], "2623"),
    ([], ""),
    (["lauter"], ""),
])
def test_words_to_digits(words, digits):
    assert words_to_digits(words) == digits


def test_word_to_number():
    assert word_to_number("neuntausendneunhundertneunzig") == 9990
    assert word_to_number("hundert") == 100
    assert word_to_number("quatsch") is None


# ------------------------------------------------------------------- Befehle
@pytest.mark.parametrize("text, kind, value", [
    ("talk group zwei sechs zwei", vc.TALKGROUP, "262"),
    ("talk group neun neun neun null", vc.TALKGROUP, "9990"),
    ("gruppe zwei sechs zwei drei", vc.TALKGROUP, "2623"),
    ("group neun eins", vc.TALKGROUP, "91"),
    ("zwei sechs zwei", vc.TALKGROUP, "262"),
    ("lautstärke sieben", vc.VOLUME_LEVEL, "7"),
    ("lautstärke zehn", vc.VOLUME_LEVEL, "10"),
    ("lauter", vc.LOUDER, ""),
    ("leiser", vc.QUIETER, ""),
    ("platz drei", vc.HOTLIST, "3"),
    ("papagei", vc.TALKGROUP, "9990"),
    ("wo bin ich", vc.WHERE, ""),
    ("status", vc.STATUS, ""),
    ("wer war das", vc.WHO, ""),
    ("wiederholen", vc.REPEAT, ""),
    ("stumm", vc.MUTE, ""),
    ("empfang an", vc.UNMUTE, ""),
    ("automatik an", vc.AGC_ON, ""),
    ("automatik aus", vc.AGC_OFF, ""),
    ("funknetz wechseln", vc.NETWORK, ""),
    ("umschalten", vc.NETWORK, ""),
    ("hilfe", vc.HELP, ""),
    ("abbrechen", vc.CANCEL, ""),
    ("deutschland", vc.FAVORITE, "262"),
    ("niedersachsen bremen", vc.FAVORITE, "2623"),
])
def test_parse_wie_vosk_erkannt(text, kind, value):
    command = vc.parse_command(text, FAVS)
    assert command is not None and (command.kind, command.value) == (kind, value)


@pytest.mark.parametrize("text", ["", "[unk]", "platz sieben", "talk group", "irgendwas"])
def test_parse_nicht_verstanden(text):
    assert vc.parse_command(text, FAVS) is None


def test_parse_lockerer():
    # Vosk lässt manchmal ein Wort weg
    assert vc.parse_command("bin ich").kind == vc.WHERE
    assert vc.parse_command("automatik").kind == vc.AGC_TOGGLE


def test_wortschatz_ohne_netz_und_mit_favoriten():
    phrases = vc.vocabulary([name for name, _ in FAVS])
    words = {w for p in phrases for w in p.split()}
    # „netz“ wurde am Modell statt „sechs“ erkannt; „ein/eine“ statt „zwei“.
    assert not words & {"netz", "ein", "eine", "talkgroup"}
    assert {"talk group", "wo bin ich", "funknetz wechseln", "sechs", "niedersachsen bremen"} <= set(phrases)
    assert len(phrases) == len(set(phrases))


# ------------------------------------------------------------- Gesten (◀ + ▶)
def test_kombi_mit_loslassen_meldet_combo_und_combo_end():
    events = []
    rec = GestureRecognizer({PREV: KeyConfig(has_double=True), NEXT: KeyConfig(has_double=True)},
                            lambda k, g: events.append((k, g)),
                            combos={VOICE: (PREV, NEXT)}, combo_releases={VOICE})
    rec.feed(PREV, True, 0.0)
    rec.feed(NEXT, True, 0.1)
    rec.tick(2.0)                      # langes Halten löst nichts weiter aus
    rec.feed(NEXT, False, 3.0)
    rec.feed(PREV, False, 3.1)
    rec.tick(4.0)
    assert events == [(VOICE, Gesture.COMBO), (VOICE, Gesture.COMBO_END)]


def test_einzelne_pfeile_bleiben_blaettern():
    events = []
    rec = GestureRecognizer({PREV: KeyConfig(has_double=True)}, lambda k, g: events.append((k, g)),
                            combos={VOICE: (PREV, NEXT)}, combo_releases={VOICE})
    rec.feed(PREV, True, 0.0)
    rec.feed(PREV, False, 0.1)
    rec.tick(1.0)
    assert events == [(PREV, Gesture.SHORT)]


class _Spy:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *a: self.calls.append(name)


def test_controller_ruft_voice_start_und_stop():
    spy = _Spy()
    controller = KeypadController(spy)
    controller.feed(PREV, True, 0.0)
    controller.feed(NEXT, True, 0.05)
    controller.feed(PREV, False, 1.5)
    controller.feed(NEXT, False, 1.6)
    controller.tick(3.0)
    assert [c for c in spy.calls if c.startswith("voice")] == ["voice_start", "voice_stop"]
    assert "browse" not in spy.calls and "select_browsed" not in spy.calls


# ----------------------------------------------------------------- Dienst
class FakeRecognizer:
    def __init__(self, text):
        self.text = text
        self.vocab = None
        self.vocabs = []

    def recognize(self, pcm16, vocabulary=None):
        self.vocab = vocabulary
        self.vocabs.append(vocabulary)
        assert isinstance(pcm16, bytes) and len(pcm16) > 0
        return self.text


def _recorder(seconds=1.0):
    def record(stop: threading.Event, max_seconds: float):
        stop.wait(max_seconds)
        return np.full(int(16_000 * seconds), 0.01, dtype="float32")
    return record


def test_dienst_nimmt_auf_und_erkennt():
    rec = FakeRecognizer("talk group zwei sechs zwei")
    service = VoiceCommandService(_recorder(), rec, favorites=lambda: FAVS)
    assert service.start() and service.listening
    assert not service.start()                     # zweiter Start wird ignoriert
    command, text = service.finish()
    assert (command.kind, command.value, text) == (vc.TALKGROUP, "262", "talk group zwei sechs zwei")
    # 1. Durchgang mit Favoritennamen, 2. (Zahlenbefehl) ohne – seit 0.2.1.209
    assert "deutschland" in rec.vocabs[0] and not service.listening


def test_dienst_zu_kurz_nichts_gehoert():
    service = VoiceCommandService(_recorder(0.1), FakeRecognizer("lauter"))
    service.start()
    assert service.finish() == (None, "")


def test_dienst_mikrofonfehler_wird_weitergegeben():
    def broken(stop, max_seconds):
        raise RuntimeError("Kein Mikrofon gewählt.")
    service = VoiceCommandService(broken, FakeRecognizer("x"))
    service.start()
    with pytest.raises(RuntimeError, match="Kein Mikrofon"):
        service.finish()


def test_pcm16_hebt_leise_aufnahme_an():
    pcm = np.frombuffer(to_pcm16(np.full(1600, 0.05, dtype="float32")), dtype="<i2")
    assert 22_000 < int(pcm.max()) < 23_500       # auf 0,7 angehoben
    pcm = np.frombuffer(to_pcm16(np.full(1600, 0.001, dtype="float32")), dtype="<i2")
    assert int(pcm.max()) == int(0.03 * 32767)    # höchstens 30-fach (Rauschen nicht aufblasen)
    assert to_pcm16(np.zeros(0)) == b""


# ------------------------------------------------------------- Vosk-Hülle
def test_vosk_ohne_modell_meldet_grund(tmp_path):
    with pytest.raises(RecognizerUnavailable, match="Sprachmodell fehlt"):
        check_model_dir(tmp_path / "fehlt")
    (tmp_path / "m").mkdir()
    with pytest.raises(RecognizerUnavailable, match="unvollständig"):
        check_model_dir(tmp_path / "m")
    assert resolve_model_path(tmp_path).name == "vosk-model-small-de-0.15"


def test_vosk_mit_wortschatz(tmp_path):
    model = tmp_path / "modell"
    (model / "am").mkdir(parents=True)
    (model / "conf").mkdir()
    created = []

    class FakeRec:
        def __init__(self, model, rate, grammar=None):
            created.append((rate, grammar))

        def AcceptWaveform(self, data):
            return False

        def FinalResult(self):
            return '{"text": "lautstärke [unk] sieben"}'

    class FakeVosk:
        Model = staticmethod(lambda path: object())
        KaldiRecognizer = FakeRec

        @staticmethod
        def SetLogLevel(level):
            pass

    rec = VoskRecognizer(model, vosk_module=FakeVosk)
    assert rec.recognize(b"\0\0" * 1600, ["lautstärke", "sieben"]) == "lautstärke sieben"
    rate, grammar = created[0]
    assert rate == 16_000 and '"[unk]"' in grammar and "lautstärke" in grammar


# -------------------------------------------------------------- Aktionen
class FakeOperation:
    def __init__(self):
        self.talkgroup = None
        self.timeslot = 2
        self.call_type = "group"
        self.transmitting = False
        self.ready = True
        self.output_volume_percent = 200
        self.receive_muted = False
        self.agc_enabled = False

    def set_output_volume_percent(self, percent):
        self.output_volume_percent = percent
        return percent

    def set_receive_muted(self, muted):
        self.receive_muted = muted

    def set_agc_enabled(self, enabled, persist=False):
        self.agc_enabled = enabled


def _actions(tmp_path, voice=None, **kw):
    voice_out = FakeVoice()
    op = FakeOperation()
    actions = BoxKeypadActions(op, BoxFavoritesService(tmp_path), Announcer(voice_out, synchronous=True),
                               background=lambda f: f(), voice=voice, **kw)
    return actions, op, voice_out


def test_lautstaerke_stufe_direkt(tmp_path):
    actions, op, out = _actions(tmp_path)
    actions.run_voice_command(vc.Command(vc.VOLUME_LEVEL, "7"))
    assert op.output_volume_percent == 280 and out.spoken[-1] == "Lautstärke 7."
    actions.run_voice_command(vc.Command(vc.VOLUME_LEVEL, "15"))
    assert op.output_volume_percent == 280 and "1 bis 10" in out.spoken[-1]


def test_talkgroup_per_sprache_nutzt_nummerneingabe(tmp_path, monkeypatch):
    actions, _, _ = _actions(tmp_path)
    seen = []
    monkeypatch.setattr(actions, "tg_entry_finish", seen.append)
    actions.run_voice_command(vc.Command(vc.TALKGROUP, "262"))
    actions.run_voice_command(vc.Command(vc.FAVORITE, "2623"))
    assert seen == ["262", "2623"]


def test_agc_und_stumm_gezielt(tmp_path):
    actions, op, out = _actions(tmp_path)
    actions.run_voice_command(vc.Command(vc.AGC_ON))
    assert op.agc_enabled and out.spoken[-1] == "AGC eingeschaltet."
    actions.run_voice_command(vc.Command(vc.AGC_ON))
    assert op.agc_enabled and out.spoken[-1] == "AGC ist schon eingeschaltet."
    actions.run_voice_command(vc.Command(vc.MUTE))
    assert op.receive_muted
    actions.run_voice_command(vc.Command(vc.UNMUTE))
    assert not op.receive_muted


def test_ablauf_taste_druecken_sprechen_loslassen(tmp_path):
    order = []
    service = VoiceCommandService(_recorder(), FakeRecognizer("lautstärke drei"))
    actions, op, out = _actions(tmp_path, voice=service, ptt_tone=lambda: order.append("ton"),
                                duck=lambda on: order.append(f"duck{int(on)}"))
    actions.voice_start()
    assert order == ["ton", "duck1"] and service.listening
    actions.voice_stop()
    assert order == ["ton", "duck1", "duck0"]
    assert op.output_volume_percent == 120 and out.spoken[-1] == "Lautstärke 3."


def test_ablauf_nicht_verstanden_und_nichts(tmp_path):
    service = VoiceCommandService(_recorder(), FakeRecognizer("bla"))
    actions, _, out = _actions(tmp_path, voice=service)
    actions.voice_start()
    actions.voice_stop()
    assert out.spoken[-1] == VOICE_NOT_UNDERSTOOD
    service2 = VoiceCommandService(_recorder(), FakeRecognizer(""))
    actions2, _, out2 = _actions(tmp_path, voice=service2)
    actions2.voice_start()
    actions2.voice_stop()
    assert out2.spoken[-1] == VOICE_NOTHING


def test_ablauf_modell_fehlt_wird_angesagt(tmp_path):
    class Missing:
        def recognize(self, pcm16, vocabulary=None):
            raise RecognizerUnavailable("Spracherkennung ist nicht eingerichtet. Das Sprachmodell fehlt.")
    service = VoiceCommandService(_recorder(), Missing())
    actions, _, out = _actions(tmp_path, voice=service)
    actions.voice_start()
    actions.voice_stop()
    assert out.spoken[-1].startswith("Spracherkennung ist nicht eingerichtet")


def test_ausgeschaltet_und_nie_beim_senden(tmp_path):
    actions, op, out = _actions(tmp_path, voice=None)
    actions.voice_start()
    assert out.spoken[-1] == "Spracherkennung ist ausgeschaltet."
    service = VoiceCommandService(_recorder(), FakeRecognizer("lauter"))
    actions2, op2, _ = _actions(tmp_path, voice=service)
    op2.transmitting = True
    actions2.voice_start()
    assert not service.listening


# ---------------------------------------------------------------- Config
def test_config_sprache(tmp_path):
    assert load_keypad_config(tmp_path).voice.enabled
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        '{"sprache": {"aktiv": false, "modell": "/x", "fester_wortschatz": false, "max_sekunden": 99}}',
        encoding="utf-8")
    voice = load_keypad_config(tmp_path).voice
    assert (voice.enabled, voice.model, voice.grammar, voice.max_seconds) == (False, "/x", False, 15.0)
