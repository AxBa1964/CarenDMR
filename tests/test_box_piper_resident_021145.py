"""0.2.1.145: Residente Piper-Stimme (Modell einmal laden, dann schnell sprechen).

Vorher startete die Box pro Ansage einen neuen piper-Prozess, der das 63-MB-Modell
jedes Mal neu lud (~1,5 s auf dem Pi). Resident wird das Modell einmal geladen.
Getestet mit einem eingespritzten Loader (ohne echtes piper/Modell).
"""
from __future__ import annotations

import threading

import numpy as np

from carendmr.box.keypad import runner
from carendmr.box.keypad.announce import EspeakVoice, ResidentPiperVoice
from carendmr.box.keypad.config import TtsConfig


class _FakeChunk:
    def __init__(self, samples: np.ndarray, sample_rate: int = 22050) -> None:
        self.audio_float_array = samples.astype(np.float32)
        self.audio_int16_array = np.clip(samples * 32767, -32768, 32767).astype(np.int16)
        self.sample_rate = sample_rate


class _FakeVoice:
    def __init__(self, *, fail: bool = False, empty: bool = False, rate: int = 22050) -> None:
        self.fail = fail
        self.empty = empty
        self.rate = rate
        self.loads = 0
        self.synth_calls = 0

    def synthesize(self, text: str):
        self.synth_calls += 1
        if self.fail:
            raise RuntimeError("synthese kaputt")
        if self.empty:
            return
        yield _FakeChunk(np.array([0.1, -0.1, 0.2, -0.2], dtype=np.float32), self.rate)


def _loader_for(voice: _FakeVoice):
    def load(path: str):
        voice.loads += 1
        return voice

    return load


def test_model_is_loaded_once_at_construction():
    fake = _FakeVoice()
    ResidentPiperVoice("m.onnx", loader=_loader_for(fake))
    assert fake.loads == 1


def test_speak_forwards_audio_to_player_with_rate():
    fake = _FakeVoice(rate=16000)
    captured = {}

    def player(samples, src_rate, stop):
        captured["samples"] = np.asarray(samples)
        captured["rate"] = src_rate

    voice = ResidentPiperVoice("m.onnx", player=player, loader=_loader_for(fake))
    voice.speak("Hallo", threading.Event())
    assert captured["rate"] == 16000
    assert captured["samples"].size == 4


def test_speak_does_nothing_if_stop_already_set():
    fake = _FakeVoice()
    calls = []
    voice = ResidentPiperVoice("m.onnx", player=lambda *a: calls.append(a), loader=_loader_for(fake))
    stop = threading.Event()
    stop.set()
    voice.speak("Hallo", stop)
    assert calls == []
    assert fake.synth_calls == 0


def test_speak_swallows_synth_error_without_raising():
    fake = _FakeVoice(fail=True)
    calls = []
    voice = ResidentPiperVoice("m.onnx", player=lambda *a: calls.append(a), loader=_loader_for(fake))
    voice.speak("Hallo", threading.Event())  # darf nicht werfen
    assert calls == []


def test_selftest_ok_with_audio():
    fake = _FakeVoice()
    voice = ResidentPiperVoice("m.onnx", loader=_loader_for(fake))
    ok, error = voice.selftest()
    assert ok is True
    assert error == ""


def test_selftest_fails_when_synthesis_raises():
    fake = _FakeVoice(fail=True)
    voice = ResidentPiperVoice("m.onnx", loader=_loader_for(fake))
    ok, error = voice.selftest()
    assert ok is False
    assert "synthese kaputt" in error


def test_selftest_fails_when_no_audio():
    fake = _FakeVoice(empty=True)
    voice = ResidentPiperVoice("m.onnx", loader=_loader_for(fake))
    ok, error = voice.selftest()
    assert ok is False


# ---------------------------------------------------- build_voice-Auswahl

class _FakeResident:
    def __init__(self, model, *, config_path=None, player=None, device_index=None):
        self.model = model
        self.player = player

    def selftest(self):
        return True, ""


def test_build_voice_uses_resident_piper_when_ok(tmp_path, monkeypatch):
    model = tmp_path / "de_DE-thorsten-medium.onnx"
    model.write_bytes(b"\x00")
    said: list[str] = []
    monkeypatch.setattr(runner, "ResidentPiperVoice", _FakeResident)
    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(model)),
                               say=said.append, player="P")
    assert isinstance(voice, _FakeResident)
    assert voice.player == "P"
    assert any("Piper" in m and "resident" in m for m in said)


def test_build_voice_falls_back_when_model_missing(tmp_path):
    said: list[str] = []
    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(tmp_path / "x.onnx")),
                               say=said.append)
    assert isinstance(voice, EspeakVoice)
    assert any("nicht gefunden" in m for m in said)


def test_build_voice_falls_back_when_load_raises(tmp_path, monkeypatch):
    model = tmp_path / "m.onnx"
    model.write_bytes(b"\x00")
    said: list[str] = []

    def boom(*a, **k):
        raise RuntimeError("kein piper installiert")

    monkeypatch.setattr(runner, "ResidentPiperVoice", boom)
    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(model)), say=said.append)
    assert isinstance(voice, EspeakVoice)
    assert any("nicht ladbar" in m for m in said)


def test_build_voice_falls_back_when_selftest_fails(tmp_path, monkeypatch):
    model = tmp_path / "m.onnx"
    model.write_bytes(b"\x00")
    said: list[str] = []

    class _BadResident:
        def __init__(self, *a, **k):
            pass

        def selftest(self):
            return False, "leeres Audio"

    monkeypatch.setattr(runner, "ResidentPiperVoice", _BadResident)
    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(model)), say=said.append)
    assert isinstance(voice, EspeakVoice)
    assert any("Selbsttest fehlgeschlagen" in m for m in said)
