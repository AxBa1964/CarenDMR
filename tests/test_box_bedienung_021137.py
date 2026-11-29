"""0.2.1.137: Web-Seite „Bedienung" – Signaltöne, Talkgroup-Ansage, Lautstärke-Stufen,
Ansagetempo; schreibt config/keypad.local.json."""
from __future__ import annotations

import json
import re

import pytest

from carendmr.box.keypad.config import DEFAULT_GPIO, load_keypad_config, save_behavior
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


# -------------------------------------------------------- save_behavior

def test_save_behavior_roundtrip_and_preserves_gpio(tmp_path):
    save_behavior(tmp_path, signal_before_tx=False, signal_after_tx=True,
                  talkgroup_announce="nummer", volume_levels=6, espeak_wpm=180)
    config = load_keypad_config(tmp_path)
    assert config.behavior.signal_before_tx is False
    assert config.behavior.signal_after_tx is True
    assert config.behavior.talkgroup_announce == "nummer"
    assert config.behavior.volume_levels == 6
    assert config.tts.espeak_wpm == 180
    # GPIO-Vorgaben bleiben erhalten
    assert config.gpio == DEFAULT_GPIO


def test_save_behavior_keeps_existing_gpio_and_tts(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        json.dumps({"gpio": {"ptt": 7}, "tts": {"engine": "piper", "piper_model": "/x.onnx"}}),
        encoding="utf-8")
    save_behavior(tmp_path, signal_before_tx=True, signal_after_tx=True,
                  talkgroup_announce="name", volume_levels=10, espeak_wpm=160)
    data = json.loads((tmp_path / "config" / "keypad.local.json").read_text())
    assert data["gpio"]["ptt"] == 7                       # nicht angetastet
    assert data["tts"]["piper_model"] == "/x.onnx"        # Stimme bleibt
    assert data["tts"]["espeak_wpm"] == 160
    assert data["bedienung"]["talkgroup_ansage"] == "name"


def test_save_behavior_validates(tmp_path):
    with pytest.raises(ValueError, match="Modus"):
        save_behavior(tmp_path, signal_before_tx=True, signal_after_tx=True,
                      talkgroup_announce="quatsch", volume_levels=10, espeak_wpm=160)
    with pytest.raises(ValueError, match="Stufen"):
        save_behavior(tmp_path, signal_before_tx=True, signal_after_tx=True,
                      talkgroup_announce="name", volume_levels=99, espeak_wpm=160)
    with pytest.raises(ValueError, match="Ansagetempo"):
        save_behavior(tmp_path, signal_before_tx=True, signal_after_tx=True,
                      talkgroup_announce="name", volume_levels=10, espeak_wpm=5000)


# --------------------------------------------------------------- Web

def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore())
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def _csrf(app, token):
    html = app.handle(Request("GET", "/bedienung", {}, {SESSION_COOKIE: token})).body
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_page_shows_fields(tmp_path):
    app, token = _app(tmp_path)
    page = app.handle(Request("GET", "/bedienung", {}, {SESSION_COOKIE: token})).body
    assert "Bedienung" in page
    assert 'name="signal_before_tx"' in page and 'name="signal_after_tx"' in page
    assert 'name="talkgroup_announce"' in page
    assert 'name="volume_levels"' in page and 'name="espeak_wpm"' in page
    # Vorgaben vorausgewählt/gesetzt
    assert "checked" in page                       # Signaltöne standardmäßig an


def test_save_via_web(tmp_path):
    app, token = _app(tmp_path)
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/bedienung", {
        "csrf": csrf, "signal_before_tx": "1", "talkgroup_announce": "nummer",
        "volume_levels": "8", "espeak_wpm": "200"}, {SESSION_COOKIE: token})).body
    assert "Bedienung gespeichert" in page
    config = load_keypad_config(tmp_path)
    assert config.behavior.signal_before_tx is True
    assert config.behavior.signal_after_tx is False    # Haken nicht gesetzt
    assert config.behavior.talkgroup_announce == "nummer"
    assert config.behavior.volume_levels == 8
    assert config.tts.espeak_wpm == 200


def test_save_invalid_shows_error(tmp_path):
    app, token = _app(tmp_path)
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/bedienung", {
        "csrf": csrf, "talkgroup_announce": "name_nummer",
        "volume_levels": "99", "espeak_wpm": "160"}, {SESSION_COOKIE: token})).body
    assert "Stufen" in page and "gespeichert" not in page
