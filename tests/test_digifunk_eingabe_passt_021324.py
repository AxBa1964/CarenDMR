"""0.2.1.324: Pi 12.12. – beim QRZ-Schlüssel lagen „OK“/„Abbrechen“ unter dem Bildrand (636 > 600 px)."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QPushButton

from carendmr.digifunk.dialogs import TextDialog
from carendmr.digifunk.i18n import TEXTS, tr
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

DISPLAY_HEIGHT = 600


def test_qrz_key_dialog_shows_ok_on_600_pixel(qt):  # noqa: F811
    dialog = TextDialog(None, "de", tr("log.qrz_key_title", "de"), secret=True, hint=tr("log.qrz_key_hint", "de"))
    dialog.resize(1024, DISPLAY_HEIGHT)
    dialog.show()
    QApplication.processEvents()
    assert dialog.height() <= DISPLAY_HEIGHT
    ok = next(b for b in dialog.findChildren(QPushButton) if b.text().endswith(tr("ok", "de")))
    bottom = ok.mapTo(dialog, ok.rect().bottomLeft()).y()
    assert bottom < DISPLAY_HEIGHT
    dialog.close()


def test_every_hint_fits(qt):  # noqa: F811
    for key, text in TEXTS.items():
        if key.endswith("_hint"):
            dialog = TextDialog(None, "de", "Titel", secret=True, hint=text["de"])
            dialog.resize(1024, DISPLAY_HEIGHT)
            assert dialog.minimumSizeHint().height() <= DISPLAY_HEIGHT - 10, key


def test_text_dialog_fullscreen_like_parent(qt):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog

    page = QDialog()
    page.setWindowState(Qt.WindowState.WindowFullScreen)
    dialog = TextDialog(page, "de", "Schlüssel", secret=True)
    assert dialog.windowState() & Qt.WindowState.WindowFullScreen
    normal = QDialog()
    plain = TextDialog(normal, "de", "Schlüssel")
    assert not plain.windowState() & Qt.WindowState.WindowFullScreen
