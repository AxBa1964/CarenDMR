"""DigiFunk – Vorwarnton vor dem Sendezeitlimit (0.2.1.243)."""
from __future__ import annotations

import json
from types import SimpleNamespace

from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.tx_warning import TxWarning, WARNING_CHOICES, warning_tone_samples
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make_warning(limit=60, warning=10):
    clock, tones = Clock(), []
    guard = TxWarning(lambda: limit, lambda: warning, tone=lambda: tones.append(clock.now), clock=clock)
    return guard, clock, tones


def test_warns_once_before_limit():
    guard, clock, tones = make_warning()
    assert guard.update(False) is None
    guard.start()
    clock.now += 49
    assert guard.update(True) is None and tones == []
    clock.now += 2                                   # noch 9 s
    assert guard.update(True) == 9
    clock.now += 3
    assert guard.update(True) == 6
    assert len(tones) == 1                            # nur einmal je Durchgang
    assert guard.update(False) is None and not guard.active
    guard.start()
    clock.now += 55
    guard.update(True)
    assert len(tones) == 2                            # nächster Durchgang warnt wieder


def test_no_warning_when_off_or_unlimited():
    for limit, warning in ((0, 10), (60, 0), (None, 10)):
        guard, clock, tones = make_warning(limit, warning)
        guard.start()
        clock.now += 59
        assert guard.update(True) is None and tones == []


def test_starts_on_first_transmitting_update_and_survives_tone_error():
    clock = Clock()

    def broken():
        raise RuntimeError("kein Lautsprecher")

    guard = TxWarning(lambda: 30, lambda: 10, tone=broken, clock=clock)
    assert guard.update(True) is None and guard.active
    clock.now += 25
    assert guard.update(True) == 5                   # Fehler beim Ton stört nicht


def test_tone_samples():
    samples, rate = warning_tone_samples()
    assert rate == 16_000 and 0.2 < len(samples) / rate < 0.3
    assert float(abs(samples).max()) <= 0.26


def test_setting_saved_and_validated(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.tx_warning_seconds == 10
    store.update(tx_warning_seconds=20)
    assert SettingsStore(tmp_path).settings.tx_warning_seconds == 20
    raw = json.loads(store.path.read_text())
    raw["tx_warning_seconds"] = 7
    store.path.write_text(json.dumps(raw))
    assert SettingsStore(tmp_path).settings.tx_warning_seconds == 10


def test_dmr_backend_reads_core_limit():
    from carendmr.digifunk.radio import DmrBackend

    core = SimpleNamespace(audio_send_service=SimpleNamespace(tx_safety_limit_seconds=180))
    backend = DmrBackend.__new__(DmrBackend)
    backend._core = core
    assert backend.tx_limit_seconds() == 180
    backend._core = None
    assert backend.tx_limit_seconds() == 0


def test_window_shows_remaining_time_and_plays_tone(qt, tmp_path):  # noqa: F811
    window, backend, radio = make_window(tmp_path)
    backend.tx_limit_seconds = lambda: 30
    clock, tones = Clock(), []
    window.tx_warning = TxWarning(radio.tx_limit_seconds, lambda: window.settings.settings.tx_warning_seconds,
                                  tone=lambda: tones.append(True), clock=clock)
    window.ptt_down()
    assert window.call_label.text() == "▲ sendet   0:00"            # 0.2.1.308: laufende Sendezeit
    clock.now += 22
    window.refresh()
    assert window.call_label.text() == "▲ sendet   0:22 · noch 8 s"
    assert tones == [True]
    window.ptt_up()
    assert not window.tx_warning.active
    window.close()


def test_settings_page_cycles_warning(qt, tmp_path):  # noqa: F811
    window, backend, _radio = make_window(tmp_path)
    backend.tx_limit_seconds = lambda: 300
    page = window.build_page("settings")
    assert page.tx_warning_button.text() == "Vorwarnung vor Sendezeitende: 10 s vorher"
    assert "Sendezeitlimit: 300 s" in page.tx_limit_label.text()
    seen = []
    for _ in WARNING_CHOICES:
        page.next_tx_warning()
        seen.append(window.settings.settings.tx_warning_seconds)
    assert seen == [20, 30, 0, 5, 10]
    page.next_tx_warning()
    page.next_tx_warning()
    page.next_tx_warning()
    assert page.tx_warning_button.text() == "Vorwarnung vor Sendezeitende: aus"
    backend.tx_limit_seconds = lambda: 0
    page.update_texts()
    assert "unbegrenzt" in page.tx_limit_label.text()
    page.reject()
    window.close()
