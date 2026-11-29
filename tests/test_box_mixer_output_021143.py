"""Tests für den einen Box-Ausgang (BoxMixerOutput): RX + Ansage, selbst gemischt.

Belegt den Kern des Fixes: Empfang und Ansagen laufen durch EINEN Strom; beim
Ducking (RX stumm) spielt die Ansage trotzdem weiter – kein zweiter ALSA-Strom.
"""
import struct
import unittest

from carendmr.box.audio_output import BoxMixerOutput


def _mixer(**kwargs):
    # Geräterate = RX-Rate, damit ohne Resampling gerechnet wird (klare Zahlen).
    params = dict(output_sample_rate=8000, rx_sample_rate=8000)
    params.update(kwargs)
    return BoxMixerOutput(**params)


class RxLaneTests(unittest.TestCase):
    def test_rx_samples_pass_through_at_volume_one(self):
        mix = _mixer(rx_volume=lambda: 1.0)
        mix.write_rx((1000, -1000))
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        self.assertEqual((1000, -1000), struct.unpack("<2h", data))

    def test_rx_volume_scales(self):
        mix = _mixer(rx_volume=lambda: 0.5)
        mix.write_rx((1000, -1000))
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        self.assertEqual((500, -500), struct.unpack("<2h", data))

    def test_rx_underrun_zero_fills_and_counts(self):
        mix = _mixer()
        mix.write_rx((7,))
        data = bytearray(8)
        mix._callback(memoryview(data), 4, None, None)
        self.assertEqual((7, 0, 0, 0), struct.unpack("<4h", data))
        self.assertEqual(1, mix.underrun_callbacks)

    def test_rx_buffer_is_bounded_and_drops_oldest(self):
        mix = BoxMixerOutput(output_sample_rate=4, rx_sample_rate=4, rx_buffer_seconds=1.0)
        mix.write_rx((1, 2, 3, 4))
        mix.write_rx((5, 6))
        data = bytearray(8)
        mix._callback(memoryview(data), 4, None, None)
        self.assertEqual((3, 4, 5, 6), struct.unpack("<4h", data))
        self.assertEqual(2, mix.rx_dropped_samples)


class AnnounceLaneTests(unittest.TestCase):
    def test_announcement_float_is_scaled_to_int16(self):
        mix = _mixer()
        mix.write_announcement([1.0, -1.0, 0.0], src_rate=8000)
        data = bytearray(6)
        mix._callback(memoryview(data), 3, None, None)
        self.assertEqual((32767, -32767, 0), struct.unpack("<3h", data))

    def test_stop_announcement_clears_backlog(self):
        mix = _mixer()
        mix.write_announcement([0.5] * 100, src_rate=8000)
        self.assertEqual(100, mix.announcement_backlog())
        mix.stop_announcement()
        self.assertEqual(0, mix.announcement_backlog())

    def test_callback_consumes_announcement_backlog(self):
        mix = _mixer()
        mix.write_announcement([0.25] * 4, src_rate=8000)
        self.assertEqual(4, mix.announcement_backlog())
        mix._callback(memoryview(bytearray(8)), 4, None, None)
        self.assertEqual(0, mix.announcement_backlog())


class MixAndDuckingTests(unittest.TestCase):
    def test_rx_and_announcement_are_summed(self):
        mix = _mixer(rx_volume=lambda: 1.0)
        mix.write_rx((1000, 1000))
        mix.write_announcement([0.0, 0.0], src_rate=8000)  # 0 + rx = rx
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        self.assertEqual((1000, 1000), struct.unpack("<2h", data))

    def test_sum_is_clipped_to_int16(self):
        mix = _mixer(rx_volume=lambda: 1.0)
        mix.write_rx((30000, -30000))
        mix.write_announcement([1.0, -1.0], src_rate=8000)  # +32767 / -32767
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        values = struct.unpack("<2h", data)
        self.assertEqual((32767, -32768), values)

    def test_ducking_mutes_rx_but_announcement_still_plays(self):
        """Der Kern des Fixes: RX stumm (Ducking) – Ansage bleibt hörbar."""
        muted = {"v": True}
        mix = _mixer(rx_muted=lambda: muted["v"], rx_volume=lambda: 1.0)
        mix.write_rx((5000, 5000))        # RX-Lane wird bei Stumm verworfen
        mix.write_announcement([0.5, 0.5], src_rate=8000)
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        left, right = struct.unpack("<2h", data)
        self.assertEqual(round(0.5 * 32767), left)
        self.assertEqual(round(0.5 * 32767), right)
        # Keine Unterlauf-Zählung, wenn eine Ansage spielt.
        self.assertEqual(0, mix.underrun_callbacks)

    def test_muted_without_announcement_is_silence(self):
        mix = _mixer(rx_muted=lambda: True)
        mix.write_rx((5000, 5000))
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        self.assertEqual((0, 0), struct.unpack("<2h", data))
        self.assertEqual(0, len(mix._rx_buf))


