"""0.2.1.317: Logbuch mit Reitern, große QSO-Rückfrage (QRZ.com/ADIF je QSO), Sperrliste, Rückruf-Text."""
from __future__ import annotations

from carendmr.digifunk.i18n import tr
from carendmr.digifunk.logbook import LoggedQso, parse_adif_records
from tests.test_digifunk_logbuch_021240 import FakeQrz, heard, make_logbook, window_with_logbook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_journal_und_haken(tmp_path):
    book, history = make_logbook(tmp_path, qrz=FakeQrz())
    book.set_qrz_key("KEY")
    heard(history)
    summary = book.stations()[0]
    result = book.log_qso(summary, adif=False, qrz=True)          # nur QRZ.com
    assert not book.adif_path.exists() and result.adif_file is None and result.qrz_started
    qsos = book.logged_qsos()
    assert len(qsos) == 1 and qsos[0].callsign == "DO4ADK" and not qsos[0].adif and qsos[0].qrz
    assert book.entry_qrz_logid(qsos[0]) == "4711"
    book.log_qso(summary, adif=True, qrz=False)                   # nur ADIF
    assert book.adif_path.exists() and len(book.qrz.calls) == 1
    assert len(book.logged_qsos()) == 2


def test_qrz_vorgabe_aus_einstellungen(tmp_path):
    book, history = make_logbook(tmp_path, qrz=FakeQrz())
    heard(history)
    book.log_qso(book.stations()[0])                              # ohne Schlüssel: kein QRZ
    assert book.qrz.calls == []
    book.set_qrz_key("KEY")
    book.set_qrz_enabled(False)
    book.log_qso(book.stations()[0], qrz=True)                    # Haken gesetzt: trotzdem senden
    assert len(book.qrz.calls) == 1


def test_alte_qsos_aus_der_adif_datei(tmp_path):
    book, _history = make_logbook(tmp_path)
    book.adif_path.parent.mkdir(parents=True, exist_ok=True)
    book.adif_path.write_text(
        "DigiFunk QSOs (CarenDMR)\n<ADIF_VER:5>3.1.4<EOH>\n"
        "<CALL:5>DK5AC<QSO_DATE:8>20261210<TIME_ON:6>184200<NAME:4>Karl"
        "<COMMENT:32>CarenDMR BrandMeister TG 262 TS2<EOR>\n", encoding="utf-8")
    qsos = book.logged_qsos()
    assert qsos == (LoggedQso("DK5AC", "2026-12-10T18:42:00+00:00", 0, "Karl", "", "", 262, 2, True, False),)
    assert parse_adif_records("<call:3>ABC<eor>") == [{"CALL": "ABC"}]


def test_reiter_und_sperrliste(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    from carendmr.digifunk.blocklist import Blocklist

    window, book, history = window_with_logbook(tmp_path)
    heard(history)
    page = pages.LogbookPage(window, "de", book, radio=window.radio, blocklist=Blocklist(tmp_path))
    assert page.heard_tab.isChecked() and not page.log_tab.isChecked()
    assert not page.log_button.isHidden() and page.qrz_button.isHidden()
    assert not page.blocklist_button.isHidden()
    page.show_tab("log")
    assert page.log_tab.isChecked() and page.log_button.isHidden() and page.call_button.isHidden()
    assert page.list_buttons == [] and page.qrz_button.isEnabled() is False
    opened = []
    monkeypatch.setattr(pages.BlocklistPage, "exec", lambda self: opened.append(True) or 0)
    page.open_blocklist()
    assert opened and page.mode == "log"
    page.reject()


def test_grosse_rueckfrage(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.dialogs import StationDialog
    from carendmr.digifunk.pages import station_lines

    book, history = make_logbook(tmp_path)
    lines = station_lines(book, "de", "DK5AC", 0, name="Karl", country="Germany", talkgroup=262, when="11.12.2026  18:42")
    assert lines == ["DK5AC   Karl, Germany", "TG 262   ·   11.12.2026  18:42"]
    dialog = StationDialog(None, "de", "QSO loggen?", lines, qrz=False, adif=True)
    assert dialog.use_adif and not dialog.use_qrz
    assert dialog.qrz_button.text() == "☐ QRZ.com" and dialog.adif_button.text() == "☑ ADIF-Datei"
    dialog.qrz_button.click()
    dialog.adif_button.click()
    assert dialog.use_qrz and not dialog.use_adif and dialog.qrz_button.text() == "☑ QRZ.com"
    plain = StationDialog(None, "de", "Zu den Funkfreunden?", lines)
    assert plain.qrz_button.isHidden() and not plain.use_qrz


def test_taste_qso_loggen_mit_haken(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, book, history = window_with_logbook(tmp_path)
    heard(history)
    monkeypatch.setattr(pages, "ask_log_qso", lambda *a: (False, False))
    window.log_last_qso()
    assert "QSO mit DO4ADK geloggt." in window.message_label.text()
    assert not book.adif_path.exists() and len(book.logged_qsos()) == 1
    monkeypatch.setattr(pages, "ask_log_qso", lambda *a: None)
    heard(history, 2621235, "DL2XX")
    window.log_last_qso()
    assert len(book.logged_qsos()) == 1


def test_rueckruf_text_verstaendlich():
    text = tr("cb.confirm", "de", station="DO4ADK")
    assert text.startswith("Privatruf an DO4ADK vorbereiten?") and "PTT drücken = rufen" in text


def test_reiter_flaeche_0_2_1_319(qt, tmp_path):  # noqa: F811
    """0.2.1.319: echte Reiter, Knöpfe in der Reiter-Fläche, Sperrliste/Einstellungen unten."""
    from carendmr.digifunk import pages
    from carendmr.digifunk.blocklist import Blocklist

    window, book, history = window_with_logbook(tmp_path)
    heard(history)
    page = pages.LogbookPage(window, "de", book, radio=window.radio, blocklist=Blocklist(tmp_path))
    assert page.heard_tab.objectName() == "tab" and page.tab_panel.objectName() == "tabpanel"
    assert page.log_button.parent() is page.heard_side and page.qrz_button.parent() is page.log_side
    assert page.footer.indexOf(page.blocklist_button) >= 0 and page.footer.indexOf(page.settings_button) >= 0
    assert not page.heard_side.isHidden() and page.log_side.isHidden()
    page.show_tab("log")
    assert page.heard_side.isHidden() and not page.log_side.isHidden()
    assert page.list_buttons == [] or page.list_buttons[0].text().startswith("DO4ADK")
    page.reject()


def test_logbuch_passt_auf_600_pixel(qt, tmp_path):  # noqa: F811
    """0.2.1.320: Pi 12.12. – Fußzeile war unten abgeschnitten; Mindesthöhe deutlich unter 600."""
    from carendmr.digifunk import pages
    from carendmr.digifunk.blocklist import Blocklist

    window, book, history = window_with_logbook(tmp_path)
    heard(history)
    page = pages.LogbookPage(window, "de", book, radio=window.radio, blocklist=Blocklist(tmp_path),
                             callwatch=window.callwatch)
    page.show()
    assert page.minimumSizeHint().height() <= 530
    assert page.back_button.property("compact") == "true"
    page.reject()
