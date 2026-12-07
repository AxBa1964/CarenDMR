"""Aktivität auf den Favoriten-TGs, Scanner und Wasserfall (Qt-frei, Ideen 13 und 12).

DMR über BrandMeister trägt je Verbindung nur **einen** Sprachstrom – mehrere TGs
gleichzeitig hören geht nicht (Analyse A13). Stattdessen zeigt DigiFunk aus dem
Last-Heard-Feed (``lastheard.FeedHub``), auf welchen Favoriten-TGs gerade jemand
spricht, und springt auf Wunsch hin:

- ``ActivityBoard`` sammelt die Durchgänge auf den Favoriten-TGs (aktiv und die
  letzte Stunde, auch für den „Wasserfall“).
- ``Scanner`` (ein/aus, Taste „Scanner“): Ist es auf dem eigenen Kanal ruhig und
  spricht jemand auf einem anderen Favoriten, wechselt DigiFunk dorthin (wie ein
  Rückruf: nicht als letzter Kanal gemerkt, „zurück“ führt heim). Ist es dort
  ``HANG_SECONDS`` still, geht es zurück zum eigenen Kanal.
- Nie während des Sendens, nie während auf dem eigenen Kanal jemand spricht, und
  nach einem eigenen Durchgang/Empfang erst nach ``HOME_HOLD_SECONDS`` (Antwort abwarten).
- Wählt man selbst einen Kanal, wird das der neue eigene Kanal.

Der Feed meldet den Beginn eines Durchgangs; bis DigiFunk umgeschaltet und
angemeldet ist, vergehen ein, zwei Sekunden – den Anfang hört man nicht.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

HISTORY_SECONDS = 3600.0        # Wasserfall: letzte Stunde
MAX_CALL_SECONDS = 300.0        # länger gilt ein Durchgang ohne Ende-Meldung als beendet
HANG_SECONDS = 8.0              # so lange still auf der angesprungenen TG → zurück
HOME_HOLD_SECONDS = 6.0         # nach Betrieb auf dem eigenen Kanal so lange nicht wegspringen


@dataclass
class Span:
    talkgroup: int
    station: str
    start: float
    end: float | None = None

    def active(self, now: float) -> bool:
        return self.end is None and now - self.start < MAX_CALL_SECONDS

    def stop(self, now: float) -> float:
        if self.end is not None:
            return self.end
        return min(now, self.start + MAX_CALL_SECONDS)


@dataclass(frozen=True)
class TalkgroupState:
    talkgroup: int
    active: Span | None = None
    last: Span | None = None
    count: int = 0                      # Durchgänge in der letzten Stunde
    spans: tuple[Span, ...] = field(default_factory=tuple)


class ActivityBoard:
    """Durchgänge auf den beobachteten TGs (Feed-Thread schreibt, Oberfläche liest)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._talkgroups: frozenset[int] = frozenset()
        self._open: dict[str, Span] = {}
        self._spans: dict[int, deque[Span]] = {}

    def set_talkgroups(self, talkgroups) -> None:
        wanted = frozenset(int(tg) for tg in talkgroups if int(tg) > 0)
        with self._lock:
            self._talkgroups = wanted
            for tg in list(self._spans):
                if tg not in wanted:
                    del self._spans[tg]
            self._open = {k: s for k, s in self._open.items() if s.talkgroup in wanted}

    @property
    def talkgroups(self) -> frozenset[int]:
        return self._talkgroups

    def on_activity(self, activity) -> None:
        tg = int(getattr(activity, "target", 0) or 0)
        if tg not in self._talkgroups:
            return
        now = self._clock()
        source = int(getattr(activity, "source_id", 0) or 0)
        station = str(getattr(activity, "callsign", "") or "").strip().upper() or str(source)
        key = str(getattr(activity, "session_id", "") or "") or f"{tg}:{source}"
        active = bool(getattr(activity, "active", False))
        with self._lock:
            span = self._open.get(key)
            if span is None:
                if not active:
                    return                      # Ende ohne Beginn (vor dem Start von DigiFunk)
                span = Span(tg, station, now)
                self._open[key] = span
                self._spans.setdefault(tg, deque()).append(span)
            if not active:
                span.end = now
                self._open.pop(key, None)
            self._prune(now)

    def _prune(self, now: float) -> None:
        limit = now - HISTORY_SECONDS
        for spans in self._spans.values():
            while spans and spans[0].stop(now) < limit:
                spans.popleft()
        for key in [k for k, s in self._open.items() if not s.active(now)]:
            del self._open[key]

    def state(self, talkgroup: int) -> TalkgroupState:
        now = self._clock()
        with self._lock:
            self._prune(now)
            spans = tuple(self._spans.get(int(talkgroup), ()))
        active = next((s for s in reversed(spans) if s.active(now)), None)
        return TalkgroupState(int(talkgroup), active, spans[-1] if spans else None, len(spans), spans)

    def active_talkgroups(self) -> list[tuple[int, Span]]:
        """Gerade belegte TGs, zuletzt begonnener Durchgang zuerst."""
        now = self._clock()
        with self._lock:
            self._prune(now)
            found = {}
            for span in self._open.values():
                if span.active(now) and (span.talkgroup not in found or span.start > found[span.talkgroup].start):
                    found[span.talkgroup] = span
        return sorted(found.items(), key=lambda item: item[1].start, reverse=True)

    def now(self) -> float:
        return self._clock()


