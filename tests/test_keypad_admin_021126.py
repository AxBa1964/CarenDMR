"""0.2.1.126: Affengriff startet die Web-Verwaltung; Dreifachklick-Geste."""
from __future__ import annotations

from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad import (
    POWER, FakeButtonSource, Gesture, GestureRecognizer, KeyConfig,
    KeypadController, pump,
)
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.keypad.controller import default_key_configs


def _recorder():
    events: list[tuple[str, Gesture]] = []
    return events, (lambda key, gesture: events.append((key, gesture)))


# ------------------------------------------------- Dreifachklick-Geste

def test_triple_click_emits_triple():
    events, on = _recorder()
    rec = GestureRecognizer({"p": KeyConfig(has_triple=True, double_window=0.35)}, on)
    rec.feed("p", True, 0.0); rec.feed("p", False, 0.05)
    rec.feed("p", True, 0.15); rec.feed("p", False, 0.2)
    assert events == []                       # nach zwei Klicks noch nichts
    rec.feed("p", True, 0.3); rec.feed("p", False, 0.35)
    assert events == [("p", Gesture.TRIPLE)]  # beim dritten Klick


def test_two_clicks_on_triple_key_do_nothing():
    events, on = _recorder()
    rec = GestureRecognizer({"p": KeyConfig(has_triple=True, double_window=0.35)}, on)
    rec.feed("p", True, 0.0); rec.feed("p", False, 0.05)
    rec.feed("p", True, 0.15); rec.feed("p", False, 0.2)
    rec.tick(0.7)                             # Fenster abgelaufen
    assert events == []                       # kein Einzel-/Doppelklick auf dieser Taste


def test_power_long_still_shuts_down_with_triple_enabled():
    events, on = _recorder()
    rec = GestureRecognizer(default_key_configs(), on)
    rec.feed(POWER, True, 0.0)
    rec.tick(3.0)
    assert events == [(POWER, Gesture.LONG)]


# ----------------------------------------------------------- Dispatch

class SpyActions:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, *args))


def test_dispatch_power_triple_starts_admin():
    spy = SpyActions()
    controller = KeypadController(spy)
    source = (FakeButtonSource()
              .tap(POWER, at=0.0).tap(POWER, at=0.15).tap(POWER, at=0.3))
    pump(controller, source)
    assert ("start_admin",) in spy.calls


# ----------------------------------------------------- start_admin

def test_start_admin_calls_action_and_announces(tmp_path):
    voice = FakeVoice()
    called: list[str] = []

    def admin():
        called.append("start")
        return "Adresse carendmr-box.local, Port 8080."

    actions = BoxKeypadActions(
        object(), BoxFavoritesService(tmp_path), Announcer(voice, synchronous=True),
        admin_action=admin,
    )
    actions.start_admin()
    assert called == ["start"]
    assert any("Verwaltung läuft" in text for text in voice.spoken)
    assert any("carendmr-box.local" in text for text in voice.spoken)


def test_start_admin_without_action_announces_unavailable(tmp_path):
    voice = FakeVoice()
    actions = BoxKeypadActions(
        object(), BoxFavoritesService(tmp_path), Announcer(voice, synchronous=True),
    )
    actions.start_admin()
    assert any("nicht verfügbar" in text for text in voice.spoken)
