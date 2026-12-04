"""DigiFunk – Funktionskatalog, Tastenbelegung, Einstellungen, Funkbedienung (Qt-frei)."""
from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, LABELS, label, parse_action
from carendmr.digifunk.bindings import BUTTONS, KeyBindings
from carendmr.digifunk.i18n import TEXTS, tr
from carendmr.digifunk.radio import Channel, DigiFunkRadio, DmrBackend, Heard, format_age
from carendmr.digifunk.settings import LastChannel, SettingsStore


def test_every_action_has_german_and_english_label():
    for action in Action:
        assert LABELS[action]["de"] and LABELS[action]["en"]
    assert label(Action.MUTE, "en") == "mute"


def test_every_text_has_german_and_english():
    for key, texts in TEXTS.items():
        assert texts.get("de") and texts.get("en"), key
    assert tr("minutes_ago", "de", n=3) == "vor 3 Min."


def test_ptt_is_not_assignable():
    assert Action.PTT not in ASSIGNABLE_ACTIONS
    assert parse_action("gibt_es_nicht") is None


def test_bindings_defaults_and_save(tmp_path):
    bindings = KeyBindings(tmp_path)
    assert set(bindings.as_dict()) == set(BUTTONS)
    assert bindings.action_for("R1") is Action.HOTLIST_1
    bindings.assign("R1", "long", Action.WHO_WAS_THAT)
    assert KeyBindings(tmp_path).action_for("R1", "long") is Action.WHO_WAS_THAT
    bindings.reset()
    assert KeyBindings(tmp_path).action_for("R1", "long") is Action.NONE


def test_bindings_ignore_unknown_entries(tmp_path):
    path = tmp_path / "config" / "digifunk_tasten.local.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"R1": {"short": "quatsch", "long": "mute"},
                                "X9": {"short": "menu"}, "L1": {"short": "ptt"}}), encoding="utf-8")
    bindings = KeyBindings(tmp_path)
    assert bindings.action_for("R1") is Action.HOTLIST_1
    assert bindings.action_for("R1", "long") is Action.MUTE
    assert bindings.action_for("L1") is Action.MENU   # PTT nicht belegbar


def test_bindings_survive_broken_file(tmp_path):
    path = tmp_path / "config" / "digifunk_tasten.local.json"
    path.parent.mkdir()
    path.write_text("{kaputt", encoding="utf-8")
    assert KeyBindings(tmp_path).action_for("R5") is Action.VOLUME_UP


def test_bindings_reject_invalid_assignments(tmp_path):
    bindings = KeyBindings(tmp_path)
    with pytest.raises(ValueError):
        bindings.assign("R1", "short", Action.PTT)
    with pytest.raises(ValueError):
        bindings.assign("Z1", "short", Action.MUTE)


