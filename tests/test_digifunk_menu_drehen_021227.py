"""DigiFunk – „Menü“ als Eintrag der Drehliste in der Hauptansicht (0.2.1.227)."""
from __future__ import annotations

from carendmr.digifunk.panel import KNOB, PanelEvent
from carendmr.digifunk.window import BROWSE_MENU
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


def test_rotation_runs_in_a_circle_through_menu_and_favorites(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    favorites = window.radio.favorites()
    window.radio.select(favorites[0])                  # 91 verbunden
    seen = [window.browse(1) for _ in range(len(favorites) + 1)]
    labels = [e if e is BROWSE_MENU else e.talkgroup for e in seen]
    expected_tgs = [c.talkgroup for c in favorites[1:]]
    assert labels == [*expected_tgs, BROWSE_MENU, favorites[0].talkgroup]
    assert window.browse(-1) is BROWSE_MENU            # rückwärts wieder auf „Menü“
    assert "Menü" in window.message_label.text()
    assert window.menu_button.property("marked")
    window.close()


def test_press_on_menu_entry_opens_menu(qt, tmp_path, monkeypatch):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    opened = []
    monkeypatch.setattr(window, "open_menu", lambda: opened.append(True))
    window.radio.select(window.radio.favorites()[0])
    count = len(backend.connected)
    assert window.browse(-1) is BROWSE_MENU            # vom ersten Favoriten zurück = Menü
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))
    assert opened == [True]
    assert len(backend.connected) == count             # nichts verbunden
    assert not window.menu_button.property("marked")
    window.browse(1)                                    # Menü → nächster Favorit
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))
    assert opened == [True] and len(backend.connected) == count + 1
    window.close()


def test_without_channel_rotation_starts_at_menu(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    favorites = window.radio.favorites()
    assert window.browse(1).talkgroup == favorites[0].talkgroup
    window._browse = None
    assert window.browse(-1).talkgroup == favorites[-1].talkgroup
    window.close()
