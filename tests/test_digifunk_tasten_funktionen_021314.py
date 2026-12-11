"""DigiFunk – Gehäuse-Tasten belegt: AGC, Herz, DMR/YSF direkt, Seiten per Taste (0.2.1.314)."""
from __future__ import annotations

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, PAGE_ACTIONS, Action, label
from carendmr.digifunk.bindings import BUTTONS, CASE_BUTTONS, KeyBindings
from carendmr.digifunk.window import MENU_TILES, SETTINGS_TILES
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


class FakeAgcAudio:
    def __init__(self, enabled=False):
        self.enabled = enabled

    def agc_enabled(self):
        return self.enabled

    def set_agc_enabled(self, enabled):
        self.enabled = bool(enabled)


# ------------------------------------------------------------ Katalog/Vorbelegung
def test_new_actions_assignable_with_labels():
    for action in (Action.AGC, Action.BUDDY, Action.NETWORK_DMR, Action.NETWORK_YSF):
        assert action in ASSIGNABLE_ACTIONS
    assert label(Action.NETWORK_YSF) == "auf YSF"
    assert label(Action.PAGE_ACTIVITY) == "Seite: Aktivität"


def test_every_menu_tile_has_a_page_action():
    assert set(PAGE_ACTIONS.values()) == set(MENU_TILES) | set(SETTINGS_TILES)
    assert all(action in ASSIGNABLE_ACTIONS for action in PAGE_ACTIONS)


def test_case_defaults_from_axel(tmp_path):
    bindings = KeyBindings(tmp_path)
    assert bindings.action_for("SAVE") is Action.LOG_QSO
    assert bindings.action_for("BUDDY") is Action.BUDDY
    assert bindings.action_for("DMR") is Action.NETWORK_DMR
    assert bindings.action_for("YSF") is Action.NETWORK_YSF
    assert bindings.action_for("AGC") is Action.AGC
    assert bindings.action_for("FN") is Action.NONE and bindings.action_for("FUNC") is Action.NONE


# ------------------------------------------------------------ Fenster
def test_agc_key_toggles_and_shows_in_status(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    backend.audio = FakeAgcAudio(False)
    window.trigger(Action.AGC)
    assert backend.audio.enabled is True
    assert "Automatische Lautstärke: ein" in window.message_label.text()
    window.refresh()
    assert "AGC" in window.state_label.text()
    window.trigger(Action.AGC)
    assert backend.audio.enabled is False
    window.refresh()
    assert "AGC" not in window.state_label.text()


def test_agc_without_audio(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    backend.audio = None
    assert window.toggle_agc() is None
    assert "nicht einstellbar" in window.message_label.text()


def test_buddy_key_adds_speaking_station_without_notify(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    monkeypatch.setattr(window, "confirm_buddy", lambda *a: True)   # Rückfrage seit 0.2.1.317
    window.refresh()
    friend = window.add_buddy()
    assert friend is not None and friend.callsign == "DL1ABC" and friend.name == "Hans"
    stored = window.friendwatch.watchlist.entries()
    assert stored[-1].callsign == "DL1ABC" and stored[-1].notify is False
    assert "Funkfreund" in window.message_label.text()
    assert window.add_buddy() is None                      # schon drin: Meldung, kein Absturz
    assert "schon" in window.message_label.text()


def test_network_keys_go_direct(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    assert window.go_network("dmr") == "dmr"
    assert "Schon im DMR-Netz" in window.message_label.text()
    assert window.go_network("ysf") == "dmr"               # YSF nicht eingerichtet
    assert "YSF" in window.message_label.text()
    used = []
    monkeypatch.setattr(type(window.radio), "networks", property(lambda self: ("dmr", "ysf")))
    monkeypatch.setattr(window.radio, "use_network", lambda name, disconnect=False: used.append(name) or name)
    window.go_network("ysf")
    assert used == ["ysf"]


def test_page_key_opens_tile_and_returns_home(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    opened, menus = [], []
    monkeypatch.setattr(window, "open_page", lambda key: opened.append(key) or True)
    monkeypatch.setattr(window, "open_menu", lambda: menus.append(True))
    window.trigger(Action.PAGE_ACTIVITY)
    window.trigger(Action.PAGE_SOUND)
    assert opened == ["activity", "sound"]
    assert menus == []                                      # „Zurück“ → Hauptansicht, kein Menü
    settings = []
    monkeypatch.setattr(window, "open_settings_menu", lambda: settings.append(True) or True)
    window.trigger(Action.PAGE_SETTINGS)
    assert settings == [True]


# ------------------------------------------------------------ Tasten belegen
def test_keys_page_shows_only_case_keys_with_expanders(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, hardware = make_panel_window(tmp_path)
    assert window.build_page("keys").buttons == BUTTONS     # ohne Expander: alle
    hardware.expander = object()
    page = window.build_page("keys")
    assert page.buttons == CASE_BUTTONS
    assert ("R1", "short") not in page.slot_buttons
    assert page.learn("R1", "short") is False


def test_choice_shows_where_action_is_used(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, hardware = make_panel_window(tmp_path)
    hardware.expander = object()
    page = window.build_page("keys")
    page.bindings.assign("F9", "long", Action.PAGE_ACTIVITY)
    assert page.option_text(Action.MUTE) == "stumm   (Stumm · kurz)"
    assert page.option_text(Action.PAGE_ACTIVITY) == "Seite: Aktivität   (F9 · lang)"
    assert page.option_text(Action.PAGE_ACTIVITY, skip=("F9", "long")) == "Seite: Aktivität"
    assert page.option_text(Action.NONE) == "keine Funktion"
    assert page.option_text(Action.SCAN) == "Scanner ein/aus"
