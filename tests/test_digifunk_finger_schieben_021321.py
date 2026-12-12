"""0.2.1.321: Listen mit dem Finger schieben – auch wenn der Finger auf einem Knopf beginnt."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from carendmr.digifunk.dialogs import ChoiceDialog
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def _mouse(widget, kind, y, buttons=Qt.MouseButton.LeftButton):
    local = QPointF(20, y)
    glob = QPointF(widget.mapToGlobal(local.toPoint()))
    button = Qt.MouseButton.LeftButton if kind != QEvent.Type.MouseMove else Qt.MouseButton.NoButton
    event = QMouseEvent(kind, local, glob, button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, event)


def test_schieben_auf_knopf_scrollt_ohne_klick(qt):  # noqa: F811
    options = [(str(i), f"Funktion {i}") for i in range(60)]
    dialog = ChoiceDialog(None, "de", "Funktion wählen", options)
    dialog.resize(1000, 580)
    dialog.show()
    QApplication.processEvents()
    area = dialog.buttons["0"].parentWidget().parentWidget().parentWidget()
    bar = area.verticalScrollBar()
    assert bar.maximum() > 0 and bar.value() == 0
    button = dialog.buttons["3"]
    _mouse(button, QEvent.Type.MouseButtonPress, 30)
    _mouse(button, QEvent.Type.MouseMove, 20)          # unter der Schwelle: noch kein Schieben
    assert bar.value() == 0
    _mouse(button, QEvent.Type.MouseMove, -170)        # 200 Pixel nach oben gezogen
    assert bar.value() == 200
    _mouse(button, QEvent.Type.MouseButtonRelease, -170, Qt.MouseButton.NoButton)
    assert dialog.choice == "" and dialog.isVisible()   # kein Klick nach dem Schieben
    dialog.close()


def test_antippen_bleibt_klick(qt):  # noqa: F811
    dialog = ChoiceDialog(None, "de", "Funktion wählen", [("a", "A"), ("b", "B")])
    dialog.show()
    QApplication.processEvents()
    button = dialog.buttons["b"]
    _mouse(button, QEvent.Type.MouseButtonPress, 20)
    _mouse(button, QEvent.Type.MouseMove, 24)
    _mouse(button, QEvent.Type.MouseButtonRelease, 24, Qt.MouseButton.NoButton)
    assert dialog.choice == "b"


def test_auch_nachtraeglich_eingefuegte_knoepfe(qt):  # noqa: F811
    from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

    from carendmr.digifunk.dialogs import make_scroll

    host = QWidget()
    layout = QVBoxLayout(host)
    area, column = make_scroll(layout)
    for i in range(40):
        column.addWidget(QPushButton(f"später {i}"))
    host.resize(600, 300)
    host.show()
    QApplication.processEvents()
    late = column.itemAt(20).widget()
    _mouse(late, QEvent.Type.MouseButtonPress, 30)
    _mouse(late, QEvent.Type.MouseMove, -120)
    assert area.verticalScrollBar().value() == 150
    _mouse(late, QEvent.Type.MouseButtonRelease, -120, Qt.MouseButton.NoButton)
    host.close()


def test_aktuelle_belegung_steht_mittig(qt):  # noqa: F811
    options = [(str(i), f"Funktion {i}") for i in range(60)]
    dialog = ChoiceDialog(None, "de", "Taste DMR · kurz: Funktion wählen", options, current="40",
                          hint="Jetzt belegt mit: Funktion 40")
    dialog.resize(1000, 580)
    dialog.show()
    QApplication.processEvents()
    dialog.center_current()
    area = dialog.area
    button = dialog.buttons["40"]
    top = button.mapTo(area.viewport(), button.rect().topLeft()).y()
    view = area.viewport().height()
    assert area.verticalScrollBar().value() > 0
    assert view // 4 < top < view * 3 // 4                       # ungefähr in der Mitte
    assert dialog.hint_label.text() == "Jetzt belegt mit: Funktion 40"
    assert not dialog.hint_label.isHidden()
    dialog.close()


def test_tasten_belegen_nennt_taste_und_belegung():
    from pathlib import Path

    from carendmr.digifunk import pages
    from carendmr.digifunk.i18n import tr

    assert tr("keys.choose", "de", slot="DMR · kurz") == "Taste DMR · kurz: Funktion wählen"
    assert tr("keys.choose_hint", "de", action="Lauter") == "Jetzt belegt mit: Lauter"
    assert 'hint=tr("keys.choose_hint"' in Path(pages.__file__).read_text(encoding="utf-8")