class ResampleTests(unittest.TestCase):
    def test_rx_resamples_8k_to_16k(self):
        mix = BoxMixerOutput(output_sample_rate=16000, rx_sample_rate=8000)
        mix.write_rx((1000,) * 8)
        # 8 Samples bei 8k -> ~16 Samples bei 16k.
        self.assertGreaterEqual(mix.announcement_backlog(), 0)  # kein Ansage-Backlog
        data = bytearray(16 * 2)
        mix._callback(memoryview(data), 16, None, None)  # darf nicht abstürzen
        self.assertEqual(16 * 2, len(data))


class RxSessionShimTests(unittest.TestCase):
    def test_shim_opens_session_and_forwards_writes(self):
        started = {"n": 0}

        class FakeStream:
            def start(self):
                started["n"] += 1

            def stop(self):
                pass

            def close(self):
                pass

        class FakeSd:
            def RawOutputStream(self, **kwargs):
                self.kwargs = kwargs
                return FakeStream()

        mix = _mixer(sounddevice_module=FakeSd())
        factory = mix.rx_output_factory()
        shim = factory(sample_rate=8000, muted=None, volume=None)
        self.assertFalse(shim.is_open)
        shim.start()
        self.assertTrue(shim.is_open)
        self.assertTrue(mix.is_open)
        shim.write((1234, -1234))
        self.assertEqual(4, len(mix._rx_buf))
        shim.close()
        self.assertFalse(shim.is_open)
        self.assertEqual(0, len(mix._rx_buf))  # Rest verworfen

    def test_start_opens_single_stream_with_device_rate(self):
        class FakeStream:
            def __init__(self):
                self.started = self.stopped = self.closed = False

            def start(self):
                self.started = True

            def stop(self):
                self.stopped = True

            def close(self):
                self.closed = True

        class FakeSd:
            def __init__(self):
                self.streams = []

            def query_devices(self, device, kind):
                return {"default_samplerate": 48000.0}

            def RawOutputStream(self, **kwargs):
                self.kwargs = kwargs
                stream = FakeStream()
                self.streams.append(stream)
                return stream

        sd = FakeSd()
        mix = BoxMixerOutput(sounddevice_module=sd)  # keine Rate -> Abfrage
        mix.start()
        mix.start()  # idempotent: kein zweiter Strom
        self.assertEqual(1, len(sd.streams))
        self.assertEqual(48000, sd.kwargs["samplerate"])
        self.assertEqual(1, sd.kwargs["channels"])
        self.assertEqual(960, sd.kwargs["blocksize"])
        self.assertTrue(sd.streams[0].started)
        mix.close()
        self.assertTrue(sd.streams[0].stopped)
        self.assertTrue(sd.streams[0].closed)
        self.assertFalse(mix.is_open)


class PlayAnnouncementTests(unittest.TestCase):
    def test_blocking_play_returns_when_drained(self):
        mix = _mixer()

        # Ein Consumer-Thread leert die Ansage-Lane wie der Audio-Callback.
        import threading
        import time

        def drain():
            for _ in range(200):
                if mix.announcement_backlog() == 0:
                    break
                mix._callback(memoryview(bytearray(8)), 4, None, None)
                time.sleep(0.005)

        mix.write_announcement([0.1] * 8, src_rate=8000)
        t = threading.Thread(target=drain)
        t.start()
        # write_announcement nochmal + blockierendes Warten
        mix.play_announcement([0.1] * 8, src_rate=8000, block=True)
        t.join(timeout=2.0)
        self.assertEqual(0, mix.announcement_backlog())

    def test_stop_event_aborts_blocking_play(self):
        import threading

        mix = _mixer()
        stop = threading.Event()
        stop.set()  # sofort abbrechen
        mix.play_announcement([0.2] * 1000, src_rate=8000, stop=stop, block=True)
        self.assertEqual(0, mix.announcement_backlog())


if __name__ == "__main__":
    unittest.main()
