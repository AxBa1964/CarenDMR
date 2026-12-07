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
    from carendmr.digifunk.window import SETTINGS_TILES

    # 0.2.1.277: Menü in zwei Ebenen (Namen vom Nutzer bestätigt 07.12.2026)
    assert MENU_TILES == ("favorites", "logbook", "rounds", "friends", "watch", "recordings",
                          "activity", "settings")
    assert SETTINGS_TILES == ("sound", "assist", "display", "updates", "setup", "operation",
                              "keys", "system")
    menu = MenuDialog(None, "de")
    texts = [menu.buttons[key].text() for key in MENU_TILES]
    assert texts == ["Meine Gruppen", "Logbuch", "Runden", "Funkfreunde", "Ausguck", "Aufnahmen",
                     "Aktivität", "Einstellungen"]
    sub = MenuDialog(None, "de", tiles=SETTINGS_TILES, title_key="tile.settings")
    assert [sub.buttons[key].text() for key in SETTINGS_TILES] == [
        "Klang", "Sprachhilfe", "Anzeige", "Updates", "Einrichtung", "Funkbetrieb", "Tasten", "System"]
    for key in MENU_TILES + SETTINGS_TILES:
        assert (ICON_DIR / f"{key}.svg").is_file()
        assert not tile_icon(key).isNull(), key
    assert "quit" not in menu.buttons and menu.buttons["close"].text() == "Zurück"   # Wunsch 07.12.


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
    menu = MenuDialog(None, "de", focus="watch", status=status)
    menu.show()
    qt.processEvents()
    assert menu.focusWidget() is menu.buttons["watch"]
    assert menu.detail_label.text().startswith("Ausguck: Rufzeichen beobachten")
    assert menu.status_label.text() == "● verbunden · TG 91 · VOL 100"
    menu.buttons["rounds"].setFocus()
    qt.processEvents()
    assert menu.detail_label.text().startswith("Runden: Funkrunden")
    menu.reject()


def test_rotary_walks_tiles_in_order_and_arrows_jump_rows(qt):  # noqa: F811
    menu = MenuDialog(None, "de")
    menu.show()
    qt.processEvents()
    for expected in ("logbook", "rounds", "friends", "watch"):
        # Drehregler: synthetische Taste (nicht spontan) → eine Kachel weiter
        menu.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier))
        qt.processEvents()
        assert menu.focusWidget() is menu.buttons[expected]
    menu.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier))
    qt.processEvents()
    assert menu.focusWidget() is menu.buttons["friends"]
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
    for key in ("assist", "display", "setup", "operation"):     # Unterkacheln (0.2.1.277)
        page = window.build_page(key)
        assert isinstance(page, pages.SettingsPage) and page.section == key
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
