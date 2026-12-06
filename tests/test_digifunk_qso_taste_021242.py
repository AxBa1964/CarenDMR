"""DigiFunk – „QSO loggen“ per Taste und Sprachbefehl (0.2.1.242)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from carendmr.digifunk import voice
from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label
from carendmr.digifunk.logbook import LogbookError
from tests.test_digifunk_logbuch_021240 import FakeQrz, heard, make_logbook, window_with_logbook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_action_is_assignable():
    assert Action.LOG_QSO in ASSIGNABLE_ACTIONS
    assert label(Action.LOG_QSO) == "QSO loggen"


def test_log_last_logs_latest_station_once(tmp_path):
    book, history = make_logbook(tmp_path)
    with pytest.raises(LogbookError, match="niemand"):
        book.log_last()
    heard(history, 2621111, "DL1AAA")
    heard(history)                                     # DO4ADK zuletzt
    result = book.log_last()
    assert result.callsign == "DO4ADK"
    with pytest.raises(LogbookError, match="schon geloggt"):
        book.log_last()                                # kein Doppel in 5 Minuten
    assert book.adif_path.read_text(encoding="utf-8").count("<EOR>") == 1
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    history.set_worked(2621234, False)
    history.mark_worked(2621234)
    import sqlite3
    with sqlite3.connect(history.database_path) as db:
        db.execute("UPDATE qso_history SET worked_at = ? WHERE source_id = 2621234", (old,))
    assert book.log_last().callsign == "DO4ADK"        # nach 10 Minuten wieder erlaubt


def test_voice_parses_log_command():
    for text in ("q s o loggen", "hey digi q s o loggen", "loggen", "ins logbuch"):
        command = voice.parse(text)
        assert command is not None and command.kind == voice.LOG_QSO, text
    assert "loggen" in voice.vocabulary()
    assert "QSO loggen" in voice.help_text("de")


class RadioWithLogbook:
    def __init__(self, book):
        self._book = book

    def logbook(self):
        return self._book


def test_voice_executes_log(tmp_path):
    book, history = make_logbook(tmp_path, qrz=FakeQrz())
    radio = RadioWithLogbook(book)
    command = voice.parse("q s o loggen")
    outcome = voice.execute(command, radio)
    assert outcome.text == "Noch niemand gehört." and not outcome.done
    heard(history)
    outcome = voice.execute(command, radio)
    assert outcome.text == "QSO mit DO4ADK geloggt." and outcome.done
    assert not voice.execute(command, radio).done      # Fehlauslöser: kein zweites QSO
    assert voice.execute(command, RadioWithLogbook(None)).text == "Logbuch nicht verfügbar."


def test_key_logs_after_confirmation(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import window as window_module

    window, book, history = window_with_logbook(tmp_path, qrz=FakeQrz())
    asked = []
    monkeypatch.setattr(window_module.ConfirmDialog, "ask",
                        classmethod(lambda cls, parent, lang, question: asked.append(question) or False))
    window.trigger(Action.LOG_QSO)
    assert "noch niemand gehört" in window.message_label.text()
    heard(history)
    window.trigger(Action.LOG_QSO)
    assert asked == ["Zuletzt gehört: DO4ADK. QSO jetzt loggen?"]
    assert not book.adif_path.exists()                 # Nein → nichts geloggt
    monkeypatch.setattr(window_module.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    window.trigger(Action.LOG_QSO)
    assert "QSO mit DO4ADK geloggt." in window.message_label.text()
    assert history.is_worked(2621234)
    window.close()


def test_main_view_reports_qrz_result(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import window as window_module

    window, book, history = window_with_logbook(tmp_path, qrz=FakeQrz())
    book.set_qrz_key("KEY")
    heard(history)
    monkeypatch.setattr(window_module.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    window.trigger(Action.LOG_QSO)                     # QRZ läuft (hier sofort fertig)
    window.refresh()
    assert "LOGID 4711" in window.message_label.text()
    window.close()


def test_key_without_logbook(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    window.trigger(Action.LOG_QSO)
    assert window.message_label.text() == "Logbuch nicht verfügbar."
    window.close()


def test_text_dialog_has_screen_keyboard(qt):  # noqa: F811
    from carendmr.digifunk.dialogs import TextDialog

    dialog = TextDialog(None, "de", "UDP-Empfänger")
    assert dialog.keyboard.target is dialog.edit
