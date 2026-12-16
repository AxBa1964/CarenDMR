"""DigiFunk – Rundenprotokoll: wer wann wie lange spricht (0.2.1.377, Wunsch 15.12.2026)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

from carendmr.digifunk.radio import Channel, Heard
from carendmr.digifunk.round_log import (
    IDLE_END_MINUTES,
    RoundLog,
    clock_text,
    list_saved,
)
from carendmr.digifunk.rounds import Round, RoundsStore
from tests.test_digifunk_funkrunden_021247 import at, make
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

BEGIN = datetime(2026, 12, 7, 19, 30)


def heard(callsign, source_id, talkgroup=2623, seconds=0.0):
    return Heard(callsign, talkgroup=talkgroup, seconds=seconds, source_id=source_id)


class Feed:
    """Spielt Durchgänge sekundenweise in das Protokoll ein."""

    def __init__(self, log: RoundLog, start: datetime = BEGIN) -> None:
        self.log = log
        self.now = start

    def talk(self, callsign, source_id, seconds, *, talkgroup=2623, own=False, on_channel=True):
        for second in range(int(seconds) + 1):
            current = None if own else heard(callsign, source_id, talkgroup, float(second))
            self.log.update(current, own, own_callsign="DK7EE" if own else "", on_round_channel=on_channel,
                            now=self.now)
            if second < seconds:
                self.now += timedelta(seconds=1)

    def pause(self, seconds):
        steps = max(1, int(seconds * 5))
        for _ in range(steps):
            self.now += timedelta(seconds=seconds / steps)
            self.log.update(None, False, now=self.now)


def started(tmp_path):
    log = RoundLog(tmp_path, clock=lambda: BEGIN)
    log.start("Rundspruch NI", 2623, now=BEGIN)
    return log, Feed(log)


def test_turns_order_and_talk_times(tmp_path):
    log, feed = started(tmp_path)
    feed.talk("DL1ABC", 2621001, 30)
    feed.pause(3)
    feed.talk("DB2XY", 2622002, 45)
    feed.pause(3)
    feed.talk("", 0, 10, own=True)                 # eigener Durchgang mit eigenem Rufzeichen
    feed.pause(3)
    feed.talk("DL1ABC", 2621001, 20)
    feed.pause(3)
    people = log.participants()
    assert [p.callsign for p in people] == ["DL1ABC", "DB2XY", "DK7EE"]
    first = people[0]
    assert first.turns == 2 and round(first.total_seconds) == 50 and round(first.last_seconds) == 20
    assert people[2].own and round(people[2].total_seconds) == 10
    assert [t.callsign for t in log.turns()] == ["DL1ABC", "DB2XY", "DK7EE", "DL1ABC"]
    assert log.next_up().callsign == "DB2XY"           # nach DL1ABC kommt in der Reihenfolge DB2XY


def test_short_overs_ignored_and_gaps_merged(tmp_path):
    log, feed = started(tmp_path)
    feed.talk("DL1ABC", 2621001, 1)                    # Kerchunk: zählt nicht
    feed.pause(3)
    assert log.turns() == () and log.participants() == ()
    feed.talk("DB2XY", 2622002, 10)
    feed.pause(1.0)                                    # kurze Lücke: derselbe Durchgang
    feed.talk("DB2XY", 2622002, 10)
    feed.pause(3)
    assert len(log.turns()) == 1 and round(log.turns()[0].seconds) >= 20


def test_other_talkgroup_and_own_tx_elsewhere_not_counted(tmp_path):
    log, feed = started(tmp_path)
    feed.talk("DL1ABC", 2621001, 10, talkgroup=262)
    feed.pause(3)
    feed.talk("", 0, 10, own=True, on_channel=False)
    feed.pause(3)
    assert log.turns() == ()


def test_speaking_and_duration(tmp_path):
    log, feed = started(tmp_path)
    feed.talk("DL1ABC", 2621001, 12)
    callsign, seconds, own = log.speaking(feed.now)
    assert callsign == "DL1ABC" and round(seconds) == 12 and not own
    assert log.duration(BEGIN + timedelta(minutes=5)) == 300
    assert clock_text(65) == "1:05" and clock_text(3723) == "1:02:03"


def test_idle_end_and_saved_files(tmp_path):
    log, feed = started(tmp_path)
    feed.talk("DL1ABC", 2621001, 30)
    feed.pause(3)
    feed.talk("DB2XY", 2622002, 15)
    feed.pause(3)
    last = feed.now
    assert not log.idle_expired(last + timedelta(minutes=IDLE_END_MINUTES - 1))
    later = last + timedelta(minutes=IDLE_END_MINUTES)
    assert log.idle_expired(later)
    result = log.stop(later)
    assert not log.active
    assert result.ended_at <= last                      # Leerlauf zählt nicht zur Rundendauer
    json_path, csv_path, txt_path = result.paths
    assert json_path.parent.name == "Runden" and json_path.name == "Funkrunde_2026-12-07_19-30_Rundspruch_NI.json"
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert [p["callsign"] for p in data["participants"]] == ["DL1ABC", "DB2XY"]
    assert data["participants"][0]["dmr_id"] == 2621001 and len(data["turns"]) == 2
    rows = csv_path.read_text(encoding="utf-8-sig").splitlines()
    assert rows[0] == "Nr;Beginn;Rufzeichen;DMR-ID;Dauer (s);Dauer;Name;Ort" and rows[1].startswith("1;2026-12-07 19:30:00;DL1ABC")
    text = txt_path.read_text(encoding="utf-8")
    assert "2 Teilnehmer, 2 Durchgänge" in text and "DB2XY" in text
    saved = list_saved(tmp_path)
    assert len(saved) == 1 and saved[0].participants == 2 and saved[0].name == "Rundspruch NI"


def test_stop_without_turns_saves_nothing(tmp_path):
    log, _feed = started(tmp_path)
    result = log.stop(BEGIN + timedelta(minutes=1))
    assert result.turns == () and result.paths == ()
    assert not (tmp_path / "Runden").exists()


def test_round_protocol_flag_stored(tmp_path):
    store = RoundsStore(tmp_path)
    item = store.put(Round("NI", 2623))
    assert item.protocol is True
    store.put(Round("NI", 2623, protocol=False, id=item.id))
    assert store.load()[0].protocol is False


# ------------------------------------------------------------ Fenster
def test_window_starts_log_with_round_and_finishes(qt, tmp_path):  # noqa: F811
    window, backend, radio = make(tmp_path)
    window.check_rounds(at(19, 30))
    assert window.round_log.active and window.round_log.talkgroup == 2623
    status = SimpleNamespace(current=heard("DL1ABC", 2621001, 2623, 0.0), transmitting=False)
    window.round_log._clock = lambda: at(19, 31)
    window.update_round_log(status)
    window.round_log._clock = lambda: at(19, 31) + timedelta(seconds=40)
    window.update_round_log(SimpleNamespace(current=heard("DL1ABC", 2621001, 2623, 40.0), transmitting=False))
    text = window.finish_round_log()
    assert "1 Teilnehmer, 1 Durchgänge" in text and "Runden/" in text
    assert not window.round_log.active and not backend.tx
    window.close()


def test_window_round_without_protocol(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make(tmp_path)
    item = window.rounds.store.load()[0]
    window.rounds.store.put(Round(item.name, item.talkgroup, days=item.days, start=item.start,
                                  protocol=False, id=item.id))
    window.check_rounds(at(19, 30))
    assert not window.round_log.active
    window.close()


def test_manual_start_needs_dmr_group(qt, tmp_path):  # noqa: F811
    window, _backend, radio = make_window(tmp_path)
    radio.select(Channel(2623, "Niedersachsen"))
    assert window.start_round_log_now() is None
    assert window.round_log.active and window.round_log.talkgroup == 2623 and window.round_log.manual
    window.finish_round_log()
    window.close()


def test_round_log_page(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, radio = make_window(tmp_path)
    page = window.build_page("round_log")
    assert page.start_button.isVisibleTo(page) and not page.end_button.isVisibleTo(page)
    assert "Noch keine Runde gespeichert" in page.rows[0].text()
    radio.select(Channel(2623, "Niedersachsen"))
    page.start_round()
    assert window.round_log.active and page.end_button.isVisibleTo(page)
    assert "TG 2623" in page.head_label.text() and "Noch kein Durchgang" in page.speaking_label.text()
    monkeypatch.setattr(pages.ConfirmDialog, "ask", staticmethod(lambda *a, **k: True))
    page.end_round()
    assert not window.round_log.active and "kein Durchgang" in page.message_label.text()
    page.timer.stop()
    rounds = window.build_page("rounds")
    assert rounds.protocol_button.isVisibleTo(rounds)
    edit = pages.RoundEditPage(rounds, "de", window.rounds.store, Round("NI", 2623))
    assert edit.protocol_button.text() == "Protokoll führen: ein"
    edit.toggle_protocol()
    assert edit.protocol_button.text() == "Protokoll führen: aus"
    window.close()
