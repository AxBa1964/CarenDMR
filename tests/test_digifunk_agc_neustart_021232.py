"""DigiFunk – AGC und Lautstärke überstehen „DigiFunk neu starten“ (Fehler 06.12., 0.2.1.232)."""
from __future__ import annotations

import json

from carendmr.digifunk.radio import apply_saved_audio
from carendmr.digifunk.menu_services import AudioControls


class FakeAudio:
    def __init__(self):
        self.agc_enabled = False
        self.output_volume_percent = 100

    def set_agc_enabled(self, enabled):
        self.agc_enabled = bool(enabled)

    def set_output_volume_percent(self, value):
        self.output_volume_percent = int(value)
        return self.output_volume_percent


class FakeReceive:
    def __init__(self):
        self.agc_enabled = False      # Funkkern startet mit AGC aus
        self.volume = 100

    def set_agc_enabled(self, enabled):
        self.agc_enabled = bool(enabled)

    def set_output_volume_percent(self, value):
        self.volume = value


class Core:
    controller = None
    events = None

    def __init__(self):
        self.receive_service = FakeReceive()
        self.audio_send_service = FakeAudio()


def make_operation(tmp_path):
    from carendmr.box.operation import BoxOperation

    core = Core()
    return BoxOperation(tmp_path, core=core, say=lambda _t: None,
                        announce_tx=False, announce_connect=False), core


def write_settings(tmp_path, **values):
    (tmp_path / "config").mkdir(exist_ok=True)
    data = {"output_volume_percent": 100, "microphone_gain_percent": 100,
            "tx_input_gain_db": 0, "agc_enabled": True}
    data.update(values)
    (tmp_path / "config" / "audio_send.local.json").write_text(json.dumps(data), encoding="utf-8")


def test_saved_agc_and_volume_applied_at_start(tmp_path, monkeypatch):
    write_settings(tmp_path, agc_enabled=True, output_volume_percent=140)
    operation, core = make_operation(tmp_path)
    saved = []
    monkeypatch.setattr(core.audio_send_service, "save_settings", lambda: saved.append(True), raising=False)
    assert apply_saved_audio(tmp_path, operation)
    assert core.receive_service.agc_enabled is True
    assert core.audio_send_service.agc_enabled is True       # wird beim Speichern mitgeschrieben
    assert core.receive_service.volume == 140
    assert operation.agc_enabled is True                      # das zeigt die Audio-Seite


def test_agc_off_stays_off(tmp_path):
    write_settings(tmp_path, agc_enabled=False)
    operation, core = make_operation(tmp_path)
    core.receive_service.agc_enabled = True
    core.audio_send_service.save_settings = lambda: None
    assert apply_saved_audio(tmp_path, operation)
    assert core.receive_service.agc_enabled is False


def test_without_file_nothing_changes(tmp_path):
    operation, core = make_operation(tmp_path)
    assert not apply_saved_audio(tmp_path, operation)
    assert core.receive_service.agc_enabled is False
    assert not (tmp_path / "config").exists()


def test_broken_operation_does_not_stop_start(tmp_path):
    write_settings(tmp_path)
    assert not apply_saved_audio(tmp_path, object())


def test_switch_on_restart_shows_on(tmp_path):
    """Ablauf wie am Pi: Audio-Seite AGC ein → Neustart → Audio-Seite zeigt „ein“."""
    from carendmr.box.audio_settings import BoxAudioSettings

    write_settings(tmp_path, agc_enabled=False)
    operation, core = make_operation(tmp_path)

    def save():
        BoxAudioSettings(tmp_path).save(
            output_volume_percent=core.audio_send_service.output_volume_percent,
            microphone_gain_percent=100, agc_enabled=core.audio_send_service.agc_enabled)

    core.audio_send_service.save_settings = save
    AudioControls(core, operation, run_async=lambda w: w()).set_agc_enabled(True)
    # „DigiFunk neu starten“: neuer Funkkern, AGC wieder aus
    operation2, core2 = make_operation(tmp_path)
    core2.audio_send_service.save_settings = lambda: None
    apply_saved_audio(tmp_path, operation2)
    assert AudioControls(core2, operation2, run_async=lambda w: w()).agc_enabled() is True
