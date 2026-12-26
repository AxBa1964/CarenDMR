"""Ruf-Hinweis: Privatruf an die eigene DMR-ID melden (Qt-frei, Wunsch Axel 26.12.2026, 0.2.1.442).

Hört man eine TG und ruft jemand die eigene DMR-ID **privat**, liefert BrandMeister die Pakete an
das Gerät; der Funkkern spielt sie nicht ab (falsches Ziel), meldet den Ruf aber über
``ReceiveService.set_incoming_private_observer``. Hier wird gesammelt, die Oberfläche fragt
„DL1ABC ruft dich privat. Antworten?“ und ruft bei Ja per Privatruf zurück
(``DigiRadio.call_private``, Rückweg mit „zurück“).

Ein Ruf auf einer Sprechgruppe trägt nicht, wen er meint – den kann man nicht erkennen
(Entscheidung Axel 26.12.: nur Privatruf). Kein Last-Heard-Feed, also keine Zusatzdaten über LTE.

Genutzt von DigiFunk und DigiFunkPortable. Dieselbe Station wird frühestens nach
``REPEAT_SECONDS`` erneut gemeldet (jeder Durchgang ist ein eigener Strom).
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

REPEAT_SECONDS = 60.0          # dieselbe Station frühestens nach einer Minute wieder melden
QUEUE_LIMIT = 8


@dataclass(frozen=True)
class PrivateCall:
    source_id: int
    callsign: str = ""

    def station(self) -> str:
        return self.callsign or f"ID {self.source_id}"


class IncomingPrivateCalls:
    """Sammelt Privatrufe aus dem Empfangs-Thread; ``take`` holt sie im Oberflächen-Thread ab."""

    def __init__(self, callsign_lookup: Callable[[int], str] | None = None, *,
                 repeat_seconds: float = REPEAT_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.callsign_lookup = callsign_lookup
        self.repeat_seconds = float(repeat_seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self._pending: list[PrivateCall] = []
        self._reported: dict[int, float] = {}

    def install(self, core) -> bool:
        """An den Empfang des Funkkerns hängen. True bei Erfolg."""
        service = getattr(core, "receive_service", None)
        setter = getattr(service, "set_incoming_private_observer", None)
        if setter is None:
            return False
        setter(self.report)
        return True

    def report(self, source_id: int, stream_id: int | None = None) -> None:
        """Aus dem Empfangs-Thread: Privatruf von ``source_id`` an die eigene ID."""
        source_id = int(source_id or 0)
        if source_id <= 0:
            return
        now = self._clock()
        with self._lock:
            last = self._reported.get(source_id)
            if last is not None and now - last < self.repeat_seconds:
                return
            self._reported[source_id] = now
        callsign = ""
        lookup = self.callsign_lookup
        if lookup is not None:
            try:
                callsign = str(lookup(source_id) or "").strip().upper()
            except Exception:
                callsign = ""
        with self._lock:
            self._pending = [c for c in self._pending if c.source_id != source_id]
            self._pending.append(PrivateCall(source_id, callsign))
            del self._pending[:-QUEUE_LIMIT]

    def take(self) -> tuple[PrivateCall, ...]:
        with self._lock:
            calls, self._pending = tuple(self._pending), []
        return calls


def question_text(call: PrivateCall, language: str = "de") -> str:
    if language == "en":
        return f"{call.station()} is calling you privately. Answer?"
    return f"{call.station()} ruft dich privat. Antworten?"
