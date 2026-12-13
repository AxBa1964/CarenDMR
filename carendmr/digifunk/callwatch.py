"""Rufzeichen beobachten und melden (Qt-frei, Idee 3, 0.2.1.263).

Eine Beobachtungsliste mit Rufzeichen oder DMR-IDs. Sobald eine davon irgendwo bei
BrandMeister spricht, meldet DigiFunk das („DL1ABC spricht gerade auf TG 262“) –
egal, welche TG man selbst gerade hört.

Quelle ist der öffentliche Last-Heard-Feed von BrandMeister (Socket.IO
``api.brandmeister.network/lh``, „join everything“) – derselbe wie im TG-Monitor
(``tg_monitor/activity_service.py``, hier nur gelesen, nicht geändert). Er liefert
jede Aussendung weltweit; gefiltert wird hier am Gerät.

- Der Feed läuft nur, solange die Liste Einträge hat und „Beobachten“ eingeschaltet
  ist (Datenmenge auf dem Pi, siehe Pi-Test).
- **Keine Vergangenheit**: BrandMeister bietet keinen Abruf früherer Aussendungen.
  „Suchen“ zeigt deshalb nur, was DigiFunk selbst gesehen hat: im Feed seit dem
  Programmstart (``last_seen``) und im eigenen Logbuch (gehörte Durchgänge).
- „Angemeldet, ohne zu sprechen“ gibt es bei BrandMeister nur für Hotspots/Relais
  (``/device/byCall``, Bedeutung von ``status`` nicht dokumentiert) – nicht umgesetzt.
- Gemeldet wird beim Beginn eines Durchgangs; dieselbe Station auf derselben TG
  frühestens nach ``REPEAT_SECONDS`` wieder.

Datei: ``config/digifunk_beobachten.local.json`` (Aufbau wie die Sperrliste).
"""
from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Callable

from carendmr.digifunk.blocklist import Blocklist
from carendmr.digifunk.lastheard import STATES, FeedHub, LastHeardFeed  # noqa: F401

_log = logging.getLogger("carendmr.digifunk")

WATCH_FILE = "digifunk_beobachten.local.json"
REPEAT_SECONDS = 600.0          # dieselbe Station auf derselben TG frühestens nach 10 Min. wieder
SEEN_LIMIT = 5000               # so viele Stationen merkt sich „Suchen“ seit dem Start
HITS_LIMIT = 50


class Watchlist(Blocklist):
    """Beobachtete Stationen – Datei und Bedienung wie die Sperrliste."""

    FILE = WATCH_FILE
    LABEL = "Beobachten"

    def matches(self, source_id: int = 0, callsign: str = "") -> bool:
        return self.blocked(source_id, callsign)


@dataclass(frozen=True)
class Sighting:
    callsign: str
    source_id: int
    name: str
    talkgroup: int
    talkgroup_name: str
    at: float                   # Unix-Zeit

    def station(self) -> str:
        return self.callsign or str(self.source_id)


def _sighting(activity, now: float) -> Sighting:
    start = float(getattr(activity, "started_at", 0) or 0)
    return Sighting(callsign=str(getattr(activity, "callsign", "") or "").strip().upper(),
                    source_id=int(getattr(activity, "source_id", 0) or 0),
                    name=str(getattr(activity, "source_name", "") or "").strip(),
                    talkgroup=int(getattr(activity, "target", 0) or 0),
                    talkgroup_name=str(getattr(activity, "talkgroup_name", "") or "").strip(),
                    at=start if start > 0 else now)


