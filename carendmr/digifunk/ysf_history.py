"""Empfangshistorie des YSF-Netzes (Qt-frei, 0.2.1.331).

Die DMR-Historie (``QsoHistoryService``) ist nach DMR-ID geordnet; YSF liefert nur das
Rufzeichen. Damit Logbuch, „schon gearbeitet?“ und QRZ.com auch in YSF gehen, führt
DigiFunk hier eine kleine Historie nach Rufzeichen mit derselben Schnittstelle, die
``DigiLogbook`` und ``StationInfo`` benutzen.

- Name, Ort und Land kommen aus den Kontaktdaten (RadioID, Suche nach Rufzeichen).
- ``source_id`` bleibt 0 (keine DMR-ID im YSF-Netz) – „Privat anrufen“ entfällt.
- QRZ-LOGIDs werden zusätzlich in der DMR-Historie vermerkt (``fallback``), damit ein
  YSF-QSO auch im DMR-Netz im Reiter „Logbuch“ gelöscht werden kann – und umgekehrt.

Datei: ``data/digifunk_ysf_historie.json`` (je Station, siehe ``stations.DATA_FILES``).
"""
from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

HISTORY_FILE = "digifunk_ysf_historie.json"
KEEP_CALLS = 500
_CALL = re.compile(r"^[A-Z0-9]{1,3}[0-9][A-Z0-9]{0,4}[A-Z]$")


def base_callsign(text: str) -> str:
    """YSF-Rufzeichen säubern: „DL1ABC/P“, „DL1ABC-7“, „DL1ABC  “ → „DL1ABC“."""
    value = str(text or "").strip().upper()
    for part in re.split(r"[/\-\s]+", value):
        if _CALL.match(part):
            return part
    return value


@dataclass(frozen=True)
class YsfEntry:
    started_at: str
    ended_at: str
    duration_seconds: float
    source_id: int
    callsign: str
    name: str
    city: str
    state: str
    country: str
    talkgroup: int            # Reflektor
    timeslot: int = 0
    room: int | None = None
    worked: bool = False
    worked_at: str = ""


@dataclass(frozen=True)
class YsfSummary:
    source_id: int
    callsign: str
    name: str
    city: str
    state: str
    country: str
    last_heard_at: str
    last_talkgroup: int       # Reflektor
    last_timeslot: int
    heard_count: int
    total_duration_seconds: float
    worked: bool
    worked_at: str
    room: int | None = None
    network: str = "ysf"


