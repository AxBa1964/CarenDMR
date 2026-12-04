"""Verbindung der Box: Grund ansagen und selbst neu verbinden (0.2.1.212).

- ``explain_not_connected``: Zustand + Fehlermeldung des Funkkerns → kurzer
  Ansagetext mit Grund und Ort (Internet/WLAN, BrandMeister-Server, Station).
- ``ConnectionWatcher``: bemerkt eine verlorene DMR-Verbindung (Zustand ERROR),
  sagt sie einmal mit Grund an, verbindet im Hintergrund mit wachsendem Abstand
  neu und sagt „Wieder verbunden …“, sobald es klappt.

Ohne Qt, ohne Audio; Betrieb, Ansage und Uhr sind injiziert – voll testbar.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

_log = logging.getLogger("carendmr.box.connection")

NOT_CONNECTED = "Noch nicht verbunden."
CONNECTING = "Die Verbindung wird gerade aufgebaut. Bitte kurz warten."
NO_INTERNET = "Die Box erreicht das Internet nicht. Bitte WLAN und Router prüfen."
SERVER_SILENT = "Der BrandMeister-Server antwortet nicht."
SERVER_ENDED = "Der BrandMeister-Server hat die Verbindung beendet."
REJECTED = ("Der BrandMeister-Server hat die Anmeldung abgelehnt. Bitte Rufzeichen, DMR-ID "
            "und Hotspot-Kennwort in der Web-Verwaltung prüfen.")
STATION_MISSING = ("Die Station ist nicht vollständig eingerichtet. Bitte in der "
                   "Web-Verwaltung unter DMR-Station eintragen.")
UNKNOWN = "Der Grund ist unbekannt. Details stehen in der Web-Verwaltung."

# Wachsender Abstand zwischen den Versuchen (Sekunden), danach immer der letzte.
RETRY_DELAYS = (5.0, 10.0, 20.0, 30.0, 60.0)

# Erkennungsmerkmale in den Fehlermeldungen des Funkkerns (Reihenfolge zählt).
_REASONS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("brandmeister.local.json", "konfiguration", "passwort fehlt", "dmr-id",
      "rufzeichen fehlt", "rufzeichen darf", "servername fehlt"), STATION_MISSING),
    (("mstnak", "abgelehnt", "erkennt die angemeldete station nicht"), REJECTED),
    (("verbindung beendet",), SERVER_ENDED),
    (("aufgelöst", "keine udp-adresse", "nicht gesendet", "nicht geöffnet",
      "unreachable", "nicht erreichbar", "errno 101", "errno 113"), NO_INTERNET),
    (("zeitlimit", "antwortet nicht", "timed out", "timeout"), SERVER_SILENT),
)


def reason_text(message: str) -> str:
    """Fehlermeldung des Funkkerns → Grund mit Ort (ohne „Noch nicht verbunden.“)."""
    text = (message or "").lower()
    for needles, reason in _REASONS:
        if any(needle in text for needle in needles):
            return reason
    return UNKNOWN


def explain_not_connected(state: str, message: str) -> str:
    """Ansage für „nicht sendebereit“. ``state``: Name des Funkzustands (``RadioState``)."""
    state = (state or "").lower()
    if state in ("connecting", "disconnecting"):
        return f"{NOT_CONNECTED} {CONNECTING}"
    if state == "error":
        return f"{NOT_CONNECTED} {reason_text(message)}"
    if state == "disconnected":
        return f"{NOT_CONNECTED} Bitte eine Talkgroup wählen."
    return NOT_CONNECTED


class ConnectionWatcher:
    """Wacht über die DMR-Verbindung der Box (``BoxOperation``) und verbindet neu.

    ``tick()`` wird regelmäßig aufgerufen (Hintergrund-Thread der Box). Reagiert
    nur auf den Zustand ERROR und nur, solange die Box verbunden sein will
    (``operation.wants_connection``) – ein Netzwechsel zu FM oder ein gewollter
    Wechsel der Talkgroup lösen nichts aus.
    """

    def __init__(self, operation, announce: Callable[[str], None], *,
                 clock: Callable[[], float] = time.monotonic,
                 retry_delays: tuple[float, ...] = RETRY_DELAYS,
                 run_async: Callable[[Callable[[], None]], None] | None = None,
                 label: Callable[[], str] | None = None) -> None:
        self._op = operation
        self._announce = announce
        self._clock = clock
        self._delays = tuple(retry_delays) or (30.0,)
        self._run_async = run_async or self._thread
        self._label = label
        self._lost = False
        self._ever_connected = False
        self._attempt = 0
        self._next_try = 0.0
        self._busy = threading.Event()

    @staticmethod
    def _thread(func: Callable[[], None]) -> None:
        threading.Thread(target=func, daemon=True, name="box-reconnect").start()

    @property
    def lost(self) -> bool:
        return self._lost

    def tick(self) -> None:
        if self._busy.is_set():
            return
        op = self._op
        if not getattr(op, "wants_connection", False) or getattr(op, "talkgroup", None) is None:
            self._lost = False
            return
        state, message = op.connection_state()
        if state != "error":
            if state == "connected":
                self._ever_connected = True
                if self._lost:
                    self._restored()
            return
        now = self._clock()
        if not self._lost:
            self._lost = True
            self._attempt = 0
            self._next_try = now + self._delays[0]
            _log.warning("Verbindung verloren: %s", message)
            start = "Verbindung verloren." if self._ever_connected else "Keine Verbindung."
            self._announce(f"{start} {reason_text(message)} Ich versuche es weiter.")
            return
        if now < self._next_try:
            return
        self._busy.set()
        self._run_async(self._try_reconnect)

    def _try_reconnect(self) -> None:
        try:
            self._attempt += 1
            _log.info("Neu verbinden, Versuch %d", self._attempt)
            try:
                ok = bool(self._op.reconnect())
            except Exception as error:
                _log.warning("Neu verbinden fehlgeschlagen: %s", error)
                ok = False
            if ok:
                self._restored()
            else:
                delay = self._delays[min(self._attempt, len(self._delays) - 1)]
                self._next_try = self._clock() + delay
        finally:
            self._busy.clear()

    def _restored(self) -> None:
        if not self._lost:
            return
        self._lost = False
        self._attempt = 0
        label = ""
        if self._label is not None:
            try:
                label = self._label()
            except Exception:
                label = ""
        _log.info("Verbindung wiederhergestellt")
        self._announce(f"Wieder verbunden{': ' + label if label else ''}.")


__all__ = ["ConnectionWatcher", "explain_not_connected", "reason_text", "RETRY_DELAYS"]
