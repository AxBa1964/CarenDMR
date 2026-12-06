"""DigiFunk – Rückruf: Privatruf / ihre TG, Station wählen oder eingeben (0.2.1.245)."""
from __future__ import annotations

import sqlite3

import pytest

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action
from carendmr.digifunk.callback import CallbackError, contact_text, find_stations
from carendmr.digifunk.radio import Channel
from carendmr.domain.radio_contact import RadioContact
from tests.test_digifunk_core import make_radio
from tests.test_digifunk_logbuch_021240 import heard, window_with_logbook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def contacts_db(tmp_path, rows):
    path = tmp_path / "data" / "contacts.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE contacts (dmr_id INTEGER PRIMARY KEY, callsign TEXT, first_name TEXT,"
                   " last_name TEXT, city TEXT, state TEXT, country TEXT, remarks TEXT)")
        db.executemany("INSERT INTO contacts VALUES (?, ?, ?, '', ?, '', 'Germany', '')", rows)
    return path


# ------------------------------------------------------------ Suche
def test_find_by_callsign_and_id(tmp_path):
    contacts_db(tmp_path, [(262123401, "DO4ADK", "Anna", "Kiel"), (2621234, "DO4ADK", "Anna", "Kiel"),
                           (2627777, "DK7EE", "Axel", "")])
    found = find_stations(tmp_path, " do4adk ")
    assert [c.dmr_id for c in found] == [2621234, 262123401]      # zwei IDs → Auswahl
    assert find_stations(tmp_path, "2627777")[0].callsign == "DK7EE"
    unknown = find_stations(tmp_path, "3101234")                   # unbekannte ID: trotzdem rufbar
    assert unknown == (RadioContact(3101234, ""),)
    assert contact_text(found[0]) == "DO4ADK Anna, Kiel · ID 2621234"
    assert contact_text(unknown[0]) == "ID 3101234"


def test_find_errors(tmp_path):
    with pytest.raises(CallbackError, match="Keine Kontaktdaten"):
        find_stations(tmp_path, "DO4ADK")
    contacts_db(tmp_path, [])
    for text, message in (("", "fehlt"), ("0", "ungültig"), ("HALLO", "ungültig"), ("D#1", "ungültig"),
                          ("DL9ZZZ", "nicht in den Kontaktdaten")):
        with pytest.raises(CallbackError, match=message):
            find_stations(tmp_path, text)


# ------------------------------------------------------------- Funk
def test_private_call_keeps_way_back():
    saved = []
    radio, backend = make_radio(saved=saved)
    radio.select(Channel(262, "Deutschland"))
    channel = radio.call_private(2621234, "DO4ADK", 1)
    assert channel == Channel(2621234, "DO4ADK", 1, "private")
    assert backend.connected[-1] == channel
    assert radio.return_channel == Channel(262, "Deutschland")
    assert [c.talkgroup for _n, c in saved] == [262]              # Rückruf nicht als „letzter Kanal“
    radio.visit_talkgroup(91)                                      # weiterer Wechsel: Rückweg bleibt
    assert radio.return_channel.talkgroup == 262
    assert radio.return_to_previous().talkgroup == 262
    assert backend.connected[-1].talkgroup == 262 and radio.return_channel is None
    assert radio.return_to_previous() is None


def test_normal_selection_drops_way_back():
    radio, _backend = make_radio()
    radio.select(Channel(262))
    radio.call_private(2621234, "DO4ADK")
    radio.select(Channel(91))
    assert radio.return_channel is None


# -------------------------------------------------------- Oberfläche
def test_action_assignable():
    assert Action.CALL_BACK in ASSIGNABLE_ACTIONS


def open_logbook(qt, tmp_path):  # noqa: F811
    window, book, history = window_with_logbook(tmp_path)
    window.radio.select(Channel(262, "Deutschland"))
    heard(history, tg=91)
    page = window.build_page("logbook")
    return window, page


