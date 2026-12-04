"""Gestenerkennung für die Tasten der CarenDMR-Box (Qt-frei, hardwarefrei testbar).

Macht aus rohen Drücken/Loslassen die Gesten **kurz**, **lang** und **doppelt** –
plus **Halten** (für PTT). Die Uhr wird übergeben, damit Tests ohne echte
Wartezeit auskommen; im Betrieb ruft eine kleine Schleife regelmäßig ``tick`` auf.

Regeln:
- Eine Taste mit Lang-Funktion löst „lang" aus, sobald sie lange genug gehalten
  wird (beim ``tick``), das anschließende Loslassen wird dann verworfen.
- Eine Taste mit Doppel-Funktion wartet nach dem ersten Loslassen kurz: kommt ein
  zweiter Druck im Fenster, ist es „doppelt"; sonst wird „kurz" nachgeholt.
- Eine Taste ohne Doppel-Funktion löst „kurz" sofort beim Loslassen aus.
- PTT (``is_hold``) läuft nie darüber: Drücken = Halten-Start, Loslassen = Ende.
- **Kombination** (0.2.1.187): Wird eine Taste gedrückt, während ihre Partnertaste
  noch gehalten wird, löst sofort die Kombination aus (Geste ``COMBO`` unter dem
  Namen der Kombination). Beide Tasten sind damit verbraucht – ihr Loslassen löst
  nichts mehr aus, es gibt also kein „lauter“ oder „leiser“ nebenbei. Wer nur eine
  Taste kurz tippt, bekommt wie bisher „kurz“.
- **Gehaltene Kombination** (0.2.1.199): Für Kombinationen mit Haltezeit
  (``combo_holds``) meldet das gemeinsame Drücken ``COMBO`` (Hinweis-Ansage) und
  erst das Weiterhalten beider Tasten bis zur Haltezeit ``LONG``. Wird eine der
  beiden vorher losgelassen, passiert nichts weiter.
- **Kombination mit Loslassen** (0.2.1.208, Spracherkennung): Für Kombinationen in
  ``combo_releases`` meldet das gemeinsame Drücken ``COMBO`` und das Loslassen der
  ersten der beiden Tasten genau einmal ``COMBO_END`` (wie eine Sprechtaste).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable


class Gesture(str, Enum):
    SHORT = "short"
    LONG = "long"
    DOUBLE = "double"
    TRIPLE = "triple"
    COMBO = "combo"
    COMBO_END = "combo_end"
    HOLD_START = "hold_start"
    HOLD_END = "hold_end"


DEFAULT_LONG_SECONDS = 0.7
DEFAULT_DOUBLE_WINDOW = 0.35


@dataclass(frozen=True)
class KeyConfig:
    """Welche Gesten eine Taste kennt und mit welchen Schwellen (Sekunden)."""
    has_long: bool = False
    has_double: bool = False
    has_triple: bool = False
    is_hold: bool = False
    long_seconds: float = DEFAULT_LONG_SECONDS
    double_window: float = DEFAULT_DOUBLE_WINDOW


@dataclass
class _KeyState:
    press_time: float | None = None
    long_fired: bool = False
    awaiting_double_until: float | None = None
    clicks: int = 0
    triple_deadline: float | None = None


class GestureRecognizer:
    def __init__(
        self,
        configs: dict[str, KeyConfig],
        on_gesture: Callable[[str, Gesture], None],
        combos: dict[str, tuple[str, str]] | None = None,
        combo_holds: dict[str, float] | None = None,
        hold_paused: Callable[[], bool] | None = None,
        combo_releases: set[str] | frozenset[str] | None = None,
    ) -> None:
        self._configs = dict(configs)
        self._on_gesture = on_gesture
        self._states: dict[str, _KeyState] = {}
        # Name der Kombination → (Taste A, Taste B)
        self._combos = dict(combos or {})
        # Name der Kombination → Haltezeit (s); laufende: Name → Startzeit
        self._combo_holds = dict(combo_holds or {})
        self._held_combos: dict[str, float] = {}
        # Solange True (z. B. Rückfrage wird noch gesprochen), läuft die Haltezeit
        # gehaltener Kombinationen nicht – sie zählt erst ab dem Ende (0.2.1.203).
        self._hold_paused = hold_paused
        # Kombinationen, deren Loslassen gemeldet wird; laufende werden gemerkt.
        self._combo_releases = set(combo_releases or ())
        self._active_releases: set[str] = set()

    def _config(self, key: str) -> KeyConfig:
        return self._configs.get(key, KeyConfig())

    def _state(self, key: str) -> _KeyState:
        state = self._states.get(key)
        if state is None:
            state = _KeyState()
            self._states[key] = state
        return state

    def feed(self, key: str, pressed: bool, now: float) -> None:
        config = self._config(key)
        if config.is_hold:
            self._on_gesture(key, Gesture.HOLD_START if pressed else Gesture.HOLD_END)
            return
        state = self._state(key)
        if pressed and self._try_combo(key, state, now):
            return
        if not pressed:
            self._cancel_held_combos(key)
            self._end_release_combos(key)
        if pressed:
            self._on_press(key, config, state, now)
        else:
            self._on_release(key, config, state, now)

    def _cancel_held_combos(self, key: str) -> None:
        for name in list(self._held_combos):
            if key in self._combos.get(name, ()):
                del self._held_combos[name]

    def _end_release_combos(self, key: str) -> None:
        for name in sorted(self._active_releases):
            if key in self._combos.get(name, ()):
                self._active_releases.discard(name)
                self._on_gesture(name, Gesture.COMBO_END)

    def _try_combo(self, key: str, state: _KeyState, now: float = 0.0) -> bool:
        for name, (a, b) in self._combos.items():
            if key not in (a, b):
                continue
            partner = b if key == a else a
            other = self._states.get(partner)
            if other is None or other.press_time is None:
                continue
            # Partner wird noch gehalten → Kombination; beide Drücke verbrauchen.
            for st in (state, other):
                st.press_time = None
                st.long_fired = False
                st.awaiting_double_until = None
                self._reset_clicks(st)
            if name in self._combo_holds:
                self._held_combos[name] = now
            if name in self._combo_releases:
                self._active_releases.add(name)
            self._on_gesture(name, Gesture.COMBO)
            return True
        return False

    @staticmethod
    def _reset_clicks(state: _KeyState) -> None:
        state.clicks = 0
        state.triple_deadline = None

    def _on_press(self, key: str, config: KeyConfig, state: _KeyState, now: float) -> None:
        if (config.has_double and not config.has_triple
                and state.awaiting_double_until is not None
                and now <= state.awaiting_double_until):
            # Zweiter Druck im Fenster → Doppelklick; dieser Druck wird „verbraucht".
            state.awaiting_double_until = None
            state.press_time = None
            state.long_fired = False
            self._on_gesture(key, Gesture.DOUBLE)
            return
        state.press_time = now
        state.long_fired = False

    def _on_release(self, key: str, config: KeyConfig, state: _KeyState, now: float) -> None:
        if state.press_time is None:
            return  # gehört zum zweiten Druck eines Doppelklicks – verwerfen
        held = now - state.press_time
        state.press_time = None
        if config.has_long and held >= config.long_seconds:
            self._reset_clicks(state)
            self._on_gesture(key, Gesture.LONG)
            return
        if config.has_triple:
            # Dreifachklick: Klicks zählen, bei drei sofort auslösen.
            state.clicks += 1
            state.triple_deadline = now + config.double_window
            if state.clicks >= 3:
                self._reset_clicks(state)
                self._on_gesture(key, Gesture.TRIPLE)
            return
        if config.has_double:
            state.awaiting_double_until = now + config.double_window
        else:
            self._on_gesture(key, Gesture.SHORT)

    def tick(self, now: float) -> None:
        paused = False
        if self._held_combos and self._hold_paused is not None:
            try:
                paused = bool(self._hold_paused())
            except Exception:
                paused = False
        for name, started in list(self._held_combos.items()):
            if paused:
                self._held_combos[name] = now   # Zählung beginnt nach der Ansage neu
                continue
            if now - started >= self._combo_holds[name]:
                del self._held_combos[name]
                self._on_gesture(name, Gesture.LONG)
        for key, state in list(self._states.items()):
            config = self._config(key)
            if (state.press_time is not None and config.has_long and not state.long_fired
                    and (now - state.press_time) >= config.long_seconds):
                state.long_fired = True
                state.press_time = None
                self._reset_clicks(state)
                self._on_gesture(key, Gesture.LONG)
            if state.awaiting_double_until is not None and now > state.awaiting_double_until:
                state.awaiting_double_until = None
                self._on_gesture(key, Gesture.SHORT)
            if state.triple_deadline is not None and now > state.triple_deadline:
                # Fenster für den Dreifachklick abgelaufen: Einzeltipp wird als „kurz"
                # nachgeholt (z. B. Kreis kurz = Empfang stumm), ein Doppeltipp nur,
                # wenn die Taste eine Doppel-Funktion hat; mehr wird verworfen.
                clicks = state.clicks
                self._reset_clicks(state)
                if clicks == 1:
                    self._on_gesture(key, Gesture.SHORT)
                elif clicks == 2 and config.has_double:
                    self._on_gesture(key, Gesture.DOUBLE)
