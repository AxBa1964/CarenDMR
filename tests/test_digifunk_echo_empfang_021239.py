"""DigiFunk – Sprachassistent auch beim Empfang: Echo-Unterdrückung, Absenken, Ton (0.2.1.239)."""
from __future__ import annotations

import struct
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from carendmr.box.voice import commands as box
from carendmr.digifunk import echo as echo_module
from carendmr.digifunk import rx_output, voice
from carendmr.digifunk.echo import EchoCanceller, to_rate
from carendmr.digifunk.rx_output import DigiFunkPcmOutput
from carendmr.digifunk.settings import DigiFunkSettings
from carendmr.digifunk.voice_listener import (COMMAND, NOTHING, WAKE_ONLY, SpeechFeedback,
                                              VoiceAssistant)
from tests.test_digifunk_sprachassistent_021235 import FakeEngine, FakeStream, wait_for


@pytest.fixture(autouse=True)
def _clean_globals():
    rx_output.release_duck()
    rx_output.set_reference_sink(None)
    yield
    rx_output.release_duck()
    rx_output.set_reference_sink(None)
    while rx_output.duck_factor() != 1.0:
        pass


# ------------------------------------------------------------- Echo-Unterdrückung
class FakeFrame:
    def __init__(self, data: bytes):
        self.data = bytearray(data)


class SubtractProcessor:
    """Nimmt den Bezug 1:1 aus dem Mikrofon – wie ein ideal eingeschwungener AEC."""

    def __init__(self):
        self.reverse = []

    def process_reverse_stream(self, frame):
        self.reverse.append(np.frombuffer(bytes(frame.data), dtype="<i2").astype("int32"))

    def process_stream(self, frame):
        mic = np.frombuffer(bytes(frame.data), dtype="<i2").astype("int32")
        frame.data[:] = np.clip(mic - self.reverse[-1], -32768, 32767).astype("<i2").tobytes()


def make_canceller():
    processor = SubtractProcessor()
    return EchoCanceller(processor, FakeFrame), processor


def test_canceller_removes_reference_in_10ms_frames():
    canceller, processor = make_canceller()
    radio = np.full(480, 0.25, dtype="float32")
    canceller.push_reference((radio * 32767).astype("int16"), 48000)      # 10 ms bei 48 kHz
    voice_part = np.full(160, 0.1, dtype="float32")
    out = canceller.process(voice_part + 0.25)
    assert out.size == 160 and len(processor.reverse) == 1
    assert np.allclose(out, 0.1, atol=0.002)


def test_canceller_keeps_rest_and_pads_missing_reference():
    canceller, processor = make_canceller()
    assert canceller.process(np.zeros(100, dtype="float32")).size == 0     # < 10 ms: wartet
    out = canceller.process(np.full(100, 0.2, dtype="float32"))
    assert out.size == 160                                               # Rest 40 bleibt
    assert not processor.reverse[0].any()                                # kein Bezug → Stille


def test_reset_drops_old_reference():
    canceller, processor = make_canceller()
    canceller.push_reference(np.full(320, 0.5, dtype="float32"), 16000)
    canceller.reset_reference()
    canceller.process(np.zeros(160, dtype="float32"))
    assert not processor.reverse[0].any()


def test_reference_is_limited_to_one_second():
    canceller, _processor = make_canceller()
    canceller.push_reference(np.zeros(16000 * 3, dtype="float32"), 16000)
    assert len(canceller._reference) == 16000


def test_to_rate():
    assert to_rate(np.ones(480), 48000).size == 160
    assert to_rate(np.ones(441), 44100).size == 160
    assert to_rate(np.ones(16), 16000).size == 16


def test_create_without_livekit_returns_none(monkeypatch):
    monkeypatch.setattr(echo_module, "available", lambda: False)
    assert echo_module.create() is None


# ------------------------------------------------------------------ Absenken
def make_output(volume=1.0):
    return DigiFunkPcmOutput(sample_rate=8000, output_sample_rate=8000,
                             volume=lambda: volume, muted=lambda: False)


def run_callback(output, frames=80):
    data = bytearray(frames * 2 * output._channels)
    output._callback(memoryview(data), frames, None, None)
    return struct.unpack(f"<{len(data) // 2}h", bytes(data))