class YsfHistory:
    def __init__(self, project_root: Path, *, fallback=None,
                 contact: Callable[[str], object] | None = None,
                 now: Callable[[], datetime] | None = None) -> None:
        self.root = Path(project_root)
        self.path = self.root / "data" / HISTORY_FILE
        self.fallback = fallback            # DMR-Historie (nur für QRZ-LOGIDs)
        self._contact = contact or self._find_contact
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()
        self._data = self._load()

    # ------------------------------------------------------------ Datei
    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        calls = [c for c in raw.get("calls", []) if isinstance(c, dict) and c.get("callsign")]
        worked = raw.get("worked") if isinstance(raw.get("worked"), dict) else {}
        qrz = [q for q in raw.get("qrz", []) if isinstance(q, dict)]
        return {"calls": calls[:KEEP_CALLS], "worked": dict(worked), "qrz": qrz}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            tmp.replace(self.path)
        except OSError as error:
            _log.warning("YSF-Historie nicht gespeichert: %s", error)

    def _find_contact(self, callsign: str):
        from carendmr.digifunk.station_line import find_contact

        return find_contact(self.root, callsign)

    # ------------------------------------------------------------ Empfang
    def add_call(self, callsign: str, *, reflector: int, duration: float, room: int | None = None,
                 ended_at: datetime | None = None) -> YsfEntry | None:
        """Ein beendeter Durchgang (vom YSF-Netz gemeldet)."""
        call = base_callsign(callsign)
        if not call:
            return None
        ended = ended_at or self._now()
        if ended.tzinfo is None:
            ended = ended.replace(tzinfo=timezone.utc)
        duration = max(0.0, float(duration or 0))
        started = datetime.fromtimestamp(ended.timestamp() - duration, timezone.utc)
        contact = None
        try:
            contact = self._contact(call)
        except Exception:
            contact = None
        name = " ".join(part for part in (str(getattr(contact, "first_name", "") or "").strip(),
                                          str(getattr(contact, "last_name", "") or "").strip()) if part)
        raw = {
            "started_at": started.isoformat(), "ended_at": ended.isoformat(), "duration_seconds": duration,
            "callsign": call, "name": name, "city": str(getattr(contact, "city", "") or ""),
            "state": str(getattr(contact, "state", "") or ""), "country": str(getattr(contact, "country", "") or ""),
            "talkgroup": int(reflector or 0), "room": room if isinstance(room, int) else None,
        }
        with self._lock:
            self._data["calls"].insert(0, raw)
            del self._data["calls"][KEEP_CALLS:]
            self._save()
        return self._entry(raw)

    def _entry(self, raw: dict) -> YsfEntry:
        worked_at = str(self._data["worked"].get(raw["callsign"], "") or "")
        return YsfEntry(str(raw.get("started_at", "")), str(raw.get("ended_at", "")),
                        float(raw.get("duration_seconds", 0) or 0), 0, raw["callsign"],
                        str(raw.get("name", "")), str(raw.get("city", "")), str(raw.get("state", "")),
                        str(raw.get("country", "")), int(raw.get("talkgroup", 0) or 0), 0,
                        raw.get("room"), bool(worked_at), worked_at)

    # ------------------------------------------------------------ Lesen (wie QsoHistoryService)
    def list_recent(self, limit: int = 500) -> tuple[YsfEntry, ...]:
        with self._lock:
            return tuple(self._entry(raw) for raw in self._data["calls"][:max(0, int(limit))])

    def list_station_summaries(self, search: str = "", limit: int = 500) -> tuple[YsfSummary, ...]:
        needle = str(search or "").strip().upper()
        grouped: dict[str, dict] = {}
        order: list[str] = []
        with self._lock:
            calls = list(self._data["calls"])
            worked = dict(self._data["worked"])
        for raw in calls:
            call = raw["callsign"]
            item = grouped.get(call)
            if item is None:
                item = {"raw": raw, "count": 0, "total": 0.0}
                grouped[call] = item
                order.append(call)
            item["count"] += 1
            item["total"] += float(raw.get("duration_seconds", 0) or 0)
        for call, worked_at in worked.items():      # gearbeitet, aber nicht mehr in der Liste
            if call not in grouped:
                grouped[call] = {"raw": {"callsign": call, "ended_at": worked_at, "talkgroup": 0},
                                 "count": 0, "total": 0.0}
                order.append(call)
        result = []
        for call in order:
            item = grouped[call]
            raw = item["raw"]
            text = " ".join(str(raw.get(k, "")) for k in ("callsign", "name", "city", "country")).upper()
            if needle and needle not in text:
                continue
            worked_at = str(worked.get(call, "") or "")
            result.append(YsfSummary(0, call, str(raw.get("name", "")), str(raw.get("city", "")),
                                     str(raw.get("state", "")), str(raw.get("country", "")),
                                     str(raw.get("ended_at", "")), int(raw.get("talkgroup", 0) or 0), 0,
                                     item["count"], item["total"], bool(worked_at), worked_at, raw.get("room")))
            if len(result) >= limit:
                break
        return tuple(result)

    def last_worked_at(self, _source_id: int) -> str:
        return ""                               # keine DMR-ID im YSF-Netz; Suche über Rufzeichen

    def is_worked(self, _source_id: int) -> bool:
        return False

    # ------------------------------------------------------------ Ändern
    def mark_worked(self, _source_id: int, *, callsign: str, **_details) -> str:
        call = base_callsign(callsign)
        worked_at = self._now().astimezone(timezone.utc).isoformat()
        with self._lock:
            self._data["worked"][call] = worked_at
            self._save()
        return worked_at

    def set_worked_callsign(self, callsign: str, worked: bool) -> None:
        call = base_callsign(callsign)
        with self._lock:
            if worked:
                self._data["worked"][call] = self._now().astimezone(timezone.utc).isoformat()
            else:
                self._data["worked"].pop(call, None)
            self._save()

    def set_worked(self, source_id: int, worked: bool) -> None:
        if self.fallback is not None and int(source_id or 0) > 0:
            self.fallback.set_worked(source_id, worked)

    def record_qrz_log(self, source_id: int, callsign: str, qso_at: str, logid: str) -> None:
        call = base_callsign(callsign)
        with self._lock:
            self._data["qrz"] = [q for q in self._data["qrz"]
                                 if not (q.get("callsign") == call and q.get("qso_at") == qso_at)]
            self._data["qrz"].append({"callsign": call, "qso_at": qso_at, "logid": str(logid)})
            self._save()
        if self.fallback is not None:           # auch dort, damit beide Netze löschen können
            try:
                self.fallback.record_qrz_log(source_id, call, qso_at, logid)
            except Exception as error:
                _log.info("QRZ-LOGID nicht in der DMR-Historie vermerkt: %s", error)

    def qrz_logid(self, callsign: str, qso_at: str) -> str:
        call = base_callsign(callsign)
        with self._lock:
            for q in self._data["qrz"]:
                if q.get("callsign") == call and q.get("qso_at") == qso_at:
                    return str(q.get("logid") or "")
        if self.fallback is not None:
            try:
                return str(self.fallback.qrz_logid(callsign, qso_at) or "")
            except Exception:
                return ""
        return ""
