"""DigiFunk – AGC gleicht auf normalen Sprecherpegel an, Lautstärke gilt (0.2.1.234)."""
from __future__ import annotations

import math
from types import SimpleNamespace

from carendmr.audio.pcm_output import BufferedPcmOutput
from carendmr.digifunk.rx_output import (
    AGC_REFERENCE_RMS,
    LIMITER_CEILING,
    LIMITER_KNEE,
    DigiFunkPcmOutput,
    digifunk_output_factory,
    install,
    soft_limit_sample,
)


def tone(rms: float, n: int = 160) -> tuple[int, ...]:
    peak = rms * math.sqrt(2)
    return tuple(int(peak * math.sin(2 * math.pi * i / 20)) for i in range(n))


def rms_of(values) -> float:
    return math.sqrt(sum(v * v for v in values) / len(values))


def settle(output, rms, rounds=400):
    values = ()
    for _ in range(rounds):
        values = output._apply_agc(tone(rms))
    return rms_of(values)


def test_agc_reaches_reference_for_quiet_and_loud_stations():
    for station in (600.0, 2000.0, 7000.0):
        out = DigiFunkPcmOutput(agc_enabled=lambda: True)
        assert abs(settle(out, station) - AGC_REFERENCE_RMS) / AGC_REFERENCE_RMS < 0.1, station


def test_agc_on_no_longer_jumps_to_minus_14_dbfs():
    pc = BufferedPcmOutput(agc_enabled=lambda: True)
    digi = DigiFunkPcmOutput(agc_enabled=lambda: True)
    assert settle(pc, 2000.0) > 2.5 * settle(digi, 2000.0)   # vorher ~6500 RMS


def test_agc_off_passes_through():
    out = DigiFunkPcmOutput(agc_enabled=lambda: False)
    values = tone(1500.0)
    assert out._apply_agc(values) == values


def test_soft_limiter():
    assert soft_limit_sample(1000.4) == 1000
    assert soft_limit_sample(-LIMITER_KNEE) == -round(LIMITER_KNEE)
    assert LIMITER_KNEE < soft_limit_sample(60000) <= LIMITER_CEILING
    assert soft_limit_sample(-60000) == -soft_limit_sample(60000)
    assert DigiFunkPcmOutput._limit_pcm16(90000) <= LIMITER_CEILING


def test_volume_scales_agc_level_in_callback():
    """Callback: AGC-Pegel × Lautstärke; 50 % halbiert, 200 % verdoppelt (unter dem Knie)."""
    import struct

    results = {}
    for volume in (0.5, 1.0, 2.0):
        out = DigiFunkPcmOutput(agc_enabled=lambda: True, volume=lambda v=volume: v)
        out._agc_gain = AGC_REFERENCE_RMS / 1000.0            # schon eingeschwungen
        samples = tone(1000.0, 800)
        out._buffer[:] = struct.pack(f"<{len(samples)}h", *samples)
        buffer = bytearray(len(samples) * 2)
        out._callback(memoryview(buffer), len(samples), None, None)
        played = struct.unpack(f"<{len(samples)}h", bytes(buffer))
        results[volume] = rms_of(played)
    assert abs(results[1.0] / results[0.5] - 2.0) < 0.2
    assert abs(results[2.0] / results[1.0] - 2.0) < 0.3


def test_factory_uses_selected_speaker_and_install():
    device = SimpleNamespace(index=3, default_sample_rate=48000.0)

    class Manager:
        devices = [device]

        def resolve(self, direction):
            return SimpleNamespace(device=device)

    audio = SimpleNamespace(manager=Manager())
    out = digifunk_output_factory(audio)(sample_rate=8000, agc_enabled=lambda: True)
    assert isinstance(out, DigiFunkPcmOutput)
    assert out._output_device_index == 3 and out._output_sample_rate == 48000
    seen = {}
    core = SimpleNamespace(audio_send_service=audio,
                           receive_service=SimpleNamespace(set_output_factory=lambda f: seen.setdefault("f", f)))
    assert install(core) and callable(seen["f"])
    assert not install(object())
