"""DigiFunk – Aufnahme-Knopf in der Statusleiste (Wunsch 07.12., 0.2.1.275)."""
from __future__ import annotations

import os
import wave
from datetime import datetime

import pytest

from carendmr.digifunk.round_recorder import RoundRecorder

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def test_free_recording_takes_all_talkgroups_and_own_voice(tmp_path):
    clock = Clock()
    rec = RoundRecorder(tmp_path, clock=clock)
    path = rec.start_free(now=datetime(2026, 12, 7, 19, 5, 30))
    assert path.name == "Aufnahme_2026-12-07_19-05-30.wav" and rec.free and rec.active
    rec.add_rx(262, [100] * 160)
    rec.add_rx(91, [100] * 160)                  # jede TG, die zu hören ist
    rec.add_tx([200] * 160)                      # eigener Durchgang, ohne Rundenkanal
    clock.t += 3 * 3600                          # keine feste Dauer …
    assert not rec.expired()
    saved = rec.stop()
    with wave.open(str(saved)) as handle:
        assert handle.getnframes() >= 480
    clock.t += 5 * 3600
    rec.start_free(now=datetime(2026, 12, 7, 19, 5, 30))
    clock.t += 4 * 3600 + 1                       # … aber Sicherheitsgrenze 4 h
    assert rec.expired()
    assert rec.stop() is None                    # nichts gehört → keine Datei


def test_round_recording_unchanged(tmp_path):
    rec = RoundRecorder(tmp_path, clock=Clock())
    path = rec.start("Abendrunde", 262, 30, now=datetime(2026, 12, 7, 19, 0))
    assert path.name == "Funkrunde_2026-12-07_19-00_Abendrunde.wav" and not rec.free
    rec.add_rx(91, [1] * 160)                    # andere TG bleibt draußen
    rec.add_tx([1] * 160)                        # nicht auf der Runden-TG
    assert rec.stop() is None


def test_record_button_toggles_and_blinks(tmp_path, monkeypatch):
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6 import QtWidgets

    from tests.test_digifunk_window import make_window

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window, _backend, _settings = make_window(tmp_path)
    recorder = RoundRecorder(tmp_path)
    window.radio.recorder = lambda: recorder
    window.render_record_button()
    assert window.record_button.text() == "●" and window.record_button.property("rec") == "idle"
    assert window.record_button.accessibleName() == "Aufnahme starten"
    window.record_button.click()
    assert recorder.active and recorder.free
    states = set()
    for t in (0.0, 0.7, 1.3):
        monkeypatch.setattr("time.monotonic", lambda t=t: t)
        window.render_record_button()
        states.add(window.record_button.property("rec"))
    assert window.record_button.text() == "■" and states == {"on", "dim"}   # Stopp blinkt
    recorder.add_rx(262, [50] * 800)
    window.record_button.click()
    assert not recorder.active
    assert window.message_label.text().startswith("Aufnahme gespeichert (Aufnahme_")
    assert window.record_button.text() == "●"
    window.close()
