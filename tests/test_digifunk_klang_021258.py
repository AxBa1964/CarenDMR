"""DigiFunk – Klangregler für den Empfang: Tiefen/Höhen (Idee 7, 0.2.1.258)."""
from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.signal import freqz

from carendmr.digifunk import rx_output
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


@pytest.fixture(autouse=True)
def flat_tone():
    rx_output.set_tone(0, 0)
    yield
    rx_output.set_tone(0, 0)


def gain_db(kind, frequency, db, at):
    b, a = rx_output.shelf_coefficients(kind, frequency, db)
    _w, h = freqz(b, a, worN=[at], fs=rx_output.TONE_RATE)
    return 20 * np.log10(abs(h[0]))


def test_shelf_filters_reach_their_gain():
    assert gain_db("low", 300, 6, 20) == pytest.approx(6, abs=0.2)
    assert gain_db("low", 300, 6, 3500) == pytest.approx(0, abs=0.3)
    assert gain_db("high", 2000, -6, 3990) == pytest.approx(-6, abs=0.3)
    assert gain_db("high", 2000, -6, 100) == pytest.approx(0, abs=0.3)


def test_tone_filter_flat_is_untouched_and_treble_lifts_highs():
    tone = rx_output.ToneFilter()
    samples = tuple(range(-50, 50))
    assert tone.process(samples) is samples
    rx_output.set_tone(0, 6)
    t = np.arange(1600) / 8000.0
    high = (8000 * np.sin(2 * np.pi * 3000 * t)).astype(int)
    blocks = [tone.process(tuple(high[i:i + 160])) for i in range(0, 1600, 160)]
    out = np.concatenate([np.asarray(b) for b in blocks])[800:]
    ratio = np.sqrt(np.mean(out.astype(float) ** 2)) / np.sqrt(np.mean(high[800:].astype(float) ** 2))
    assert 20 * np.log10(ratio) == pytest.approx(5, abs=1.2)       # bei 3 kHz fast die vollen +6 dB
    assert max(abs(v) for v in out) <= 32767


def test_settings_keep_only_valid_tone(tmp_path):
    store = SettingsStore(tmp_path)
    assert (store.settings.rx_bass_db, store.settings.rx_treble_db) == (0, 0)
    store.update(rx_bass_db=-3, rx_treble_db=6)
    assert SettingsStore(tmp_path).settings.rx_treble_db == 6
    store.path.write_text(json.dumps({"rx_bass_db": 5, "rx_treble_db": "x"}), encoding="utf-8")
    assert (SettingsStore(tmp_path).settings.rx_bass_db, SettingsStore(tmp_path).settings.rx_treble_db) == (0, 0)


def test_audio_page_cycles_and_applies(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("audio")
    assert page.treble_button.text() == "Höhen: +0 dB"
    page.treble_button.click()
    assert page.treble_button.text() == "Höhen: +3 dB" and rx_output.tone() == (0, 3)
    for _ in range(3):
        page.bass_button.click()
    assert page.bass_button.text() == "Tiefen: -6 dB" and rx_output.tone() == (-6, 3)
    assert window.settings.settings.rx_bass_db == -6
    page.close()
    window.close()
