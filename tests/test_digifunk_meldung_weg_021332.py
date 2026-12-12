"""0.2.1.332: Meldungen auf den Seiten verschwinden nach einigen Sekunden (Axel 12.12.)."""
from __future__ import annotations

import time

from carendmr.digifunk.dialogs import MESSAGE_SECONDS, MESSAGE_SECONDS_MAX, message_seconds
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_dauer_nach_laenge():
    assert message_seconds("ok") == MESSAGE_SECONDS
    assert message_seconds("x" * 120) == 10.0
    assert message_seconds("x" * 1000) == MESSAGE_SECONDS_MAX


def test_meldung_verschwindet(qt):
    from carendmr.digifunk.dialogs import Page

    page = Page(None, "de", "Test")
    page.show_message("QSO bei QRZ.com gelöscht.", seconds=0.05)
    assert page.message_label.text() == "QSO bei QRZ.com gelöscht."
    end = time.monotonic() + 2.0
    while page.message_label.text() and time.monotonic() < end:
        qt.processEvents()
        time.sleep(0.01)
    assert page.message_label.text() == ""


def test_neue_meldung_verlaengert(qt):
    from carendmr.digifunk.dialogs import Page

    page = Page(None, "de", "Test")
    page.show_message("läuft …", seconds=0.05)
    page.show_message("gesendet", seconds=5)
    end = time.monotonic() + 0.3
    while time.monotonic() < end:
        qt.processEvents()
        time.sleep(0.01)
    assert page.message_label.text() == "gesendet"


def test_qso_modus_meldet_qrz_ergebnis():
    from carendmr.digifunk.qso_mode import QsoPage

    shown = []

    class Book:
        def take_result(self):
            return ("qrz", "DC6PZ:777", "")

    fake = type("P", (), {"logbook": Book(), "language": "de", "show_message": lambda self, text: shown.append(text)})()
    QsoPage.poll_qrz(fake)
    assert shown and "DC6PZ" in shown[0]
