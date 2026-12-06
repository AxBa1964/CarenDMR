"""DigiFunk – Quittung über den Empfangs-Ausgang, Weckwort großzügiger (0.2.1.238, Pi-Test 06.12.)."""
from __future__ import annotations

import struct
import threading

import numpy as np
import pytest

from carendmr.digifunk import rx_output, voice
from carendmr.digifunk.rx_output import DigiFunkPcmOutput, active_output
from carendmr.digifunk.voice_listener import SpeechFeedback

MISSED_AT_PI = ["hey idee lautstärke um acht prozent", "hey g", "herr d", "a d", "d"]
STILL_NOT = ["drei", "hey wie geht es", "gruppe an neuen neuen in null", "hätte g a d", "heilige",
             "hey die diagnose war gut", "hi du kommst du mal", "herr müller kommt"]


@pytest.mark.parametrize("text", MISSED_AT_PI)
def test_variants_missed_at_pi_are_candidates(text):
    assert voice.wake_candidate(text.split())


@pytest.mark.parametrize("text", STILL_NOT)
def test_sentences_still_not_candidates(text):
    assert not voice.wake_candidate(text.split())


def test_wake_only_needs_digi_from_grammar():
    assert voice.only_wake_word("hey digi")
    assert not voice.only_wake_word("")                # Geräusch: kein „Ich höre …“
    assert not voice.only_wake_word("hey digi lautstärke achtzig")


def test_noise_candidate_without_digi_stays_silent():
    from tests.test_digifunk_sprachassistent_021235 import FakeEngine, make_assistant, wait_for

    assistant, _stream, _settings = make_assistant(FakeEngine(free_text="a d", command_text=""))
    assistant.apply_settings()
    events = wait_for(assistant, seconds=0.6)
    assistant.close()
    assert not events


# ------------------------------------------------------------ Quittung
def make_output(volume=1.0, muted=False):
    return DigiFunkPcmOutput(sample_rate=8000, output_sample_rate=8000,
                             volume=lambda: volume, muted=lambda: muted)


def run_callback(output, frames=80):
    data = bytearray(frames * 2 * output._channels)
    output._callback(memoryview(data), frames, None, None)
    return struct.unpack(f"<{len(data) // 2}h", bytes(data))


def test_announcement_is_mixed_into_open_output_even_when_muted():
    output = make_output(muted=True)
    seconds = output.announce(np.full(160, 0.5, dtype="float32"), 8000)
    assert seconds == pytest.approx(0.02)
    first = run_callback(output)
    assert all(abs(v - round(0.5 * 0.7 * 32767)) <= 1 for v in first)
    run_callback(output)
    assert run_callback(output) == (0,) * 80          # Ansage zu Ende


def test_announcement_stereo_and_resampled():
    output = make_output()
    output._channels = 2
    seconds = output.announce(np.full(441, 0.2, dtype="float32"), 44100)   # 10 ms
    assert seconds == pytest.approx(0.01, abs=0.001)
    values = run_callback(output, frames=40)
    assert values[0] == values[1] and values[40] == values[41] and values[40] > 3000


def test_announcement_follows_volume_with_minimum():
    quiet = make_output(volume=0.0)
    quiet.announce(np.full(80, 0.5, dtype="float32"), 8000)
    assert abs(run_callback(quiet)[0] - 0.5 * 0.7 * 0.3 * 32767) <= 1


def test_active_output_registered_while_open():
    class FakeSd:
        class RawOutputStream:
            def __init__(self, **kwargs):
                pass

            def start(self):
                pass

            def stop(self):
                pass

            def close(self):
                pass

        @staticmethod
        def query_devices(*_args, **_kwargs):
            return {"max_output_channels": 2}

    output = DigiFunkPcmOutput(sample_rate=8000, output_sample_rate=48000, sounddevice_module=FakeSd)
    assert active_output() is None
    output.start()
    assert active_output() is output
    output.close()
    assert active_output() is None


def test_speech_feedback_plays_through_open_output(tmp_path, monkeypatch):
    calls = []

    class Output:
        def announce(self, samples, rate):
            calls.append(("rx", rate))
            return 0.0

    monkeypatch.setattr(rx_output, "active_output", lambda: Output())
    speech = SpeechFeedback(tmp_path, lambda: 3, factory=lambda *_: None)
    speech.play(np.zeros(10, dtype="float32"), 22050, threading.Event())
    assert calls == [("rx", 22050)]


def test_speech_feedback_plays_directly_without_connection(tmp_path, monkeypatch):
    import carendmr.box.keypad.announce as announce

    calls = []
    monkeypatch.setattr(rx_output, "active_output", lambda: None)
    monkeypatch.setattr(announce, "play_audio",
                        lambda samples, rate, *, device_index, stop: calls.append((rate, device_index)))
    speech = SpeechFeedback(tmp_path, lambda: 3, factory=lambda *_: None)
    speech.play(np.zeros(10, dtype="float32"), 22050, threading.Event())
    assert calls == [(22050, 3)]
