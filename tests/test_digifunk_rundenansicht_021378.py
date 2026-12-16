"""DigiFunk – Rundenliste wächst von selbst, Rundenansicht statt Betriebsmaske (0.2.1.378, Wunsch 16.12.2026)."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.round_log import RoundLog
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_rundenprotokoll_021377 import BEGIN, Feed, heard


def started(tmp_path):
    log = RoundLog(tmp_path, clock=lambda: BEGIN)
    log.start("Runde NI", 2623, now=BEGIN)
    return log, Feed(log)


def calls(log):
    return [p.callsign for p in log.participants()]


def test_first_speaker_leads_and_new_stations_append(tmp_path):
    log, feed = started(tmp_path)
    assert log.participants() == () and log.pending() is None
    feed.talk("DL1ABC", 1, 20)
    feed.pause(3)
    assert calls(log) == ["DL1ABC"] and log.participants()[0].leader
    assert log.pending() is None                         # der Rundenleiter wird nicht nachgefragt
    feed.talk("DB2XY", 2, 20)
    feed.pause(3)
    feed.talk("DO3ZZ", 3, 20)
    feed.pause(3)
    assert calls(log) == ["DL1ABC", "DB2XY", "DO3ZZ"]   # ohne Antippen: ans Ende
    new = log.pending()
    assert new.callsign == "DB2XY" and log.person(new.after).callsign == "DL1ABC"
    log.place(new.key, "end")
    assert log.pending().callsign == "DO3ZZ"


def test_place_after_previous_speaker_and_drop(tmp_path):
    log, feed = started(tmp_path)
    for call, sid in (("DL1ABC", 1), ("DB2XY", 2), ("DO3ZZ", 3)):
        feed.talk(call, sid, 20)
        feed.pause(3)
    log.place(log.pending().key, "end")                  # DB2XY bleibt
    feed.talk("DL1ABC", 1, 10)                           # Leiter gibt weiter …
    feed.pause(3)
    feed.talk("DK1NEW", 4, 10)                           # … und ein Neuer meldet sich mittendrin
    feed.pause(3)
    log.place(log.pending().key, "drop")                 # DO3ZZ nicht aufnehmen
    newcomer = log.pending()
    assert newcomer.callsign == "DK1NEW" and log.person(newcomer.after).callsign == "DL1ABC"
    log.place(newcomer.key, "after")
    assert calls(log) == ["DL1ABC", "DK1NEW", "DB2XY"]
    feed.talk("DO3ZZ", 3, 10)                            # nicht aufgenommen: wird nicht wieder angeboten
    feed.pause(3)
    assert "DO3ZZ" not in calls(log) and log.pending() is None
    assert [t.callsign for t in log.turns()].count("DO3ZZ") == 2    # Durchgänge zählen trotzdem


def test_next_up_cycles_back_to_leader_and_highlight_keys(tmp_path):
    log, feed = started(tmp_path)
    for call, sid in (("DL1ABC", 1), ("DB2XY", 2), ("DO3ZZ", 3)):
        feed.talk(call, sid, 10)
        feed.pause(3)
    assert log.next_up().callsign == "DL1ABC"            # nach dem Letzten wieder der Rundenleiter
    feed.talk("DB2XY", 2, 5)
    assert log.speaking_key() == log.participants()[1].key
    assert log.next_up().callsign == "DO3ZZ"


def test_move_remove_and_leader(tmp_path):
    log, feed = started(tmp_path)
    for call, sid in (("DL1ABC", 1), ("DB2XY", 2), ("DO3ZZ", 3)):
        feed.talk(call, sid, 10)
        feed.pause(3)
    keys = [p.key for p in log.participants()]
    log.move(keys[2], -1)
    assert calls(log) == ["DL1ABC", "DO3ZZ", "DB2XY"]
    log.set_leader(keys[1])
    assert calls(log) == ["DB2XY", "DL1ABC", "DO3ZZ"] and log.participants()[0].leader
    assert not log.person(keys[0]).leader
    log.remove(keys[1])                                  # Rundenleiter meldet sich ab
    assert calls(log) == ["DL1ABC", "DO3ZZ"] and log.participants()[0].leader
    feed.talk("DB2XY", 2, 10)                            # kommt wieder: am Ende, wird angeboten, Zeit bleibt
    feed.pause(3)
    assert calls(log)[-1] == "DB2XY" and log.person(keys[1]).turns == 2
    result = log.stop(feed.now)
    text = result.paths[2].read_text(encoding="utf-8")
    assert "Rundenliste (Reihenfolge):" in text and "(Rundenleiter)" in text


# ------------------------------------------------------------ Fenster und Ansicht
def make_round_window(tmp_path, monkeypatch):
    from carendmr.digifunk.round_view import RoundView

    opened = []
    monkeypatch.setattr(RoundView, "exec", lambda self: opened.append(self) or 0)
    window, backend, radio = make_window(tmp_path)
    radio.select(Channel(2623, "Niedersachsen"))
    return window, radio, opened


def test_view_opens_on_round_tg_and_after_dismiss_only_when_back(qt, tmp_path, monkeypatch):  # noqa: F811
    window, radio, opened = make_round_window(tmp_path, monkeypatch)
    status = SimpleNamespace(current=None, transmitting=False)
    window.update_round_log(status)
    assert not window._round_view_due and not window.round_button.isVisibleTo(window)
    assert window.start_round_log_now() is None
    window.update_round_log(status)
    assert window._round_view_due                        # Ansicht kommt (aus dem Zeitgeber)
    window._open_round_view_due()
    assert len(opened) == 1 and window.round_view is None and window._round_view_dismissed
    window.update_round_log(status)
    assert not window._round_view_due and window.round_button.isVisibleTo(window)
    radio.select(Channel(262, "Deutschland"))            # andere TG: Betriebsmaske, Protokoll läuft weiter
    window.update_round_log(status)
    assert window.round_log.active and not window._round_view_dismissed
    radio.select(Channel(2623, "Niedersachsen"))         # zurück: Ansicht kommt wieder
    window.update_round_log(status)
    assert window._round_view_due
    window.finish_round_log()
    window.close()


def test_round_view_page(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import round_view
    from carendmr.digifunk.round_view import RoundView

    window, radio, _opened = make_round_window(tmp_path, monkeypatch)
    window.start_round_log_now()
    log = window.round_log
    now = [BEGIN]
    log._clock = lambda: now[0]
    log.started_at = BEGIN
    page = RoundView(window)
    assert "Noch niemand gehört" in page.rows[0].text() and not page.new_bar.isVisibleTo(page)
    for call, sid in (("DL1ABC", 1), ("DB2XY", 2)):
        for second in range(11):
            log.update(heard(call, sid, 2623, float(second)), now=now[0])
            now[0] += timedelta(seconds=1)
        now[0] += timedelta(seconds=3)
        log.update(None, now=now[0])
    log.update(heard("DL1ABC", 1, 2623, 0.0), now=now[0])
    page.refresh()
    assert page.rows[0].texts()[0] == "★ DL1ABC" and page.rows[0].property("rlog") == "speaking"
    assert page.rows[1].property("rlog") == "next" and "DB2XY" in page.next_label.text()
    assert page.new_bar.isVisibleTo(page) and page.new_after.text() == "Nach DL1ABC"
    page.place("end")
    assert not page.new_bar.isVisibleTo(page)
    page.select(log.participants()[1].key)
    page.make_leader()
    assert log.participants()[0].callsign == "DB2XY"
    triggered = []
    monkeypatch.setattr(window, "trigger", lambda action: triggered.append(action.value))
    page.louder_button.click()
    page.quieter_button.click()
    page.mute_button.click()
    assert triggered == ["volume_up", "volume_down", "mute"]
    monkeypatch.setattr(round_view.ConfirmDialog, "ask", staticmethod(lambda *a, **k: True))
    page.end_round()
    assert not log.active and "2 Teilnehmer" in window.message_label.text()
    window.close()


def test_round_view_closes_when_tg_changes(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk.round_view import RoundView

    window, radio, _opened = make_round_window(tmp_path, monkeypatch)
    window.start_round_log_now()
    page = RoundView(window)
    radio.select(Channel(262, "Deutschland"))
    page.refresh()
    assert page.result() == RoundView.DialogCode.Accepted
    window.finish_round_log()
    window.close()


# ------------------------------------------------------------ 0.2.1.379: Name/Ort, feste Spalten, Mitscrollen
def test_rows_show_name_place_and_short_times(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk.radio import Heard
    from carendmr.digifunk.round_log import short_seconds
    from carendmr.digifunk.round_view import RoundView

    assert short_seconds(42.4) == "42 s" and short_seconds(65) == "1:05"
    window, radio, _opened = make_round_window(tmp_path, monkeypatch)
    window.start_round_log_now()
    log = window.round_log
    now = [BEGIN]
    log._clock = lambda: now[0]
    log.started_at = BEGIN
    for second in range(43):
        log.update(Heard("DL1ABC", "Hans", "Augsburg", "Germany", 2623, float(second), source_id=1), now=now[0])
        now[0] += timedelta(seconds=1)
    page = RoundView(window)
    assert page.speaking_call.text() == "▶ DL1ABC" and page.speaking_about.text() == "Hans · Augsburg"
    now[0] += timedelta(seconds=3)
    log.update(None, now=now[0])
    page.refresh()
    assert page.rows[0].texts() == ["★ DL1ABC", "Hans · Augsburg", "1×", "zul. 42 s", "ges. 0:42"]
    assert page.controls.currentIndex() == 0
    page.select(log.participants()[0].key)
    assert page.controls.currentIndex() == 1                    # Bearbeiten statt Funkknöpfe
    page.done_button.click()
    assert page.controls.currentIndex() == 0
    window.finish_round_log()
    window.close()


def test_list_follows_speaker_and_pauses_after_own_scroll(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk.radio import Heard
    from carendmr.digifunk.round_view import RoundView
    from carendmr.digifunk.style import SCREEN_HEIGHT, SCREEN_WIDTH

    window, radio, _opened = make_round_window(tmp_path, monkeypatch)
    window.start_round_log_now()
    log = window.round_log
    now = [BEGIN]
    log._clock = lambda: now[0]
    log.started_at = BEGIN

    def talk(index, seconds=6):
        for second in range(seconds):
            log.update(Heard(f"DL{index}AB", talkgroup=2623, seconds=float(second), source_id=index + 1),
                       now=now[0])
            now[0] += timedelta(seconds=1)

    for index in range(14):
        talk(index)
        now[0] += timedelta(seconds=3)
        log.update(None, now=now[0])
    for person in list(log.participants()):
        log.place(person.key, "end")
    page = RoundView(window)
    page.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
    page.show()
    qt.processEvents()
    bar = page.list_area.verticalScrollBar()
    talk(12, 2)                                   # weit unten spricht jemand
    page.refresh()
    qt.processEvents()
    assert bar.value() > 0
    row = page.row_for(log.speaking_key())
    top = row.mapTo(page.list_area.viewport(), row.rect().topLeft()).y()
    assert 0 <= top < page.list_area.viewport().height()
    page.list_area.dragger.dragging = True
    bar.setValue(0)                               # selbst nach oben geschoben: Liste hält still
    page.list_area.dragger.dragging = False
    page.refresh()
    assert bar.value() == 0
    page._user_scrolled -= 11                     # nach der Pause folgt sie wieder
    page.refresh()
    assert bar.value() > 0
    page.close()
    window.finish_round_log()
    window.close()