def test_duck_ramps_down_and_back():
    rx_output.duck(5.0)
    assert rx_output.ducking()
    factors = [rx_output.duck_factor() for _ in range(6)]
    assert factors[0] < 1.0 and factors[-1] == pytest.approx(rx_output.DUCK_LEVEL)
    rx_output.duck(0.1)                                   # verkürzt nicht
    assert rx_output.ducking()
    rx_output.release_duck()
    assert not rx_output.ducking()
    factors = [rx_output.duck_factor() for _ in range(6)]
    assert factors[0] > rx_output.DUCK_LEVEL and factors[-1] == 1.0


def test_volume_of_output_follows_duck_announcement_does_not():
    output = make_output(volume=0.8)
    assert output._volume() == pytest.approx(0.8)
    rx_output.duck(5.0)
    for _ in range(6):
        rx_output.duck_factor()
    assert output._volume() == pytest.approx(0.8 * rx_output.DUCK_LEVEL)
    output.announce(np.full(80, 0.5, dtype="float32"), 8000)               # Quittung bleibt laut
    assert abs(run_callback(output)[0] - 0.5 * 0.7 * 0.8 * 32767) <= 1


def test_played_audio_goes_to_reference_sink():
    got = []
    rx_output.set_reference_sink(lambda pcm, rate: got.append((pcm.copy(), rate)))
    output = make_output()
    output.announce(np.full(80, 0.5, dtype="float32"), 8000)
    run_callback(output)
    assert got and got[0][1] == 8000 and got[0][0].size == 80 and got[0][0][0] > 10000


def test_broken_reference_sink_never_disturbs_playback():
    def broken(*_):
        raise RuntimeError("kaputt")

    rx_output.set_reference_sink(broken)
    output = make_output()
    output.announce(np.full(80, 0.5, dtype="float32"), 8000)
    assert run_callback(output)[0] > 10000


# --------------------------------------------------------- Assistent beim Empfang
class LoudStream(FakeStream):
    """Lautes Mikrofon (eigene Stimme über dem Funk), dann Stille."""

    def __call__(self, stop, max_seconds, on_block):
        self.opened += 1
        for index in range(400):
            if stop.is_set():
                return
            on_block(np.full(320, 0.2 if index < 30 else 0.0, dtype="float32"))
        while not stop.is_set():
            time.sleep(0.005)


class PassEcho:
    def __init__(self):
        self.processed = 0
        self.resets = 0

    def process(self, block):
        self.processed += 1
        return block

    def reset_reference(self):
        self.resets += 1


class SequenceEngine(FakeEngine):
    """Befehlserkennung liefert der Reihe nach die Texte (bereinigt, roh, …)."""

    def __init__(self, free_text, texts):
        super().__init__(free_text=free_text, command_text="")
        self.texts = list(texts)

    def recognize(self, pcm, vocabulary=None):
        self.vocabularies.append(vocabulary)
        return self.texts.pop(0) if self.texts else ""


def make_rx_assistant(engine, *, receiving=True, echo=True, setting=True):
    settings = SimpleNamespace(voice_enabled=True, voice_wake_word=True, voice_echo=setting)
    ducks, beeps = [], []
    assistant = VoiceAssistant(LoudStream(), engine, settings=lambda: settings,
                               receiving=lambda: receiving, echo=PassEcho() if echo else None,
                               beep=lambda: beeps.append(1), duck=ducks.append)
    return assistant, ducks, beeps


def test_wake_paused_while_receiving_without_echo():
    assistant, _d, _b = make_rx_assistant(FakeEngine(), echo=False)
    assert not assistant.echo_available and assistant._wake_paused()
    assistant, _d, _b = make_rx_assistant(FakeEngine(), setting=False)
    assert assistant.echo_available and not assistant.echo_enabled and assistant._wake_paused()
    assistant, _d, _b = make_rx_assistant(FakeEngine())
    assert assistant.echo_enabled and not assistant._wake_paused()
    assistant, _d, _b = make_rx_assistant(FakeEngine(), receiving=False, echo=False)
    assert not assistant._wake_paused()


def test_own_speech_while_receiving_ducks_and_runs_command():
    engine = SequenceEngine("bla bla", ["hey digi talk group neun eins"])
    assistant, ducks, _beeps = make_rx_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant)
    assistant.close()
    commands = [e for e in events if e.kind == "command"]
    assert commands and (commands[0].command.kind, commands[0].command.value) == (box.TALKGROUP, "91")
    assert assistant.ducked >= 1 and ducks and assistant._echo.processed


