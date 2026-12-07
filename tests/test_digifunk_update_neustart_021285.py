"""DigiFunk – nach dem Update gleich neu starten (Wunsch Pi 07.12.2026, 0.2.1.285)."""
from __future__ import annotations

from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def install(window, monkeypatch, answer):
    from carendmr.digifunk import pages

    asked = []
    monkeypatch.setattr(pages.ConfirmDialog, "ask",
                        classmethod(lambda cls, parent, lang, question: asked.append(question) or answer))
    page = window.build_page("updates")
    assert not page.update_restart_button.isVisible()
    page.check_update()
    page.poll()
    page.install_update()
    page.poll()
    return page, asked


def test_yes_restarts_right_away(qt, tmp_path, monkeypatch):  # noqa: F811
    restarted = []
    window, _backend, _radio = make_window(tmp_path)
    window._restart = lambda: restarted.append(True)
    page, asked = install(window, monkeypatch, True)
    assert asked == ["Update installiert. DigiFunk jetzt neu starten?"]
    assert restarted == [True]
    window.close()


def test_no_keeps_restart_button_on_updates_page(qt, tmp_path, monkeypatch):  # noqa: F811
    restarted = []
    window, _backend, _radio = make_window(tmp_path)
    window._restart = lambda: restarted.append(True)
    page, asked = install(window, monkeypatch, False)
    page.show()
    qt.processEvents()
    assert restarted == [] and page.update_restart_button.isVisible()
    assert page.update_restart_button.text() == "DigiFunk neu starten"
    assert "Bitte DigiFunk neu starten." in page.message_label.text()
    from carendmr.digifunk import pages

    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.update_restart_button.click()
    assert restarted == [True]
    window.close()
