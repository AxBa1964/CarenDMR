"""0.2.1.301: Weiße Desktop-Tastatur kam noch (Funkfreunde) – Feld antwortet „keine Texteingabe“."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QInputMethodQueryEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit  # noqa: E402

IM_ENABLED = Qt.InputMethodQuery.ImEnabled


def _app():
    return QApplication.instance() or QApplication([])


def _asks(widget) -> bool:
    """Die Frage, die Qt unter Wayland vor dem Einblenden der Desktop-Tastatur stellt."""
    event = QInputMethodQueryEvent(IM_ENABLED)
    QApplication.sendEvent(widget, event)
    return bool(event.value(IM_ENABLED))


def test_normales_feld_sagt_ja_unser_feld_nein() -> None:
    _app()
    from carendmr.digifunk.keyboard import TouchLineEdit

    assert _asks(QLineEdit())                           # darum kam die weiße Tastatur
    edit = TouchLineEdit("DK7EE")
    edit.show()
    edit.setFocus()
    assert not _asks(edit)
    for mode in (QLineEdit.EchoMode.Password, QLineEdit.EchoMode.Normal):
        edit.setEchoMode(mode)
        assert not _asks(edit)


def test_textdialog_wie_bei_funkfreunden() -> None:
    _app()
    from carendmr.digifunk.dialogs import TextDialog

    for kwargs in ({"callsign": True}, {"callsign": False}, {"secret": True}, {"clock": True}):
        dialog = TextDialog(None, "de", "Funkfreund", "DK7EE", **kwargs)
        assert not _asks(dialog.edit), kwargs
        dialog.deleteLater()


def test_andere_fragen_unveraendert() -> None:
    _app()
    from carendmr.digifunk.keyboard import TouchLineEdit

    edit = TouchLineEdit("DK7EE")
    assert edit.inputMethodQuery(Qt.InputMethodQuery.ImSurroundingText) == "DK7EE"
