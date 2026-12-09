"""0.2.1.117: Gestenerkennung und Dispatch der Box-Tastatur (ohne Hardware, ohne Ton)."""
from __future__ import annotations

from carendmr.box.keypad import (
    FAV, INFO, LOUDER, NEXT, POWER, PREV, PTT, QUIETER, X,
    FakeButtonSource, Gesture, GestureRecognizer, KeyConfig, KeypadController,
    default_key_configs, pump,
)
from carendmr.box.keypad.controller import POWER_LONG_SECONDS


# ----------------------------------------------------- Gestenerkennung

def _recorder():
    events: list[tuple[str, Gesture]] = []
    return events, (lambda key, gesture: events.append((key, gesture)))


def test_short_press_without_double_fires_on_release():
    events, on = _recorder()
    rec = GestureRecognizer({"k": KeyConfig()}, on)
    rec.feed("k", True, 0.0)
    rec.feed("k", False, 0.05)
    assert events == [("k", Gesture.SHORT)]


def test_long_press_fires_at_threshold_and_release_is_ignored():
    events, on = _recorder()
    rec = GestureRecognizer({"k": KeyConfig(has_long=True, long_seconds=0.7)}, on)
    rec.feed("k", True, 0.0)
    rec.tick(0.5)                     # noch nicht lang genug
    assert events == []
    rec.tick(0.75)                    # Schwelle erreicht → lang
    assert events == [("k", Gesture.LONG)]
    rec.feed("k", False, 1.2)         # Loslassen darf nichts mehr auslösen
    assert events == [("k", Gesture.LONG)]


def test_long_press_detected_on_release_without_tick():
    events, on = _recorder()
    rec = GestureRecognizer({"k": KeyConfig(has_long=True, long_seconds=0.7)}, on)
    rec.feed("k", True, 0.0)
    rec.feed("k", False, 0.9)         # ohne tick: beim Loslassen als lang erkannt
    assert events == [("k", Gesture.LONG)]


def test_double_tap_within_window():
    events, on = _recorder()
    rec = GestureRecognizer({"k": KeyConfig(has_double=True, double_window=0.35)}, on)
    rec.feed("k", True, 0.0)
    rec.feed("k", False, 0.05)        # erster Tipp – wartet auf zweiten
    assert events == []
    rec.feed("k", True, 0.2)          # zweiter Druck im Fenster → doppelt
    assert events == [("k", Gesture.DOUBLE)]
    rec.feed("k", False, 0.25)        # zugehöriges Loslassen wird verworfen
    assert events == [("k", Gesture.DOUBLE)]


def test_single_tap_becomes_short_after_window():
    events, on = _recorder()
    rec = GestureRecognizer({"k": KeyConfig(has_double=True, double_window=0.35)}, on)
    rec.feed("k", True, 0.0)
    rec.feed("k", False, 0.05)
    rec.tick(0.3)                     # Fenster noch offen
    assert events == []
    rec.tick(0.45)                    # Fenster vorbei → kurz nachgeholt
    assert events == [("k", Gesture.SHORT)]


def test_hold_key_emits_start_and_end():
    events, on = _recorder()
    rec = GestureRecognizer({"ptt": KeyConfig(is_hold=True)}, on)
    rec.feed("ptt", True, 0.0)
    rec.feed("ptt", False, 2.0)
    assert events == [("ptt", Gesture.HOLD_START), ("ptt", Gesture.HOLD_END)]


def test_info_long_beats_double_when_held():
    # Info kennt kurz, lang und doppelt – langes Halten muss „lang" geben.
    events, on = _recorder()
    rec = GestureRecognizer({INFO: KeyConfig(has_long=True, has_double=True)}, on)
    rec.feed(INFO, True, 0.0)
    rec.tick(0.8)
    assert events == [(INFO, Gesture.LONG)]
    rec.feed(INFO, False, 1.0)
    assert events == [(INFO, Gesture.LONG)]


# --------------------------------------------------------- Dispatch

class SpyActions:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    # Der Controller ruft dies vor jeder Nicht-Stumm-Geste auf; hier bewusst ein
    # echtes No-Op (nicht aufgezeichnet), damit die Dispatch-Erwartungen sauber
    # bleiben. Die eigentliche Umschalt-Geste (POWER kurz) wird weiter via
    # __getattr__ als ("toggle_receive_mute",) protokolliert.
    def clear_receive_mute(self) -> bool:
        return False

    def __getattr__(self, name):
        # jede Aktion protokolliert ihren Aufruf mit Argumenten
        def record(*args):
            self.calls.append((name, *args))
        return record


def _press(controller, key, *, press_at, release_at):
    controller.feed(key, True, press_at)
    controller.feed(key, False, release_at)


def test_dispatch_ptt_hold():
    spy = SpyActions()
    c = KeypadController(spy)
    c.feed(PTT, True, 0.0)
    c.feed(PTT, False, 1.5)
    assert spy.calls == [("ptt_start",), ("ptt_stop",)]


def test_dispatch_fav_short_and_long():
    spy = SpyActions()
    c = KeypadController(spy)
    # kurz: Platz wählen
    _press(c, FAV[0], press_at=0.0, release_at=0.05)
    # lang: speichern (tick über die Schwelle)
    c.feed(FAV[2], True, 1.0)
    c.tick(1.8)
    assert spy.calls == [("select_hotlist", 1), ("save_hotlist", 3)]


