"""0.2.1.111: Mikrofon-Verstärkung (tx_input_gain_db) im Sendeweg und in der Box-Web-App."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from carendmr.application.audio_send_service import AudioSendService
from carendmr.box.audio_settings import BoxAudioSettings, BoxAudioSettingsError
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


# ------------------------------------------------- AudioSendService

def test_gain_factor_and_bounds():
    assert AudioSendService._validate_tx_input_gain(0) == 0.0
    assert AudioSendService._validate_tx_input_gain(6) == 6.0
    assert AudioSendService._validate_tx_input_gain(99) == AudioSendService.MAX_TX_INPUT_GAIN_DB
    # 0.2.1.115: ein Regler kann auch leiser machen (negativer dB-Bereich).
    assert AudioSendService._validate_tx_input_gain(-5) == -5.0
    assert AudioSendService._validate_tx_input_gain(-99) == AudioSendService.MIN_TX_INPUT_GAIN_DB
    assert AudioSendService._validate_tx_input_gain("laut") == 0.0


def test_service_loads_tx_input_gain(tmp_path, monkeypatch):
    # Qt-/Hardware-frei: nur die Einstellungslogik prüfen, kein Audiogerät.
    path = tmp_path / "config" / "audio_send.local.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"tx_input_gain_db": 9}), encoding="utf-8")

    class Probe(AudioSendService):
        def __init__(self, root):
            settings = json.loads((root / "config" / "audio_send.local.json").read_text())
            self._tx_input_gain_db = self._validate_tx_input_gain(settings.get("tx_input_gain_db", 0.0))

    probe = Probe(tmp_path)
    assert probe.tx_input_gain_db == 9.0
    assert probe.tx_input_gain_factor == pytest.approx(10 ** (9 / 20))


# ------------------------------------------------- BoxAudioSettings

def test_box_settings_roundtrip_with_boost(tmp_path):
    settings = BoxAudioSettings(tmp_path)
    settings.save(output_volume_percent=100, microphone_gain_percent=100, tx_input_gain_db=12)
    again = BoxAudioSettings(tmp_path)
    assert again.tx_input_gain_db() == 12
    assert again.output_volume_percent() == 100


def test_box_settings_boost_bounds(tmp_path):
    with pytest.raises(BoxAudioSettingsError, match="Lautstärke"):
        BoxAudioSettings(tmp_path).save(output_volume_percent=100, microphone_gain_percent=100, tx_input_gain_db=40)
    with pytest.raises(BoxAudioSettingsError, match="Lautstärke"):
        BoxAudioSettings(tmp_path).save(output_volume_percent=100, microphone_gain_percent=100, tx_input_gain_db=-40)
    # Negativer Bereich (leiser) ist jetzt erlaubt.
    BoxAudioSettings(tmp_path).save(output_volume_percent=100, microphone_gain_percent=100, tx_input_gain_db=-12)
    assert BoxAudioSettings(tmp_path).tx_input_gain_db() == -12


def test_box_settings_default_boost_zero(tmp_path):
    assert BoxAudioSettings(tmp_path).tx_input_gain_db() == 0


# ------------------------------------------------- Web-App

def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(), audio_factory=None)
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def _csrf(app, token):
    import re

    html = app.handle(Request("GET", "/audio", {}, {SESSION_COOKIE: token})).body
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_audio_page_shows_boost_field(tmp_path):
    app, token = _app(tmp_path)
    page = app.handle(Request("GET", "/audio", {}, {SESSION_COOKIE: token})).body
    assert "Mikrofon-Lautstärke (dB)" in page


def test_audio_save_boost(tmp_path):
    app, token = _app(tmp_path)
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/audio", {
        "csrf": csrf, "aktion": "save_levels", "volume": "100", "gain": "100", "boost": "10"},
        {SESSION_COOKIE: token})).body
    assert "Lautstärke gespeichert" in page
    assert BoxAudioSettings(tmp_path).tx_input_gain_db() == 10
    # landet in derselben Datei, die der Funkkern liest
    data = json.loads((tmp_path / "config" / "audio_send.local.json").read_text())
    assert data["tx_input_gain_db"] == 10


def test_service_load_gain_clamps_instead_of_crashing():
    # Ein zu hoher Mikrofonpegel in der Konfiguration bricht den Start NICHT ab.
    assert AudioSendService._load_gain(180) == 100
    assert AudioSendService._load_gain(-20) == 0
    assert AudioSendService._load_gain("x") == 100
    # Beim Speichern bleibt die Prüfung streng (UI-Rückmeldung).
    import pytest as _pytest
    with _pytest.raises(ValueError):
        AudioSendService._validate_gain(180)


def test_box_mic_gain_limited_to_100(tmp_path):
    from carendmr.box.audio_settings import BoxAudioSettings, BoxAudioSettingsError
    with pytest.raises(BoxAudioSettingsError, match="Mikrofonpegel"):
        BoxAudioSettings(tmp_path).save(output_volume_percent=100, microphone_gain_percent=150)
    # Lautstärke darf bis 400
    BoxAudioSettings(tmp_path).save(output_volume_percent=300, microphone_gain_percent=100)
    assert BoxAudioSettings(tmp_path).output_volume_percent() == 300