def test_settings_roundtrip_and_validation(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.language == "de"
    store.update(language="en", last_channel=LastChannel("dmr", 262, 2, "group"))
    again = SettingsStore(tmp_path).settings
    assert again.language == "en" and again.last_channel.talkgroup == 262
    store.path.write_text(json.dumps({"language": "fr", "volume_step": 999,
                                      "last_channel": {"talkgroup": "x"}}), encoding="utf-8")
    broken = SettingsStore(tmp_path).settings
    assert broken.language == "de" and broken.volume_step == 50 and broken.last_channel.talkgroup == 0


class FakeBackend:
    name = "dmr"

    def __init__(self):
        self.connected = []
        self.tx = False
        self.ready = True
        self._volume = 100
        self._muted = False
        self.closed = False

    def connect(self, channel):
        self.connected.append(channel)
        return True

    def disconnect(self):
        self.connected.append(None)

    def start_tx(self):
        self.tx = self.ready
        return self.tx

    def stop_tx(self):
        self.tx = False

    def state(self):
        return ("transmitting" if self.tx else "connected"), ""

    def current(self):
        return Heard("DL1ABC", "Hans", "Augsburg", "Germany", 262, 37.0)

    def recent(self, count):
        return (Heard("DK7EE", "Axel", seconds=180.0),)

    def volume(self):
        return self._volume

    def set_volume(self, percent):
        self._volume = percent
        return percent

    def muted(self):
        return self._muted

    def set_muted(self, muted):
        self._muted = muted

    def channel_name(self, talkgroup):
        return {262: "Deutschland"}.get(talkgroup, "")

    def close(self):
        self.closed = True


@dataclass(frozen=True)
class FavItem:
    talkgroup: int
    name: str = ""
    timeslot: int = 2
    call_type: str = "group"


class FakeFavorites:
    def __init__(self, favorites=(), hotlist=(None, None, None, None)):
        self._favorites = tuple(favorites)
        self._hotlist = tuple(hotlist)

    def favorites(self, network):
        return self._favorites

    def hotlist(self, network):
        return self._hotlist


def make_radio(favorites=None, saved=None):
    backend = FakeBackend()
    radio = DigiFunkRadio({"dmr": backend}, favorites=favorites, run_async=lambda job: job(),
                          on_channel_changed=(lambda n, c: saved.append((n, c))) if saved is not None else None)
    return radio, backend


def test_hotlist_falls_back_to_default_channels():
    radio, backend = make_radio()
    hotlist = radio.hotlist()
    assert [c.talkgroup for c in hotlist] == [91, 9990, 262, 2623]
    assert hotlist[1].call_type == "private"   # Papagei nur als Privatruf
    radio.perform(Action.HOTLIST_2)
    assert backend.connected[-1].talkgroup == 9990


def test_hotlist_uses_saved_favorites():
    favorites = FakeFavorites([FavItem(262, "DL")], [None, FavItem(3100, "USA"), None, None])
    radio, backend = make_radio(favorites)
    assert radio.hotlist()[0] is None
    radio.perform(Action.HOTLIST_1)          # freier Platz: nichts passiert
    assert backend.connected == []
    radio.perform(Action.HOTLIST_2)
    assert backend.connected[-1] == Channel(3100, "USA")


def test_step_favorite_wraps_and_remembers_channel():
    saved = []
    radio, backend = make_radio(saved=saved)
    radio.perform(Action.NEXT_FAVORITE)
    assert radio.channel.talkgroup == 91
    radio.perform(Action.PREVIOUS_FAVORITE)
    assert radio.channel.talkgroup == 2623
    assert saved[-1] == ("dmr", radio.channel)


def test_select_talkgroup_uses_favorite_or_name():
    radio, backend = make_radio()
    radio.select_talkgroup(9990)
    assert backend.connected[-1].call_type == "private"
    radio.select_talkgroup(262)
    assert backend.connected[-1].name == "Deutschland"


def test_volume_and_mute():
    radio, backend = make_radio()
    radio.perform(Action.VOLUME_UP, volume_step=10)
    assert backend.volume() == 110
    radio.perform(Action.MUTE)
    assert backend.muted()
    radio.perform(Action.VOLUME_DOWN, volume_step=10)   # Lautstärke ändern hebt stumm auf
    assert not backend.muted() and backend.volume() == 100
    backend._volume = 5
    radio.change_volume(-10)
    assert backend.volume() == 0


def test_ptt_and_status():
    radio, backend = make_radio()
    radio.select(Channel(262))
    assert radio.ptt_pressed()
    status = radio.status()
    assert status.transmitting and status.channel_name == "Deutschland"
    radio.ptt_released()
    assert not radio.status().transmitting
    backend.ready = False
    assert not radio.ptt_pressed()


def test_ui_actions_are_left_to_window():
    radio, _ = make_radio()
    for action in (Action.MENU, Action.ENTER_TALKGROUP, Action.WHO_WAS_THAT, Action.NETWORK):
        assert radio.perform(action) is False


def test_single_network_does_not_switch():
    radio, backend = make_radio()
    assert radio.switch_network() == "dmr"
    assert backend.connected == []


def test_format_age():
    assert format_age(20, "de") == "gerade eben"
    assert format_age(200, "en") == "3 min ago"


class FakeOperation:
    def __init__(self):
        self.ready = True
        self.transmitting = False
        self.calls = []

    def connect(self, tg, ts, call_type):
        self.calls.append((tg, ts, call_type))
        return True

    def start_tx(self):
        self.transmitting = True

    def stop_tx(self):
        self.transmitting = False

    def connection_state(self):
        return "connected", "ok"

    def current_call(self):
        return None

    def recent_heard(self, count):
        return ()


class FakeNames:
    def cached(self, tg):
        return "World" if tg == 91 else ""


def test_dmr_backend_uses_box_operation():
    op = FakeOperation()
    backend = DmrBackend(None, operation=op, names=FakeNames())
    assert backend.connect(Channel(91, timeslot=1, call_type="group"))
    assert op.calls == [(91, 1, "group")]
    assert backend.start_tx() and backend.state()[0] == "transmitting"
    backend.stop_tx()
    assert backend.state() == ("connected", "ok")
    assert backend.channel_name(91) == "World"
    op.ready = False
    assert backend.start_tx() is False


def test_digifunk_does_not_change_box_code():
    """Konzept „Nichts kaputt machen“: DigiFunk importiert Box-Code nur."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "carendmr" / "box"
    for path in root.rglob("*.py"):
        assert "digifunk" not in path.read_text(encoding="utf-8"), path


def test_channel_name_looked_up_once_on_select():
    radio, backend = make_radio()
    calls = []
    original = backend.channel_name
    backend.channel_name = lambda tg: calls.append(tg) or original(tg)
    radio.select(Channel(262))
    for _ in range(5):
        assert radio.status().channel_name == "Deutschland"
    assert calls == [262]