def test_page_private_call_after_confirmation(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, page = open_logbook(qt, tmp_path)
    assert page.call_button.isEnabled()
    assert page.visit_button.text() == "Auf ihre TG 91" and page.visit_button.isEnabled()
    questions = []
    monkeypatch.setattr(pages.ConfirmDialog, "ask",
                        classmethod(lambda cls, parent, lang, q: questions.append(q) or False))
    page.call_current()
    assert window.radio.channel.talkgroup == 262                    # Nein → nichts geändert
    assert "DO4ADK Anna · ID 2621234" in questions[0] and "PTT" in questions[0]
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.call_current()
    assert window.radio.channel == Channel(2621234, "DO4ADK", 2, "private")
    assert "Privatruf DO4ADK" in window.message_label.text()
    assert "Deutschland" in window.message_label.text()
    window.refresh()
    assert window.channel_label.text() == "☎ DO4ADK"
    assert "ID 2621234" in window.mode_label.text() and "zurück: 262 Deutschland" in window.mode_label.text()
    window.trigger(Action.BACK)                                     # Taste „zurück“
    assert window.radio.channel.talkgroup == 262
    assert window.message_label.text() == "Zurück auf 262 Deutschland."
    window.close()


def test_page_visit_talkgroup(qt, tmp_path):  # noqa: F811
    window, page = open_logbook(qt, tmp_path)
    page.visit_current()
    assert window.radio.channel.talkgroup == 91 and window.radio.channel.call_type == "group"
    assert window.radio.return_channel.talkgroup == 262
    page2 = window.build_page("logbook")
    assert not page2.visit_button.isEnabled()                       # schon auf TG 91
    page2.reject()
    window.close()


def test_page_enter_station_with_choice(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    contacts_db(tmp_path, [(2621234, "DO4ADK", "Anna", "Kiel"), (262123401, "DO4ADK", "Anna", "Kiel")])
    window, page = open_logbook(qt, tmp_path)
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    monkeypatch.setattr(page, "_ask_station", lambda: "DL9ZZZ")
    page.enter_station()
    assert "nicht in den Kontaktdaten" in page.message_label.text()
    monkeypatch.setattr(page, "_ask_station", lambda: "do4adk")
    offered = []

    class FakeChoice:
        DialogCode = pages.ChoiceDialog.DialogCode

        def __init__(self, parent, lang, title, options):
            offered.append((title, options))
            self.choice = options[1][0]

        def exec(self):
            return self.DialogCode.Accepted

    monkeypatch.setattr(pages, "ChoiceDialog", FakeChoice)
    page.enter_station()
    assert offered[0][0] == "DO4ADK: welche DMR-ID?" and len(offered[0][1]) == 2
    assert window.radio.channel == Channel(262123401, "DO4ADK", 2, "private")
    window.close()


def test_page_enter_unknown_id_calls_directly(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, page = open_logbook(qt, tmp_path)
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    monkeypatch.setattr(page, "_ask_station", lambda: "3101234")
    page.enter_station()
    assert window.radio.channel == Channel(3101234, "3101234", 2, "private")
    window.refresh()
    assert window.channel_label.text().startswith("TG 3101234")     # ohne Rufzeichen: nur ID
    window.close()


def test_key_call_back_last_station(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import window as window_module

    window, _book, history = window_with_logbook(tmp_path)
    window.trigger(Action.CALL_BACK)
    assert "noch niemand gehört" in window.message_label.text()
    heard(history)
    monkeypatch.setattr(window_module.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    window.trigger(Action.CALL_BACK)
    assert window.radio.channel.call_type == "private" and window.radio.channel.talkgroup == 2621234
    window.close()


def test_back_in_main_view_without_callback_does_nothing(qt, tmp_path):  # noqa: F811
    window, _book, _history = window_with_logbook(tmp_path)
    window.radio.select(Channel(262))
    window.trigger(Action.BACK)
    assert window.radio.channel.talkgroup == 262 and window.message_label.text() == ""
    window.close()
