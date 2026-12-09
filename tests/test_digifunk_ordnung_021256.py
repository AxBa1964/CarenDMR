"""DigiFunk – Knopf-Blöcke linksbündig, System nach Gruppen, Verlauf als Block (0.2.1.256)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QPushButton  # noqa: E402

from carendmr.digifunk import look  # noqa: E402
from carendmr.digifunk.dialogs import Page  # noqa: E402
from carendmr.digifunk.i18n import tr  # noqa: E402
from carendmr.digifunk.radio import Heard  # noqa: E402
from carendmr.digifunk.window import HISTORY_ROWS, RECENT_ROWS  # noqa: E402


@pytest.fixture()
def qt():
    return QApplication.instance() or QApplication([])


def test_page_body_is_left_block_footer_stays_center(qt):
    page = Page(None, "de", "Demo")
    block = QPushButton(tr("sys.info"))
    minus = QPushButton("−")
    fav = QPushButton(tr("fav.hotlist", n=1))
    for button in (block, minus, fav):
        page.body.addWidget(button)
    page.show()
    assert page.body_widget.objectName() == "body" and page.body_widget.isAncestorOf(block)
    assert block.property("center") is None                  # linksbündig im Block
    assert minus.property("center") is True and fav.property("center") is True
    assert not page.body_widget.isAncestorOf(page.back_button)   # Fußzeile mittig
    page.close()


def test_system_page_groups_and_power_bar(qt, tmp_path):
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    updates = window.build_page("updates")                   # 0.2.1.277: eigene Kachel, ohne Beenden-Leiste
    assert [label.text() for label in updates.findChildren(QLabel, "section")] == [
        tr("sys.group.info"), tr("sys.group.updates")]
    assert updates.findChild(QFrame, "powerbar").isHidden()
    updates.close()
    page = window.build_page("system")
    sections = [label.text() for label in page.findChildren(QLabel, "section")]
    assert sections == [tr("sys.group.backup"), tr("sys.group.start")]
    bar = page.findChild(QFrame, "powerbar")
    texts = [b.text() for b in bar.findChildren(QPushButton)]
    assert texts == [tr("sys.restart_app"), tr("quit"), tr("sys.reboot"), tr("sys.shutdown")]
    assert not page.body_widget.isAncestorOf(bar)            # immer sichtbar, nicht im Scrollbereich
    page.show()
    roles = [b.property("role") for b in bar.findChildren(QPushButton)]
    assert roles == [None, "danger", "danger", "danger"]
    page.close()
    window.close()


def _many_heard(self, count):
    names = [("TB1TUC", "Mustafa", "TEKIRDAG"), ("KZ4DE", "Eric", "Fort Lauderdale"),
             ("AD5IA", "James", "San Jose"), ("DB0XYZ", "Relais", ""), ("DF2QQ", "Petra", "")]
    return tuple(Heard(c, n, city, seconds=60.0 * i) for i, (c, n, city) in enumerate(names[:count]))


@pytest.mark.parametrize("font", ["", "DejaVu Sans"])
def test_main_view_fits_600_with_long_texts(qt, tmp_path, monkeypatch, font):
    """Pi 06.12.: mit 5 Stationen und langer Empfangszeile war unten PTT/STUMM abgeschnitten."""
    from tests.test_digifunk_core import FakeBackend
    from tests.test_digifunk_window import make_window

    monkeypatch.setattr(FakeBackend, "recent", _many_heard)
    old = qt.font()
    if font:
        qt.setFont(QFont(font))
    try:
        window, _backend, _settings = make_window(tmp_path)
        window.show()
        window.refresh()
        window.call_label.setText("▶ 9H5JO  Joe · Ghajn Tuta Street  Kercem  Gozo · Malta   0:00")
        window.station_label.setText("noch nicht gearbeitet · Entfernung/Richtung: QRZ.com-Abfrage "
                                     "unter Logbuch → Einstellungen")
        hint = window.centralWidget().minimumSizeHint()
        assert hint.height() <= 600 and hint.width() <= 1024, hint
        # 0.2.1.308: 3 Zeilen sichtbar, Verlauf bis HISTORY_ROWS per Wischen
        assert RECENT_ROWS == 3 and len(window.recent_rows) == HISTORY_ROWS
        assert window.recent_rows[2][0].text().startswith("AD5IA")
        assert window.recent_rows[0][1].text()                   # Alter rechts
        assert window.findChild(QFrame, "history") is not None
        window.close()
    finally:
        qt.setFont(old)


def test_empty_history_says_nobody(qt, tmp_path, monkeypatch):
    from tests.test_digifunk_core import FakeBackend
    from tests.test_digifunk_window import make_window

    monkeypatch.setattr(FakeBackend, "recent", lambda self, count: ())
    window, _backend, _settings = make_window(tmp_path)
    window.refresh()
    assert tr("nobody_heard") in window.recent_label.text()
    assert all(not name.text() for name, _age in window.recent_rows)
    window.close()


def test_toggle_keeps_function_icon_and_switch(qt):
    button = QPushButton(tr("set.wake_on"))
    button.setCheckable(True)
    button.setChecked(True)
    look.style_button(button, "de")
    assert not button.icon().isNull()
    assert look.switch_label(button).property("state") == "switch_on"
