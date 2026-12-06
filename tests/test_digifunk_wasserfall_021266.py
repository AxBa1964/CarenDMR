"""DigiFunk – Wasserfall: Aktivitäts-Zeitleiste je Favoriten-TG (Idee 12, 0.2.1.266)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.scanner import ActivityBoard, waterfall_rows
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_scanner_021265 import Clock, event


def test_rows_place_spans_on_timeline():
    clock = Clock()
    board = ActivityBoard(clock)
    board.set_talkgroups([262, 91])
    board.on_activity(event(262))
    clock.now += 60
    board.on_activity(event(262, active=False))
    clock.now += 4 * 60
    board.on_activity(event(91, session="s2"))
    clock.now += 60
    rows = waterfall_rows(board, [Channel(262, "Deutschland"), Channel(91, "Weltweit")], 10)
    assert [r.label for r in rows] == ["262 Deutschland", "91 Weltweit"]
    (start, end, active), = rows[0].blocks
    assert round(start, 2) == 0.4 and round(end, 2) == 0.5 and not active
    assert round(rows[0].busy_percent) == 10 and rows[0].count == 1
    (start, end, active), = rows[1].blocks
    assert round(start, 2) == 0.9 and end == 1.0 and active
    clock.now += 10 * 60                                   # aus dem Fenster gelaufen
    assert waterfall_rows(board, [Channel(262)], 10)[0].blocks == ()
    assert waterfall_rows(board, [Channel(262)], 30)[0].count == 1


def test_settings_defaults(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.waterfall_minutes == 30 and not store.settings.activity_always
    store.update(waterfall_minutes=60, activity_always=True)
    again = SettingsStore(tmp_path).settings
    assert again.waterfall_minutes == 60 and again.activity_always


def test_page_switches_view_range_and_always(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    window.feed_hub._factory = lambda on_activity, on_state: SimpleNamespace(
        start=lambda: on_state("on"), stop=lambda: None)
    assert not window.feed_hub.running                       # Vorgabe: nicht ständig
    page = window.activity_page(window)
    assert page.view_button.text() == "Ansicht: Wasserfall"
    group = [c for c in window.radio.favorites() if c.call_type == "group"]
    window.board.on_activity(event(group[0].talkgroup))
    page.toggle_view()
    assert page.show_waterfall and page.view_button.text() == "Ansicht: Liste"
    assert page.waterfall.rows[0].blocks and "1 Durchgänge" in page.waterfall.accessibleDescription()
    page.waterfall.resize(600, 300)
    page.waterfall.grab()                                    # zeichnet ohne Fehler
    page.next_range()
    assert page.range_button.text() == "Zeitraum: 60 Min." and page.waterfall.minutes == 60
    page.toggle_always()
    assert window.settings.settings.activity_always and page.always_button.text() == "Immer mitschreiben: ein"
    page.done(0)
    assert window.feed_hub.demand == frozenset({"always"})
    page = window.activity_page(window)
    page.toggle_always()
    page.done(0)
    assert not window.feed_hub.running
    window.close()
