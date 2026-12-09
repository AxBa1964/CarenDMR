"""0.2.1.309: DigiFunk – Schlüssel/Passwort im Eingabefenster einblenden (Wunsch 09.12.2026)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QLineEdit  # noqa: E402

from carendmr.digifunk.dialogs import TextDialog  # noqa: E402
from carendmr.digifunk.i18n import tr  # noqa: E402


@pytest.fixture()
def qt():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_secret_starts_hidden_and_can_be_shown(qt):
    dialog = TextDialog(None, "de", "QRZ.com-API-Schlüssel", secret=True)
    assert dialog.show_button is not None and dialog.show_button.text() == tr("kbd.show", "de")
    assert dialog.edit.echoMode() == QLineEdit.EchoMode.Password          # zuerst verborgen
    dialog.edit.setText("ABCD-1234")
    dialog.show_button.click()
    assert dialog.edit.echoMode() == QLineEdit.EchoMode.Normal            # Klartext
    dialog.show_button.click()
    assert dialog.edit.echoMode() == QLineEdit.EchoMode.Password
    assert dialog.text == "ABCD-1234"
    dialog.reject()


def test_plain_text_has_no_show_button(qt):
    dialog = TextDialog(None, "de", "Adresse")
    assert dialog.show_button is None
    assert dialog.edit.echoMode() == QLineEdit.EchoMode.Normal
    dialog.reject()


def test_qrz_and_web_passwords_use_secret_dialog():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "pages.py").read_text(encoding="utf-8")
    for key in ("log.qrz_key_title", "sta.qrz_password_title"):
        start = source.index(key)
        assert "secret=True" in source[start:start + 200], key
    assert "secret=True, hint=tr(\"web.password_hint\"" in source
