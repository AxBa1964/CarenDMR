"""DigiFunk – Sprachassistent „Hey Digi“: Befehle, Zuhören, Quittung, Einstellungen (0.2.1.235)."""
from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from carendmr.box.voice import commands as box
from carendmr.digifunk import voice
from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label
from carendmr.digifunk.i18n import TEXTS
from carendmr.digifunk.radio import DigiFunkRadio
from carendmr.digifunk.settings import DigiFunkSettings, SettingsStore
from carendmr.digifunk.voice_listener import SilenceDetector, SpeechFeedback, VoiceAssistant, result_words
from tests.test_digifunk_core import FakeBackend
from tests.test_digifunk_menu_021221 import USB, make_audio
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


# ------------------------------------------------------------- Auswertung
@pytest.mark.parametrize("text, kind, value", [
    ("hey digi lautstärke achtzig", box.VOLUME_LEVEL, "80"),
    ("lautstärke acht", box.VOLUME_LEVEL, "80"),
    ("lautstärke acht prozent", box.VOLUME_LEVEL, "8"),
    ("lautstärke hundert zwanzig prozent", box.VOLUME_LEVEL, "120"),
    ("lautstärke neunhundert", box.VOLUME_LEVEL, "200"),
    ("hey digi a g c ein", box.AGC_ON, ""),
    ("a g c aus", box.AGC_OFF, ""),
    ("automatik aus", box.AGC_OFF, ""),
    ("hey digi talk group neun eins", box.TALKGROUP, "91"),
    ("t g zwei sechs zwei", box.TALKGROUP, "262"),
    ("papagei", box.TALKGROUP, "9990"),
    ("favorit zwei", box.HOTLIST, "2"),
    ("lauter", box.LOUDER, ""),
    ("stumm", box.MUTE, ""),
    ("ton an", box.UNMUTE, ""),
    ("wer war das", box.WHO, ""),
    ("abbrechen", box.CANCEL, ""),
])
def test_parse_commands(text, kind, value):
    command = voice.parse(text)
    assert command is not None and (command.kind, command.value) == (kind, value)


@pytest.mark.parametrize("text", ["", "hey digi", "heidi", "neun", "favorit sieben"])
def test_parse_nothing(text):
    assert voice.parse(text) is None


def test_favorite_by_name():
    command = voice.parse("hey digi deutschland", [("Deutschland", "262")])
    assert (command.kind, command.value) == (box.FAVORITE, "262")


def test_wake_word_free_text():
    assert voice.has_wake_word(["heidi", "die", "lautstärke"])
    assert voice.has_wake_word([("hey", 0.9), ("digi", 0.8)])
    assert not voice.has_wake_word([("heidi", 0.3)])           # zu unsicher
    assert not voice.has_wake_word(["hey", "du", "kommst"])
    assert not voice.has_wake_word(["hallo", "dieter"])
    assert not voice.has_wake_word(["digitalfunk", "macht", "spaß"])
    assert voice.strip_wake_word("hey digi papagei") == "papagei"


def test_vocabulary_has_wake_phrase_commands_and_numbers():
    words = voice.vocabulary(["Deutschland"])
    for phrase in ("hey digi", "a g c", "favorit", "lautstärke", "achtzig", "neun", "deutschland"):
        assert phrase in words
    assert len(words) == len(set(words))


def test_result_words():
    raw = json.dumps({"result": [{"word": "heidi", "conf": 0.9}], "text": "heidi"})
    assert result_words(raw) == [("heidi", 0.9)]
    assert result_words('{"text": "hallo welt"}') == [("hallo", 1.0), ("welt", 1.0)]
    assert result_words("kaputt") == []


def test_spoken_feedback_text():
    assert voice.spoken("Lautstärke 80 %") == "Lautstärke 80 Prozent"
    assert voice.spoken("TG 9990") == "Talkgroup 9 9 9 0"
    assert voice.spoken("FAV 2: TG 91") == "Favorit 2: Talkgroup 91"


# -------------------------------------------------------------- Ausführen
class AgcAudio:
    def __init__(self):
        self.agc = False

    def agc_enabled(self):
        return self.agc

    def set_agc_enabled(self, enabled):
        self.agc = enabled


def make_radio():
    backend = FakeBackend()
    backend.audio = AgcAudio()
    radio = DigiFunkRadio({"dmr": backend}, run_async=lambda job: job())
    return radio, backend


