"""DigiFunk – Weckwort großzügig erkennen, mit Befehl bestätigen (0.2.1.237, Sprachtest am Pi 06.12.)."""
from __future__ import annotations

import pytest

from carendmr.digifunk import voice
from tests.test_digifunk_sprachassistent_021235 import FakeEngine, make_assistant, wait_for

# So schrieb Vosk „Hey Digi“ am Pi (Elektret-Mikrofon) bzw. mit Testsätzen
PI_WAKE = ["hey d", "hey d g", "hey die g", "hey digital neuen eins", "handy lautstärke achtzig",
           "hey digi", "heidi", "heidi coco neuen eins"]
# Gegenproben: gehörte Sätze am Pi und Testsätze ohne Weckwort
NOT_WAKE = ["hätte g a d", "heilige", "hallo dieter wie geht es dir", "hi du kommst du mal",
            "hey die diagnose war gut", "digitalfunk macht spaß", "die digitaltechnik ist toll",
            "kennst du die die die sendung", "druck gruppe neuen eins",
            "idee dass es herrn test hier abtauchen gartenschlauch steuern kannst"]


@pytest.mark.parametrize("text", PI_WAKE)
def test_pi_variants_are_candidates(text):
    assert voice.wake_candidate(text.split())


@pytest.mark.parametrize("text", NOT_WAKE)
def test_other_sentences_are_not(text):
    assert not voice.wake_candidate(text.split())


def test_agc_needs_on_or_off():
    assert voice.parse("a g c") is None
    assert voice.parse("automatik") is None
    assert voice.parse("a g c ein").kind == "agc_on"


def test_candidate_with_command_executes():
    engine = FakeEngine(free_text="hey d g lautstärke achtzig", command_text="hey digi lautstärke achtzig")
    assistant, _stream, _settings = make_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant)
    assistant.close()
    # Erster Befehl zählt: Das Test-Mikrofon liefert ohne Pause sofort den nächsten Satz – unter Last kommt
    # derselbe Befehl ein zweites Mal an, bevor der Test abholt (0.2.1.343, kein Fehler am Gerät).
    commands = [e.command.value for e in events if e.kind == "command"]
    assert commands and set(commands) == {"80"}


def test_candidate_without_command_is_dropped_silently():
    engine = FakeEngine(free_text="hey d g", command_text="hey digi papa")   # kein gültiger Befehl
    assistant, _stream, _settings = make_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant, seconds=0.6)
    assistant.close()
    assert not [e for e in events if e.kind in ("command", "listening")]


def test_wake_only_then_nothing_stays_quiet():
    engine = FakeEngine(free_text="hey d", command_text="hey digi")
    assistant, _stream, _settings = make_assistant(engine)
    assistant.apply_settings()
    events = wait_for(assistant, "quiet", seconds=4.0)
    assistant.close()
    kinds = [e.kind for e in events]
    assert "listening" in kinds and "quiet" in kinds and "command" not in kinds


def test_push_to_talk_still_says_not_understood():
    engine = FakeEngine(command_text="papa")
    assistant, _stream, _settings = make_assistant(engine, wake=False)
    assistant.apply_settings()
    assert assistant.push_to_talk()
    events = wait_for(assistant)
    assistant.close()
    assert events[-1].kind == "command" and events[-1].command is None


def test_window_clears_listening_on_quiet(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.voice_listener import VoiceEvent
    from tests.test_digifunk_panel_021225 import make_panel_window
    from tests.test_digifunk_sprachassistent_021235 import FakeAssistant

    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    assistant = FakeAssistant()
    window.attach_voice(assistant)
    assistant.events = [VoiceEvent("listening")]
    window.refresh()
    assert window.message_label.text() == "Ich höre …"
    assistant.events = [VoiceEvent("quiet")]
    window.refresh()
    assert window.message_label.text() == ""
    window.close()


from tests.test_digifunk_panel_021225 import qt  # noqa: E402,F401
