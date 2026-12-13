"""0.2.1.344: Keine Meldung für Funkfreunde und Ausguck, wenn man schon auf deren TG zuhört (Axel 13.12.)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from carendmr.digifunk.callwatch import CallWatch, Watchlist
from carendmr.digifunk.friends import FRIEND_REPEAT_SECONDS, FriendList
from tests.test_digifunk_funkfreunde_021276 import FakeHub, activity


def _friends(tmp_path, here):
    clock = SimpleNamespace(t=1000.0)
    friends = FriendList(tmp_path)
    friends.add("DC3AN", "Andreas")
    watch = CallWatch(friends, hub=FakeHub(), need="friends", repeat_seconds=FRIEND_REPEAT_SECONDS,
                      per_talkgroup=False, clock=lambda: clock.t, listening=lambda: here[0])
    return watch, clock


def test_funkfreund_auf_eigener_tg_gar_keine_meldung(tmp_path):
    here = [26538]
    watch, _clock = _friends(tmp_path, here)
    watch.on_activity(activity("DC3AN", 2630001, 26538))
    assert watch.take_hits() == []
    # Sperrzeit nicht verbraucht: auf einer anderen TG meldet es sofort
    here[0] = 262
    watch.on_activity(activity("DC3AN", 2630001, 26538))
    assert [h.talkgroup for h in watch.take_hits()] == [26538]


def test_inzwischen_hingewechselt_meldung_entfaellt(tmp_path):
    here = [262]
    watch, _clock = _friends(tmp_path, here)
    watch.on_activity(activity("DC3AN", 2630001, 26538))
    here[0] = 26538                                      # vor dem Abholen auf die TG gewechselt
    assert watch.take_hits() == []


def test_ausguck_ebenso(tmp_path):
    here = [91]
    watchlist = Watchlist(tmp_path)
    watchlist.add("DL1ABC")
    watch = CallWatch(watchlist, hub=FakeHub(), listening=lambda: here[0])
    watch.on_activity(activity("DL1ABC", 2620001, 91))
    assert watch.take_hits() == []
    watch.on_activity(activity("DL1ABC", 2620001, 262))
    assert [h.talkgroup for h in watch.take_hits()] == [262]


def test_ohne_kanal_oder_fehler_meldet_wie_bisher(tmp_path):
    watchlist = Watchlist(tmp_path)
    watchlist.add("DL1ABC")

    def broken():
        raise RuntimeError("weg")

    for listening in (None, lambda: 0, broken):
        watch = CallWatch(watchlist, hub=FakeHub(), listening=listening)
        watch.on_activity(activity("DL1ABC", 2620001, 91))
        assert [h.talkgroup for h in watch.take_hits()] == [91]


def test_echtes_fenster(tmp_path):
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6 import QtWidgets

    from carendmr.digifunk.radio import Channel
    from tests.test_digifunk_window import make_window

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window, _backend, _settings = make_window(tmp_path)
    try:
        window.radio.select(Channel(26538, "Nordharz", 2, "group"))
        assert window.listening_talkgroup() == 26538
        window.friendwatch.watchlist.add("DC3AN", "Andreas")
        window.callwatch.watchlist.add("DL1ABC")
        window.message_label.setText("")
        window.friendwatch.on_activity(activity("DC3AN", 2630001, 26538))
        window.callwatch.on_activity(activity("DL1ABC", 2620001, 26538))
        window.report_watch()
        assert window.message_label.text() == ""          # weder Text noch Ansage
        window.friendwatch.on_activity(activity("DC3AN", 2630001, 262))
        window.report_watch()
        assert "DC3AN" in window.message_label.text() and "262" in window.message_label.text()
        window.radio.select(Channel(9990, "Papagei", 2, "private"))
        assert window.listening_talkgroup() == 0
    finally:
        window.close()
