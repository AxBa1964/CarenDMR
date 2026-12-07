"""DigiFunk – Aufnahme ohne Lücken durch Netz-Jitter (Pi 07.12.2026, 0.2.1.280)."""
from __future__ import annotations

import wave

from carendmr.digifunk.round_recorder import GAP_TOLERANCE, MAX_PAUSE_SECONDS, SAMPLE_RATE, RoundRecorder


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def frames(path):
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes()


def test_jittery_packets_are_joined_without_gaps(tmp_path):
    clock = Clock()
    recorder = RoundRecorder(tmp_path, clock=clock)
    path = recorder.start_free()
    # 20 Pakete à 60 ms, mal 150 ms zu spät, dann im Pulk
    for index in range(20):
        recorder.add_rx(262, [100] * 480)
        clock.now += 0.21 if index % 4 == 0 else 0.0 if index % 4 == 1 else 0.06
    assert recorder.stop() == path
    assert frames(path) == 20 * 480                       # kein eingefügtes Stück Stille


def test_real_pause_between_transmissions_stays_short(tmp_path):
    clock = Clock()
    recorder = RoundRecorder(tmp_path, clock=clock)
    path = recorder.start_free()
    recorder.add_rx(262, [100] * 480)
    clock.now += 0.06 + 0.8                               # Durchgang zu Ende, 0,8 s Ruhe
    recorder.add_rx(262, [100] * 480)
    clock.now += 600                                      # lange Ruhe → 1 s
    recorder.add_rx(262, [100] * 480)
    recorder.stop()
    expected = 3 * 480 + int(0.8 * SAMPLE_RATE) + int(MAX_PAUSE_SECONDS * SAMPLE_RATE)
    assert abs(frames(path) - expected) <= 1                # Rundung der Uhrzeit


def test_tolerance_is_half_a_second():
    assert GAP_TOLERANCE == SAMPLE_RATE // 2
