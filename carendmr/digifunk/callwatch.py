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

_log = logging.getLogger("carendmr.digifunk")

WATCH_FILE = "digifunk_beobachten.local.json"
REPEAT_SECONDS = 600.0          # dieselbe Station auf derselben TG frühestens nach 10 Min. wieder
SEEN_LIMIT = 5000               # so viele Stationen merkt sich „Suchen“ seit dem Start
HITS_LIMIT = 50
STATES = ("off", "connecting", "on", "lost", "missing", "error")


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


class LastHeardFeed:
    """Last-Heard-Feed in einem eigenen Thread; meldet jede Aussendung an ``on_activity``."""

    def __init__(self, on_activity: Callable[[object], None], on_state: Callable[[str], None]) -> None:
        self._on_activity = on_activity
        self._on_state = on_state
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._client = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="digifunk-callwatch", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        client = self._client
        if client is not None:
            try:
                client.disconnect()
            except Exception:
                pass

    def _run(self) -> None:
        from carendmr.tg_monitor.activity_service import (
            BRANDMEISTER_LASTHEARD_SOCKET_PATH,
            BRANDMEISTER_LASTHEARD_URL,
            TalkgroupActivityService,
        )

        try:
            import socketio
        except ImportError:
            _log.warning("Beobachten: python-socketio fehlt")
            self._on_state("missing")
            return
        client = socketio.Client(reconnection=True, logger=False, engineio_logger=False)
        self._client = client

        @client.event
        def connect():
            client.emit("join", "everything")
            self._on_state("on")

        @client.event
        def disconnect(reason=None):
            if not self._stop.is_set():
                self._on_state("lost")

        @client.on("mqtt")
        def on_mqtt(data):
            activity = TalkgroupActivityService._parse_activity(data)
            if activity is not None:
                self._on_activity(activity)

        try:
            self._on_state("connecting")
            client.connect(BRANDMEISTER_LASTHEARD_URL, socketio_path=BRANDMEISTER_LASTHEARD_SOCKET_PATH,
                           wait_timeout=10)
            client.wait()
        except Exception as error:
            _log.warning("Beobachten: Last-Heard-Feed nicht erreichbar: %s", error)
            if not self._stop.is_set():
                self._on_state("error")
        finally:
            self._client = None
            if self._stop.is_set():
                self._on_state("off")


class CallWatch:
    """Filtert den Feed auf die Beobachtungsliste; ``take_hits`` holt neue Meldungen ab."""

    def __init__(self, watchlist: Watchlist, *, enabled: Callable[[], bool] = lambda: True,
                 feed_factory: Callable[..., object] | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self.watchlist = watchlist
        self._enabled = enabled
        self._feed_factory = feed_factory or LastHeardFeed
        self._clock = clock
        self._lock = threading.Lock()
        self._feed = None
        self.state = "off"
        self._seen_ids: OrderedDict[int, Sighting] = OrderedDict()
        self._seen_calls: dict[str, int] = {}
        self._reported: dict[tuple[str, int], float] = {}
        self._hits: deque[Sighting] = deque(maxlen=HITS_LIMIT)

    # ------------------------------------------------------------ Feed an/aus
    @property
    def running(self) -> bool:
        return self._feed is not None

    def sync(self) -> bool:
        """Feed starten oder anhalten, je nach Liste und Einstellung; True = läuft."""
        try:
            want = bool(self._enabled()) and len(self.watchlist) > 0
        except Exception:
            want = False
        if want and self._feed is None:
            self._feed = self._feed_factory(self.on_activity, self._set_state)
            self.state = "connecting"
            self._feed.start()
        elif not want and self._feed is not None:
            self.stop()
        return self._feed is not None

    def stop(self) -> None:
        feed, self._feed = self._feed, None
        if feed is not None:
            try:
                feed.stop()
            except Exception as error:
                _log.warning("Beobachten: Feed nicht beendet: %s", error)
        self.state = "off"

    def _set_state(self, state: str) -> None:
        if self._feed is None and state != "off":
            return                                  # Nachzügler eines beendeten Feeds
        self.state = state if state in STATES else "error"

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
        key = (seen.callsign or str(seen.source_id), seen.talkgroup)
        with self._lock:
            last = self._reported.get(key)
            if last is not None and now - last < REPEAT_SECONDS:
                return
            self._reported[key] = now
            self._hits.append(seen)
        _log.info("Beobachten: %s spricht auf TG %s", seen.station(), seen.talkgroup)

    def take_hits(self) -> list[Sighting]:
        with self._lock:
            hits = list(self._hits)
            self._hits.clear()
        return hits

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

