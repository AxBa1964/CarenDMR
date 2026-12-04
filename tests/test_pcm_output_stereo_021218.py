"""0.2.1.218: Mono-Empfang auf beiden Kanälen eines Stereo-Geräts (DigiFunk, Pi 5)."""
import struct

from carendmr.audio.pcm_output import BufferedPcmOutput


class FakeStream:
    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def start(self):
        pass

    def stop(self):
        pass

    def close(self):
        pass


class FakeSd:
    def __init__(self, channels):
        self.channels = channels
        self.stream = None

    def query_devices(self, index=None, kind=None):
        return {"max_output_channels": self.channels}

    def RawOutputStream(self, **kwargs):  # noqa: N802
        self.stream = FakeStream(**kwargs)
        return self.stream


def test_stereo_device_gets_signal_on_left_and_right():
    sd = FakeSd(2)
    output = BufferedPcmOutput(sounddevice_module=sd, output_device_index=2)
    output.start()
    assert sd.stream.kwargs["channels"] == 2
    output.write((1000, -2000))
    target = bytearray(3 * 2 * 2)
    output._callback(memoryview(target), 3, None, None)
    assert struct.unpack("<6h", target) == (1000, 1000, -2000, -2000, 0, 0)
    assert output.underrun_callbacks == 1


def test_stereo_mute_fills_whole_buffer():
    sd = FakeSd(2)
    output = BufferedPcmOutput(sounddevice_module=sd, muted=lambda: True)
    output.start()
    target = bytearray(b"\x11" * 8)
    output._callback(memoryview(target), 2, None, None)
    assert bytes(target) == bytes(8)


def test_mono_device_stays_mono():
    sd = FakeSd(1)
    output = BufferedPcmOutput(sounddevice_module=sd)
    output.start()
    assert sd.stream.kwargs["channels"] == 1
    output.write((7,))
    target = bytearray(2)
    output._callback(memoryview(target), 1, None, None)
    assert struct.unpack("<h", target) == (7,)
