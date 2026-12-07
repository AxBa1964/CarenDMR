"""Räume und Aktivität eines YSF-Reflektors aus seinem Dashboard (Qt-frei, 0.2.1.294).

Das YSF-Protokoll kennt keine Raumliste, und weitergeleitete Rahmen tragen DG-ID 0
(Pi-Test 07.12.2026). Das Dashboard von **YSF 26200** (pYSFReflector3 mit Dashboard
von DC9VQ, GPLv3) hat dagegen eine öffentlich beschriebene JSON-Schnittstelle
(``docs/API.md`` auf dem Server)::

    api/data.php?view=dashboard  →  rows, rooms, counts, reflector

- ``reflector.pdgid_list``: erlaubte Räume, ``pdgid_def`` Standardraum, ``pdgid_loc``
  lokaler Raum (geht nicht ins Netz);
- ``rooms``: Räume mit Namen (``pdgid``, ``pgid_desc``);
- ``rows``: letzte Aktivität je Rufzeichen (``pcall``, ``pdgid``, ``pstatus`` – „TX“ =
  spricht gerade –, ``pdate_time`` Beginn, ``ptime`` „HH:MM:SS(mm:ss)“ mit Dauer).

Rücksicht auf den Betreiber (Nutzer-Entscheidung 07.12.2026): Abruf nur, solange
DigiFunk mit dem Reflektor verbunden ist und das Spektrum zeigt, alle 30 s, mit
Kennung „CarenDMR/<Version>“; bei Fehlern seltener (bis 5 Min.), Funkbetrieb
unberührt. Die Raumliste für die Favoriten wird einmal abgerufen und gespeichert
(``ysf/rooms.py``, 0.2.1.302).
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable

# Reflektoren mit bekannter Dashboard-Schnittstelle: Nummer → Basisadresse
DASHBOARDS: dict[int, str] = {26200: "https://ysf-deutschland.de/"}

INTERVAL_SECONDS = 30.0
MAX_INTERVAL_SECONDS = 300.0
RECENT_SECONDS = 15 * 60          # wie „max_age_minutes 15“ der Raumübersicht
TIMEOUT_SECONDS = 10.0
_MAX_BYTES = 2_000_000
_DURATION = re.compile(r"\((\d+):(\d{2})\)")


class DashboardError(RuntimeError):
    pass


@dataclass(frozen=True)
class Room:
    dgid: int
    name: str = ""

    def label(self) -> str:
        return f"{self.dgid} {self.name}".strip() if self.name and self.name != f"DGID {self.dgid}" \
            else str(self.dgid)


@dataclass(frozen=True)
class RoomActivity:
    dgid: int
    name: str
    live: bool                    # spricht gerade jemand (Status „TX“)
    station: str                  # zuletzt gehört
    age_seconds: float            # seit Ende des letzten Durchgangs (0 bei live)
    stations: tuple[str, ...] = ()


@dataclass(frozen=True)
class DashboardSnapshot:
    rooms: tuple[Room, ...] = ()
    allowed: tuple[int, ...] = ()
    default_dgid: int = 0
    local_dgid: int = 0
    activity: tuple[RoomActivity, ...] = ()
    last_room: dict = field(default_factory=dict)        # Rufzeichen → zuletzt benutzter Raum

    def room_name(self, dgid: int) -> str:
        for room in self.rooms:
            if room.dgid == dgid:
                return "" if room.name == f"DGID {dgid}" else room.name
        return ""

    def activity_for(self, dgid: int) -> RoomActivity | None:
        return next((a for a in self.activity if a.dgid == dgid), None)

    def room_list(self) -> tuple[Room, ...]:
        """Alle erlaubten Räume mit Namen, ohne den lokalen (der geht nicht ins Netz)."""
        numbers = list(self.allowed) or [r.dgid for r in self.rooms]
        for room in self.rooms:
            if room.dgid not in numbers:
                numbers.append(room.dgid)
        return tuple(Room(n, self.room_name(n)) for n in sorted(set(numbers))
                     if n != self.local_dgid or not self.local_dgid)


def api_url(base: str) -> str:
    return base.rstrip("/") + "/api/data.php?view=dashboard"


def _int(value, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _parse_list(raw) -> tuple[int, ...]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = re.findall(r"\d+", raw)
    result: list[int] = []
    for item in raw if isinstance(raw, (list, tuple)) else ():
        number = _int(item, -1)
        if 0 <= number <= 127 and number not in result:
            result.append(number)
    return tuple(result)


def _local_time(text) -> datetime | None:
    try:
        return datetime.strptime(str(text).strip()[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _duration(text) -> float:
    match = _DURATION.search(str(text or ""))
    return int(match.group(1)) * 60 + int(match.group(2)) if match else 0.0


def parse_dashboard(data: dict, *, recent_seconds: float = RECENT_SECONDS) -> DashboardSnapshot:
    """Antwort von ``api/data.php?view=dashboard`` → Räume und Aktivität je Raum."""
    if not isinstance(data, dict) or data.get("ok") is False:
        raise DashboardError(str(data.get("error", "Antwort ungültig")) if isinstance(data, dict)
                             else "Antwort ungültig")
    reflector = data.get("reflector") if isinstance(data.get("reflector"), dict) else {}
    rooms = []
    for item in data.get("rooms") or ():
        if isinstance(item, dict):
            number = _int(item.get("pdgid"), -1)
            if 0 <= number <= 127:
                rooms.append(Room(number, str(item.get("pgid_desc") or "").strip()))
    # Bezugszeit: Serverzeit der Antwort (lokale Zeit des Servers, ohne Zone verglichen)
    now = _local_time(str(data.get("generated_at", "")).replace("T", " "))
    by_room: dict[int, dict] = {}
    last_room: dict[str, int] = {}
    for row in data.get("rows") or ():
        if not isinstance(row, dict):
            continue
        dgid = _int(row.get("pdgid"), -1)
        call = str(row.get("pcall") or "").strip().upper()
        if dgid < 0 or not call:
            continue
        last_room.setdefault(call, dgid)
        live = str(row.get("pstatus") or "").strip().upper() == "TX"
        start = _local_time(row.get("pdate_time"))
        if live:
            age = 0.0
        elif start is not None and now is not None:
            end = start + timedelta(seconds=_duration(row.get("ptime")))
            age = max(0.0, (now - end).total_seconds())
        else:
            continue
        if not live and age > recent_seconds:
            continue
        entry = by_room.setdefault(dgid, {"name": str(row.get("pgid_desc") or "").strip(),
                                          "live": False, "station": "", "age": None, "stations": []})
        if call not in entry["stations"]:
            entry["stations"].append(call)
        if live and not entry["live"]:
            entry["live"], entry["station"], entry["age"] = True, call, 0.0
        elif not entry["live"] and (entry["age"] is None or age < entry["age"]):
            entry["station"], entry["age"] = call, age
    activity = tuple(sorted(
        (RoomActivity(dgid, e["name"], e["live"], e["station"], float(e["age"] or 0.0), tuple(e["stations"]))
         for dgid, e in by_room.items()),
        key=lambda a: (not a.live, a.age_seconds)))
    return DashboardSnapshot(rooms=tuple(rooms), allowed=_parse_list(reflector.get("pdgid_list")),
                             default_dgid=_int(reflector.get("pdgid_def")),
                             local_dgid=_int(reflector.get("pdgid_loc")),
                             activity=activity, last_room=last_room)


def user_agent() -> str:
    from carendmr.version import get_version

    return f"CarenDMR/{get_version()}"


def fetch_dashboard(base: str, *, timeout: float = TIMEOUT_SECONDS) -> dict:
    """Einmal abrufen (mit Kennung); Fehler als ``DashboardError``."""
    request = urllib.request.Request(api_url(base), headers={
        "User-Agent": user_agent(), "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(_MAX_BYTES + 1)
    except Exception as error:   # Netz, HTTP-Fehler, Zeitüberschreitung
        raise DashboardError(f"Dashboard nicht erreichbar: {error}") from error
    if len(raw) > _MAX_BYTES:
        raise DashboardError("Antwort zu groß")
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError as error:
        raise DashboardError("Antwort ist kein JSON") from error


def dashboard_for(number: int) -> str | None:
    return DASHBOARDS.get(int(number))


class DashboardWatcher:
    """Fragt ein Dashboard höchstens alle ``INTERVAL_SECONDS`` ab, im Hintergrund.

    ``poll(base)`` wird regelmäßig vom Fenster gerufen, solange das Spektrum sichtbar
    und der Reflektor verbunden ist; es startet nur dann einen Abruf, wenn er fällig ist.
    Bei Fehlern verdoppelt sich der Abstand bis ``MAX_INTERVAL_SECONDS``.
    """

    def __init__(self, *, fetch: Callable[[str], dict] = fetch_dashboard,
                 clock: Callable[[], float] = time.monotonic,
                 start_thread: Callable[[Callable[[], None]], None] | None = None,
                 interval: float = INTERVAL_SECONDS) -> None:
        self._fetch = fetch
        self._clock = clock
        self._start = start_thread or (lambda job: threading.Thread(
            target=job, name="ysf-dashboard", daemon=True).start())
        self.interval = float(interval)
        self._lock = threading.Lock()
        self._base: str | None = None
        self._snapshot: DashboardSnapshot | None = None
        self._fetched_at: float | None = None
        self._next_at = 0.0
        self._wait = self.interval
        self._busy = False
        self.error = ""

    def snapshot(self, base: str) -> DashboardSnapshot | None:
        with self._lock:
            return self._snapshot if base == self._base else None

    def age(self) -> float | None:
        with self._lock:
            return None if self._fetched_at is None else self._clock() - self._fetched_at

    def poll(self, base: str) -> bool:
        """Abruf starten, wenn fällig. Rückgabe: ob einer gestartet wurde."""
        now = self._clock()
        with self._lock:
            if base != self._base:        # anderer Reflektor: alles neu
                self._base, self._snapshot, self._fetched_at = base, None, None
                self._next_at, self._wait, self.error = 0.0, self.interval, ""
            if self._busy or now < self._next_at:
                return False
            self._busy = True
        self._start(lambda: self._run(base))
        return True

    def _run(self, base: str) -> None:
        try:
            snapshot = parse_dashboard(self._fetch(base))
            error = ""
        except Exception as exc:          # nie den Funkbetrieb stören
            snapshot, error = None, str(exc) or exc.__class__.__name__
        now = self._clock()
        with self._lock:
            self._busy = False
            if base != self._base:
                return
            if snapshot is not None:
                self._snapshot, self._fetched_at, self.error = snapshot, now, ""
                self._wait = self.interval
            else:
                self.error = error
                self._wait = min(MAX_INTERVAL_SECONDS, self._wait * 2)
            self._next_at = now + self._wait
