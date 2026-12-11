"""DigiFunk – Logbuch: QSO loggen als ADIF-Datei, per UDP und an QRZ.com (0.2.1.240)."""
from __future__ import annotations

import json
import socket

import pytest

from carendmr.adif_udp import AdifUdpConfig
from carendmr.application.qso_history_service import QsoHistoryService
from carendmr.digifunk.logbook import (
    DigiLogbook,
    LogbookError,
    is_callsign,
    parse_host_port,
)
from carendmr.domain import CurrentCall
from carendmr.domain.radio_contact import RadioContact
from carendmr.qrz.logbook import QrzLogbookConfig, QrzLogResult
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class FakeQrz:
    def __init__(self, fail: str = ""):
        self.calls = []
        self.fail = fail

    def insert_dmr_qso(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            from carendmr.qrz.logbook import QrzLogbookError

            raise QrzLogbookError(self.fail)
        return QrzLogResult(logid="4711")


def heard(history, source_id=2621234, callsign="DO4ADK", tg=262):
    contact = RadioContact(source_id, callsign, "Anna", "", "Kiel", "SH", "Germany") if callsign else None
    history.add_completed_call(CurrentCall(source_id, tg, 2, 1, 12.0, contact))


def make_logbook(tmp_path, qrz=None, own="DK7EE"):
    history = QsoHistoryService(tmp_path)
    book = DigiLogbook(tmp_path, history, station_callsign=lambda: own,
                       qrz=None, run_async=lambda job: job())
    if qrz is not None:
        book.qrz = qrz
    return book, history


def test_helpers():
    assert is_callsign("DO4ADK") and not is_callsign("2621234") and not is_callsign("")
    assert parse_host_port("192.168.1.20:2333") == ("192.168.1.20", 2333)
    assert parse_host_port("logpc") == ("logpc", 2237)
    for bad in ("", ":2237", "pc:0", "pc:x", "a b:1"):
        with pytest.raises(LogbookError):
            parse_host_port(bad)


def test_log_writes_adif_file_and_marks_worked(tmp_path):
    book, history = make_logbook(tmp_path)
    heard(history)
    heard(history, 2622222, "DL1ABC", 91)
    stations = book.stations()
    assert [s.callsign for s in stations] == ["DL1ABC", "DO4ADK"]
    result = book.log_qso(stations[1])
    assert result.callsign == "DO4ADK" and not result.udp and not result.qrz_started
    assert history.is_worked(2621234) and not history.is_worked(2622222)
    text = book.adif_path.read_text(encoding="utf-8")
    assert text.count("<EOH>") == 1 and "<CALL:6>DO4ADK" in text and "<STATION_CALLSIGN:5>DK7EE" in text
    assert "<SUBMODE:3>DMR" in text and "TG 262 TS2" in text
    book.log_qso(book.stations()[0])
    text = book.adif_path.read_text(encoding="utf-8")
    assert text.count("<EOH>") == 1 and text.count("<EOR>") == 2   # Kopf nur einmal


def test_log_refuses_without_callsigns(tmp_path):
    book, history = make_logbook(tmp_path)
    heard(history, 2629999, "")
    with pytest.raises(LogbookError, match="Rufzeichen"):
        book.log_qso(book.stations()[0])
    heard(history)
    book_no_own, _ = make_logbook(tmp_path, own="")
    with pytest.raises(LogbookError, match="Eigenes Rufzeichen"):
        book_no_own.log_qso(book_no_own.stations()[0])
    assert not book.adif_path.exists()


def test_log_sends_udp_when_enabled(tmp_path):
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver.bind(("127.0.0.1", 0))
    receiver.settimeout(2.0)
    try:
        book, history = make_logbook(tmp_path)
        heard(history)
        book.set_udp_target(f"127.0.0.1:{receiver.getsockname()[1]}")
        book.set_udp_enabled(True)
        result = book.log_qso(book.stations()[0])
        assert result.udp_ok and result.udp.startswith("127.0.0.1:")
        packet, _ = receiver.recvfrom(65535)
        assert b"<CALL:6>DO4ADK" in packet
    finally:
        receiver.close()
    saved = json.loads((tmp_path / "config" / "adif_udp.local.json").read_text())
    assert saved["enabled"] is True                   # gleiche Datei wie beim Desktop


def test_log_sends_qrz_in_background_and_records_logid(tmp_path):
    qrz = FakeQrz()
    book, history = make_logbook(tmp_path, qrz=qrz)
    with pytest.raises(LogbookError):
        book.set_qrz_enabled(True)                    # ohne Schlüssel nicht einschaltbar
    book.set_qrz_key("ABCD-1234")
    assert book.qrz_ready()
    heard(history)
    result = book.log_qso(book.stations()[0])
    assert result.qrz_started
    assert qrz.calls[0]["callsign"] == "DO4ADK" and qrz.calls[0]["station_callsign"] == "DK7EE"
    assert book.take_result() == ("qrz", "DO4ADK:4711", "")
    assert book.qrz_logid(book.stations()[0]) == "4711"
    with pytest.raises(LogbookError, match="schon"):
        book.send_qrz(book.stations()[0])             # nicht doppelt
    book.set_qrz_enabled(False)
    assert not book.qrz_ready() and book.qrz_has_key()


def test_send_qrz_later_after_failure(tmp_path):
    qrz = FakeQrz(fail="Duplicate")
    book, history = make_logbook(tmp_path, qrz=qrz)
    heard(history)
    with pytest.raises(LogbookError, match="Erst das QSO"):
        book.send_qrz(book.stations()[0])
    book.log_qso(book.stations()[0])                  # QRZ noch aus
    book.set_qrz_key("KEY")
    assert book.send_qrz(book.stations()[0])
    name, _result, error = book.take_result()
    assert name == "qrz" and "Duplicate" in error
    assert book.qrz_logid(book.stations()[0]) == ""


def test_key_is_saved_only_in_local_file(tmp_path):
    book, _ = make_logbook(tmp_path)
    with pytest.raises(LogbookError):
        book.set_qrz_key("mit leer")
    book.set_qrz_key("  SECRET  ")
    cfg = QrzLogbookConfig.load(tmp_path / "config" / "qrz_logbook.local.json")
    assert cfg == QrzLogbookConfig(True, "SECRET")


# ------------------------------------------------------------- Oberfläche
def window_with_logbook(tmp_path, qrz=None):
    window, backend, radio = make_window(tmp_path)
    book, history = make_logbook(tmp_path, qrz=qrz)
    backend.logbook = book
    return window, book, history


def test_menu_has_logbook_page(qt, tmp_path):  # noqa: F811
    from PySide6.QtWidgets import QPushButton

    from carendmr.digifunk.window import MENU_PAGES, MenuDialog

    assert "logbook" in MENU_PAGES
    texts = [b.text() for b in MenuDialog(None, "de").buttons.values()]
    assert "Logbuch" in texts
    window, _backend, _radio = make_window(tmp_path)
    assert window.build_page("logbook") is None        # ohne Funkkern: „kommt später“


def test_logbook_page_logs_selected_station(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, book, history = window_with_logbook(tmp_path, qrz=FakeQrz())
    heard(history)
    page = window.build_page("logbook")
    assert len(page.list_buttons) == 1 and "DO4ADK   Anna" in page.list_buttons[0].text()
    assert page.targets_label.text() == "Ziele: ADIF-Datei"
    assert page.qrz_button.isHidden()                      # 0.2.1.317: nur im Reiter „Logbuch“
    monkeypatch.setattr(pages, "ask_log_qso", lambda *a: (True, False))
    page.log_current()
    assert "QSO mit DO4ADK geloggt." in page.message_label.text()
    assert "QSO " in page.list_buttons[0].text()
    book.set_qrz_key("KEY")
    page.show_tab("log")
    assert "QRZ.com" in page.targets_label.text()
    assert page.log_button.isHidden() and not page.qrz_button.isHidden()
    assert page.list_buttons[0].text().startswith("DO4ADK   Anna · TG 262")
    assert page.qrz_button.isEnabled()
    page.send_qrz()
    page.poll()
    assert "LOGID 4711" in page.message_label.text()
    assert "QRZ ✓" in page.list_buttons[0].text()
    assert not page.qrz_button.isEnabled()
    page.reject()


def test_logbook_page_without_stations_and_cancel(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, book, history = window_with_logbook(tmp_path)
    page = window.build_page("logbook")
    assert page.list_buttons == [] and not page.log_button.isEnabled()
    page.log_current()
    assert "Erst eine Station" in page.message_label.text()
    heard(history)
    page.rebuild()
    monkeypatch.setattr(pages, "ask_log_qso", lambda *a: None)
    page.log_current()
    assert not book.adif_path.exists()


def test_logbook_settings_page(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    _window, book, _history = window_with_logbook(tmp_path)
    page = pages.LogbookSettingsPage(None, "de", book)
    assert page.udp_button.text() == "ADIF per UDP senden: aus"
    assert page.udp_target_button.text() == "UDP-Empfänger: 127.0.0.1:2237"
    assert page.qrz_key_button.text() == "QRZ-Schlüssel eingeben"
    page.toggle_qrz()
    assert "Schlüssel" in page.message_label.text()
    answers = iter(["192.168.1.20:2333", "KEY-1"])
    monkeypatch.setattr(page, "_ask_text", lambda *a, **k: next(answers))
    page.edit_udp_target()
    page.toggle_udp()
    assert book.udp_config() == AdifUdpConfig(True, "192.168.1.20", 2333)
    assert page.udp_button.text() == "ADIF per UDP senden: ein"
    page.edit_qrz_key()
    assert page.qrz_button.text() == "QRZ.com Logbuch: ein"
    assert page.qrz_key_button.text() == "QRZ-Schlüssel ändern (gespeichert)"
    assert "KEY-1" not in page.hint.text()


def test_text_dialog_hides_secret(qt):  # noqa: F811
    from PySide6.QtWidgets import QLineEdit

    from carendmr.digifunk.dialogs import TextDialog

    dialog = TextDialog(None, "de", "Schlüssel", secret=True)
    assert dialog.edit.echoMode() == QLineEdit.EchoMode.Password
    dialog.edit.setText("  abc ")
    assert dialog.text == "abc"


def test_make_logbook_uses_core_history(tmp_path):
    from types import SimpleNamespace

    from carendmr.digifunk.radio import make_logbook as build

    history = QsoHistoryService(tmp_path)
    core = SimpleNamespace(project_root=tmp_path, receive_service=SimpleNamespace(history=history))
    book = build(core)
    assert isinstance(book, DigiLogbook) and book.history is history
    assert build(SimpleNamespace()) is None            # ohne Kern: kein Absturz
