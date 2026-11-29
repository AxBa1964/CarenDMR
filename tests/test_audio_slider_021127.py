"""0.2.1.127: Audio-Feinschliff – Web-Schieberegler, stummes RX-Startsignal, Doppelton."""
from __future__ import annotations

from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore
from carendmr.brandmeister.listen import _synthetic_samples


def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(), audio_factory=None)
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def test_audio_page_has_sliders(tmp_path):
    app, token = _app(tmp_path)
    page = app.handle(Request("GET", "/audio", {}, {SESSION_COOKIE: token})).body
    # Empfangslautstärke als Stufen-Schieber, Mikrofon als dB-Schieber.
    assert 'type="range"' in page
    assert 'name="volume"' in page and 'data-unit="Stufe {}"' in page
    assert 'name="boost"' in page and 'data-unit="{} dB"' in page
    assert "Stufe 1–10" in page


def test_volume_snaps_to_level(tmp_path):
    # 100 % wird auf eine Stufe gerastet (Vielfaches von 40) angezeigt.
    app, token = _app(tmp_path)
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "audio_send.local.json").write_text(
        '{"output_volume_percent": 200}', encoding="utf-8")
    page = app.handle(Request("GET", "/audio", {}, {SESSION_COOKIE: token})).body
    # 200 % = Stufe 5
    assert 'value="200"' in page and ">Stufe 5<" in page


def test_synthetic_samples_are_silent():
    samples = _synthetic_samples(8000)
    assert len(samples) == int(8000 * 0.18)
    assert set(samples) == {0}          # kein hörbarer Ton mehr
