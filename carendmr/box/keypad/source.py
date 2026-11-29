"""Tastenquelle: liefert rohe Drücken/Loslassen an den ``KeypadController``.

Hier nur die Schnittstelle und eine Fake-Quelle für Tests sowie ein kleiner
Abspieler (``pump``) mit virtueller Uhr. Die echte GPIO-Quelle (gpiozero) kommt
mit dem kopflosen Betrieb ``--box-keypad``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator, Protocol


@dataclass(frozen=True)
class ButtonEvent:
    key: str
    pressed: bool
    time: float


class ButtonSource(Protocol):
    def events(self) -> Iterable[ButtonEvent]: ...


class FakeButtonSource:
    """Spielt eine feste Liste von Ereignissen ab (für Tests, ohne Hardware)."""

    def __init__(self, events: Iterable[ButtonEvent] | None = None) -> None:
        self._events: list[ButtonEvent] = list(events or [])

    def press(self, key: str, at: float) -> "FakeButtonSource":
        self._events.append(ButtonEvent(key, True, at))
        return self

    def release(self, key: str, at: float) -> "FakeButtonSource":
        self._events.append(ButtonEvent(key, False, at))
        return self

    def tap(self, key: str, at: float, hold: float = 0.05) -> "FakeButtonSource":
        """Kurzer Tipp: drücken und kurz darauf loslassen."""
        self.press(key, at)
        self.release(key, at + hold)
        return self

    def events(self) -> Iterator[ButtonEvent]:
        return iter(sorted(self._events, key=lambda event: event.time))


def pump(controller, source: ButtonSource, *, tick_interval: float = 0.02,
         trailing_seconds: float = 1.0) -> None:
    """Spielt die Ereignisse einer Quelle ab und tickt dazwischen (virtuelle Uhr).

    Für Tests und zum Nachstellen gedacht: Die Zeit schreitet in kleinen Schritten
    voran, Ereignisse werden zu ihrem Zeitpunkt eingespeist und ``tick`` wird
    regelmäßig aufgerufen, damit verzögerte Kurz-/Lang-Gesten noch auslösen.
    """
    events = list(source.events())
    if not events:
        return
    now = events[0].time
    end = events[-1].time + trailing_seconds
    index = 0
    while now <= end + 1e-9:
        while index < len(events) and events[index].time <= now + 1e-9:
            event = events[index]
            controller.feed(event.key, event.pressed, event.time)
            index += 1
        controller.tick(now)
        now += tick_interval
