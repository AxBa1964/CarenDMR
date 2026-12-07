"""DigiFunk – TG-Wechsel ansagen, wenn die Quittung Sprache nutzt (Wunsch 07.12., 0.2.1.274)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from carendmr.digifunk.actions import Action  # noqa: E402
from carendmr.digifunk.radio import Channel  # noqa: E402
from carendmr.digifunk.window import announce_text, channel_key  # noqa: E402
from tests.test_digifunk_window import make_window  # noqa: E402


class FakeSpeech:
    speaking = False

    def __init__(self):
        self.said = []

    def say(self, text, language="de"):
        self.said.append(text)


@pytest.fixture()
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_announce_text_and_key():
    assert announce_text(Channel(26486, "Test"), "de") == "TG 26486 Test"
    assert announce_text(Channel(2621234, call_type="private"), "de") == "Privat 2621234"
    assert channel_key(Channel(262, "A")) == channel_key(Channel(262, "B"))
    assert channel_key(None) is None


def test_every_change_is_spoken_only_with_speech_feedback(app, tmp_path):
    window, _backend, settings = make_window(tmp_path)
    speech = FakeSpeech()
    window.attach_voice(None, speech)
    window.refresh()                                   # Startkanal: keine Ansage
    assert speech.said == []
    window.trigger(Action.HOTLIST_3)                   # Anzeige (Vorgabe): still
    window.refresh()
    assert speech.said == []
    settings.update(voice_feedback="speech")
    window.trigger(Action.HOTLIST_2)
    window.refresh()
    assert speech.said == ["Privat 9990 Papagei"]               # Papagei ist Privatruf
    count = len(speech.said)
    window.refresh()                                   # kein Wechsel → nichts
    assert len(speech.said) == count
    window.radio.visit_talkgroup(26486)                # Hinwechseln/Rückruf: auch angesagt
    window.refresh()
    assert speech.said[-1].startswith("TG 26486")
    settings.update(voice_feedback="both")
    window.radio.return_to_previous()
    window.refresh()
    assert len(speech.said) == count + 2
    window.close()
