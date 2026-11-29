"""0.2.1.139: Verbindungen serialisieren (kein Boot-Wettlauf) und robustes Dispatch
(ein Fehler in einer Aktion legt die Tastenerkennung nicht lahm)."""
from __future__ import annotations

import threading
import time

from carendmr.box.keypad.controller import KeypadController
from carendmr.box.operation import BoxOperation


# ------------------------------------------- Verbindung serialisiert

class _Snapshot:
    can_transmit = True
    can_edit_parameters = True


class _FakeController:
    def __init__(self) -> None:
        self.active = False
        self.overlap = False
        self.calls = 0

    def snapshot(self):
        return _Snapshot()

    def connect(self, talkgroup, timeslot, call_type):
        self.calls += 1
        if self.active:
            self.overlap = True
        self.active = True
        time.sleep(0.05)
        self.active = False

    def disconnect(self, *, wait_timeout=None):
        pass


class _FakeCore:
    def __init__(self, controller):
        self.controller = controller
        self.events = None


def test_connect_is_serialized():
    controller = _FakeController()
    op = BoxOperation(".", core=_FakeCore(controller), say=lambda *_: None,
                      announce_connect=False)
    threads = [threading.Thread(target=lambda: op.connect(262)) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert controller.calls == 4
    assert controller.overlap is False     # nie gleichzeitig


# --------------------------------------------- Robustes Dispatch

class _BoomActions:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def who_was_that(self):
        raise RuntimeError("boom")

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, *args))


def test_action_error_does_not_break_recognizer():
    actions = _BoomActions()
    controller = KeypadController(actions)
    # X kurz -> who_was_that() wirft -> wird abgefangen
    controller.feed("x", True, 0.0)
    controller.feed("x", False, 0.05)
    # Danach muss eine andere Taste weiter funktionieren
    controller.feed("louder", True, 1.0)
    controller.feed("louder", False, 1.05)
    assert ("volume_step", 1) in actions.calls
