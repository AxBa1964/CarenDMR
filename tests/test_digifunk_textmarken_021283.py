"""DigiFunk – Textmarken für Audacity neben jeder Aufnahme (Wunsch 07.12.2026, 0.2.1.283)."""
from __future__ import annotations

from datetime import datetime, timedelta

from carendmr.digifunk.round_recorder import RoundRecorder, labels_path, labels_text, list_recordings


class Clock:
    def __init__(self):
        self.now = 100.0
        self.wall = datetime(2026, 12, 7, 19, 31, 5)

    def __call__(self):
        return self.now

    def tick(self, seconds):
        self.now += seconds
        self.wall += timedelta(seconds=seconds)


def test_labels_per_transmission(tmp_path):
    clock = Clock()
    recorder = RoundRecorder(tmp_path, clock=clock, wallclock=lambda: clock.wall,
                             callsign_lookup={2621234: "DL1ABC"}.get)
    path = recorder.start_free()
    for _ in range(10):                                   # DL1ABC, 0,6 s mit Jitter
        recorder.add_rx(262, [1] * 480, 2621234)
        clock.tick(0.06)
    clock.tick(3)
    recorder.add_tx([2] * 160)                             # eigene Antwort
    clock.tick(0.02)
    recorder.add_tx([2] * 160)
    clock.tick(0.1)
    recorder.add_rx(91, [3] * 480, 2629999)                # andere Station gleich danach, ohne Kontakt
    recorder.stop()
    lines = labels_path(path).read_text(encoding="utf-8").splitlines()
    assert lines == [
        "0.000000\t0.600000\t19:31:05 DL1ABC TG 262",
        "1.600000\t1.640000\t19:31:08 eigene Aussendung",
        "1.640000\t1.700000\t19:31:08 2629999 TG 91",
    ]
    assert labels_path(path).name == path.name.replace(".wav", ".txt")
    assert [r.path for r in list_recordings(tmp_path)] == [path]     # .txt ist keine Aufnahme


def test_nothing_recorded_no_labels(tmp_path):
    recorder = RoundRecorder(tmp_path)
    path = recorder.start_free()
    assert recorder.stop() is None
    assert not labels_path(path).exists()


def test_label_format():
    assert labels_text([(8000, 16000, "19:00:00  DL1ABC\tTG 262")]) == "1.000000\t2.000000\t19:00:00 DL1ABC TG 262\n"
    assert labels_text([]) == ""


def test_round_hook_passes_source(tmp_path):
    from types import SimpleNamespace

    from carendmr.digifunk.radio import make_recorder

    listeners = []
    hub = SimpleNamespace(add_pcm_listener=listeners.append, callsign_lookup=None)
    core = SimpleNamespace(project_root=tmp_path,
                           audio_send_service=SimpleNamespace(set_tx_pcm_observer=lambda cb: None))
    recorder = make_recorder(core, hub)
    hub.callsign_lookup = {2621234: "DL1ABC"}.get             # kommt erst nach dem Start
    path = recorder.start_free()
    listeners[0](2621234, 262, 2, 7, (5,) * 480, 0)
    recorder.stop()
    assert labels_path(path).read_text(encoding="utf-8").split("\t")[2].split()[1:] == ["DL1ABC", "TG", "262"]


class FakePlayer:
    def stop(self):
        pass


def test_remove_deletes_labels(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    recorder = RoundRecorder(tmp_path)
    path = recorder.start_free()
    recorder.add_rx(262, [1] * 480, 1)
    recorder.stop()
    assert labels_path(path).exists()
    monkeypatch.setattr(pages.ConfirmDialog, "ask", staticmethod(lambda *a, **k: True))
    page = pages.RecordingsPage(None, "de", tmp_path, player=FakePlayer())
    page.selected = 0
    page.remove_current()
    assert not path.exists() and not labels_path(path).exists()


from tests.test_digifunk_panel_021225 import qt  # noqa: E402,F401
