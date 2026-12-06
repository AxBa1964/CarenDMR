"""Verteiler für den Empfang des Funkkerns (Qt-frei, 0.2.1.257).

Der Funkkern hat je einen Beobachter für „Durchgang beginnt/endet“
(``set_call_activity_observer``) und für den entschlüsselten Ton
(``set_decoded_pcm_callback``). DigiFunk braucht beide mehrfach (Aufzeichnung der
Funkrunden, Mitschnitte, Sperrliste) – ``RxHub`` hängt sich einmal an und verteilt.

Sperrliste: Der Kern meldet die Quell-ID vor jedem Sprachrahmen; ``blocked_now``
sagt der Tonausgabe (``rx_output``), dass sie nicht schreiben soll. Nach dem Ende
bleibt der Zustand bis zum nächsten Durchgang stehen – so geht auch der Rest im
Jitterpuffer nicht durch.
"""
from __future__ import annotations

import logging
import threading
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

PcmListener = Callable[[int, int, int, "int | None", tuple, int], None]


class RxHub:
    def __init__(self, blocklist=None) -> None:
        self.blocklist = blocklist
        self._lock = threading.Lock()
        self._pcm: list[PcmListener] = []
        self._activity: list[Callable] = []
        self.source_id = 0              # Quelle des laufenden bzw. letzten Durchgangs
        self.active = False
        self.callsign_lookup: Callable[[int], str] | None = None   # DMR-ID → Rufzeichen
        self._cache: dict[int, bool] = {}
        self._cache_key: object = None

    # ------------------------------------------------------------ Anmelden
    def add_pcm_listener(self, listener: PcmListener) -> None:
        with self._lock:
            self._pcm.append(listener)

    def add_activity_listener(self, listener: Callable) -> None:
        with self._lock:
            self._activity.append(listener)

    def install(self, core) -> bool:
        """An den Empfang des Funkkerns hängen. True bei Erfolg."""
        try:
            core.receive_service.set_call_activity_observer(self.on_activity)
            core.receive_service.set_decoded_pcm_callback(self.on_pcm)
        except Exception as error:
            _log.warning("Empfangsverteiler nicht verfügbar: %s", error)
            return False
        return True

    # ------------------------------------------------------------ Sperrliste
    def is_blocked(self, source_id: int) -> bool:
        blocklist = self.blocklist
        if blocklist is None or not source_id:
            return False
        key = blocklist.entries()           # neues Tupel bei jeder Änderung
        if key is not self._cache_key:
            self._cache, self._cache_key = {}, key
        if not key:
            return False
        cached = self._cache.get(source_id)
        if cached is None:                  # je Rahmen gefragt: Rufzeichen nur einmal suchen
            try:
                cached = bool(blocklist.blocked(source_id, self._callsign(source_id)))
            except Exception:
                cached = False
            self._cache[source_id] = cached
        return cached

    def _callsign(self, source_id: int) -> str:
        lookup = self.callsign_lookup
        if lookup is None:
            return ""
        try:
            return str(lookup(source_id) or "")
        except Exception:
            return ""

    def blocked_now(self) -> bool:
        """Läuft (oder lief zuletzt) ein Durchgang einer gesperrten Station?"""
        return self.is_blocked(self.source_id)

    # ------------------------------------------------------------ Ereignisse
    def on_activity(self, activity) -> None:
        if getattr(activity, "active", False):
            self.source_id = int(getattr(activity, "source_id", 0) or 0)
            self.active = True
        else:
            self.active = False             # source_id bleibt bis zum nächsten Durchgang
        for listener in tuple(self._activity):
            try:
                listener(activity)
            except Exception as error:
                _log.warning("Empfangsbeobachter: %s", error)

    def on_pcm(self, source_id, talkgroup, timeslot, stream_id, samples, errors=0) -> None:
        if self.is_blocked(int(source_id or 0)):
            return                          # gesperrt: nicht aufzeichnen, nicht mitschneiden
        for listener in tuple(self._pcm):
            try:
                listener(source_id, talkgroup, timeslot, stream_id, samples, errors)
            except Exception as error:
                _log.warning("Empfangston-Beobachter: %s", error)
