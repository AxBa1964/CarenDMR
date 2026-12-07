"""DigiFunk – „Zurück“ geht immer genau eine Ebene zurück (Fehler 06.12., 0.2.1.227)."""
from __future__ import annotations

from carendmr.digifunk import window as window_module
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


class FakeMenu:
    """Ersetzt das Menü: wählt nacheinander die vorgegebenen Einträge."""

    script: list[str] = []
    focus_seen: list[str] = []

    def __init__(self, _parent, _language, _contacts=None, focus="favorites", status=None,
                 tiles=(), title_key="menu"):
        FakeMenu.focus_seen.append(focus)
        self.choice = ""

    def setStyleSheet(self, _style):
        pass

    def exec(self):
        self.choice = FakeMenu.script.pop(0) if FakeMenu.script else "close"
        return 0


def run_menu(monkeypatch, window, script, page_results):
    FakeMenu.script = list(script)
    FakeMenu.focus_seen = []
    opened = []

    def fake_open_page(key):
        opened.append(key)
        return page_results.pop(0)

    monkeypatch.setattr(window_module, "MenuDialog", FakeMenu)
    monkeypatch.setattr(window, "open_page", fake_open_page)
    window.open_menu()
    return opened


def test_back_from_page_returns_to_menu_with_focus(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    opened = run_menu(monkeypatch, window, ["logbook", "rounds", "close"], [True, True])
    assert opened == ["logbook", "rounds"]
    assert FakeMenu.focus_seen == ["favorites", "logbook", "rounds"]   # Fokus auf dem Eintrag
    window.close()


def test_settings_tiles_are_second_level(qt, tmp_path, monkeypatch):  # noqa: F811
    """0.2.1.277: Einstellungen → Kachelseite; Zurück aus einer Seite → Einstellungen, dann Hauptmenü."""
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    opened = run_menu(monkeypatch, window, ["settings", "system", "sound", "close", "close"], [True, True])
    assert opened == ["system", "sound"]
    assert FakeMenu.focus_seen == ["favorites", "sound", "system", "sound", "settings"]
    opened = run_menu(monkeypatch, window, ["settings", "keys"], [False])      # Seite schließt ab
    assert opened == ["keys"] and FakeMenu.focus_seen == ["favorites", "sound"]
    window.close()


def test_page_finished_goes_to_main_view(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    opened = run_menu(monkeypatch, window, ["favorites", "audio"], [False])   # Favorit gewählt
    assert opened == ["favorites"]
    assert FakeMenu.focus_seen == ["favorites"]
    window.close()


def test_closing_window_from_page_does_not_reopen_menu(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)

    def page_closes_window(key):
        window.close()
        return True

    FakeMenu.script = ["logbook", "rounds"]
    FakeMenu.focus_seen = []
    monkeypatch.setattr(window_module, "MenuDialog", FakeMenu)
    monkeypatch.setattr(window, "open_page", page_closes_window)
    window.open_menu()
    assert FakeMenu.focus_seen == ["favorites"]


def test_open_page_reports_back(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)

    class FakePage:
        def __init__(self, result):
            self.result = result

        def show_fullscreen_like(self, _parent):
            pass

        def exec(self):
            return self.result

    from PySide6.QtWidgets import QDialog

    monkeypatch.setattr(window, "build_page", lambda key: FakePage(QDialog.DialogCode.Rejected))
    assert window.open_page("audio") is True
    monkeypatch.setattr(window, "build_page", lambda key: FakePage(QDialog.DialogCode.Accepted))
    assert window.open_page("audio") is False
    monkeypatch.setattr(window, "build_page", lambda key: FakePage(0))   # int wie von Qt
    assert window.open_page("audio") is True
    monkeypatch.setattr(window, "build_page", lambda key: None)
    assert window.open_page("audio") is False
    window.close()


def test_menu_dialog_focus_entry(qt):  # noqa: F811
    menu = window_module.MenuDialog(None, "de", focus="watch")
    assert menu.focusWidget() in (None, menu.buttons["watch"])
    menu.show()
    qt.processEvents()
    assert menu.focusWidget() is menu.buttons["watch"]
    menu.reject()
