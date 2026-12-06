"""DigiFunk – Hauptmenü als Kacheln mit Symbolen (Wunsch 06.12.2026, 0.2.1.241)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent

from carendmr.digifunk import window as window_module
from carendmr.digifunk.radio import Channel, RadioStatus
from carendmr.digifunk.window import (
    ICON_DIR,
    MENU_TILES,
    MenuDialog,
    menu_status_text,
    tile_icon,
)
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_zurueck_021227 import FakeMenu, run_menu


def test_eight_tiles_with_icons(qt):  # noqa: F811
    assert MENU_TILES == ("favorites", "audio", "logbook", "keys", "system", "settings",
                          "contacts", "rounds")      # „Sprache“ → Einstellungen (0.2.1.248)
    menu = MenuDialog(None, "de")
    texts = [menu.buttons[key].text() for key in MENU_TILES]
    assert texts == ["Favoriten", "Audio", "Logbuch", "Tasten", "System", "Einstellungen",
                     "Kontakte", "Funkrunden"]
    for key in MENU_TILES:
        assert (ICON_DIR / f"{key}.svg").is_file()
        assert not tile_icon(key).isNull(), key
        assert not menu.buttons[key].icon().isNull()
    assert not menu.buttons["contacts"].isEnabled()      # ohne Kontaktdienst
    assert "quit" in menu.buttons and "close" in menu.buttons


def test_own_png_replaces_svg(qt, tmp_path):  # noqa: F811
    from PySide6.QtGui import QColor, QPixmap

    assert tile_icon("audio", tmp_path).isNull()          # nichts da → nur Text
    pixmap = QPixmap(32, 32)
    pixmap.fill(QColor("red"))
    pixmap.save(str(tmp_path / "audio.png"))
    (tmp_path / "audio.svg").write_text("kaputt")
    icon = tile_icon("audio", tmp_path)
    assert not icon.isNull()
    assert icon.pixmap(32, 32).toImage().pixelColor(5, 5) == QColor("red")


def test_status_line():
    status = RadioStatus(state="connected", channel=Channel(262), volume=80)
    assert menu_status_text(status, "de") == "● verbunden · TG 262 · VOL 80"
    assert menu_status_text(RadioStatus(muted=True), "en") == "● disconnected · MUTED"
    assert menu_status_text(None, "de") == ""


def test_focus_shows_detail_and_status(qt):  # noqa: F811
    status = RadioStatus(state="connected", channel=Channel(91), volume=100)
    menu = MenuDialog(None, "de", focus="keys", status=status)
    menu.show()
    qt.processEvents()
    assert menu.focusWidget() is menu.buttons["keys"]
    assert menu.detail_label.text() == "Tasten belegen"
    assert menu.status_label.text() == "● verbunden · TG 91 · VOL 100"
    menu.buttons["rounds"].setFocus()
    qt.processEvents()
    assert menu.detail_label.text() == "Funkrunden"
    menu.reject()


def test_rotary_walks_tiles_in_order_and_arrows_jump_rows(qt):  # noqa: F811
    menu = MenuDialog(None, "de")
    menu.show()
    qt.processEvents()
    for expected in ("audio", "logbook", "keys", "system"):
        # Drehregler: synthetische Taste (nicht spontan) → eine Kachel weiter
        menu.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier))
        qt.processEvents()
        assert menu.focusWidget() is menu.buttons[expected]
    menu.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier))
    qt.processEvents()
    assert menu.focusWidget() is menu.buttons["keys"]
    menu.reject()


def test_enter_and_click_choose_tile(qt):  # noqa: F811
    menu = MenuDialog(None, "de")
    menu.buttons["logbook"].keyPressEvent(
        QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
    assert menu.choice == "logbook"
    menu = MenuDialog(None, "de")
    menu.buttons["settings"].click()
    assert menu.choice == "settings"


def test_settings_tile_opens_settings_page(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("settings")
    assert isinstance(page, pages.SettingsPage)
    page.reject()
    window.close()


def test_rounds_tile_opens_page_and_returns(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    opened = run_menu(monkeypatch, window, ["rounds", "close"], [True])
    assert opened == ["rounds"]
    assert FakeMenu.focus_seen == ["favorites", "rounds"]     # Zurück → Menü, Fokus auf „Funkrunden“
    window.close()


def test_menu_gets_status_from_window(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    seen = []

    class Spy(FakeMenu):
        def __init__(self, *args, status=None, **kwargs):
            seen.append(status)
            super().__init__(*args, **kwargs)

    Spy.script = ["close"]
    monkeypatch.setattr(window_module, "MenuDialog", Spy)
    window.open_menu()
    assert isinstance(seen[0], RadioStatus)
    window.close()
