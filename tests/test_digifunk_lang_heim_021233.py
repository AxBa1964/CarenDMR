"""DigiFunk – Drehregler lang = ganz zurück in die Hauptansicht, doppelt = eine Ebene (0.2.1.233)."""
from __future__ import annotations

import pytest

from carendmr.digifunk import window as window_module
from carendmr.digifunk.dialogs import ChoiceDialog
from carendmr.digifunk.panel import KNOB, PanelEvent
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401
from tests.test_digifunk_zurueck_021227 import FakeMenu


def show_modal(qt, dialog):
    dialog.setModal(True)
    dialog.show()
    qt.processEvents()
    if qt.activeModalWidget() is not dialog:
        pytest.skip("Qt-Plattform meldet kein modales Fenster")


def test_long_closes_every_level(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("keys")
    show_modal(qt, page)
    choice = ChoiceDialog(page, "de", "Funktion", [("mute", "stumm"), ("menu", "Menü")])
    show_modal(qt, choice)
    window.handle_panel_event(PanelEvent("knob", KNOB, "long"))
    qt.processEvents()
    assert not choice.isVisible() and not page.isVisible()
    assert qt.activeModalWidget() is None
    assert window._go_home
    window.close()


def test_double_goes_back_one_level_only(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("keys")
    show_modal(qt, page)
    choice = ChoiceDialog(page, "de", "Funktion", [("mute", "stumm")])
    show_modal(qt, choice)
    window.handle_panel_event(PanelEvent("knob", KNOB, "double"))
    qt.processEvents()
    assert not choice.isVisible() and page.isVisible()
    assert not window._go_home
    page.reject()
    window.close()


def test_long_in_slider_editing_goes_home_value_kept(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("audio")
    show_modal(qt, page)
    page.volume_bar.setFocus()
    page.volume_bar.knob_press()
    window.handle_panel_event(PanelEvent("rotate", steps=1))
    value = backend.volume()
    window.handle_panel_event(PanelEvent("knob", KNOB, "long"))
    qt.processEvents()
    assert not page.isVisible()
    assert backend.volume() == value                 # eingestellter Wert bleibt
    window.close()


def test_menu_not_reopened_after_long(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    FakeMenu.script = ["system", "audio"]
    FakeMenu.focus_seen = []
    monkeypatch.setattr(window_module, "MenuDialog", FakeMenu)

    def page_left_by_long(key):
        window.go_home()
        return True                                   # Seite meldet „Zurück“

    monkeypatch.setattr(window, "open_page", page_left_by_long)
    window.open_menu()
    assert FakeMenu.focus_seen == ["favorites"]       # Menü nicht erneut geöffnet
    FakeMenu.script = ["system", "close"]             # nächstes Öffnen funktioniert normal
    FakeMenu.focus_seen = []
    monkeypatch.setattr(window, "open_page", lambda key: True)
    window.open_menu()
    assert FakeMenu.focus_seen == ["favorites", "system"]
    window.close()


def test_long_in_main_view_still_opens_menu(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    opened = []
    monkeypatch.setattr(window, "open_menu", lambda: opened.append(True))
    window.handle_panel_event(PanelEvent("knob", KNOB, "long"))
    assert opened == [True]
    window.close()


def test_long_unwinds_real_nested_menu(qt, tmp_path):  # noqa: F811
    """Echt geschachtelt: Menü → Einstellungen (0.2.1.277) → Tasten belegen → Auswahl, dann lang."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    seen = []

    def step_menu():
        menu = QApplication.activeModalWidget()
        seen.append(type(menu).__name__)
        if menu is None:
            return
        menu.buttons["settings"].click()             # zweite Kachelseite öffnen

    def step_settings():
        menu = QApplication.activeModalWidget()
        seen.append(type(menu).__name__)
        if menu is None:
            return
        menu.buttons["keys"].click()                 # Seite öffnen

    def step_page():
        page = QApplication.activeModalWidget()
        seen.append(type(page).__name__)
        if page is None:
            return
        page.slot_buttons[("R1", "short")].click()   # Auswahlliste öffnen

    def step_choice():
        seen.append(type(QApplication.activeModalWidget()).__name__)
        window.handle_panel_event(PanelEvent("knob", KNOB, "long"))

    def emergency():
        while QApplication.activeModalWidget() is not None:
            QApplication.activeModalWidget().reject()

    QTimer.singleShot(100, step_menu)
    QTimer.singleShot(250, step_settings)
    QTimer.singleShot(450, step_page)
    QTimer.singleShot(650, step_choice)
    QTimer.singleShot(3000, emergency)
    window.open_menu()                               # kehrt erst nach „lang“ zurück
    if "NoneType" in seen:
        pytest.skip("Qt-Plattform meldet kein modales Fenster")
    assert seen == ["MenuDialog", "MenuDialog", "KeysPage", "ChoiceDialog"]
    assert QApplication.activeModalWidget() is None
    window.close()
