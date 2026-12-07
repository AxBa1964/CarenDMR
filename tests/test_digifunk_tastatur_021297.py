"""0.2.1.297: DigiFunk-Eingabefelder ohne Bildschirmtastatur des Desktops."""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IM = Qt.WidgetAttribute.WA_InputMethodEnabled


def _app():
    return QApplication.instance() or QApplication([])


def test_feld_meldet_keine_texteingabe_an_den_desktop() -> None:
    _app()
    from carendmr.digifunk.keyboard import TouchLineEdit

    plain = QLineEdit()
    assert plain.testAttribute(IM)                      # normales Feld: Desktop-Tastatur käme
    edit = TouchLineEdit("DK7EE")
    assert not edit.testAttribute(IM) and edit.text() == "DK7EE"
    edit.setEchoMode(QLineEdit.EchoMode.Password)       # Qt würde es hier wieder einschalten
    assert not edit.testAttribute(IM)
    edit.setEchoMode(QLineEdit.EchoMode.Normal)
    assert not edit.testAttribute(IM)


def test_tastatur_dialog_und_textdialog_nutzen_das_feld() -> None:
    _app()
    from carendmr.digifunk.keyboard import TextEntryDialog  # noqa: F401 – Dialog mit DigiFunk-Tastatur

    for name in ("carendmr/digifunk/keyboard.py", "carendmr/digifunk/dialogs.py"):
        source = (ROOT / name).read_text(encoding="utf-8")
        assert "TouchLineEdit(" in source
        assert "= QLineEdit(" not in source, name


def test_usb_tastatur_tippt_weiter() -> None:
    _app()
    from PySide6.QtTest import QTest

    from carendmr.digifunk.keyboard import TouchLineEdit

    edit = TouchLineEdit()
    edit.show()
    edit.setFocus()
    QTest.keyClicks(edit, "dk7ee")
    assert edit.text() == "dk7ee"
