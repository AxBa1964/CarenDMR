"""Verbindungsanzeige als Ampel (Qt-frei, Idee 9, 0.2.1.260).

DigiFunk schickt dem BrandMeister-Server ohnehin alle 5 s ein RPTPING, der Server
antwortet mit MSTPONG. ``LinkQuality`` beobachtet genau diese Pakete – ohne den
gemeinsamen Funkcode (``brandmeister/listen.py``) zu ändern: Es hängt sich an die
Sende- und Empfangsfunktion der gerade offenen Verbindung (nur diese eine Instanz).

- **Laufzeit** (Ping → Pong) in Millisekunden, Mittel der letzten Antworten,
- **Verlust**: Pings ohne Pong (nach ``PONG_WAIT_SECONDS``) im letzten Fenster,
- **Aussetzer** im Ton: verdeckte Sprachrahmen je empfangene (Statistik des Kerns).

Ampel: grün = gut, gelb = merklich (Laufzeit > 150 ms, Verlust oder Aussetzer ≥ 5 %),
rot = keine Verbindung, seit ``SILENT_SECONDS`` keine Antwort oder Verlust ≥ 20 %,
grau = noch keine Messung.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

WINDOW = 12                    # Pings im Fenster (≈ 1 Minute)
PONG_WAIT_SECONDS = 4.0        # so lange auf die Antwort warten, dann gilt der Ping als verloren
SILENT_SECONDS = 15.0          # so lange gar keine Antwort → rot
LATENCY_YELLOW_MS = 150.0
LOSS_YELLOW = 5.0
LOSS_RED = 20.0
GAPS_YELLOW = 5.0

COLORS = {"green": "#2ecc71", "yellow": "#f0c040", "red": "#e74c3c", "grey": "#8a939c"}


@dataclass(frozen=True)
class LinkReport:
    light: str = "grey"                 # green/yellow/red/grey
    latency_ms: float | None = None
    loss_percent: float | None = None
    gaps_percent: float | None = None
    reason: str = ""                     # Schlüssel des Grundes (``link.reason.*``) oder ""

    @property
    def color(self) -> str:
        return COLORS[self.light]


class LinkQuality:
    def __init__(self, client_source: Callable[[], object], *,
                 statistics: Callable[[], object] | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._client_source = client_source
        self._statistics = statistics
        self._clock = clock
        self._lock = threading.Lock()
        self._transport = None
        self._pending: deque[float] = deque()      # Sendezeiten offener Pings
        self._results: deque[float | None] = deque(maxlen=WINDOW)   # ms oder None = verloren
        self._last_answer: float | None = None
        self._gap_marks: deque[tuple[float, int, int]] = deque()

    # ------------------------------------------------------------ Anhängen
    def attach(self) -> bool:
        """An die gerade offene Verbindung hängen (bei jedem Prüfen; neue Verbindung → neu)."""
        try:
            client = self._client_source()
        except Exception:
            client = None
        transport = getattr(client, "transport", None) if client is not None else None
        if transport is None or transport is self._transport:
            return transport is not None
        send, receive = getattr(transport, "send", None), getattr(transport, "receive", None)
        if send is None or receive is None:
            return False
        if not getattr(transport, "_digifunk_link_tap", False):
            def tapped_send(packet, _send=send):
                if bytes(packet[:7]) == b"RPTPING":
                    self.ping_sent()
                return _send(packet)

            def tapped_receive(*args, _receive=receive, **kwargs):
                datagram = _receive(*args, **kwargs)
                if bytes(datagram[:7]) == b"MSTPONG":
                    self.pong_received()
                return datagram

            transport.send = tapped_send
            transport.receive = tapped_receive
            transport._digifunk_link_tap = True
        with self._lock:
            self._transport = transport
            self._pending.clear()
        return True

    # ------------------------------------------------------------ Ereignisse
    def ping_sent(self) -> None:
        with self._lock:
            self._expire()
            self._pending.append(self._clock())

    def pong_received(self) -> None:
        now = self._clock()
        with self._lock:
            self._expire()
            self._last_answer = now
            if self._pending:
                sent = self._pending.popleft()
                self._results.append((now - sent) * 1000.0)

    def _expire(self) -> None:
        now = self._clock()
        while self._pending and now - self._pending[0] > PONG_WAIT_SECONDS:
            self._pending.popleft()
            self._results.append(None)

    # ------------------------------------------------------------ Auswerten
    def _gaps(self) -> float | None:
        if self._statistics is None:
            return None
        try:
            stats = self._statistics()
            voice, concealed = int(stats.voice_bursts), int(stats.concealed_bursts)
        except Exception:
            return None
        now = self._clock()
        marks = self._gap_marks
        if marks and (voice < marks[-1][1] or concealed < marks[-1][2]):
            marks.clear()                      # neue Empfangssitzung: Zähler von vorn
        marks.append((now, voice, concealed))
        while len(marks) > 2 and now - marks[0][0] > 60.0:
            marks.popleft()
        _t, voice0, concealed0 = marks[0]
        heard = voice - voice0
        lost = concealed - concealed0
        if heard + lost < 50:                  # zu wenig Sprache für eine Aussage
            return None
        return 100.0 * lost / (heard + lost)

    def report(self, state: str) -> LinkReport:
        """Ampel zum Verbindungszustand des Funks (``connected``, ``error`` …)."""
        self.attach()
        with self._lock:
            self._expire()
            results = list(self._results)
            last_answer = self._last_answer
        gaps = self._gaps()
        answered = [r for r in results if r is not None]
        latency = sum(answered[-4:]) / len(answered[-4:]) if answered else None
        loss = 100.0 * results.count(None) / len(results) if results else None
        if state in ("error", "disconnected"):
            return LinkReport("red", latency, loss, gaps, "offline")
        if state == "transmitting":
            return LinkReport("green" if latency is not None else "grey", latency, loss, gaps)
        if last_answer is not None and self._clock() - last_answer > SILENT_SECONDS:
            return LinkReport("red", latency, loss, gaps, "silent")
        if loss is not None and loss >= LOSS_RED:
            return LinkReport("red", latency, loss, gaps, "loss")
        if latency is None:
            return LinkReport("grey", None, loss, gaps)
        if loss is not None and loss >= LOSS_YELLOW:
            return LinkReport("yellow", latency, loss, gaps, "loss")
        if gaps is not None and gaps >= GAPS_YELLOW:
            return LinkReport("yellow", latency, loss, gaps, "gaps")
        if latency > LATENCY_YELLOW_MS:
            return LinkReport("yellow", latency, loss, gaps, "slow")
        return LinkReport("green", latency, loss, gaps)


def short_text(report: LinkReport) -> str:
    """Kurz für die Statusleiste, z. B. „42 ms“ (oder "")."""
    return f"{report.latency_ms:.0f} ms" if report.latency_ms is not None else ""
