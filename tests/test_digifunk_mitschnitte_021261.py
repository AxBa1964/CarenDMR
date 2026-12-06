"""DigiFunk – Mitschnitte je Durchgang, „Nochmal hören“, Löschfrist (Idee 6, 0.2.1.261)."""
from __future__ import annotations

import wave
from datetime import datetime, timedelta
from types import SimpleNamespace

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label
from carendmr.digifunk.blocklist import Blocklist
from carendmr.digifunk.clips import MAX_CLIPS, ClipRecorder, parse_clip, read_clip
from carendmr.digifunk.rx_hub import RxHub
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def activity(active, source=2621111, tg=262, stream=1):
    return SimpleNamespace(active=active, source_id=source, talkgroup=tg, timeslot=2, stream_id=stream)


def make(tmp_path, now=datetime(2026, 12, 6, 21, 30, 45), **kwargs):
    clock = SimpleNamespace(now=now)
    recorder = ClipRecorder(tmp_path, now=lambda: clock.now, run_async=lambda job: job(),
                            callsign_lookup={2621111: "dl1abc"}.get, **kwargs)
    return recorder, clock


def talk(recorder, seconds, source=2621111, stream=1, tg=262):
    recorder.on_activity(activity(True, source, tg, stream))
    for _ in range(int(seconds * 8000 / 480)):
        recorder.on_pcm(source, tg, 2, stream, tuple([1000] * 480), 0)
    recorder.on_activity(activity(False, source, tg, stream))


def test_each_call_becomes_a_wav(tmp_path):
    recorder, _clock = make(tmp_path)
    talk(recorder, 2.0)
    clip = recorder.last()
    assert clip.path.name == "20261206_213045_DL1ABC_TG262.wav"
    assert clip.station == "DL1ABC" and clip.talkgroup == 262 and round(clip.seconds) == 2
    with wave.open(str(clip.path), "rb") as handle:
        assert (handle.getframerate(), handle.getnchannels(), handle.getsampwidth()) == (8000, 1, 2)
    samples, rate = read_clip(clip.path)
    assert rate == 8000 and abs(samples[0] - 1000 / 32768) < 1e-6


def test_short_disabled_and_unknown(tmp_path):
    recorder, clock = make(tmp_path)
    talk(recorder, 0.5)                                    # Antasten
    assert recorder.clips() == []
    recorder.configure(enabled=lambda: False)
    talk(recorder, 2.0)
    assert recorder.clips() == []
    recorder.configure(enabled=lambda: True)
    talk(recorder, 1.5, source=2629999, stream=7)
    assert recorder.last().station == "2629999"


def test_new_stream_closes_previous_call(tmp_path):
    recorder, clock = make(tmp_path)
    recorder.on_activity(activity(True, 2621111, stream=1))
    for _ in range(20):
        recorder.on_pcm(2621111, 262, 2, 1, tuple([5] * 480), 0)
    clock.now += timedelta(seconds=3)
    talk(recorder, 1.2, source=2629999, stream=2)          # ohne Ende-Meldung dazwischen
    assert [c.station for c in recorder.clips()] == ["2629999", "DL1ABC"]


def test_retention_and_ring_limit(tmp_path):
    recorder, clock = make(tmp_path, retention_days=lambda: 1)
    talk(recorder, 1.2)
    clock.now += timedelta(days=2)
    talk(recorder, 1.2, stream=2)
    assert len(recorder.clips()) == 1                      # der alte ist nach 1 Tag weg
    folder = recorder.folder
    for index in range(MAX_CLIPS + 5):
        (folder / f"20261208_{index // 3600:02d}{index // 60 % 60:02d}{index % 60:02d}_X1_TG1.wav").write_bytes(b"")
    recorder.prune()
    assert len(recorder.clips()) == MAX_CLIPS
    assert parse_clip(folder / "quatsch.wav") is None


def test_hub_keeps_blocked_stations_out(tmp_path):
    blocklist = Blocklist(tmp_path)
    blocklist.add(dmr_id=2621111)
    hub = RxHub(blocklist)
    recorder, _clock = make(tmp_path)
    hub.add_activity_listener(recorder.on_activity)
    hub.add_pcm_listener(recorder.on_pcm)
    hub.on_activity(activity(True))
    for _ in range(30):
        hub.on_pcm(2621111, 262, 2, 1, tuple([1] * 480), 0)
    hub.on_activity(activity(False))
    assert recorder.clips() == []


def test_replay_action_and_clips_page(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages
    from carendmr.digifunk.clips import ClipPlayer
    from carendmr.digifunk.dialogs import ConfirmDialog
    from tests.test_digifunk_menu_021221 import make_window

    assert Action.REPLAY in ASSIGNABLE_ACTIONS and label(Action.REPLAY) == "Nochmal hören"
    played = []
    monkeypatch.setattr(ClipPlayer, "play", lambda self, clip: played.append(clip) or 2.0)
    window, backend, radio = make_window(tmp_path)
    window.trigger(Action.REPLAY)
    assert "nicht verfügbar" in window.message_label.text()
    recorder, _clock = make(tmp_path)
    backend.clips = recorder
    window.trigger(Action.REPLAY)
    assert window.message_label.text() == "Noch kein Mitschnitt."
    talk(recorder, 2.0)
    window.trigger(Action.REPLAY)
    assert played[-1].station == "DL1ABC" and "DL1ABC · TG 262 · 21:30" in window.message_label.text()

    audio = window.build_page("audio")
    assert audio.clips_button.isVisibleTo(audio) and audio.clips_button.text() == "Mitschnitte: 1"
    page = pages.ClipsPage(None, "de", recorder, window.settings, player=ClipPlayer())
    assert [b.text() for b in page.list_buttons][0].endswith("DL1ABC · TG 262 · 2 s")
    page.play_current()
    assert len(played) == 2
    page.next_days()
    assert window.settings.settings.clips_days == 30 and page.days_button.text() == "Aufheben: 30 Tage"
    page.toggle_enabled()
    assert not window.settings.settings.clips_enabled and page.enabled_button.text() == "Mitschneiden: aus"
    monkeypatch.setattr(ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.remove_current()
    assert recorder.clips() == [] and not page.play_button.isEnabled()
    window.close()
