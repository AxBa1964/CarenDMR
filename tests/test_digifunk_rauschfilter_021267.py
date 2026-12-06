"""DigiFunk – Rauschunterdrückung beim Senden (Idee 11, 0.2.1.267)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from carendmr.digifunk import tx_noise
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.tx_noise import BYPASS_SECONDS, FRAME, RATE, NoiseSuppressor, TxNoiseFilter
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class HalfApm:
    """Ersatz für die WebRTC-Verarbeitung: halbiert jeden Rahmen (in place, wie livekit)."""

    def __init__(self):
        self.frames = 0

    def process_stream(self, frame):
        data = np.frombuffer(frame.data, dtype="<i2") // 2
        frame.data = data.astype("<i2").tobytes()
        self.frames += 1


def fake_suppressor():
    return NoiseSuppressor(HalfApm(), lambda pcm: SimpleNamespace(data=pcm))


class Backend:
    def __init__(self, blocks):
        self.blocks = blocks

    def stream_input_blocks_until(self, *, input_index, stop_event, max_duration_seconds, sample_rate,
                                  channels, block_callback, level_callback=None):
        for block in self.blocks:
            block_callback(block)


def run(backend, **kw):
    got = []
    backend.stream_input_blocks_until(input_index=0, stop_event=None, max_duration_seconds=1,
                                      sample_rate=kw.get("rate", RATE), channels=1, block_callback=got.append)
    return got


def blocks(count, value=0.5, size=320):
    return [np.full((size, 1), value, dtype="float32") for _ in range(count)]


def test_off_passes_blocks_unchanged():
    state = {"on": False}
    backend = Backend(blocks(3))
    service = SimpleNamespace(backend=backend)
    flt = TxNoiseFilter(lambda: state["on"], factory=fake_suppressor)
    assert flt.install(service) and flt.install(service)          # einmal einhängen
    got = run(backend)
    assert len(got) == 3 and got[0].shape == (320, 1) and not flt.active


def test_on_bypasses_start_then_filters_without_losing_samples():
    backend = Backend(blocks(10))
    flt = TxNoiseFilter(lambda: True, factory=fake_suppressor)
    flt.install(SimpleNamespace(backend=backend))
    got = run(backend)
    bypass = int(RATE * BYPASS_SECONDS) // 320 + (int(RATE * BYPASS_SECONDS) % 320 > 0)
    assert flt.active
    assert all(np.allclose(b, 0.5, atol=1e-3) for b in got[:bypass])          # ungefiltert
    assert all(np.allclose(b, 0.25, atol=1e-3) for b in got[bypass:])         # gefiltert
    assert sum(b.size for b in got) == 10 * 320


def test_odd_block_sizes_keep_remainder():
    suppressor = fake_suppressor()
    out = suppressor.process(np.ones(250, dtype="float32"))
    assert out.size == FRAME
    out = suppressor.process(np.ones(70, dtype="float32"))
    assert out.size == 2 * FRAME - FRAME                        # 90 + 70 = 160


def test_failures_never_stop_sending():
    def broken():
        raise RuntimeError("kein livekit")

    backend = Backend(blocks(2))
    flt = TxNoiseFilter(lambda: True, factory=broken)
    flt.install(SimpleNamespace(backend=backend))
    assert len(run(backend)) == 2 and not flt.active and "livekit" in flt.last_error
    flt = TxNoiseFilter(lambda: True, factory=fake_suppressor)
    assert flt.wrap(print, 48000) is print                      # andere Rate: unverändert
    assert not flt.install(SimpleNamespace(backend=None))


def test_real_livekit_reduces_noise():
    pytest.importorskip("livekit")
    rng = np.random.default_rng(1)
    noise = (0.05 * rng.standard_normal(RATE)).astype("float32")
    suppressor = NoiseSuppressor()
    out = suppressor.process(noise)
    assert np.sqrt(np.mean(out[RATE // 2:] ** 2)) < 0.5 * np.sqrt(np.mean(noise[RATE // 2:] ** 2))


def test_setting_and_audio_button(qt, tmp_path, monkeypatch):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    assert not SettingsStore(tmp_path).settings.tx_noise
    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("audio")
    assert page.noise_button.isVisibleTo(page) and page.noise_button.text() == "Sende-Rauschfilter: aus"
    monkeypatch.setattr(tx_noise, "available", lambda: False)
    page.toggle_noise()
    assert not window.settings.settings.tx_noise and "livekit fehlt" in page.message_label.text()
    monkeypatch.setattr(tx_noise, "available", lambda: True)
    page.toggle_noise()
    assert window.settings.settings.tx_noise and page.noise_button.text() == "Sende-Rauschfilter: ein"
    window.close()
