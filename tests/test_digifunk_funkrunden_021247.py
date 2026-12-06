"""DigiFunk – Timer für Funkrunden: erinnern, umschalten, nie senden (0.2.1.247)."""
from __future__ import annotations

from datetime import datetime, time

import pytest

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.rounds import (
    Round,
    RoundScheduler,
    RoundsError,
    RoundsStore,
    days_text,
    parse_time,
)
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

# 07.12.2026 ist ein Montag
MONDAY = datetime(2026, 12, 7)


def at(hour, minute, day=MONDAY):
    return day.replace(hour=hour, minute=minute)


def test_parse_time_and_days():
    assert parse_time("19:30") == time(19, 30)
    assert parse_time("1930") == time(19, 30) and parse_time("930") == time(9, 30)
    assert parse_time("7.05") == time(7, 5)
    for bad in ("", "25:00", "abc", "19:3x"):
        with pytest.raises(RoundsError):
            parse_time(bad)
    assert days_text((0, 2)) == "Mo, Mi" and days_text(tuple(range(7))) == "täglich"
    assert days_text((6,), "en") == "Sun"


def test_store_validates_and_sorts(tmp_path):
    store = RoundsStore(tmp_path)
    assert store.load() == ()
    with pytest.raises(RoundsError, match="Talkgroup"):
        store.put(Round())
    with pytest.raises(RoundsError, match="Wochentag"):
        store.put(Round(talkgroup=262, days=()))
    late = store.put(Round("Abendrunde", 2623, start="2030", days=(0, 2)))
    early = store.put(Round("Frührunde", 262, start="8:00"))
    assert [r.name for r in store.load()] == ["Frührunde", "Abendrunde"]
    assert late.start == "20:30"
    store.put(Round("Abendrunde NI", 2623, start="20:30", days=(0,), id=late.id))   # ändern
    assert len(store.load()) == 2 and store.load()[1].name == "Abendrunde NI"
    store.remove(early.id)
    assert [r.name for r in store.load()] == ["Abendrunde NI"]
    store.path.write_text('{"rounds": [{"talkgroup": "x"}, {"talkgroup": 91, "days": [1], "start": "9:00"}]}')
    assert [r.talkgroup for r in store.load()] == [91]               # Kaputtes übersprungen


def test_scheduler_reminds_starts_once(tmp_path):
    store = RoundsStore(tmp_path)
    store.put(Round("NI", 2623, days=(0,), start="19:30", remind_minutes=5))
    store.put(Round("Aus", 91, days=(0,), start="19:30", enabled=False))
    scheduler = RoundScheduler(store)
    assert scheduler.due(at(19, 20)) == []
    events = scheduler.due(at(19, 26))
    assert [e.kind for e in events] == ["remind"]
    scheduler.done(events[0])
    assert scheduler.due(at(19, 27)) == []
    events = scheduler.due(at(19, 31))
    assert [e.kind for e in events] == ["start"]
    scheduler.done(events[0])
    assert scheduler.due(at(19, 32)) == []
    assert scheduler.due(at(19, 45)) == []                           # nach 10 Minuten nicht mehr
    assert scheduler.due(at(19, 31, datetime(2026, 12, 8))) == []    # Dienstag: keine Runde


def test_scheduler_remind_over_midnight_and_next(tmp_path):
    store = RoundsStore(tmp_path)
    store.put(Round("Mitternacht", 262, days=(1,), start="00:05", remind_minutes=10))   # Dienstag
    scheduler = RoundScheduler(store)
    assert [e.kind for e in scheduler.due(at(23, 58))] == ["remind"]                   # Montag
    upcoming = scheduler.next_start(at(12, 0))
    assert upcoming.at == datetime(2026, 12, 8, 0, 5)


def make(tmp_path):
    window, backend, radio = make_window(tmp_path)
    window.rounds.store.put(Round("Rundspruch NI", 2623, days=(0,), start="19:30"))
    radio.select(Channel(262, "Deutschland"))
    return window, backend, radio


