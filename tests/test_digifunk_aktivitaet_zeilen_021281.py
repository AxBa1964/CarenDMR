"""DigiFunk – Seite Aktivität: Zeilen zweizeilig, nie breiter als die Liste (Pi-Foto 07.12.2026, 0.2.1.281)."""
from __future__ import annotations

from PySide6.QtWidgets import QSizePolicy

from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_scanner_021265 import event


def test_rows_wrap_and_stay_inside_list(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    window.update_board_talkgroups(force=True)
    window.board.on_activity(event(91, call="2358202"))
    window.board.on_activity(event(91, call="2358202", active=False))
    page = window.activity_page(window)
    page.resize(1024, 600)
    page.show()
    qt.processEvents()
    first = page.list_buttons[0]
    assert first.text().startswith("TG 91 World\nruhig · zuletzt 2358202 ")
    assert first.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Ignored
    for button in page.list_buttons:
        assert button.geometry().right() <= page.list_area.viewport().width()
    assert page.height() <= 600
    page.reject()
    window.close()
