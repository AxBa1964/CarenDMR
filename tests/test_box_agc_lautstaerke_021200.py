"""0.2.1.200: Bei AGC an wirkt die Lautstärke (Zielpegel) – kein Abschneiden mehr.

Pi 03.12.2026: +/− zählte 5, 6, 7 …, hörbar blieb es gleich. Der AGC-Pegel
(~6500 RMS) wurde danach noch ×2 (Stufe 5) verstärkt und hart abgeschnitten.
"""
from __future__ import annotations

import math
import struct

import numpy as np

from carendmr.box.audio_output import (
    AGC_TOP_RMS,
    LIMITER_CEILING,
    LIMITER_KNEE,
    BoxMixerOutput,
    soft_limit,
)

STEP = 0.4  # Faktor je Stufe (400 % / 10 Stufen)


def _settled_rms(level: int, *, agc: bool, amplitude: int = 3000) -> float:
    mix = BoxMixerOutput(output_sample_rate=8000, rx_sample_rate=8000,
                         rx_agc_enabled=lambda: agc, rx_volume=lambda: level * STEP)
    wave = [int(amplitude * math.sin(2 * math.pi * 440 * i / 8000)) for i in range(160)]
    samples = ()
    for _ in range(250):  # AGC einschwingen lassen
        mix.write_rx(wave)
        data = bytearray(320)
        mix._callback(memoryview(data), 160, None, None)
        samples = struct.unpack("<160h", data)
    return float(np.sqrt(np.mean(np.square(np.array(samples, dtype=np.float64)))))


def test_jede_stufe_ist_hoerbar_anders_bei_agc_an():
    levels = [_settled_rms(n, agc=True) for n in range(1, 11)]
    for lower, higher in zip(levels, levels[1:]):
        assert higher > lower * 1.05, levels


def test_stufen_5_6_7_unterscheiden_sich():
    five, six, seven = (_settled_rms(n, agc=True) for n in (5, 6, 7))
    assert six > five * 1.1 and seven > six * 1.1


def test_agc_gleicht_stationen_bei_gleicher_stufe_an():
    quiet = _settled_rms(5, agc=True, amplitude=1500)
    loud = _settled_rms(5, agc=True, amplitude=12000)
    assert abs(quiet - loud) / loud < 0.15


def test_stufe_10_bleibt_unter_uebersteuerung():
    rms = _settled_rms(10, agc=True)
    assert rms < 32767 * 0.5
    assert rms > AGC_TOP_RMS * 0.6


def test_begrenzer_rundet_statt_abschneiden():
    loud = np.array([0.0, LIMITER_KNEE * 0.5, LIMITER_KNEE, 40000.0, -90000.0], dtype=np.float32)
    out = soft_limit(loud)
    assert out[1] == loud[1] and out[2] == loud[2]      # unterhalb Knie unverändert
    assert LIMITER_KNEE < out[3] < LIMITER_CEILING
    assert -LIMITER_CEILING <= out[4] < -out[3]          # lauter, aber begrenzt


def test_agc_aus_lautstaerke_wirkt_weiter():
    assert _settled_rms(6, agc=False) > _settled_rms(3, agc=False) * 1.5
