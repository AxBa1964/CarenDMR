"""0.2.1.318: „Funktion wählen“ & Co. öffnen im Vollbild, wenn die Seite darunter Vollbild ist."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

from carendmr.digifunk.dialogs import ChoiceDialog
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_auswahl_vollbild_wie_die_seite(qt):  # noqa: F811
    page = QDialog()
    page.setWindowState(Qt.WindowState.WindowFullScreen)
    dialog = ChoiceDialog(page, "de", "Funktion wählen", [("a", "A"), ("b", "B")])
    assert dialog.windowState() & Qt.WindowState.WindowFullScreen
    normal = QDialog()
    plain = ChoiceDialog(normal, "de", "Funktion wählen", [("a", "A")])
    assert not plain.windowState() & Qt.WindowState.WindowFullScreen
    assert not ChoiceDialog(None, "de", "x", [("a", "A")]).windowState() & Qt.WindowState.WindowFullScreen
