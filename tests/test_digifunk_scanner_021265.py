"""DigiFunk – Aktivität auf den Favoriten und Scanner (Idee 13, 0.2.1.265)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.digifunk.actions import Action
from carendmr.digifunk.lastheard import FeedHub
from carendmr.digifunk.radio import Channel
from carendmr.digifunk.scanner import (
    HANG_SECONDS,
    HISTORY_SECONDS,
    HOME_HOLD_SECONDS,
    MAX_CALL_SECONDS,
    ActivityBoard,
    Scanner,
)
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def event(tg, call="DL1ABC", active=True, session="s1", source=2621234):
    return SimpleNamespace(target=tg, callsign=call, active=active, session_id=session, source_id=source)


class FakeRadio:
    def __init__(self, favorites):
        self._favorites = favorites
        self.channel = favorites[0]
        self.return_channel = None
        self.selected = []

    def favorites(self):
        return tuple(self._favorites)

    def select(self, channel, *, temporary=False):
        if temporary:
            if self.return_channel is None:
                self.return_channel = self.channel
        else:
            self.return_channel = None
        self.channel = channel
        self.selected.append((channel.talkgroup, temporary))

    def return_to_previous(self):
        channel = self.return_channel
        if channel is None:
            return None
        self.select(channel)
        return channel


QUIET = SimpleNamespace(transmitting=False, current=None)
HEARING = SimpleNamespace(transmitting=False, current=object())

FAVS = [Channel(262, "Deutschland"), Channel(91, "Weltweit"), Channel(9990, "Papagei", 2, "private"),
        Channel(2623, "Hessen")]


def board_with(clock):
    board = ActivityBoard(clock)
    board.set_talkgroups([262, 91, 2623])
    return board


def test_board_tracks_spans_only_for_favorites():
    clock = Clock()
    board = board_with(clock)
    board.on_activity(event(4000))                              # keine Favoriten-TG
    board.on_activity(event(91, active=False, session="x"))     # Ende ohne Beginn
    assert board.active_talkgroups() == [] and board.state(4000).count == 0
    board.on_activity(event(91))
    clock.now += 5
    board.on_activity(event(2623, call="DO1XYZ", session="s2"))
    assert [tg for tg, _span in board.active_talkgroups()] == [2623, 91]
    clock.now += 10
    board.on_activity(event(91, active=False))
    state = board.state(91)
    assert state.active is None and state.last.station == "DL1ABC" and state.count == 1
    assert state.last.end - state.last.start == 15
    clock.now += MAX_CALL_SECONDS                                 # Ende-Meldung fehlt
    assert board.active_talkgroups() == []
    clock.now += HISTORY_SECONDS
    assert board.state(91).count == 0 and board.state(91).last is None


def test_scanner_jumps_when_home_is_quiet_and_returns_after_silence():
    clock = Clock()
    board = board_with(clock)
    radio = FakeRadio(FAVS)
    scanner = Scanner(board, radio, clock)
    assert scanner.tick(QUIET) is None                           # aus
    scanner.set_enabled(True)
    board.on_activity(event(91))
    assert scanner.tick(QUIET) is None                           # erst Pause auf dem eigenen Kanal
    clock.now += HOME_HOLD_SECONDS
    jump = scanner.tick(QUIET)
    assert jump.kind == "jump" and jump.channel.talkgroup == 91 and radio.selected[-1] == (91, True)
    clock.now += 3
    assert scanner.tick(HEARING) is None                         # man hört die Station
    board.on_activity(event(91, active=False))
    clock.now += HANG_SECONDS - 1
    assert scanner.tick(QUIET) is None
    clock.now += 1
    back = scanner.tick(QUIET)
    assert back.kind == "back" and radio.channel.talkgroup == 262 and radio.return_channel is None


def test_scanner_never_leaves_while_busy_or_for_private_or_own_tg():
    clock = Clock()
    board = board_with(clock)
    radio = FakeRadio(FAVS)
    scanner = Scanner(board, radio, clock)
    scanner.set_enabled(True)
    clock.now += HOME_HOLD_SECONDS
    board.on_activity(event(262))                                # eigene TG
    assert scanner.tick(QUIET) is None
    board.on_activity(event(2623, session="s2"))
    assert scanner.tick(SimpleNamespace(transmitting=True, current=None)) is None
    clock.now += HOME_HOLD_SECONDS - 1
    assert scanner.tick(QUIET) is None                           # nach eigenem Senden warten
    radio.return_channel = Channel(5)                            # Rückruf läuft
    clock.now += HOME_HOLD_SECONDS
    assert scanner.tick(QUIET) is None
    radio.return_channel = None
    clock.now += HOME_HOLD_SECONDS
    assert scanner.tick(QUIET).channel.talkgroup == 2623


def test_own_choice_becomes_home_and_switching_off_returns():
    clock = Clock()
    board = board_with(clock)
    radio = FakeRadio(FAVS)
    scanner = Scanner(board, radio, clock)
    scanner.set_enabled(True)
    clock.now += HOME_HOLD_SECONDS
    board.on_activity(event(91))
    scanner.tick(QUIET)
    assert scanner.set_enabled(False).kind == "back" and radio.channel.talkgroup == 262
    scanner.set_enabled(True)
    clock.now += HOME_HOLD_SECONDS
    scanner.tick(QUIET)
    radio.select(Channel(2623, "Hessen"))                        # selbst gewählt
    board.on_activity(event(91, active=False))
    clock.now += HANG_SECONDS * 2
    assert scanner.tick(QUIET) is None and scanner.jumped is None and radio.channel.talkgroup == 2623


def test_feed_hub_one_connection_for_all():
    made = []

    class Feed:
        def __init__(self, on_activity, on_state):
            self.on_activity, self.on_state, self.stopped = on_activity, on_state, False
            made.append(self)

        def start(self):
            self.on_state("on")

        def stop(self):
            self.stopped = True

    hub = FeedHub(Feed)
    seen = []
    hub.add_listener(seen.append)
    hub.add_listener(lambda _a: 1 / 0)                             # Fehler stört andere nicht
    assert hub.need("watch", True) and hub.need("scan", True) and len(made) == 1
    made[0].on_activity("x")
    assert seen == ["x"]
    assert hub.need("watch", False) and not made[0].stopped
    assert not hub.need("scan", False) and made[0].stopped and hub.state == "off"


def test_window_page_and_scan_key(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, radio = make_window(tmp_path)
    window.feed_hub._factory = lambda on_activity, on_state: SimpleNamespace(
        start=lambda: on_state("on"), stop=lambda: None)
    favorites = window.build_page("favorites")
    assert favorites is None or not hasattr(favorites, "activity_button")   # eigene Kachel (0.2.1.277)
    page = window.build_page("activity")
    assert "activity" in window.feed_hub.demand and page.state_label.text() == "Feed: verbunden"
    group = [c for c in window.radio.favorites() if c.call_type == "group"]
    assert len(page.list_buttons) == len(group)
    window.board.on_activity(event(group[-1].talkgroup))
    page.update_texts()
    assert "spricht: DL1ABC" in page.list_buttons[-1].text()
    page.mark(len(group) - 1)
    page.go_current()
    assert window.radio.channel.talkgroup == group[-1].talkgroup
    page.toggle_scan()
    assert window.scanner.enabled and page.scan_button.text() == "Scanner: ein"
    page.done(0)
    assert window.feed_hub.demand == frozenset({"scan"})
    window.refresh()
    assert "SCAN" in window.state_label.text()
    window.trigger(Action.SCAN)
    assert not window.scanner.enabled and not window.feed_hub.running
    window.close()
