"""DigiFunk – Sprachtest --digifunk-sprachtest (0.2.1.236)."""
from __future__ import annotations

from carendmr.box.voice.commands import Command
from carendmr.digifunk.voice_listener import VoiceEvent
from carendmr.digifunk.voice_test import describe, level_bar, run_test


class FakeAssistant:
    def __init__(self, events, sentences=()):
        self.events = list(events)
        self.sentences = list(sentences)
        self.on_sentence = None
        self.level_peak = 0.4
        self.ready = True
        self.closed = False

    def apply_settings(self):
        for words, wake, peak in self.sentences:
            self.on_sentence(words, wake, peak)

    def take_events(self):
        events, self.events = self.events, []
        return events

    def close(self):
        self.closed = True


def test_describe_shows_confirmation():
    assert describe(Command("volume_level", "80")) == "volume_level 80 → Quittung „Lautstärke 80 %“"
    assert describe(Command("talkgroup", "91")) == "talkgroup 91 → Quittung „TG 91“"
    assert describe(None) == "nicht verstanden"
    assert level_bar(0.5, 4) == "██··"


def test_run_test_prints_sentences_wake_and_command(monkeypatch):
    import carendmr.digifunk.voice_test as module

    monkeypatch.setattr(module, "LEVEL_SECONDS", 0.0)
    lines = []
    assistant = FakeAssistant(
        [VoiceEvent("listening"), VoiceEvent("command", Command("agc_on"), "hey digi a g c ein")],
        [([("heidi", 0.95)], True, 0.3), ([("hallo", 1.0), ("dieter", 1.0)], False, 0.2)])
    assert run_test(assistant, out=lines.append, max_seconds=0.2) == 0
    text = "\n".join(lines)
    assert "Gehört: „heidi“" in text and "Weckwort: Kandidat" in text and "Weckwort: nein" in text
    assert "Ich höre" in text and "agc_on → Quittung „AGC ein“" in text
    assert "Bereit" in text and "Mikrofon-Pegel" in text
    assert assistant.closed


def test_run_test_stops_on_error():
    lines = []
    assistant = FakeAssistant([VoiceEvent("error", text="Das Sprachmodell fehlt.")])
    assert run_test(assistant, out=lines.append, max_seconds=1.0) == 1
    assert "FEHLER: Das Sprachmodell fehlt." in lines


def test_cli_option_registered():
    from pathlib import Path

    app = (Path(__file__).resolve().parents[1] / "carendmr" / "app.py").read_text(encoding="utf-8")
    assert '"--digifunk-sprachtest"' in app and "run_voice_test(project_root)" in app


def test_voice_assistant_reports_sentences_to_test():
    """Jeder gehörte Satz geht an den Sprachtest (auch ohne Weckwort)."""
    from tests.test_digifunk_sprachassistent_021235 import FakeEngine, make_assistant, wait_for

    seen = []
    assistant, _stream, _settings = make_assistant(FakeEngine(free_text="hallo dieter"))
    assistant.on_sentence = lambda words, wake, peak: seen.append((words, wake, peak))
    assistant.apply_settings()
    wait_for(assistant, seconds=0.5)
    assistant.close()
    assert seen and seen[0][0] == [("hallo", 1.0), ("dieter", 1.0)] and seen[0][1] is False
    assert seen[0][2] > 0.1 and assistant.level_peak > 0.1
