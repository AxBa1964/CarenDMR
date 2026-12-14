"""0.2.1.199: Platz 1 + großer Kreis zusammen 3 s halten startet die Box neu."""
from __future__ import annotations

from pathlib import Path

from carendmr.box.keypad.actions import REBOOT_HINT, REBOOT_MESSAGE, BoxKeypadActions
from carendmr.box.keypad.controller import (
    FAV,
    FAV1_POWER,
    POWER,
    REBOOT_HOLD_SECONDS,
    KeypadController,
)

ROOT = Path(__file__).resolve().parents[1]


class _Actions:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def announcing(self) -> bool:
        return False

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append(name)

    def relevant(self) -> list[str]:
        return [c for c in self.calls if c != "clear_receive_mute"]


def _press_both(ctl, start=0.0):
    ctl.feed(FAV[0], True, start)
    ctl.feed(POWER, True, start + 0.05)


def test_halten_startet_neu():
    actions = _Actions()
    ctl = KeypadController(actions)
    _press_both(ctl)
    assert actions.relevant() == ["reboot_hint"]
    for t in (0.5, 1.0, 2.0, 2.9):
        ctl.tick(t)
    assert "reboot" not in actions.relevant()
    ctl.tick(0.05 + REBOOT_HOLD_SECONDS + 0.01)
    ctl.feed(FAV[0], False, 3.2)
    ctl.feed(POWER, False, 3.25)
    for t in (3.5, 4.0, 7.0):
        ctl.tick(t)
    # Genau ein Neustart; weder Favorit speichern/wählen noch Herunterfahren.
    assert actions.relevant() == ["reboot_hint", "reboot"]


def test_frueh_loslassen_bricht_ab():
    actions = _Actions()
    ctl = KeypadController(actions)
    _press_both(ctl)
    ctl.tick(1.0)
    ctl.feed(POWER, False, 1.5)
    ctl.feed(FAV[0], False, 1.6)
    for t in (2.0, 3.5, 5.0, 8.0):
        ctl.tick(t)
    assert actions.relevant() == ["reboot_hint"]


def test_reihenfolge_egal_kreis_zuerst():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(POWER, True, 0.0)
    ctl.feed(FAV[0], True, 0.1)
    ctl.tick(3.2)
    assert actions.relevant() == ["reboot_hint", "reboot"]


def test_platz1_allein_bleibt_unveraendert():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(FAV[0], True, 0.0)
    ctl.feed(FAV[0], False, 0.1)
    ctl.tick(0.5)
    assert actions.relevant() == ["select_hotlist"]
    actions.calls.clear()
    ctl.feed(FAV[0], True, 1.0)
    ctl.tick(1.8)
    ctl.feed(FAV[0], False, 1.9)
    assert actions.relevant() == ["save_hotlist"]


def test_kreis_lang_bleibt_herunterfahren():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(POWER, True, 0.0)
    ctl.tick(3.2)
    ctl.feed(POWER, False, 3.3)
    assert actions.relevant() == ["shutdown"]


def test_combo_name():
    assert FAV1_POWER == "fav1+power"


class _Say:
    def __init__(self) -> None:
        self.said: list[str] = []
        self.blocking: list[str] = []

    def announce(self, text, **_):
        self.said.append(text)

    def say_blocking(self, text):
        self.blocking.append(text)


def _actions(say, reboot):
    return BoxKeypadActions(object(), object(), say, reboot_action=reboot,
                            background=lambda f: f())


def test_aktion_spricht_erst_und_startet_dann_neu():
    say, order = _Say(), []
    reboot = lambda: order.append(("reboot", list(say.blocking)))
    acts = _actions(say, reboot)
    acts.reboot_hint()
    assert say.said == [REBOOT_HINT]
    acts.reboot()
    assert order == [("reboot", [REBOOT_MESSAGE])]


def test_aktion_ohne_neustart_funktion():
    say = _Say()
    _actions(say, None).reboot()
    assert say.said == ["Neustart ist hier nicht verfügbar."]


def test_aktion_fehler_wird_angesagt():
    say = _Say()

    def boom():
        raise RuntimeError("kaputt")

    _actions(say, boom).reboot()
    assert say.said == ["Neustart nicht möglich: kaputt"]


def test_runner_nutzt_system_neustart():
    runner = (ROOT / "carendmr" / "box" / "keypad" / "runner.py").read_text(encoding="utf-8")
    assert "reboot_action=system_control.reboot if hw.reboot else None," in runner