class CallWatch:
    """Filtert den Feed auf die Beobachtungsliste; ``take_hits`` holt neue Meldungen ab."""

    def __init__(self, watchlist: Watchlist, *, enabled: Callable[[], bool] = lambda: True,
                 hub: FeedHub | None = None, feed_factory: Callable[..., object] | None = None,
                 clock: Callable[[], float] = time.time, need: str = "watch",
                 repeat_seconds: float = REPEAT_SECONDS, per_talkgroup: bool = True,
                 listening: Callable[[], int] | None = None) -> None:
        """``need``/``repeat_seconds``/``per_talkgroup``: auch für die Funkfreunde (0.2.1.276) –
        die melden je Station (nicht je TG) und seltener.

        ``listening``: TG, auf der man gerade zuhört (0 = keine Gruppe). Spricht die Station dort, gibt es
        keine Meldung – man hört sie ja schon (Axel 13.12., 0.2.1.344); die Sperrzeit wird dabei nicht
        verbraucht, später auf einer anderen TG meldet es wie gewohnt."""
        self.watchlist = watchlist
        self._need = need
        self._repeat = float(repeat_seconds)
        self._per_talkgroup = per_talkgroup
        self._enabled = enabled
        self._listening = listening
        self.hub = hub if hub is not None else FeedHub(feed_factory)
        self.hub.add_listener(self.on_activity)
        self._clock = clock
        self._lock = threading.Lock()
        self._wanted = False
        self._seen_ids: OrderedDict[int, Sighting] = OrderedDict()
        self._seen_calls: dict[str, int] = {}
        self._reported: dict[tuple[str, int], float] = {}
        self._hits: deque[Sighting] = deque(maxlen=HITS_LIMIT)

    # ------------------------------------------------------------ Feed an/aus
    @property
    def running(self) -> bool:
        return self._wanted and self.hub.running

    @property
    def state(self) -> str:
        return self.hub.state if self._wanted else "off"

    def sync(self) -> bool:
        """Feed anfordern oder freigeben, je nach Liste und Einstellung; True = läuft für uns."""
        try:
            wanted = getattr(self.watchlist, "wanted", None)
            filled = wanted() if callable(wanted) else len(self.watchlist) > 0
            want = bool(self._enabled()) and bool(filled)
        except Exception:
            want = False
        self._wanted = want
        self.hub.need(self._need, want)
        return self.running

    def stop(self) -> None:
        self._wanted = False
        self.hub.need(self._need, False)

    # ------------------------------------------------------------ Aussendungen
    def on_activity(self, activity) -> None:
        """Eine Aussendung aus dem Feed (eigener Thread)."""
        now = self._clock()
        seen = _sighting(activity, now)
        if not seen.source_id and not seen.callsign:
            return
        with self._lock:
            if seen.source_id:
                self._seen_ids[seen.source_id] = seen
                self._seen_ids.move_to_end(seen.source_id)
                if seen.callsign:
                    self._seen_calls[seen.callsign] = seen.source_id
                while len(self._seen_ids) > SEEN_LIMIT:
                    _old_id, old = self._seen_ids.popitem(last=False)
                    if self._seen_calls.get(old.callsign) == old.source_id:
                        del self._seen_calls[old.callsign]
        if not getattr(activity, "active", False):
            return
        if not self.watchlist.matches(seen.source_id, seen.callsign):
            return
        if self.listening_on(seen.talkgroup):
            return
        key = (seen.callsign or str(seen.source_id), seen.talkgroup if self._per_talkgroup else 0)
        with self._lock:
            last = self._reported.get(key)
            if last is not None and now - last < self._repeat:
                return
            self._reported[key] = now
            self._hits.append(seen)
        _log.info("%s: %s spricht auf TG %s", self.watchlist.LABEL, seen.station(), seen.talkgroup)

    def listening_on(self, talkgroup: int) -> bool:
        """Hört man gerade auf genau dieser TG zu?"""
        if self._listening is None or talkgroup <= 0:
            return False
        try:
            return int(self._listening() or 0) == int(talkgroup)
        except Exception:
            return False

    def take_hits(self) -> list[Sighting]:
        """Neue Meldungen – ohne die auf der TG, auf die man inzwischen gewechselt ist."""
        with self._lock:
            hits = list(self._hits)
            self._hits.clear()
        return [hit for hit in hits if not self.listening_on(hit.talkgroup)]

    # ------------------------------------------------------------ Suchen
    def last_seen(self, callsign: str = "", source_id: int = 0) -> Sighting | None:
        """Zuletzt im Feed gesehen (seit Programmstart) – per Rufzeichen oder DMR-ID."""
        call = str(callsign or "").strip().upper()
        with self._lock:
            if not source_id and call:
                source_id = self._seen_calls.get(call, 0)
            return self._seen_ids.get(int(source_id or 0))


def parse_station(text: str) -> tuple[str, int]:
    """Eingabe „DL1ABC“ oder „2621234“ → (Rufzeichen, DMR-ID)."""
    text = str(text or "").strip().upper().replace(" ", "")
    if text.isdigit():
        return "", int(text)
    return text, 0


def find_in_logbook(stations, callsign: str = "", source_id: int = 0):
    """Eintrag im eigenen Logbuch (gehörte Stationen) oder None."""
    call = str(callsign or "").strip().upper()
    for summary in stations or ():
        if source_id and int(getattr(summary, "source_id", 0) or 0) == int(source_id):
            return summary
        if call and str(getattr(summary, "callsign", "") or "").upper() == call:
            return summary
    return None

