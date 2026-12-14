"""0.2.1.352: Info lang (voller Status) sagt das Rufzeichen der Station buchstabiert an."""
from __future__ import annotations

from pathlib import Path

from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice


class _Op:
    talkgroup = None
    call_type = "group"


def _status(tmp_path, provider):
    voice = FakeVoice()
    actions = BoxKeypadActions(
        _Op(), BoxFavoritesService(tmp_path), Announcer(voice, synchronous=True),
        background=lambda func: func(),
        status_runner=lambda command: "192.168.1.50" if command[:1] == ["hostname"] else "",
        callsign_provider=provider,
    )
    actions.full_status()
    return voice.spoken[-1]


def test_full_status_starts_with_spelled_callsign(tmp_path):
    text = _status(tmp_path, lambda: "dl9af")
    assert text.startswith("Rufzeichen Delta Lima 9, Alfa Foxtrot. Version ")
    assert "192 Punkt 168 Punkt 1 Punkt 50" in text


def test_full_status_other_callsign(tmp_path):
    assert "Rufzeichen Delta Kilo 7, Echo Echo." in _status(tmp_path, lambda: "DK7EE")


def test_full_status_without_station_or_on_error(tmp_path):
    def broken():
        raise ValueError("keine Station")

    for provider in (None, lambda: "", broken):
        text = _status(tmp_path, provider)
        assert "Rufzeichen" not in text and text.startswith("Version ")


def test_runner_passes_station_callsign():
    source = Path("carendmr/box/keypad/runner.py").read_text(encoding="utf-8")
    assert "callsign_provider=station.station_callsign" in source
