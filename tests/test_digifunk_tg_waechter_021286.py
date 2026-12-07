"""DigiFunk – TG-Wächter: wichtige TGs melden, auf den Hauskanal springen (Wunsch 07.12.2026, 0.2.1.286)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.digifunk.scanner import ActivityBoard
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.tg_guard import ALERT_REPEAT_SECONDS, TalkgroupGuard
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_scanner_021265 import Clock, event


def board_with(clock, *tgs):
    board = ActivityBoard(clock)
    board.set_talkgroups(tgs)
    return board


def test_alert_only_after_three_seconds_once_per_transmission():
    clock = Clock()
    board = board_with(clock, 26538)
    guard = TalkgroupGuard()
    board.on_activity(event(26538, call="DL1ABC"))
    clock.now += 2
    assert guard.check(board, (26538,), 0, 262, False) == []          # Antasten zählt nicht
    clock.now += 2
    (hit,) = guard.check(board, (26538,), 0, 262, False)
    assert (hit.kind, hit.talkgroup, hit.station) == ("alert", 26538, "DL1ABC")
    assert guard.check(board, (26538,), 0, 262, False) == []          # derselbe Durchgang
    board.on_activity(event(26538, call="DL1ABC", active=False))
    clock.now += 60
    board.on_activity(event(26538, call="DO4ADK", session="s2"))
    clock.now += 4
    assert guard.check(board, (26538,), 0, 262, False) == []          # 10 Min. Ruhe je TG
    board.on_activity(event(26538, call="DO4ADK", session="s2", active=False))
    clock.now += ALERT_REPEAT_SECONDS
    board.on_activity(event(26538, call="DO4ADK", session="s3"))
    clock.now += 4
    assert [e.kind for e in guard.check(board, (26538,), 0, 262, False)] == ["alert"]


def test_no_alert_on_own_talkgroup():
    clock = Clock()
    board = board_with(clock, 262)
    board.on_activity(event(262))
    clock.now += 5
    assert TalkgroupGuard().check(board, (262,), 0, 262, False) == []


def test_home_jumps_only_when_quiet_else_alert():
    clock = Clock()
    board = board_with(clock, 2623, 26538)
    board.on_activity(event(2623, call="DL1ABC"))
    board.on_activity(event(26538, call="DO4ADK", session="s2"))
    clock.now += 4
    events = TalkgroupGuard().check(board, (26538,), 2623, 262, False)
    assert [(e.kind, e.talkgroup) for e in events] == [("jump", 2623), ("alert", 26538)]
    busy = TalkgroupGuard().check(board, (), 2623, 262, True)         # eigener Kanal belegt / Senden
    assert [(e.kind, e.talkgroup) for e in busy] == [("alert", 2623)]


def test_settings_defaults(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.spectrum_alerts == () and store.settings.spectrum_home == 0
    assert store.settings.spectrum_alert_speech
    store.update(spectrum_alerts=(26538,), spectrum_home=2623, spectrum_alert_speech=False)
    again = SettingsStore(tmp_path).settings
    assert again.spectrum_alerts == (26538,) and again.spectrum_home == 2623 and not again.spectrum_alert_speech


class Speech:
    def __init__(self):
        self.said = []

    def say(self, text, lang):
        self.said.append(text)


def test_window_jumps_to_home_and_stays(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.actions import Action

    window, backend, radio = make_window(tmp_path)
    backend.current = lambda: None                                  # eigener Kanal ruhig
    window.feed_hub._factory = lambda on_activity, on_state: SimpleNamespace(
        start=lambda: on_state("on"), stop=lambda: None)
    clock = Clock()
    window.board._clock = clock
    window.trigger(Action.HOTLIST_1)
    start = radio.channel
    speech = Speech()
    window.speech = speech
    window.settings.update(spectrum_alerts=(26538,), spectrum_home=2623)
    window.refresh()
    assert "guard" in window.feed_hub.demand and {2623, 26538} <= set(window.board.talkgroups)
    window.board.on_activity(event(2623, call="DL1ABC"))
    clock.now += 4
    window.refresh()
    assert radio.channel.talkgroup == 2623 and radio.return_channel == start
    assert window.message_label.text().startswith("Hauskanal TG 2623")
    assert speech.said and "gewechselt" in speech.said[-1]
    window.board.on_activity(event(2623, call="DL1ABC", active=False))
    clock.now += 60
    window.refresh()
    assert radio.channel.talkgroup == 2623                          # bleibt dort
    window.board.on_activity(event(26538, call="DO4ADK", session="s2"))
    clock.now += 4
    window.settings.update(spectrum_alert_speech=False)
    count = len(speech.said)
    window.refresh()
    assert window.message_label.text() == "Auf TG 26538 spricht DO4ADK."
    assert len(speech.said) == count                                # Sprache aus
    assert window._offer_talkgroup == 26538                         # „Hinwechseln“ angeboten
    window.settings.update(spectrum_alerts=(), spectrum_home=0)
    window.refresh()
    assert "guard" not in window.feed_hub.demand
    window.close()


def test_list_page_marks(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, radio = make_window(tmp_path)
    page = pages.SpectrumListPage(None, "de", window.settings, radio.favorites,
                                  channel_name=radio.backend.channel_name)
    assert not page.alert_button.isEnabled()
    page.mark(1)
    tg = page.talkgroups()[1]
    page.alert_button.click()
    page.home_button.click()
    assert window.settings.settings.spectrum_alerts == (tg,) and window.settings.settings.spectrum_home == tg
    assert page.list_buttons[1].text().endswith("· Hauskanal, melden")
    page.mark(0)
    page.home_button.click()                                        # nur ein Hauskanal
    assert window.settings.settings.spectrum_home == page.talkgroups()[0]
    page.speech_button.click()
    assert not window.settings.settings.spectrum_alert_speech
    page.remove_current()                                           # Markierung geht mit weg
    assert window.settings.settings.spectrum_home == 0
    page.reject()
    window.close()
