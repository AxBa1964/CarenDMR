"""DigiFunk – Rufzeichen beobachten, suchen und melden (Idee 3, 0.2.1.263)."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from carendmr.digifunk.blocklist import Blocklist
from carendmr.digifunk.callwatch import (
    REPEAT_SECONDS,
    CallWatch,
    Watchlist,
    find_in_logbook,
    parse_station,
)
from carendmr.digifunk.settings import SettingsStore
from carendmr.tg_monitor.activity_service import TalkgroupActivityService
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


class FakeFeed:
    made: list = []

    def __init__(self, on_activity, on_state):
        self.on_activity = on_activity
        self.on_state = on_state
        self.started = self.stopped = False
        FakeFeed.made.append(self)

    def start(self):
        self.started = True
        self.on_state("on")

    def stop(self):
        self.stopped = True


def call(source_id=2621234, callsign="DL1ABC", tg=262, active=True, name="Anna", tgname="Deutschland"):
    return SimpleNamespace(source_id=source_id, callsign=callsign, target=tg, active=active,
                           source_name=name, talkgroup_name=tgname, started_at=0)


def make(tmp_path, enabled=True):
    FakeFeed.made = []
    clock = Clock()
    state = {"on": enabled}
    watch = CallWatch(Watchlist(tmp_path), enabled=lambda: state["on"], feed_factory=FakeFeed, clock=clock)
    return watch, clock, state


def test_watchlist_is_own_file_and_independent_of_blocklist(tmp_path):
    watchlist = Watchlist(tmp_path)
    watchlist.add_text("dl1abc")
    watchlist.add_text("2629999")
    assert (tmp_path / "config" / "digifunk_beobachten.local.json").exists()
    assert not (tmp_path / "config" / "digifunk_sperrliste.local.json").exists()
    assert len(Blocklist(tmp_path)) == 0
    again = Watchlist(tmp_path)
    assert again.matches(0, "DL1ABC") and again.matches(2629999) and not again.matches(1, "DO1XYZ")


def test_feed_only_runs_with_entries_and_when_enabled(tmp_path):
    watch, _clock, state = make(tmp_path)
    assert not watch.sync() and watch.state == "off" and not FakeFeed.made
    watch.watchlist.add_text("DL1ABC")
    assert watch.sync() and watch.state == "on" and FakeFeed.made[0].started
    assert watch.sync() and len(FakeFeed.made) == 1               # kein zweiter Feed
    state["on"] = False
    assert not watch.sync() and FakeFeed.made[0].stopped and watch.state == "off"
    FakeFeed.made[0].on_state("lost")                              # Nachzügler ändert nichts
    assert watch.state == "off"


def test_reports_watched_station_once_per_talkgroup(tmp_path):
    watch, clock, _state = make(tmp_path)
    watch.watchlist.add_text("DL1ABC")
    watch.sync()
    watch.on_activity(call(callsign="DO1XYZ", source_id=2625555))      # nicht beobachtet
    watch.on_activity(call())
    watch.on_activity(call())                                          # derselbe Durchgang
    hits = watch.take_hits()
    assert [h.station() for h in hits] == ["DL1ABC"] and hits[0].talkgroup == 262
    assert hits[0].name == "Anna" and watch.take_hits() == []
    watch.on_activity(call(tg=91))                                     # andere TG → neu melden
    clock.now += 60
    watch.on_activity(call())
    assert [h.talkgroup for h in watch.take_hits()] == [91]
    clock.now += REPEAT_SECONDS
    watch.on_activity(call(active=False))                              # Ende meldet nicht
    assert watch.take_hits() == []
    watch.on_activity(call())
    assert len(watch.take_hits()) == 1


def test_watch_by_dmr_id_and_search_since_start(tmp_path):
    watch, _clock, _state = make(tmp_path)
    watch.watchlist.add_text("2621234")
    watch.on_activity(call(callsign=""))
    assert watch.take_hits()[0].station() == "2621234"
    assert watch.last_seen("DO1XYZ") is None
    watch.on_activity(call(callsign="DO1XYZ", source_id=2625555, tg=2623, active=False))
    seen = watch.last_seen("do1xyz")
    assert seen is not None and seen.talkgroup == 2623
    assert watch.last_seen(source_id=2625555) == seen


def test_parse_and_logbook_lookup():
    assert parse_station(" dl1abc ") == ("DL1ABC", 0) and parse_station("2621234") == ("", 2621234)
    stations = [SimpleNamespace(callsign="DL1ABC", source_id=2621234), SimpleNamespace(callsign="", source_id=7)]
    assert find_in_logbook(stations, "dl1abc").source_id == 2621234
    assert find_in_logbook(stations, source_id=7).source_id == 7
    assert find_in_logbook(stations, "DO1XYZ") is None and find_in_logbook(None, "X") is None


def test_feed_parser_from_tg_monitor_is_reused():
    data = {"payload": '{"DestinationID": 262, "SourceID": 2621234, "SourceCall": "dl1abc", '
                       '"Start": 5, "Stop": 0, "Event": "Session-Start"}'}
    activity = TalkgroupActivityService._parse_activity(data)
    assert activity.callsign == "DL1ABC" and activity.active and activity.target == 262


def test_setting_default_on_and_requirements(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.watch_enabled
    store.update(watch_enabled=False)
    assert not SettingsStore(tmp_path).settings.watch_enabled
    assert "python-socketio" in (ROOT / "requirements-digifunk.txt").read_text(encoding="utf-8")
    assert "socketio" not in (ROOT / "requirements-box.txt").read_text(encoding="utf-8")


def test_window_reports_and_pages(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import dialogs, pages
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    assert not window.callwatch.running                         # leere Liste → kein Feed
    FakeFeed.made = []
    window.callwatch._feed_factory = FakeFeed
    settings = window.build_page("settings")
    assert settings.watch_button.text() == "Rufzeichen beobachten: 0 Stationen"
    page = pages.WatchPage(settings, "de", window.callwatch, window.settings,
                           logbook_stations=lambda: [SimpleNamespace(
                               callsign="DL1ABC", source_id=2621234, last_heard_at="2026-12-06T10:00:00+00:00",
                               last_talkgroup=262)])
    monkeypatch.setattr(dialogs.TextDialog, "exec", lambda self: dialogs.TextDialog.DialogCode.Accepted)
    monkeypatch.setattr(dialogs.TextDialog, "text", "DL1ABC", raising=False)
    page.add_station()
    assert len(window.callwatch.watchlist) == 1 and window.callwatch.running
    assert page.state_label.text() == "Feed: verbunden – Beobachtung läuft"
    assert "seit Programmstart nicht gesehen" in page.info_label.text()
    assert "Logbuch: gehört" in page.info_label.text() and "TG 262" in page.info_label.text()
    window.callwatch.on_activity(call())
    page.search_station()
    assert "DL1ABC: zuletzt" in page.info_label.text() and "Deutschland" in page.info_label.text()
    window.refresh()
    assert "DL1ABC Anna spricht gerade auf TG 262 Deutschland." in window.message_label.text()
    page.toggle_enabled()
    assert not window.settings.settings.watch_enabled and not window.callwatch.running
    assert page.enabled_button.text() == "Melden: aus"
    page.done(0)
    settings.update_texts()
    assert settings.watch_button.text() == "Rufzeichen beobachten: 1 Stationen"
    logbook = window.build_page("logbook")
    assert logbook is None or logbook.watch_button.text() == "Beobachten"
    window.close()
    assert not window.callwatch.running