def test_execute_volume_talkgroup_fav_agc_mute():
    radio, backend = make_radio()
    assert voice.execute(voice.parse("lautstärke achtzig"), radio).text == "Lautstärke 80 %"
    assert backend.volume() == 80
    assert voice.execute(voice.parse("talk group zwei sechs zwei"), radio).text == "TG 262"
    assert backend.connected[-1].talkgroup == 262
    outcome = voice.execute(voice.parse("favorit eins"), radio)
    assert outcome.text.startswith("FAV 1: ") and backend.connected[-1] == radio.hotlist()[0]
    assert voice.execute(voice.parse("a g c ein"), radio).text == "AGC ein"
    assert backend.audio.agc
    voice.execute(voice.parse("automatik aus"), radio)
    assert not backend.audio.agc
    voice.execute(voice.parse("stumm"), radio)
    assert backend.muted()
    assert voice.execute(voice.parse("wer war das"), radio, "de").text.startswith("DL1ABC")


def test_execute_not_understood_and_help():
    radio, _backend = make_radio()
    assert voice.execute(None, radio).text == "Nicht verstanden."
    assert "Papagei" in voice.execute(voice.parse("hilfe"), radio).text
    assert not voice.execute(voice.parse("abbrechen"), radio).done


# ---------------------------------------------------------- Einstellungen
def test_settings_default_off_and_saved(tmp_path):
    store = SettingsStore(tmp_path)
    assert (store.settings.voice_enabled, store.settings.voice_wake_word,
            store.settings.voice_feedback) == (False, True, "display")
    store.update(voice_enabled=True, voice_feedback="both", voice_wake_word=False)
    again = SettingsStore(tmp_path).settings
    assert (again.voice_enabled, again.voice_wake_word, again.voice_feedback) == (True, False, "both")


def test_settings_invalid_feedback_falls_back(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "digifunk.local.json").write_text(
        json.dumps({"voice_enabled": "ja", "voice_feedback": "laut"}), encoding="utf-8")
    settings = SettingsStore(tmp_path).settings
    assert settings.voice_enabled is False and settings.voice_feedback == "display"


def test_voice_action_assignable_and_texts():
    assert Action.VOICE in ASSIGNABLE_ACTIONS
    assert label(Action.VOICE) == "Sprachbefehl"
    for key in ("set.voice_on", "set.wake_on", "set.feedback.both", "voice.listening", "voice.help"):
        assert TEXTS[key]["de"] and TEXTS[key]["en"]


# ---------------------------------------------------------------- Zuhören
def block(level, seconds=0.02):
    return np.full(int(16000 * seconds), level, dtype="float32")


def test_silence_detector_ends_after_pause():
    detector = SilenceDetector()
    assert not detector.feed(block(0.0))
    for _ in range(20):
        assert not detector.feed(block(0.2))                  # Sprache
    ended = [detector.feed(block(0.0)) for _ in range(45)]     # 0,9 s Ruhe
    assert ended[-1] and detector.heard


def test_silence_detector_gives_up_without_speech():
    detector = SilenceDetector(start_timeout=0.1)
    assert not detector.feed(block(0.0, 0.05))
    assert detector.feed(block(0.0, 0.06))
    assert not detector.heard


class FakeRec:
    def __init__(self, text):
        self.text = text
        self.fed = 0

    def AcceptWaveform(self, pcm):  # noqa: N802
        self.fed += len(pcm)
        return self.fed >= 16000 * 2                           # Satzende nach 0,5 s

    def Result(self):  # noqa: N802
        return json.dumps({"text": self.text})


class FakeEngine:
    def __init__(self, free_text="heidi lautstärke achtzig", command_text="hey digi lautstärke achtzig"):
        self.free_text = free_text
        self.command_text = command_text
        self.loaded = 0
        self.vocabularies = []

    def load(self):
        self.loaded += 1

    def free_stream(self):
        return FakeRec(self.free_text)

    def recognize(self, pcm, vocabulary=None):
        self.vocabularies.append(vocabulary)
        return self.command_text


class FakeStream:
    """Mikrofon: liefert Sprache, dann Stille, bis ``stop`` gesetzt ist."""

    def __init__(self):
        self.opened = 0

    def __call__(self, stop, max_seconds, on_block):
        self.opened += 1
        for index in range(400):
            if stop.is_set():
                return
            on_block(block(0.2 if index < 30 else 0.0))
        while not stop.is_set():
            time.sleep(0.005)