def test_raw_microphone_tried_when_cleaned_gives_no_command():
    engine = SequenceEngine("bla", ["digi und", "hey digi lautstärke achtzig"])
    assistant, _ducks, _beeps = make_rx_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant)
    assistant.close()
    commands = [e for e in events if e.kind == "command"]
    assert commands and commands[0].command.value == "80"


def test_room_talk_during_rx_without_hey_digi_is_dropped():
    engine = SequenceEngine("die digitaltechnik ist toll", ["digi sechzig", "digi talk group sechzig"])
    assistant, _ducks, beeps = make_rx_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant, seconds=0.8)
    assistant.close()
    assert not [e for e in events if e.kind in ("command", "listening")] and not beeps


def test_hey_digi_during_rx_beeps_and_listens():
    engine = SequenceEngine("bla", ["digi und", "hey digi a",
                                    "lautstärke fünfzig"])
    assistant, _ducks, beeps = make_rx_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant)
    assistant.close()
    kinds = [e.kind for e in events]
    assert kinds[:2] == ["listening", "command"] and beeps == [1]


def test_raw_not_tried_when_cleaned_heard_nothing():
    engine = SequenceEngine("bla", ["", "hey digi talk group acht null"])
    assistant, _ducks, _beeps = make_rx_assistant(engine)
    assert assistant._recognize_command(np.zeros(160), np.zeros(160), need_digi=True,
                                        receiving=True) == NOTHING
    assert engine.texts == ["hey digi talk group acht null"]


def test_recognize_command_results_outside_rx_unchanged():
    assistant, _d, _b = make_rx_assistant(FakeEngine(command_text="hey digi"), receiving=False)
    assert assistant._recognize_command(np.zeros(160)) == WAKE_ONLY
    assistant, _d, _b = make_rx_assistant(FakeEngine(command_text="hey digi papagei"), receiving=False)
    assert assistant._recognize_command(np.zeros(160)) == COMMAND
    assistant, _d, _b = make_rx_assistant(FakeEngine(command_text="digi und"), receiving=False)
    assert assistant._recognize_command(np.zeros(160)) == NOTHING


def test_push_to_talk_beeps_before_recording():
    assistant, _d, beeps = make_rx_assistant(FakeEngine(command_text="papagei"), receiving=False)
    assert assistant.push_to_talk()
    events = wait_for(assistant)
    assistant.close()
    assert beeps == [1] and any(e.kind == "command" for e in events)


def test_has_wake_phrase():
    assert voice.has_wake_phrase("hey digi talk group")
    assert voice.has_wake_phrase("und hi digi")
    assert not voice.has_wake_phrase("digi lautstärke")
    assert not voice.has_wake_phrase("hey du digi")


# --------------------------------------------------------------- Ton, Einstellung
def test_beep_plays_short_tone(tmp_path, monkeypatch):
    played = []
    speech = SpeechFeedback(tmp_path, lambda: None, factory=lambda *_: None)
    monkeypatch.setattr(speech, "play", lambda samples, rate, stop: played.append((samples, rate)))
    speech.beep()
    assert played
    samples, rate = played[0]
    seconds = len(samples) / rate
    assert 0.05 <= seconds <= 0.3 and np.max(np.abs(samples)) <= 0.6


def test_speech_through_rx_output_ducks(tmp_path, monkeypatch):
    class Output:
        def announce(self, samples, rate):
            return 1.0

    monkeypatch.setattr(rx_output, "active_output", lambda: Output())
    speech = SpeechFeedback(tmp_path, lambda: None, factory=lambda *_: None)
    stop = threading.Event()
    stop.set()
    speech.play(np.zeros(10, dtype="float32"), 22050, stop)
    assert rx_output.ducking()


def test_voice_echo_setting_default_and_saved(tmp_path):
    from carendmr.digifunk.settings import SettingsStore

    assert DigiFunkSettings().voice_echo is True
    store = SettingsStore(tmp_path)
    store.update(voice_echo=False)
    assert SettingsStore(tmp_path).settings.voice_echo is False


def test_install_script_installs_livekit():
    script = Path(__file__).resolve().parents[1] / "packaging" / "install_digifunk.sh"
    assert "livekit" in script.read_text(encoding="utf-8")
