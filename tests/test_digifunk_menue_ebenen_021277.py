"""DigiFunk – Menü in zwei Ebenen wie beim Handy (Wunsch 07.12.2026, 0.2.1.277)."""
from __future__ import annotations

import os
import wave
from datetime import datetime

import pytest

from carendmr.digifunk.round_recorder import list_recordings, parse_recording

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _wav(path, seconds=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\0\0" * 8000 * seconds)


def test_recordings_are_listed_newest_first(tmp_path):
    folder = tmp_path / "Mitschnitte"
    _wav(folder / "Aufnahme_2026-12-07_19-05-30.wav", 90)
    _wav(folder / "Funkrunde_2026-12-06_19-00_Rundspruch_NI.wav")
    _wav(folder / "Funkrunde_2026-12-07_08-00_Frueh_2.wav")
    _wav(folder / "Durchgaenge" / "20261207_190000_DL1ABC_TG262.wav")   # Ringspeicher: nicht hier
    (folder / "notiz.wav").write_bytes(b"")
    items = list_recordings(tmp_path)
    assert [i.title for i in items] == ["Aufnahme", "Funkrunde Frueh", "Funkrunde Rundspruch NI"]
    assert items[0].started == datetime(2026, 12, 7, 19, 5, 30) and round(items[0].seconds) == 90
    assert parse_recording(folder / "x.wav") is None
    assert list_recordings(tmp_path / "leer") == []


@pytest.fixture()
def window(tmp_path):
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6 import QtWidgets

    from tests.test_digifunk_window import make_window

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    win, _backend, _settings = make_window(tmp_path)
    yield win
    win.close()


def test_every_tile_opens_a_page(window):
    from carendmr.digifunk.window import MENU_PAGES, MENU_TILES, SETTINGS_TILES

    assert set(MENU_PAGES) == (set(MENU_TILES) - {"settings"}) | set(SETTINGS_TILES)
    for key in MENU_PAGES:
        page = window.build_page(key)
        if key in ("favorites", "logbook") and page is None:   # Test-Funkkern ohne diese Dienste
            continue
        assert page is not None, key
        assert page.TILE == key, (key, page.TILE)              # Kopfzeile in Farbe der Kachel
        page.reject()


def test_settings_sections_show_only_their_entries(window):
    def shown(page, names):
        return [n for n in names if not getattr(page, n).isHidden()]

    every = ("language_button", "voice_button", "night_button", "tx_warning_button", "min_call_button",
             "watch_button", "bluetooth_button", "setup_button", "contacts_button")
    page = window.build_page("assist")
    assert page.windowTitle() == "Sprachhilfe" and shown(page, every) == ["voice_button"]
    page = window.build_page("display")
    assert shown(page, every) == ["language_button", "night_button"]
    page = window.build_page("operation")
    assert shown(page, every) == ["tx_warning_button", "min_call_button"]
    page = window.build_page("setup")
    assert shown(page, every) == ["setup_button", "contacts_button"]
    assert page.contacts_button.text().startswith("Kontakte aktualisieren")


def test_system_updates_sound_and_recordings(window, tmp_path):
    system = window.build_page("system")
    assert not system.packages_button.isHidden() and system.info_button.isHidden()
    updates = window.build_page("updates")
    assert not updates.info_button.isHidden() and updates.packages_button.isHidden()
    sound = window.build_page("sound")
    assert sound.windowTitle() == "Klang" and sound.clips_button.isHidden()
    assert not sound.bluetooth_button.isHidden()
    _wav(tmp_path / "Mitschnitte" / "Aufnahme_2026-12-07_19-05-30.wav")
    page = window.build_page("recordings")
    assert page.list_buttons[0].text().startswith("07.12. 19:05 · Aufnahme · 2 s")
    assert page.play_button.isEnabled()
    for widget in (system, updates, sound, page):
        widget.reject()
