"""DigiFunk – Listen nur senkrecht schiebbar, Zeilen so breit wie die Spalte (0.2.1.313).

Pi-Test 11.12.2026: Lange Zeilen (Logbuch, Meine Gruppen) machten die Liste breiter als
die Spalte – seitlich schiebbar, beim Drehen fehlte links das Rufzeichen.
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication, QPushButton, QScrollArea, QVBoxLayout, QWidget  # noqa: E402

from carendmr.digifunk.dialogs import ChoiceDialog, make_scroll  # noqa: E402
from carendmr.digifunk.style import STYLE  # noqa: E402

LONG = "DK5AC  Hans-Joachim Mustermann, Braunschweig-Wolfenbüttel, Niedersachsen, Deutschland"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_long_rows_do_not_widen_the_list(app):
    window = QWidget()
    layout = QVBoxLayout(window)
    window.resize(400, 300)
    area, column = make_scroll(layout)
    for _ in range(12):
        column.addWidget(QPushButton(LONG))
    window.show()
    app.processEvents()
    assert area.widget().width() == area.viewport().width()
    assert area.horizontalScrollBar().maximum() == 0          # nichts seitlich zu schieben
    window.resize(300, 300)                                     # schmaler: passt sich an
    app.processEvents()
    assert area.widget().width() == area.viewport().width()
    window.close()


def test_focus_on_long_row_keeps_left_edge(app):
    window = QWidget()
    layout = QVBoxLayout(window)
    window.resize(400, 300)
    area, column = make_scroll(layout)
    buttons = [QPushButton(LONG) for _ in range(12)]
    for button in buttons:
        column.addWidget(button)
    window.show()
    app.processEvents()
    area.ensureWidgetVisible(buttons[-1])                      # wie beim Drehen
    app.processEvents()
    assert area.horizontalScrollBar().value() == 0
    assert area.verticalScrollBar().value() > 0
    window.close()


def test_list_buttons_are_left_aligned():
    assert "QWidget#scrolllist QPushButton { text-align: left;" in STYLE


def test_choice_dialog_is_nearly_full_screen(app):
    dialog = ChoiceDialog(None, "de", "Funktion wählen", [(str(i), f"Funktion {i}") for i in range(40)])
    assert dialog.width() >= 1000 and dialog.height() >= 560
    area = dialog.findChildren(QScrollArea)[0]
    dialog.show()
    app.processEvents()
    assert area.horizontalScrollBar().maximum() == 0
    dialog.close()
