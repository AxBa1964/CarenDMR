"""DigiFunk – Ruhe in der Runde: auf der Runden-TG keine Hinweise, gesammelt für danach (0.2.1.380, Wunsch 16.12.2026)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.digifunk.callwatch import Sighting
from carendmr.digifunk.radio import Channel
from carendmr.digifunk.rounds import Round
from tests.test_digifunk_funkrunden_021247 import at
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

QUIET = SimpleNamespace(current=None, transmitting=False)


def in_round(tmp_path, monkeypatch):
    from carendmr.digifunk.round_view import RoundView

    monkeypatch.setattr(RoundView, "exec", lambda self: 0)
    window, backend, radio = make_window(tmp_path)
    radio.select(Channel(2623, "Niedersachsen"))
    assert window.start_round_log_now() is None
    window.message_label.clear()
    return window, radio


def friend_hit(window, monkeypatch, talkgroup=262):
    hit = Sighting("DL1ABC", 2621001, "Hans", talkgroup, "Deutschland", 0.0)
    monkeypatch.setattr(window.friendwatch, "take_hits", lambda: [hit])
    monkeypatch.setattr(window.callwatch, "take_hits", lambda: [])


def test_friend_hint_held_in_round_and_reported_after_leaving(qt, tmp_path, monkeypatch):  # noqa: F811
    window, radio = in_round(tmp_path, monkeypatch)
    spoken = []
    window.speech = SimpleNamespace(say=lambda text, lang: spoken.append(text))
    friend_hit(window, monkeypatch)
    offered = []
    monkeypatch.setattr(window, "offer_talkgroup", lambda tg: offered.append(tg))
    window.report_watch()
    assert window.message_label.text() == "" and offered == [] and spoken == []
    assert len(window.round_log.notices()) == 1 and "DL1ABC" in window.round_log.notices()[0][1]
    radio.select(Channel(262, "Deutschland"))          # Runden-TG verlassen
    window.update_round_log(QUIET)
    assert "1 Meldungen zurückgehalten" in window.message_label.text()
    window.message_label.clear()
    window.update_round_log(QUIET)                     # nur einmal nennen
    assert window.message_label.text() == ""
    window.report_watch()                              # nicht auf der Runden-TG: wie bisher
    assert "DL1ABC" in window.message_label.text() and offered == [262]
    window.close()


def test_connection_notice_still_shown_and_summary_lists_held(qt, tmp_path, monkeypatch):  # noqa: F811
    from datetime import timedelta

    from carendmr.digifunk.radio import Heard

    window, radio = in_round(tmp_path, monkeypatch)
    window.round_notice("Verbindung verloren – verbinde neu …", urgent=True)
    assert "Verbindung verloren" in window.message_label.text()
    friend_hit(window, monkeypatch)
    window.report_watch()
    log = window.round_log
    start = log.started_at
    for second in range(5):
        log.update(Heard("DB2XY", talkgroup=2623, seconds=float(second), source_id=2),
                   now=start + timedelta(seconds=second + 1))
    log._clock = lambda: start + timedelta(seconds=10)
    text = window.finish_round_log()
    assert "1 Meldungen während der Runde stehen in der Zusammenfassung" in text
    summary = sorted((tmp_path / "Runden").glob("*.txt"))[0].read_text(encoding="utf-8")
    assert "Meldungen während der Runde (zurückgehalten):" in summary and "DL1ABC" in summary
    window.close()


def test_other_round_does_not_switch_away(qt, tmp_path, monkeypatch):  # noqa: F811
    window, radio = in_round(tmp_path, monkeypatch)
    window.rounds.store.put(Round("Andere", 91, days=(0,), start="19:30", remind_minutes=5))
    window.check_rounds(at(19, 25))                    # Erinnerung: gesammelt
    window.check_rounds(at(19, 30))                    # Beginn: kein Umschalten
    assert radio.channel.talkgroup == 2623 and window.message_label.text() == ""
    assert len(window.round_log.notices()) == 2
    window.finish_round_log()
    window.close()


def test_scanner_paused_and_menu_lists_held(qt, tmp_path, monkeypatch):  # noqa: F811
    window, radio = in_round(tmp_path, monkeypatch)
    ticks = []
    monkeypatch.setattr(window.scanner, "enabled", True, raising=False)
    monkeypatch.setattr(window.scanner, "tick", lambda status: ticks.append(1))
    window.run_scanner(QUIET)
    assert ticks == []
    window.hold_notice("Nachtbetrieb beginnt")
    page = window.build_page("round_log")
    texts = [row.text() for row in page.rows]
    assert texts[0] == "Zurückgehaltene Meldungen:" and "Nachtbetrieb beginnt" in texts[1]
    page.timer.stop()
    window.finish_round_log()
    radio.select(Channel(262, "Deutschland"))
    window.run_scanner(QUIET)
    assert ticks == [1]
    window.close()