def wait_for(assistant, kind="command", seconds=3.0):
    events, end = [], time.monotonic() + seconds
    while time.monotonic() < end:
        events += assistant.take_events()
        if any(e.kind == kind for e in events):
            return events
        time.sleep(0.01)
    return events


def make_assistant(engine=None, *, wake=True, busy=lambda: False):
    settings = SimpleNamespace(voice_enabled=True, voice_wake_word=wake)
    stream = FakeStream()
    assistant = VoiceAssistant(stream, engine or FakeEngine(), settings=lambda: settings, busy=busy)
    return assistant, stream, settings


def test_wake_word_then_command_in_same_sentence():
    assistant, _stream, _settings = make_assistant()
    assistant.apply_settings()
    events = wait_for(assistant)
    assistant.close()
    commands = [e for e in events if e.kind == "command"]
    assert commands and (commands[0].command.kind, commands[0].command.value) == (box.VOLUME_LEVEL, "80")
    assert assistant.ready


def test_wake_word_alone_asks_for_command():
    engine = FakeEngine(free_text="heidi", command_text="hey digi")
    assistant, _stream, _settings = make_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant, "listening")
    assistant.close()
    assert any(e.kind == "listening" for e in events)


def test_no_wake_word_no_command():
    assistant, _stream, _settings = make_assistant(FakeEngine(free_text="hallo dieter"))
    assistant.apply_settings()
    events = wait_for(assistant, seconds=0.5)
    assistant.close()
    assert not [e for e in events if e.kind == "command"]


def test_never_listens_while_busy():
    assistant, stream, _settings = make_assistant(busy=lambda: True)
    assistant.apply_settings()
    time.sleep(0.3)
    assert not assistant.push_to_talk()
    assistant.close()
    assert stream.opened == 0


def test_push_to_talk_without_wake_word():
    assistant, _stream, _settings = make_assistant(FakeEngine(command_text="talk group neun eins"),
                                                   wake=False)
    assistant.apply_settings()
    assert assistant.push_to_talk()
    events = wait_for(assistant)
    assistant.close()
    assert events[0].kind == "listening"
    assert events[-1].command.value == "91"


def test_pause_stops_microphone():
    assistant, _stream, _settings = make_assistant(FakeEngine(free_text="hallo"))
    assistant.apply_settings()
    time.sleep(0.2)
    stop = assistant._mic_stop
    assistant.pause()
    assert stop is None or stop.is_set()
    assert not assistant.push_to_talk()
    assistant.resume()
    assistant.close()


def test_disabled_does_nothing():
    assistant, stream, settings = make_assistant()
    settings.voice_enabled = False
    assistant.apply_settings()
    assert not assistant.push_to_talk()
    time.sleep(0.1)
    assert stream.opened == 0


def test_load_error_reported():
    class Broken(FakeEngine):
        def load(self):
            raise RuntimeError("Das Sprachmodell fehlt.")

    assistant, _stream, _settings = make_assistant(Broken())
    assistant.apply_settings()
    events = wait_for(assistant, "error")
    assert events[-1].text == "Das Sprachmodell fehlt." and assistant.error


def test_stream_microphone_uses_gain_and_not_while_transmitting():
    audio, core, op = make_audio()
    fake = core.audio_send_service
    fake.SAMPLE_RATE, fake.CHANNELS, fake.tx_input_gain_factor = 16000, 1, 2.0
    seen = {}

    class Backend:
        def stream_input_blocks_until(self, **kwargs):
            seen.update(kwargs)
            kwargs["block_callback"](np.full((4, 2), 0.1, dtype="float32"))

    fake.backend = Backend()
    blocks = []
    audio.stream_microphone(threading.Event(), 5.0, blocks.append)
    assert seen["input_index"] == USB.index and seen["sample_rate"] == 16000
    assert blocks[0].shape == (4,) and abs(float(blocks[0][0]) - 0.2) < 1e-6
    assert audio.speaker_index() == USB.index
    op.transmitting = True
    from carendmr.digifunk.menu_services import MenuError

    with pytest.raises(MenuError):
        audio.stream_microphone(threading.Event(), 5.0, blocks.append)


def test_speech_feedback_speaks_in_background(tmp_path):
    spoken = []

    class Voice:
        def speak(self, text, stop):
            spoken.append(text)

    speech = SpeechFeedback(tmp_path, lambda: 3, factory=lambda language, index: Voice())
    speech.say("Lautstärke 80 %")
    for _ in range(100):
        if spoken and not speech.speaking:
            break
        time.sleep(0.01)
    assert spoken == ["Lautstärke 80 Prozent"]


