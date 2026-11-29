"""0.2.1.119: Ansage-/Ton-Audio an die Abtastrate der Soundkarte anpassen.

Grund: espeak-ng/Piper liefern z. B. 22050 Hz, die USB-Soundkarte der Box will
aber 48000 Hz. Ohne Umrechnung scheitert das Öffnen des Ausgangs (ALSA).
"""
from __future__ import annotations

import numpy as np

from carendmr.box.keypad.announce import _resample


def test_resample_same_rate_is_unchanged():
    data = np.array([0.0, 0.5, -0.5, 1.0], dtype="float32")
    out = _resample(data, 48000, 48000)
    assert np.allclose(out, data)


def test_resample_upsamples_length():
    data = np.zeros(100, dtype="float32")
    out = _resample(data, 22050, 48000)
    assert out.shape[0] == round(100 * 48000 / 22050)


def test_resample_downsamples_length():
    data = np.zeros(480, dtype="float32")
    out = _resample(data, 48000, 16000)
    assert out.shape[0] == 160


def test_resample_empty():
    out = _resample(np.array([], dtype="float32"), 22050, 48000)
    assert out.shape[0] == 0


def test_resample_preserves_constant_signal():
    data = np.full(200, 0.3, dtype="float32")
    out = _resample(data, 22050, 48000)
    # Ein konstantes Signal bleibt bei linearer Interpolation konstant.
    assert np.allclose(out, 0.3, atol=1e-5)
