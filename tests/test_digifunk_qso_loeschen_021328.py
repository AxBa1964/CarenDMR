"""0.2.1.328: QSO löschen (Reiter Logbuch, ADIF, QRZ.com) und QRZ-Abo-Stand in den Einstellungen."""
from __future__ import annotations

import io

from carendmr.digifunk import logbook as logbook_module
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.station_info import parse_subscription, subscription_text
from tests.test_digifunk_logbuch_021240 import FakeQrz, heard, make_logbook, window_with_logbook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class _Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_loeschen_journal_adif_und_gearbeitet(tmp_path):
    book, history = make_logbook(tmp_path)
    heard(history)
    heard(history, source_id=2625555, callsign="DK5AC")
    stations = {s.callsign: s for s in book.stations()}
    book.log_qso(stations["DO4ADK"], adif=True, qrz=False)
    book.log_qso(stations["DK5AC"], adif=True, qrz=False)
    assert history.is_worked(2621234)
    entry = next(e for e in book.logged_qsos() if e.callsign == "DO4ADK")
    assert book.delete_qso(entry) is False
    assert [e.callsign for e in book.logged_qsos()] == ["DK5AC"]
    text = book.adif_path.read_text(encoding="utf-8")
    assert "DO4ADK" not in text and "DK5AC" in text and "<EOH>" in text.upper()
    assert not history.is_worked(2621234) and history.is_worked(2625555)


def test_loeschen_bei_qrz(tmp_path, monkeypatch):
    book, history = make_logbook(tmp_path, qrz=FakeQrz())
    book.set_qrz_key("KEY")
    heard(history)
    book.log_qso(book.stations()[0], adif=False, qrz=True)
    entry = book.logged_qsos()[0]
    sent = []

    def fake_urlopen(request, timeout=0):
        sent.append(request.data.decode())
        return _Answer(b"RESULT=OK&COUNT=1")

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert book.delete_qso(entry, qrz=True) is True
    assert "ACTION=DELETE" in sent[0] and "LOGIDS=4711" in sent[0]
    name, result, error = book.job.take_result()
    assert (name, result, error) == ("qrz_delete", "DO4ADK:4711", "")
    assert book.logged_qsos() == ()


def test_qrz_fehler_und_ohne_logid(tmp_path, monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda request, timeout=0: _Answer(b"RESULT=FAIL&REASON=not found"))
    try:
        logbook_module.delete_qrz_logids("KEY", ["1"])
    except logbook_module.LogbookError as error:
        assert "not found" in str(error)
    else:
        raise AssertionError("Fehler erwartet")
    monkeypatch.setattr("urllib.request.urlopen", lambda request, timeout=0: _Answer(b"RESULT=AUTH"))
    try:
        logbook_module.delete_qrz_logids("KEY", ["1"])
    except logbook_module.LogbookError as error:
        assert "Berechtigung" in str(error)
    book, history = make_logbook(tmp_path)
    heard(history)
    book.log_qso(book.stations()[0], adif=True, qrz=False)
    try:
        book.delete_qso(book.logged_qsos()[0], qrz=True)
    except logbook_module.LogbookError:
        pass
    else:
        raise AssertionError("ohne LOGID kein QRZ-Löschen")
    assert len(book.logged_qsos()) == 1          # nichts gelöscht


def test_abo_stand():
    xml = (b'<?xml version="1.0"?><QRZDatabase xmlns="http://xmldata.qrz.com"><Session>'
           b'<Key>x</Key><SubExp>Wed Jan 13 12:34:03 2027</SubExp></Session></QRZDatabase>')
    assert parse_subscription(xml) == "Wed Jan 13 12:34:03 2027"
    assert subscription_text("Wed Jan 13 12:34:03 2027", "de") == "XML-Abo bis 13.01.2027"
    assert subscription_text("non-subscriber", "de") == tr("sta.qrz_no_sub", "de")
    assert subscription_text(None, "de") == tr("sta.qrz_sub_checking", "de")
    assert subscription_text("", "de") == "" and parse_subscription(b"kaputt") == ""


def test_seite_loeschen_und_hoehe(qt, tmp_path, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QApplication

    from carendmr.digifunk import dialogs, pages
    from carendmr.digifunk.blocklist import Blocklist

    window, book, history = window_with_logbook(tmp_path)
    for index in range(12):
        heard(history, source_id=2621000 + index, callsign=f"DL{index}ABC")
    book.log_qso(book.stations()[0], adif=True, qrz=False)
    page = pages.LogbookPage(window, "de", book, radio=window.radio, blocklist=Blocklist(tmp_path),
                             callwatch=window.callwatch)
    page.resize(1024, 600)
    page.show()
    for tab in ("log", "heard", "log"):
        page.show_tab(tab)
        QApplication.processEvents()
        assert page.back_button.mapTo(page, page.back_button.rect().bottomLeft()).y() < 600, tab
    assert not page.delete_button.isHidden()
    page.list_buttons[0].click()
    assert page.delete_button.isEnabled()
    monkeypatch.setattr(dialogs.StationDialog, "ask", lambda self: True)
    page.delete_qso()
    assert book.logged_qsos() == ()
    page.reject()
