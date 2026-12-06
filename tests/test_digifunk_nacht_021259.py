"""DigiFunk – Nachtbetrieb: leiser und Display dimmen zu fester Uhrzeit (Idee 8, 0.2.1.259)."""
from __future__ import annotations

import json
from datetime import datetime, time

from carendmr.digifunk.night import Backlight, NightMode, in_window
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_window_over_midnight():
    assert in_window(time(23, 0), time(22, 0), time(7, 0))
    assert in_window(time(6, 59), time(22, 0), time(7, 0))
    assert not in_window(time(7, 0), time(22, 0), time(7, 0))
    assert in_window(time(13, 0), time(12, 0), time(14, 0))
    assert not in_window(time(12, 0), time(12, 0), time(12, 0))


def make_backlight(tmp_path, value=200, maximum=255):
    device = tmp_path / "backlight" / "11-0045"
    device.mkdir(parents=True)
    (device / "brightness").write_text(str(value))
    (device / "max_brightness").write_text(str(maximum))
    return Backlight(tmp_path / "backlight"), device


class Radio:
    def __init__(self, volume=100):
        self.volume = volume

    def set_volume(self, value):
        self.volume = value
        return value


def make_night(tmp_path, radio, backlight=None, **changes):
    store = SettingsStore(tmp_path)
    store.update(night_enabled=True, **changes)
    night = NightMode(lambda: store.settings, store.update, lambda: radio.volume, radio.set_volume,
                      backlight=backlight or Backlight(tmp_path / "keins"))
    return night, store


def test_night_lowers_volume_dims_and_restores(tmp_path):
    backlight, device = make_backlight(tmp_path)
    radio = Radio(120)
    night, store = make_night(tmp_path, radio, backlight)
    assert night.tick(datetime(2026, 12, 6, 21, 0)) is None          # Start am Tag: nichts
    change = night.tick(datetime(2026, 12, 6, 22, 0))
    assert change.night and change.volume == 30 and radio.volume == 30 and not change.dim_error
    assert store.settings.night_saved_volume == 120
    assert (device / "brightness").read_text() == str(255 * 20 // 100)
    assert night.tick(datetime(2026, 12, 7, 3, 0)) is None
    change = night.tick(datetime(2026, 12, 7, 7, 0))
    assert not change.night and radio.volume == 120 and store.settings.night_saved_volume == 0
    assert (device / "brightness").read_text() == "200"


def test_volume_changed_at_night_stays(tmp_path):
    radio = Radio(80)
    night, store = make_night(tmp_path, radio, night_volume=20)
    night.tick(datetime(2026, 12, 6, 23, 0))
    assert radio.volume == 20
    radio.volume = 60                                                  # nachts selbst lauter gestellt
    change = night.tick(datetime(2026, 12, 7, 8, 0))
    assert change.volume is None and radio.volume == 60 and store.settings.night_saved_volume == 0


def test_quiet_already_is_not_raised_and_missing_display_is_reported(tmp_path):
    radio = Radio(10)
    night, store = make_night(tmp_path, radio)
    change = night.tick(datetime(2026, 12, 6, 22, 30))
    assert change.volume is None and radio.volume == 10 and store.settings.night_saved_volume == 0
    assert "Helligkeit" in change.dim_error


def test_restart_in_the_morning_restores_day_volume(tmp_path):
    radio = Radio(30)
    night, store = make_night(tmp_path, radio, night_saved_volume=90)
    change = night.tick(datetime(2026, 12, 7, 9, 0))                  # DigiFunk nachts beendet
    assert change is not None and radio.volume == 90 and store.settings.night_saved_volume == 0


def test_disabled_does_nothing(tmp_path):
    radio = Radio(100)
    night, store = make_night(tmp_path, radio)
    store.update(night_enabled=False)
    assert night.tick(datetime(2026, 12, 6, 23, 0)) is None and radio.volume == 100


def test_settings_validate_night_fields(tmp_path):
    path = tmp_path / "config" / "digifunk.local.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"night_enabled": True, "night_start": "2330", "night_end": "quatsch",
                                "night_volume": 77, "night_dim": False}), encoding="utf-8")
    settings = SettingsStore(tmp_path).settings
    assert (settings.night_enabled, settings.night_start, settings.night_end) == (True, "23:30", "07:00")
    assert settings.night_volume == 30 and settings.night_dim is False


def test_night_page_and_window_message(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages
    from tests.test_digifunk_menu_021221 import make_window

    window, backend, _radio = make_window(tmp_path)
    settings_page = window.build_page("settings")
    assert settings_page.night_button.text() == "Nachtbetrieb: aus"
    page = pages.NightPage(None, "de", window.settings, backlight=Backlight(tmp_path / "keins"))
    assert not page.start_button.isEnabled() and page.dim_note.isVisibleTo(page)
    page.enabled_button.click()
    page.volume_button.click()
    assert window.settings.settings.night_enabled and window.settings.settings.night_volume == 50
    from carendmr.digifunk import dialogs

    monkeypatch.setattr(dialogs.TextDialog, "exec", lambda self: dialogs.TextDialog.DialogCode.Accepted)
    monkeypatch.setattr(dialogs.TextDialog, "text", property(lambda self: "2215"))
    page.edit_time("night_start", "night.start_title")
    assert window.settings.settings.night_start == "22:15" and page.start_button.text() == "Beginn: 22:15 Uhr"
    window.settings.update(night_start="22:00")
    settings_page.update_texts()
    assert settings_page.night_button.text() == "Nachtbetrieb: 22:00–07:00 Uhr"
    window.night.backlight = Backlight(tmp_path / "keins")
    backend._volume = 100
    window.check_night(datetime(2026, 12, 6, 23, 0))
    assert backend.volume() == 50 and "Nachtbetrieb bis 07:00" in window.message_label.text()
    assert not backend.muted()
    window.check_night(datetime(2026, 12, 7, 7, 30))
    assert backend.volume() == 100 and window.message_label.text() == "Nachtbetrieb beendet."
    window.close()
