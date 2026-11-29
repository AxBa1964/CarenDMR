"""0.2.1.125: Anpassbare Bedienung – Signaltöne, Talkgroup-Ansage, Lautstärke-Stufen."""
from __future__ import annotations

from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.keypad.config import BehaviorConfig, load_keypad_config


class FakeOp:
    def __init__(self) -> None:
        self.talkgroup = None
        self.timeslot = 2
        self.call_type = "group"
        self.ready = True
        self.transmitting = False
        self._volume = 100

    @property
    def output_volume_percent(self) -> int:
        return self._volume

    def set_output_volume_percent(self, percent: int) -> int:
        self._volume = int(percent)
        return self._volume

    def start_tx(self) -> None:
        self.transmitting = True

    def stop_tx(self) -> None:
        self.transmitting = False


def _actions(tmp_path, **kwargs):
    favorites = BoxFavoritesService(tmp_path)
    if not favorites.favorites("dmr"):
        favorites.add_favorite("dmr", BoxChannel(9990, "Papagei", 2, "private"))
    voice = FakeVoice()
    actions = BoxKeypadActions(
        FakeOp(), favorites, Announcer(voice, synchronous=True),
        background=lambda f: f(), **kwargs,
    )
    return actions, voice


# ---------------------------------------------------- Talkgroup-Ansage

def test_talkgroup_mode_name_number(tmp_path):
    actions, voice = _actions(tmp_path, talkgroup_mode="name_nummer")
    actions.browse(+1)
    assert voice.spoken[-1] == "Papagei, 9990"


def test_talkgroup_mode_number_only(tmp_path):
    actions, voice = _actions(tmp_path, talkgroup_mode="nummer")
    actions.browse(+1)
    assert voice.spoken[-1] == "Talkgroup 9990"


def test_talkgroup_mode_name_only(tmp_path):
    actions, voice = _actions(tmp_path, talkgroup_mode="name")
    actions.browse(+1)
    assert voice.spoken[-1] == "Papagei"


# --------------------------------------------------------- Signaltöne

def test_signal_before_tx_can_be_disabled(tmp_path):
    order: list[str] = []
    actions, _voice = _actions(
        tmp_path, signal_before_tx=False,
        ptt_tone=lambda: order.append("tone"))
    actions.ptt_start()
    assert order == []                    # kein Signalton vorm Senden


def test_signal_after_tx_double_tone(tmp_path):
    order: list[str] = []
    actions, _voice = _actions(
        tmp_path, signal_after_tx=True,
        ptt_end_tone=lambda: order.append("end"))
    actions.ptt_start()
    actions.ptt_stop()
    assert order == ["end"]               # Doppelton nach dem Senden

    order.clear()
    actions2, _v = _actions(
        tmp_path, signal_after_tx=False,
        ptt_end_tone=lambda: order.append("end"))
    actions2.ptt_start()
    actions2.ptt_stop()
    assert order == []                    # abschaltbar


# --------------------------------------------------- Lautstärke-Stufen

def test_volume_levels_configurable(tmp_path):
    actions, voice = _actions(tmp_path, volume_levels=5)
    # 5 Stufen -> 400/5 = 80 % je Stufe. Start 100 % ~ Stufe 1 (round(100/80)=1).
    actions.volume_step(+1)
    assert voice.spoken[-1] == "Lautstärke 2."


# ----------------------------------------------------- Konfiguration

def test_config_behavior_defaults(tmp_path):
    behavior = load_keypad_config(tmp_path).behavior
    assert behavior.signal_before_tx and behavior.signal_after_tx
    assert behavior.talkgroup_announce == "name_nummer" and behavior.volume_levels == 10


def test_config_behavior_override(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        '{"bedienung": {"signalton_vor_senden": false, "doppelton_nach_senden": false,'
        ' "talkgroup_ansage": "nummer", "lautstaerke_stufen": 6}}',
        encoding="utf-8",
    )
    behavior = load_keypad_config(tmp_path).behavior
    assert behavior.signal_before_tx is False and behavior.signal_after_tx is False
    assert behavior.talkgroup_announce == "nummer" and behavior.volume_levels == 6


def test_behavior_provider_is_live(tmp_path):
    """0.2.1.138: Änderungen an der Bedienung wirken sofort (ohne Neustart)."""
    from carendmr.box.keypad.config import BehaviorConfig

    state = {"mode": "name_nummer"}
    actions, voice = _actions(
        tmp_path, behavior_provider=lambda: BehaviorConfig(talkgroup_announce=state["mode"]))
    actions.browse(+1)
    assert voice.spoken[-1] == "Papagei, 9990"
    state["mode"] = "name"                     # wie eine Web-Änderung
    actions.browse(+1)
    assert voice.spoken[-1] == "Papagei"       # sofort wirksam


def test_config_behavior_bad_mode_falls_back(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        '{"bedienung": {"talkgroup_ansage": "quatsch"}}', encoding="utf-8")
    assert load_keypad_config(tmp_path).behavior.talkgroup_announce == "name_nummer"