def test_dispatch_arrows_short_and_double():
    spy = SpyActions()
    c = KeypadController(spy)
    # kurz vor: blättern (+1) – nach dem Doppelfenster
    c.feed(NEXT, True, 0.0)
    c.feed(NEXT, False, 0.05)
    c.tick(0.5)
    # doppelt zurück: angesagten Eintrag wählen
    c.feed(PREV, True, 1.0)
    c.feed(PREV, False, 1.05)
    c.feed(PREV, True, 1.2)
    assert spy.calls == [("browse", 1), ("select_browsed",)]


def test_dispatch_volume():
    spy = SpyActions()
    c = KeypadController(spy)
    _press(c, LOUDER, press_at=0.0, release_at=0.05)
    _press(c, QUIETER, press_at=0.2, release_at=0.25)
    assert spy.calls == [("volume_step", 1), ("volume_step", -1)]


def test_dispatch_info_three_gestures():
    spy = SpyActions()
    c = KeypadController(spy)
    # kurz → where_am_i (nach Fenster)
    c.feed(INFO, True, 0.0)
    c.feed(INFO, False, 0.05)
    c.tick(0.5)
    # lang → full_status
    c.feed(INFO, True, 1.0)
    c.tick(1.8)
    c.feed(INFO, False, 1.9)
    # doppelt → repeat_last (seit 0.2.1.311 nach dem Fenster, weil dreimal = Tastenhilfe)
    c.feed(INFO, True, 3.0)
    c.feed(INFO, False, 3.05)
    c.feed(INFO, True, 3.2)
    c.feed(INFO, False, 3.25)
    c.tick(3.7)
    assert spy.calls == [("where_am_i",), ("full_status",), ("repeat_last",)]


def test_dispatch_x_and_power():
    spy = SpyActions()
    c = KeypadController(spy)
    # X kurz → who_was_that
    _press(c, X, press_at=0.0, release_at=0.05)
    c.tick(0.6)                        # Doppelklick-Fenster ablaufen lassen
    # X doppelt → switch_network (seit 0.2.1.201; X halten = Nummerneingabe)
    _press(c, X, press_at=1.0, release_at=1.05)
    c.feed(X, True, 1.2)
    c.feed(X, False, 1.25)
    # Power kurz → Empfang stumm/laut umschalten (nach dem Mehrfachklick-Fenster)
    _press(c, POWER, press_at=3.0, release_at=3.05)
    c.tick(4.0)                        # Fenster ablaufen lassen → SHORT fällt
    # Power lang (3 s) → shutdown
    c.feed(POWER, True, 5.0)
    c.tick(5.0 + POWER_LONG_SECONDS)
    assert spy.calls == [
        ("who_was_that",), ("switch_network",), ("toggle_receive_mute",), ("shutdown",),
    ]


class MuteSpy:
    """Actions-Fake mit echtem Mute-Zustand (für die Stumm-Logik des Controllers)."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.muted = False

    def clear_receive_mute(self) -> bool:
        self.calls.append(("clear",))
        was = self.muted
        self.muted = False
        return was

    def toggle_receive_mute(self) -> None:
        self.muted = not self.muted
        self.calls.append(("toggle", self.muted))

    def __getattr__(self, name):
        def record(*args):
            self.calls.append((name, *args))
        return record


def test_power_short_toggles_mute_and_any_other_key_clears_it():
    spy = MuteSpy()
    c = KeypadController(spy)
    # Kreis kurz → Empfang stumm
    _press(c, POWER, press_at=0.0, release_at=0.05)
    c.tick(1.0)
    assert spy.muted is True
    # Andere Taste (Info kurz) → zuerst Stumm aufheben, dann die Aktion
    c.feed(INFO, True, 2.0)
    c.feed(INFO, False, 2.05)
    c.tick(2.6)
    assert spy.muted is False
    assert ("clear",) in spy.calls
    assert spy.calls.index(("clear",)) < spy.calls.index(("where_am_i",))
    # Kreis kurz erneut → wieder stumm (Toggle wird NICHT vorher ge-cleart)
    _press(c, POWER, press_at=4.0, release_at=4.05)
    c.tick(5.0)
    assert spy.muted is True


def test_power_short_hold_does_not_shutdown():
    spy = SpyActions()
    c = KeypadController(spy)
    c.feed(POWER, True, 0.0)
    c.tick(1.0)                        # 1 s ist noch keine 3 s
    c.feed(POWER, False, 1.1)
    assert spy.calls == []


# ------------------------------------------------- Abspieler (pump)

def test_pump_replays_a_session():
    spy = SpyActions()
    c = KeypadController(spy)
    source = (FakeButtonSource()
              .tap(FAV[1], at=0.0)                 # Platz 2 wählen
              .tap(LOUDER, at=1.0)                 # lauter
              .press(PTT, at=2.0).release(PTT, at=4.0))  # senden 2 s
    pump(c, source)
    assert ("select_hotlist", 2) in spy.calls
    assert ("volume_step", 1) in spy.calls
    assert ("ptt_start",) in spy.calls and ("ptt_stop",) in spy.calls
    # Reihenfolge stimmt
    assert spy.calls.index(("ptt_start",)) < spy.calls.index(("ptt_stop",))


def test_default_configs_cover_all_keys():
    configs = default_key_configs()
    for name in (PTT, *FAV, PREV, NEXT, LOUDER, QUIETER, INFO, X, POWER):
        assert name in configs
    assert configs[PTT].is_hold
    assert configs[POWER].long_seconds == POWER_LONG_SECONDS
    assert configs[PREV].has_double and not configs[PREV].has_long
    assert configs[FAV[0]].has_long and not configs[FAV[0]].has_double