@dataclass(frozen=True)
class ScanEvent:
    kind: str                           # "jump" oder "back"
    channel: object


class Scanner:
    """Springt auf belegte Favoriten und wieder zurück; ``tick`` regelmäßig aufrufen."""

    def __init__(self, board: ActivityBoard, radio, clock: Callable[[], float] = time.monotonic) -> None:
        self.board = board
        self.radio = radio
        self._clock = clock
        self.enabled = False
        self.jumped = None                  # Kanal, auf den der Scanner gesprungen ist
        self._busy_at = 0.0

    def set_enabled(self, value: bool) -> ScanEvent | None:
        self.enabled = bool(value)
        self._busy_at = self._clock()
        if not self.enabled and self.jumped is not None:
            return self._back()
        return None

    def _favorites(self) -> dict[int, object]:
        try:
            channels = self.radio.favorites()
        except Exception:
            return {}
        return {c.talkgroup: c for c in channels if getattr(c, "call_type", "group") == "group"}

    def _back(self) -> ScanEvent | None:
        self.jumped = None
        channel = self.radio.return_to_previous()
        self._busy_at = self._clock()
        return ScanEvent("back", channel) if channel is not None else None

    def tick(self, status) -> ScanEvent | None:
        if not self.enabled:
            return None
        if getattr(self.radio, "network", "dmr") != "dmr":
            return None                     # Spektrum/Scanner kennen nur DMR-TGs (0.2.1.290)
        now = self._clock()
        current = getattr(self.radio, "channel", None)
        busy = bool(getattr(status, "transmitting", False)) or getattr(status, "current", None) is not None
        if self.jumped is not None and current != self.jumped:
            self.jumped = None              # selbst gewählt → neuer eigener Kanal
        if self.jumped is not None:
            state = self.board.state(self.jumped.talkgroup)
            if busy or state.active is not None:
                self._busy_at = now
            elif now - self._busy_at >= HANG_SECONDS:
                return self._back()
            return None
        if busy or current is None or getattr(self.radio, "return_channel", None) is not None:
            self._busy_at = now             # eigener Betrieb oder Rückruf läuft
            return None
        if now - self._busy_at < HOME_HOLD_SECONDS:
            return None
        favorites = self._favorites()
        for talkgroup, _span in self.board.active_talkgroups():
            channel = favorites.get(talkgroup)
            if channel is None or talkgroup == current.talkgroup:
                continue
            self.radio.select(channel, temporary=True)
            self.jumped = self.radio.channel
            self._busy_at = now
            return ScanEvent("jump", channel)
        return None


# ---------------------------------------------------------------- Wasserfall (Idee 12, 0.2.1.266)
WATERFALL_MINUTES = (10, 30, 60)


@dataclass(frozen=True)
class WaterfallRow:
    talkgroup: int
    label: str
    blocks: tuple[tuple[float, float, bool], ...]     # (von, bis) als Anteil 0…1, aktiv?
    count: int
    busy_percent: float


def waterfall_rows(board: ActivityBoard, channels, minutes: int) -> list[WaterfallRow]:
    """Zeitleiste je Favoriten-TG: rechts = jetzt, links = vor ``minutes`` Minuten."""
    now = board.now()
    width = max(1, int(minutes)) * 60.0
    left = now - width
    rows = []
    for channel in channels:
        state = board.state(channel.talkgroup)
        blocks = []
        busy = 0.0
        for span in state.spans:
            end = span.stop(now) if not span.active(now) else now
            if end < left:
                continue
            start = max(span.start, left)
            busy += max(0.0, end - start)
            blocks.append(((start - left) / width, (end - left) / width, span.active(now)))
        rows.append(WaterfallRow(channel.talkgroup, channel.label(), tuple(blocks), len(blocks),
                                 100.0 * busy / width))
    return rows