# ---------------------------------------------------------------- Fenster
class FakeAssistant:
    def __init__(self):
        self.events = []
        self.pushed = self.paused = self.resumed = self.applied = 0
        self.error = ""
        self.ready = True

    def apply_settings(self):
        self.applied += 1

    def push_to_talk(self):
        self.pushed += 1
        return True

    def pause(self):
        self.paused += 1

    def resume(self):
        self.resumed += 1

    def take_events(self):
        events, self.events = self.events, []
        return events

    def close(self):
        pass


class FakeSpeech:
    speaking = False

    def __init__(self):
        self.said = []

    def say(self, text, language="de"):
        self.said.append(text)


def test_window_voice_key_and_feedback(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.voice_listener import VoiceEvent

    window, backend, _panel, _hw = make_panel_window(tmp_path)
    assistant, speech = FakeAssistant(), FakeSpeech()
    window.attach_voice(assistant, speech)
    window.trigger(Action.VOICE)
    assert assistant.pushed == 0 and "aus" in window.message_label.text()   # Assistent aus
    window.settings.update(voice_enabled=True, voice_feedback="both")
    window.trigger(Action.VOICE)
    assert assistant.pushed == 1
    backend.current = lambda: None                                          # kein Empfang
    assistant.events = [VoiceEvent("command", voice.parse("lautstärke sechzig"), "")]
    window.refresh()
    assert backend.volume() == 60
    assert window.message_label.text() == "Lautstärke 60 %"
    assert speech.said == ["Lautstärke 60 %"]
    window.settings.update(voice_feedback="speech")
    assistant.events = [VoiceEvent("listening")]
    window.refresh()
    assert window.message_label.text() == "Ich höre …"
    window.close()


def test_window_ptt_pauses_and_busy(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    assistant = FakeAssistant()
    window.attach_voice(assistant)
    window.ptt_down()
    window.ptt_up()
    assert (assistant.paused, assistant.resumed) == (1, 1)
    window.refresh()
    # Seit 0.2.1.239 sperrt der Empfang nicht mehr (Echo-Unterdrückung + Absenken)
    assert window.voice_receiving() and not window.voice_busy()
    backend.current = lambda: None
    window.refresh()
    assert not window.voice_receiving() and not window.voice_busy()
    window.close()


def test_settings_page_toggles_and_system_button(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.pages import SettingsPage

    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    assistant = FakeAssistant()
    window.attach_voice(assistant)
    page = SettingsPage(window, "de", window.settings, on_change=window.voice_settings_changed,
                        voice_state=window.voice_state)
    assert page.voice_button.text() == "Sprachassistent: aus"
    assert not page.feedback_button.isEnabled()
    page.voice_button.click()
    assert window.settings.settings.voice_enabled and assistant.applied == 2
    page.feedback_button.click()
    assert window.settings.settings.voice_feedback == "speech"
    page.feedback_button.click()
    assert page.feedback_button.text() == "Quittung: Anzeige und Sprache"
    page.wake_button.click()
    assert not window.settings.settings.voice_wake_word
    assert page.state_label.text().startswith("Spracherkennung bereit. Echo-Unterdrückung fehlt")
    page.reject()
    system = window.build_page("system")
    assert system.settings_button.isEnabled() and system.settings_button.text() == "Einstellungen"
    system.reject()
    window.close()


def test_defaults_dataclass():
    assert DigiFunkSettings().voice_enabled is False


def test_install_script_offers_voice_option(tmp_path):
    import os
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "packaging" / "install_digifunk.sh"
    text = script.read_text(encoding="utf-8")
    assert "--sprache" in text and "vosk-model-small-de-0.15" in text and "piper-tts" in text
    if not sys.platform.startswith("linux") or shutil.which("bash") is None:
        return
    env = dict(os.environ, HOME=str(tmp_path), DIGIFUNK_DIR=str(tmp_path / "CarenDMR"))
    plain = subprocess.run(["bash", str(script), "--probelauf"], capture_output=True, text=True,
                           env=env, timeout=60)
    assert "pip install vosk" not in plain.stdout                # ohne --sprache nichts davon
    voice_run = subprocess.run(["bash", str(script), "--probelauf", "--sprache"], capture_output=True,
                               text=True, env=env, timeout=60)
    assert voice_run.returncode == 0, voice_run.stderr
    assert "pip install vosk piper-tts" in voice_run.stdout
    assert not (tmp_path / "CarenDMR").exists()
