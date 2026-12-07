"""Raumliste je YSF-Reflektor für die Favoriten (Qt-frei, 0.2.1.302).

Wer einen YSF-Favoriten anlegt, wählt den **Senderaum** (DG-ID) aus einer Liste mit
Namen statt Nummern zu kennen. Quelle ist das Dashboard des Reflektors (bisher nur
YSF 26200, ``dashboard.DASHBOARDS``): ``reflector.pdgid_list`` und ``rooms``.

Rücksicht auf den Betreiber: Die Liste wird **einmal** abgerufen, wenn man sie zum
ersten Mal braucht, und in ``config/ysf_rooms.local.json`` gespeichert; danach nur
noch, wenn sie älter als 30 Tage ist. Hat das Spektrum das Dashboard schon geladen,
wird diese Antwort übernommen (kein zusätzlicher Abruf).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Callable

from .dashboard import DashboardSnapshot, Room, dashboard_for, fetch_dashboard, parse_dashboard

_log = logging.getLogger("carendmr.ysf")

ROOMS_FILE = "ysf_rooms.local.json"
MAX_AGE_SECONDS = 30 * 24 * 3600
FETCH_TIMEOUT = 6.0


class YsfRoomBook:
    """``rooms(nummer)`` → Räume mit Namen (gespeichert oder einmal abgerufen)."""

    def __init__(self, project_root: Path, *, fetch: Callable[..., dict] = fetch_dashboard,
                 clock: Callable[[], float] = time.time) -> None:
        self.path = Path(project_root) / "config" / ROOMS_FILE
        self._fetch = fetch
        self._clock = clock
        self._lock = threading.Lock()
        self._cache: tuple[float, dict] | None = None   # (Änderungszeit, Inhalt): Anzeige liest oft
        self.error = ""

    def _read(self) -> dict:
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            return {}
        if self._cache is not None and self._cache[0] == mtime:
            return self._cache[1]
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        self._cache = (mtime, data)
        return data

    def _write(self, data: dict) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            tmp.replace(self.path)
            self._cache = None
        except OSError as error:
            _log.warning("YSF-Raumliste nicht gespeichert: %s", error)

    def cached(self, number: int) -> tuple[Room, ...]:
        entry = self._read().get(str(int(number)))
        if not isinstance(entry, dict):
            return ()
        rooms = []
        for item in entry.get("rooms") or ():
            try:
                dgid, name = int(item[0]), str(item[1] or "")
            except (TypeError, ValueError, IndexError):
                continue
            if 0 <= dgid <= 99:
                rooms.append(Room(dgid, name))
        return tuple(rooms)

    def default_room(self, number: int) -> int | None:
        """Gespeicherter Standardraum des Reflektors (aus dem Dashboard), sonst None."""
        entry = self._read().get(str(int(number)))
        try:
            room = int(entry["default"])
        except (TypeError, KeyError, ValueError):
            return None
        return room if 0 <= room <= 99 else None

    def _age(self, number: int) -> float | None:
        entry = self._read().get(str(int(number)))
        try:
            return self._clock() - float(entry["fetched"])
        except (TypeError, KeyError, ValueError):
            return None

    def remember(self, number: int, snapshot: DashboardSnapshot) -> tuple[Room, ...]:
        """Räume aus einer Dashboard-Antwort speichern (auch die des Spektrums)."""
        rooms = tuple(snapshot.room_list())
        if not rooms:
            return ()
        with self._lock:
            data = dict(self._read())
            entry = {"fetched": self._clock(), "rooms": [[room.dgid, room.name] for room in rooms]}
            default = int(getattr(snapshot, "default_dgid", 0) or 0)
            # Standardraum (``pdgid_def``, 26200: 63); None = Dashboard nennt keinen (0.2.1.303)
            entry["default"] = default if default in {room.dgid for room in rooms} else None
            data[str(int(number))] = entry
            self._write(data)
        return rooms

    def rooms(self, number: int, *, refresh_if_old: bool = True) -> tuple[Room, ...]:
        """Gespeicherte Räume; fehlen sie (oder sind > 30 Tage alt), einmal abrufen.

        Blockiert höchstens ``FETCH_TIMEOUT`` Sekunden. Ohne Dashboard (andere
        Reflektoren) oder ohne Netz: gespeicherte Liste oder leer (dann Nummer eintippen).
        """
        cached = self.cached(number)
        age = self._age(number)
        entry = self._read().get(str(int(number)))
        complete = isinstance(entry, dict) and "default" in entry     # Listen aus 0.2.1.302: einmal nachladen
        if cached and (not refresh_if_old or (complete and age is not None and age < MAX_AGE_SECONDS)):
            return cached
        base = dashboard_for(number)
        if base is None:
            return cached
        try:
            snapshot = parse_dashboard(self._fetch(base, timeout=FETCH_TIMEOUT))
        except Exception as error:            # ohne Netz: alte Liste oder Nummer eintippen
            self.error = str(error) or type(error).__name__
            _log.warning("YSF-Raumliste %s nicht geladen: %s", number, self.error)
            return cached
        self.error = ""
        return self.remember(number, snapshot) or cached
