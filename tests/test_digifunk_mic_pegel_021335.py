"""DigiFunk – zwei Mikrofon-Pegel: eingebaute Kapsel und RJ45-Mikrofon, bis +30 dB (0.2.1.335).

Wichtig (Axel 12.12.2026): Die Pegel dürfen nie verwechselt werden. Der gespeicherte Pegel
der Kapsel bleibt unverändert, während das Relais angezogen ist.
"""
from __future__ import annotations

import json
import math
import os
from types import SimpleNamespace

import pytest

from carendmr.application.audio_send_service import AudioSendService
from carendmr.digifunk.menu_services import MIC_GAIN_MAX_DB, MIC_RJ45_DEFAULT_DB, AudioControls
from carendmr.digifunk.panel import Panel, PanelLogic
from carendmr.digifunk.settings import SettingsStore


class Probe(AudioSendService):
    """Nur die Pegel- und Speicherlogik, kein Audiogerät."""

    def __init__(self, path, gain_db=4.0):
        self._settings_path = path
        self._tx_input_gain_db = self._validate_tx_input_gain(gain_db)
        self._gain_percent = 100
        self._output_volume_percent = 100
        self._user_muted = False
        self._agc_enabled = False
        self._tx_speech_processing_enabled = False
        self._tx_audio_tuner_settings = SimpleNamespace(to_dict=lambda: {})
        self._tx_safety_limit_seconds = 180
        self._audio_debug_wav_enabled = False
        self._audio_test_armed = False
        self._audio_test_waiting_for_rx = False


def _db(factor: float) -> float:
    return round(20 * math.log10(factor), 6)


def test_range_up_to_30_db():
    assert AudioSendService.MAX_TX_INPUT_GAIN_DB == 30.0 == MIC_GAIN_MAX_DB
    assert AudioSendService._validate_tx_input_gain(40) == 30.0


def test_override_is_used_but_never_saved(tmp_path):
    path = tmp_path / "audio_send.local.json"
    service = Probe(path, gain_db=4.0)
    assert _db(service.tx_input_gain_factor) == 4.0
    service.set_tx_input_gain_override_db(26)
    assert _db(service.tx_input_gain_factor) == 26.0
    assert service.tx_input_gain_db == 4.0               # gespeicherter Pegel unverändert
    service.save_settings()                              # z. B. AGC umgeschaltet, während RJ45 aktiv
    assert json.loads(path.read_text())["tx_input_gain_db"] == 4.0
    service.set_tx_input_gain_override_db(None)
    assert _db(service.tx_input_gain_factor) == 4.0


def _controls(tmp_path, gain_db=4.0):
    service = Probe(tmp_path / "audio_send.local.json", gain_db)
    core = SimpleNamespace(audio_send_service=service, receive_service=None)
    return AudioControls(core, SimpleNamespace(agc_enabled=False)), service


def test_controls_switch_between_capsule_and_rj45(tmp_path):
    audio, service = _controls(tmp_path, gain_db=4.0)
    audio.use_rj45(True, 24)
    assert audio.rj45_active and _db(service.tx_input_gain_factor) == 24.0
    assert audio.mic_gain_db() == 4.0                     # Regler der Kapsel zeigt weiter 4
    audio.set_rj45_gain_db(28)                            # während des Sendens nachstellen
    assert _db(service.tx_input_gain_factor) == 28.0
    audio.use_rj45(False)
    assert not audio.rj45_active and _db(service.tx_input_gain_factor) == 4.0
    audio.set_rj45_gain_db(30)                            # Relais aus: Kapsel bleibt bei 4
    assert _db(service.tx_input_gain_factor) == 4.0


def test_changing_capsule_while_rj45_active_does_not_mix(tmp_path):
    audio, service = _controls(tmp_path, gain_db=4.0)
    audio.use_rj45(True, 24)
    audio.change_mic_gain_db(2)                           # Kapsel auf 6, gilt erst nach dem Relais
    assert _db(service.tx_input_gain_factor) == 24.0
    audio.use_rj45(False)
    assert _db(service.tx_input_gain_factor) == 6.0
    assert json.loads((tmp_path / "audio_send.local.json").read_text())["tx_input_gain_db"] == 6.0


def test_setting_persists_and_is_clamped(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.mic_rj45_gain_db == MIC_RJ45_DEFAULT_DB == 24
    store.update(mic_rj45_gain_db=28)
    assert SettingsStore(tmp_path).settings.mic_rj45_gain_db == 28
    path = store.path
    data = json.loads(path.read_text(encoding="utf-8"))
    for raw, expected in ((99, 30), (-99, -20), ("laut", 24), (True, 24)):
        data["mic_rj45_gain_db"] = raw
        path.write_text(json.dumps(data), encoding="utf-8")
        assert SettingsStore(tmp_path).settings.mic_rj45_gain_db == expected


def test_panel_reports_relay_before_switching():
    order = []

    class Hardware:
        def set_mic_relay(self, on):
            order.append(("relais", on))

        def set_leds(self, *_):
            pass

    panel = Panel(PanelLogic(), Hardware())
    panel.on_mic_relay = lambda on: order.append(("pegel", on))
    panel.logic.on_input("PTT_MIC", True, now=0.0)
    panel.poll(now=0.0)
    panel.logic.on_input("PTT_MIC", False, now=1.0)
    panel.poll(now=1.0)
    assert order == [("pegel", True), ("relais", True), ("pegel", False), ("relais", False)]


@pytest.fixture()
def qt():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def test_window_uses_rj45_level_from_settings_and_sound_page(qt, tmp_path):
    from tests.test_digifunk_panel_021225 import make_panel_window

    window, backend, panel, _hardware = make_panel_window(tmp_path)
    audio, service = _controls(tmp_path, gain_db=4.0)
    audio.microphone_name = audio.speaker_name = lambda: "USB Audio Device"   # kein Audiogerät
    backend.audio = audio
    window.settings.update(mic_rj45_gain_db=26)
    assert panel.on_mic_relay == window.apply_mic_source
    panel.logic.on_input("PTT_MIC", True, now=0.0)
    window.panel_tick()
    assert audio.rj45_active and _db(service.tx_input_gain_factor) == 26.0
    page = window.build_page("sound")
    assert page.gain_slider.format().startswith("Mikrofon eingebaut +4 dB")
    assert page.rj45_slider.format().startswith("Mikrofon RJ45 +26 dB")
    page.rj45_slider.change_to(30)
    assert window.settings.settings.mic_rj45_gain_db == 30
    assert _db(service.tx_input_gain_factor) == 30.0      # Relais an → sofort wirksam
    assert service.tx_input_gain_db == 4.0
    page.reject()
    panel.logic.on_input("PTT_MIC", False, now=1.0)
    window.panel_tick()
    assert not audio.rj45_active and _db(service.tx_input_gain_factor) == 4.0
    window.close()
