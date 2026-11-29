"""0.2.1.115: Ein Mikrofon-Regler „Mikrofon-Lautstärke (dB)" (−20 bis +24).

Die beiden alten Mikrofon-Regler (abschwächender Prozent-Pegel und dB-Verstärkung)
sind zu einem einzigen dB-Regler zusammengefasst. Der Prozent-Pegel bleibt in der
Box intern auf 100; die gesamte Pegelanpassung läuft über ``tx_input_gain_db``.
"""
from __future__ import annotations

import json

import pytest

from carendmr.box.audio_settings import BoxAudioSettings
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(), audio_factory=None)
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def _csrf(app, token):
    import re

    html = app.handle(Request("GET", "/audio", {}, {SESSION_COOKIE: token})).body
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_single_control_only_one_mic_field(tmp_path):
    app, token = _app(tmp_path)
    page = app.handle(Request("GET", "/audio", {}, {SESSION_COOKIE: token})).body
    assert "Mikrofon-Lautstärke (dB)" in page
    assert "Mikrofonpegel (Prozent)" not in page  # alter Zweit-Regler ist weg
    assert "kann nur leiser machen" not in page


def test_save_sets_boost_and_keeps_percent_at_100(tmp_path):
    app, token = _app(tmp_path)
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/audio", {
        "csrf": csrf, "aktion": "save_levels", "volume": "100", "boost": "15"},
        {SESSION_COOKIE: token})).body
    assert "Lautstärke gespeichert" in page
    settings = BoxAudioSettings(tmp_path)
    assert settings.tx_input_gain_db() == 15
    assert settings.microphone_gain_percent() == 100
    data = json.loads((tmp_path / "config" / "audio_send.local.json").read_text())
    assert data["tx_input_gain_db"] == 15
    assert data["microphone_gain_percent"] == 100


def test_save_accepts_negative_boost(tmp_path):
    app, token = _app(tmp_path)
    csrf = _csrf(app, token)
    app.handle(Request("POST", "/audio", {
        "csrf": csrf, "aktion": "save_levels", "volume": "100", "boost": "-8"},
        {SESSION_COOKIE: token}))
    assert BoxAudioSettings(tmp_path).tx_input_gain_db() == -8
