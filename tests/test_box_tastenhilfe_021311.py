"""0.2.1.311: Tastenhilfe – Info dreimal kurz liest alle Tasten vor; jeder Tastendruck beendet sie."""
from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

from carendmr.box.keypad.actions import HELP_TAG, KEY_HELP, BoxKeypadActions
from carendmr.box.keypad.announce import Announcer
from carendmr.box.keypad.controller import FAV, INFO, POWER, PTT, X, KeypadController

ROOT = Path(__file__).resolve().parents[1]


class _Voice:
    """Spricht „blockierend", bis gestoppt oder freigegeben."""

    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.release = threading.Event()

    def speak(self, text, stop) -> None:
        self.spoken.append(str(text))
        while not stop.is_set() and not self.release.is_set():
            stop.wait(0.01)


class _Op:
    ready = True
    transmitting = False
    receive_muted = False

    def set_receive_muted(self, muted):
        self.receive_muted = muted

    def __init__(self) -> None:
        self.calls: list[str] = []

    def start_tx(self):
        self.calls.append("tx")

    def stop_tx(self):
        pass


def _setup():
    voice = _Voice()
    announcer = Announcer(voice)
    op = _Op()
    actions = BoxKeypadActions(op, SimpleNamespace(), announcer, background=lambda f: f())
    return KeypadController(actions), actions, announcer, voice, op


def _wait(predicate, timeout=2.0):
    import time

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def _triple_info(ctl, start=0.0):
    for i in range(3):
        ctl.feed(INFO, True, start + i * 0.2)
        ctl.feed(INFO, False, start + i * 0.2 + 0.05)


def test_hilfe_nennt_alle_tasten_und_griffe():
    text = " ".join(KEY_HELP)
    for word in ("Platz eins bis vier", "blättern", "lauter und leiser", "Senden", "wo bin ich",
                 "wer war das", "Talkgroup-Nummer", "Box ausschalten", "WLAN-Einrichtung",
                 "Neustart", "Fernwartung", "Favoriten löschen", "Sprachbefehl", "Info dreimal",
                 "Jeder Tastendruck beendet die Hilfe"):
        assert word in text, word


def test_info_dreimal_startet_hilfe_in_teilen():
    ctl, actions, announcer, voice, _op = _setup()
    try:
        _triple_info(ctl)
        assert _wait(lambda: voice.spoken[:1] == [KEY_HELP[0]])
        assert actions.help_running() and announcer.tag_active(HELP_TAG)
        voice.release.set()
        assert _wait(lambda: len(voice.spoken) == len(KEY_HELP))
        assert voice.spoken == list(KEY_HELP)
        assert _wait(lambda: not actions.help_running())
    finally:
        voice.release.set()
        announcer.close()


def test_tastendruck_beendet_hilfe_und_loest_nichts_aus():
    ctl, actions, announcer, voice, op = _setup()
    try:
        _triple_info(ctl)
        assert _wait(lambda: actions.help_running() and voice.spoken)
        ctl.feed(PTT, True, 2.0)          # sendet NICHT, beendet nur die Hilfe
        assert _wait(lambda: not actions.help_running())
        ctl.feed(PTT, False, 2.5)
        ctl.tick(3.0)
        assert op.calls == []
        assert len(voice.spoken) < len(KEY_HELP)
        # Danach wirken die Tasten wieder normal.
        voice.release.set()
        ctl.feed(PTT, True, 4.0)
        assert op.calls == ["tx"]
    finally:
        voice.release.set()
        announcer.close()


def test_jede_taste_beendet_hilfe():
    for key in (FAV[0], X, POWER, INFO):
        ctl, actions, announcer, voice, _op = _setup()
        try:
            _triple_info(ctl)
            assert _wait(lambda: actions.help_running())
            ctl.feed(key, True, 2.0)
            assert _wait(lambda: not actions.help_running()), key
            ctl.feed(key, False, 2.1)
        finally:
            voice.release.set()
            announcer.close()


def test_ohne_hilfe_keine_verschluckten_tasten():
    ctl, _actions, announcer, voice, op = _setup()
    try:
        voice.release.set()
        ctl.feed(PTT, True, 0.0)
        assert op.calls == ["tx"]
    finally:
        announcer.close()


def test_andere_ansage_ist_keine_hilfe():
    voice = _Voice()
    announcer = Announcer(voice)
    try:
        announcer.announce("Talkgroup 262")
        assert _wait(lambda: voice.spoken)
        assert not announcer.tag_active(HELP_TAG)
    finally:
        voice.release.set()
        announcer.close()


def test_handbuch_und_kurzuebersicht():
    text = (ROOT / "docs" / "box" / "CARENDMR_BOX_HANDBUCH.md").read_text(encoding="utf-8")
    assert "- Info dreimal: Tastenhilfe" in text