def test_window_reminds_and_switches(qt, tmp_path):  # noqa: F811
    window, backend, radio = make(tmp_path)
    window.check_rounds(at(19, 25))
    assert window.message_label.text() == "In 5 Minuten: Rundspruch NI auf TG 2623."
    assert radio.channel.talkgroup == 262
    window.check_rounds(at(19, 30))
    assert radio.channel.talkgroup == 2623 and radio.channel.call_type == "group"
    assert "auf TG 2623 umgeschaltet" in window.message_label.text()
    assert not backend.tx                                             # nie gesendet
    assert radio.return_channel.talkgroup == 262
    assert window.settings.settings.last_channel.talkgroup == 262   # nicht als „letzter Kanal“
    from carendmr.digifunk.actions import Action

    window.trigger(Action.BACK)
    assert radio.channel.talkgroup == 262
    window.close()


def test_window_waits_while_transmitting(qt, tmp_path):  # noqa: F811
    window, backend, radio = make(tmp_path)
    window.ptt_down()
    window.check_rounds(at(19, 30))
    assert radio.channel.talkgroup == 262                            # beim Senden nicht umschalten
    window.ptt_up()
    window.check_rounds(at(19, 31))
    assert radio.channel.talkgroup == 2623
    window.close()


def test_window_remind_only_and_already_there(qt, tmp_path):  # noqa: F811
    window, _backend, radio = make(tmp_path)
    item = window.rounds.store.load()[0]
    window.rounds.store.put(Round(item.name, item.talkgroup, days=item.days, start=item.start,
                                  switch=False, id=item.id))
    window.check_rounds(at(19, 30))
    assert radio.channel.talkgroup == 262
    assert window.message_label.text() == "Rundspruch NI beginnt jetzt auf TG 2623."
    window.close()


def test_rounds_page_new_edit_remove(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, _radio = make_window(tmp_path)
    favorites = window.build_page("favorites")
    assert favorites.rounds_button.text() == "Funkrunden …"
    page = window.build_page("rounds")
    assert page.list_buttons == [] and "Keine aktive" in page.next_label.text()
    edit = pages.RoundEditPage(page, "de", window.rounds.store, Round())
    edit.save()
    assert "Talkgroup fehlt" in edit.message_label.text()
    monkeypatch.setattr(edit, "_ask_talkgroup", lambda: 2623)
    texts = iter(["Rundspruch NI", "2015", "25 Uhr"])
    monkeypatch.setattr(edit, "_ask_text", lambda *a, **k: next(texts))
    edit.edit_talkgroup()
    edit.edit_name()
    edit.edit_time()
    edit.edit_time()
    assert "19:30" not in edit.time_button.text() and edit.time_button.text() == "Uhrzeit: 20:15"
    assert "Uhrzeit bitte" in edit.message_label.text()
    for day in (1, 2, 3, 4, 5, 6):
        edit.toggle_day(day)                                         # nur Montag
    edit.next_remind()
    edit.toggle_switch()
    edit.toggle_timeslot()
    assert edit.remind_button.text() == "Erinnerung: 10 Min. vorher"
    assert edit.switch_button.text() == "Auf TG umschalten: aus"
    edit.save()
    saved = window.rounds.store.load()
    assert len(saved) == 1
    assert (saved[0].name, saved[0].talkgroup, saved[0].start, saved[0].days, saved[0].timeslot) == \
        ("Rundspruch NI", 2623, "20:15", (0,), 1)
    page.rebuild()
    assert page.list_buttons[0].text() == "Mo 20:15 · Rundspruch NI\nTG 2623 · 10 Min. vorher · nur erinnern"
    assert page.next_label.text().startswith("Nächste: Rundspruch NI am ")
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.remove_current()
    assert window.rounds.store.load() == ()
    window.close()
