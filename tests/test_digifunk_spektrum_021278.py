"""DigiFunk – Spektrum in der Hauptansicht (Wunsch 07.12.2026, 0.2.1.278)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.digifunk import window as window_module
from carendmr.digifunk.radio import Channel
from carendmr.digifunk.scanner import ActivityBoard
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.spectrum import (
    IDLE_LEVEL,
    MAX_TALKGROUPS,
    SpectrumBar,
    parse_talkgroups,
    spectrum_bars,
    spectrum_talkgroups,
)
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_scanner_021265 import Clock, event


def test_bar_active_only_after_three_seconds_then_decays():
    clock = Clock()
    board = ActivityBoard(clock)
    board.set_talkgroups([262, 91])
    board.on_activity(event(262))
    clock.now += 2
    bar = spectrum_bars(board, [262])[0]
    assert not bar.active and bar.level == IDLE_LEVEL          # Kerchunk: kein QSO
    clock.now += 2
    bar, quiet = spectrum_bars(board, [262, 91])
    assert bar.active and bar.level == 1.0 and bar.station == "DL1ABC"
    assert not quiet.active and quiet.level == IDLE_LEVEL
    board.on_activity(event(262, active=False))
    clock.now += 2
    bar = spectrum_bars(board, [262])[0]
    assert not bar.active and 0.4 < bar.level < 0.6             # klingt ab
    clock.now += 10
    assert spectrum_bars(board, [262])[0].level == IDLE_LEVEL    # kein Verlauf


def test_short_transmission_does_not_decay_either():
    clock = Clock()
    board = ActivityBoard(clock)
    board.set_talkgroups([262])
    board.on_activity(event(262))
    clock.now += 1
    board.on_activity(event(262, active=False))
    assert spectrum_bars(board, [262])[0].level == IDLE_LEVEL


def test_describe():
    assert SpectrumBar(262, 1.0, True, "DL1ABC").describe("de") == "TG 262: läuft gerade (DL1ABC)"
    assert SpectrumBar(91, IDLE_LEVEL, False).describe("en") == "TG 91: quiet"


def test_talkgroup_list_and_parsing():
    favorites = [Channel(262), Channel(9990, call_type="private"), Channel(91), Channel(262)]
    assert spectrum_talkgroups((), favorites) == (262, 91)         # Privatrufe nicht
    assert spectrum_talkgroups((2623, 91), favorites) == (2623, 91)
    assert len(spectrum_talkgroups(tuple(range(1, 40)), ())) == MAX_TALKGROUPS
    assert parse_talkgroups([262, "91", "x", -1, 262, None]) == (262, 91)
    assert parse_talkgroups("kaputt") == ()


def test_settings_defaults(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.main_tab == "recent" and store.settings.spectrum_talkgroups == ()
    store.update(main_tab="spectrum", spectrum_talkgroups=(262, 91))
    again = SettingsStore(tmp_path).settings
    assert again.main_tab == "spectrum" and again.spectrum_talkgroups == (262, 91)


def fake_feed(window):
    window.feed_hub._factory = lambda on_activity, on_state: SimpleNamespace(
        start=lambda: on_state("on"), stop=lambda: None)


def test_tabs_switch_view_and_feed(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    fake_feed(window)
    assert window.lower_stack.currentIndex() == 0 and not window.feed_hub.running
    window.tab_buttons["spectrum"].click()
    assert window.lower_stack.currentIndex() == 1
    assert "spectrum" in window.feed_hub.demand and window.feed_hub.running
    assert window.settings.settings.main_tab == "spectrum"
    assert set(window.spectrum_talkgroups()) <= set(window.board.talkgroups)
    window.tab_buttons["recent"].click()
    assert window.lower_stack.currentIndex() == 0 and not window.feed_hub.running
    from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label

    assert Action.MAIN_TAB in ASSIGNABLE_ACTIONS and label(Action.MAIN_TAB) == "Zuletzt gehört / Spektrum"
    window.trigger(Action.MAIN_TAB)                                # belegbare Taste: hin …
    assert window.lower_stack.currentIndex() == 1
    window.trigger(Action.MAIN_TAB)                                # … und zurück
    assert window.lower_stack.currentIndex() == 0
    window.close()


def test_tap_asks_before_switching(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk.actions import Action

    window, _backend, radio = make_window(tmp_path)
    window.trigger(Action.HOTLIST_1)                               # erster Favorit: TG-Gruppenruf
    assert radio.channel is not None and radio.channel.talkgroup != 2623
    answers = []
    monkeypatch.setattr(window_module.ConfirmDialog, "ask",
                        staticmethod(lambda parent, lang, question: answers.append(question) or ok[0]))
    ok = [False]
    window.ask_spectrum_switch(2623)
    assert answers == ["Auf TG 2623 wechseln?"] and radio.channel.talkgroup != 2623   # Nein
    ok[0] = True
    window.ask_spectrum_switch(2623)
    assert radio.channel.talkgroup == 2623 and radio.return_channel is not None
    window.ask_spectrum_switch(2623)                               # schon dort → nicht fragen
    assert len(answers) == 2 and window.message_label.text() == "Du bist schon auf TG 2623."
    window.close()


def test_view_maps_taps_to_bars(qt):  # noqa: F811
    from carendmr.digifunk.spectrum_view import SpectrumView

    chosen = []
    view = SpectrumView(chosen.append, "de")
    view.resize(600, 200)
    view.set_bars([SpectrumBar(262, 1.0, True), SpectrumBar(91, IDLE_LEVEL, False)], "de")
    rects = view.bar_rects()
    assert len(rects) == 2
    center = rects[1].center()
    assert view.talkgroup_at(center.x(), center.y()) == 91
    view.grab()                                                    # Zeichnen ohne Fehler


def test_list_page_edits_spectrum_talkgroups(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import dialogs, pages

    window, _backend, radio = make_window(tmp_path)
    activity = window.activity_page(window)
    assert activity.spectrum_button.text() == "Spektrum-TGs …"
    page = pages.SpectrumListPage(activity, "de", window.settings, radio.favorites)
    favs = window.spectrum_talkgroups()
    assert [b.text().split()[:2] for b in page.list_buttons] == [["TG", str(tg)] for tg in favs]
    assert page.list_buttons[0].text() == "TG 91 World"            # Name seit 0.2.1.279
    assert page.source_label.text() == "Zurzeit: die TGs aus Meine Gruppen."
    assert not page.reset_button.isEnabled() and not page.remove_button.isEnabled()

    class Pad:
        def __init__(self, *args, **kwargs):
            pass

        def exec(self):
            return dialogs.QDialog.DialogCode.Accepted

        def talkgroup(self):
            return 26232

    monkeypatch.setattr(dialogs, "NumberPad", Pad)
    page.add_talkgroup()
    assert window.settings.settings.spectrum_talkgroups == favs + (26232,)
    assert page.source_label.text() == "" and page.reset_button.isEnabled()
    page.mark(0)
    page.remove_current()
    assert window.settings.settings.spectrum_talkgroups == favs[1:] + (26232,)
    window.settings.update(spectrum_talkgroups=tuple(range(1, MAX_TALKGROUPS + 1)))
    page.rebuild()
    page.add_talkgroup()
    assert page.message_label.text() == "Höchstens 24 TGs."
    assert len(window.settings.settings.spectrum_talkgroups) == MAX_TALKGROUPS
    page.reset()
    assert window.settings.settings.spectrum_talkgroups == ()
    page.reject()
    activity.reject()
    window.close()
