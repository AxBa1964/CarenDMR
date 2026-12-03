"""0.2.1.150: AGC (automatische Lautstärke-Angleichung) im Web an/abschaltbar + Pegel."""
from __future__ import annotations

import re
import struct

from carendmr.box.audio_output import BoxMixerOutput
from carendmr.box.audio_settings import BoxAudioSettings
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


# ---------------------------------------------------- Einstellungen

def test_agc_default_on_and_round_trip(tmp_path):
    settings = BoxAudioSettings(tmp_path)
    assert settings.agc_enabled() is True
    settings.save(output_volume_percent=200, microphone_gain_percent=100,
                  tx_input_gain_db=3, agc_enabled=False)
    assert settings.agc_enabled() is False
    # Andere Werte bleiben erhalten.
    assert settings.output_volume_percent() == 200
    assert settings.tx_input_gain_db() == 3
    settings.save(output_volume_percent=200, microphone_gain_percent=100,
                  tx_input_gain_db=3, agc_enabled=True)
    assert settings.agc_enabled() is True


# ---------------------------------------------------- Mixer-AGC

def _agc_mixer(enabled: bool, volume: float = 1.0):
    return BoxMixerOutput(
        output_sample_rate=8000, rx_sample_rate=8000,
        rx_agc_enabled=lambda: enabled, rx_volume=lambda: volume,
    )


def test_agc_raises_quiet_station():
    # Seit 0.2.1.200 bestimmt die Lautstärke den AGC-Zielpegel → hohe Stufe.
    mix = _agc_mixer(True, volume=4.0)
    result = None
    for _ in range(60):
        mix.write_rx([500] * 160)
        data = bytearray(320)
        mix._callback(memoryview(data), 160, None, None)
        result = struct.unpack("<160h", data)
    assert result is not None
    assert result[0] > 1500  # deutlich angehoben (Eingang war 500)


def test_agc_off_is_passthrough():
    mix = _agc_mixer(False)
    mix.write_rx([500, -500])
    data = bytearray(4)
    mix._callback(memoryview(data), 2, None, None)
    assert struct.unpack("<2h", data) == (500, -500)


def test_announcement_leveled_up_when_agc_on():
    # Leise Ansage (Spitze 0,1) wird bei AGC an deutlich angehoben.
    mix = _agc_mixer(True)
    mix.write_announcement([0.1, -0.1, 0.1, -0.1], src_rate=8000)
    data = bytearray(8)
    mix._callback(memoryview(data), 4, None, None)
    vals = struct.unpack("<4h", data)
    assert max(abs(v) for v in vals) > 10000  # ohne Leveling wären es ~3277


def test_announcement_natural_when_agc_off():
    mix = _agc_mixer(False)
    mix.write_announcement([0.1, -0.1], src_rate=8000)
    data = bytearray(4)
    mix._callback(memoryview(data), 2, None, None)
    vals = struct.unpack("<2h", data)
    assert max(abs(v) for v in vals) < 5000  # natürlich (~3277), nicht angehoben


# ---------------------------------------------------- Web-Audio

class _FakeRx:
    def __init__(self) -> None:
        self.agc = None

    def set_agc_enabled(self, value: bool) -> None:
        self.agc = bool(value)


def _login(app) -> str:
    return app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1",
    })).set_cookie


def _cookies(token: str) -> dict:
    return {SESSION_COOKIE: token}


def test_audio_page_has_agc_toggle_and_saves(tmp_path):
    rx = _FakeRx()
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    receive_service=rx)
    token = _login(app)

    html = app.handle(Request("GET", "/audio", {}, _cookies(token))).body
    assert 'name="agc"' in html
    csrf = re.search(r'name="csrf" value="([^"]+)"', html).group(1)

    # AGC ausschalten (kein agc-Feld gesendet).
    app.handle(Request("POST", "/audio", {
        "csrf": csrf, "aktion": "save_levels", "volume": "200", "boost": "0",
    }, _cookies(token)))
    assert BoxAudioSettings(tmp_path).agc_enabled() is False
    assert rx.agc is False  # sofort live umgeschaltet

    # AGC wieder ein.
    app.handle(Request("POST", "/audio", {
        "csrf": csrf, "aktion": "save_levels", "volume": "200", "boost": "0", "agc": "1",
    }, _cookies(token)))
    assert BoxAudioSettings(tmp_path).agc_enabled() is True
    assert rx.agc is True
