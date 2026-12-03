"""0.2.1.203: Bei Neustart und Löschen zählen die 3 s erst nach der Rückfrage.

Pi 03.12.2026: Die Haltezeit lief schon während der Ansage – war sie fertig,
waren die 3 s vorbei und Abbrechen nach dem Zuhören unmöglich.
"""
from __future__ import annotations

import threading

from carendmr.box.keypad.announce import Announcer
from carendmr.box.keypad.controller import (
    DELETE_HOLD_SECONDS,
    FAV,
    INFO,
    POWER,
    REBOOT_HOLD_SECONDS,
    X,
    KeypadController,
)


class _Spy:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.speaking = False

    def clear_receive_mute(self) -> bool:
        return False

    def announcing(self) -> bool:
        return self.speaking

    def reboot_hint(self):
        self.calls.append("reboot_hint")
        self.speaking = True           # Rückfrage wird gesprochen

    def delete_hint(self):
        self.calls.append("delete_hint")
        self.speaking = True

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append(name)


def _hold(first, second, hint, final, hold):
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(first, True, 0.0)
    ctl.feed(second, True, 0.05)
    assert spy.calls == [hint]
    # Ansage dauert 4 s – länger als die Haltezeit.
    for t in (1.0, 2.0, 3.5, 4.0):
        ctl.tick(t)
    assert final not in spy.calls
    spy.speaking = False               # Ansage fertig bei 4,0 s
    ctl.tick(4.1)
    ctl.tick(4.1 + hold - 0.2)
    assert final not in spy.calls      # jetzt noch abbrechbar
    ctl.tick(4.1 + hold + 0.01)
    assert spy.calls == [hint, final]
    return spy, ctl


def test_neustart_zaehlt_ab_ansage_ende():
    _hold(FAV[0], POWER, "reboot_hint", "reboot", REBOOT_HOLD_SECONDS)


def test_loeschen_zaehlt_ab_ansage_ende():
    _hold(X, INFO, "delete_hint", "delete_favorite", DELETE_HOLD_SECONDS)


def test_nach_ansage_loslassen_bricht_ab():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.feed(INFO, True, 0.05)
    ctl.tick(3.5)
    spy.speaking = False
    ctl.tick(4.0)
    ctl.feed(INFO, False, 5.0)          # nach dem Zuhören losgelassen
    ctl.feed(X, False, 5.1)
    for t in (6.0, 8.0, 12.0):
        ctl.tick(t)
    assert spy.calls == ["delete_hint"]


class _SlowVoice:
    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def speak(self, text, stop):
        self.started.set()
        self.release.wait(2.0)


def test_ansager_meldet_besetzt():
    voice = _SlowVoice()
    say = Announcer(voice)
    try:
        assert say.busy is False
        say.announce("Rückfrage")
        assert say.busy is True        # wartet oder spricht
        assert voice.started.wait(2.0)
        assert say.busy is True
        voice.release.set()
        for _ in range(200):
            if not say.busy:
                break
            threading.Event().wait(0.01)
        assert say.busy is False
    finally:
        say.close()
