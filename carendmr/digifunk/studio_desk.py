"""DigiFunk Studio Stufe 3 – PC und Logbuch (Qt-frei, 0.2.1.339).

Konzept ``docs/digifunk/software/DIGIFUNK_WEBAPP_KONZEPT.md``, Stufe 3:

- ``/logbook``: alle geloggten QSOs (DMR und YSF) als Tabelle; löschen (auf Wunsch auch bei
  QRZ.com) und nachträglich an QRZ.com senden – wie der Reiter „Logbuch“ am Gerät,
- ``/logbook/stats``: Statistik (Länder, „neues Land“, Monate, Uhrzeiten, Talkgroups, Stationen),
- ``/logbook/map``: Standorte der gearbeiteten Stationen für die Karte (OpenStreetMap im
  Browser). Standorte kommen aus der QRZ.com-Abfrage, die DigiFunk schon für Entfernung und
  Richtung nutzt – je Aufruf nur wenige neue Abfragen, gemerkt in ``data/digifunk_orte.json``,
- ``/logbook/adif``: ADIF-Datei herunterladen,
- ``/recordings``: Aufnahmen, Funkrunden und Mitschnitte je Durchgang – abspielen (mit Spulen),
  herunterladen, löschen; Textmarken für Audacity dazu,
- ``/desktop/…``: Abgleich der DMR-Gruppen mit CarenDMR Desktop. Die Favoriten-Datei des
  Desktops (Favoriten → „Exportieren“, JSON oder CSV) wird verglichen; fehlende Gruppen lassen
  sich einzeln oder alle übernehmen. Umgekehrt gibt es die Gruppen des Geräts als Datei für
  „Importieren“ am Desktop (dasselbe Format, ``FavoriteService``).

Löschen im Logbuch und bei den Aufnahmen steht im Verlauf, ist aber nicht rückgängig zu machen
(der Browser fragt vorher). Codeplug-Import folgt, sobald eine Beispieldatei der Anytone-CPS da ist.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import threading
import urllib.parse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_log = logging.getLogger("carendmr.digifunk")

LOG_LIMIT = 5000
POSITIONS_FILE = "digifunk_orte.json"
LOOKUPS_PER_CALL = 5            # neue QRZ.com-Abfragen je Karten-Aufruf (Rest beim nächsten)
LOG_ACTIONS = ("delete", "send_qrz")
RECORDING_ACTIONS = ("remove",)
DESKTOP_ACTIONS = ("take",)
DESKTOP_LIMIT = 500


def _error(message: str, status: int = 400, **extra):
    from carendmr.digifunk.studio import ApiError

    return ApiError(message, status, **extra)


@dataclass
class DeskBridge:
    """Was Stufe 3 von DigiFunk braucht (alles Dateien; Ändern über ``StudioBridge.call``)."""

    root: Path                                          # Datenordner (Mitschnitte, data/)
    logbooks: Callable[[], tuple] = lambda: ()          # DigiLogbook je Netz (gleiches Journal)
    station_info: Callable[[], Any] | None = None       # StationInfo (QRZ-Standorte, eigener Standort)
    recorder: Callable[[], Any] | None = None           # RoundRecorder (läuft gerade eine Aufnahme?)


# ---------------------------------------------------------------- Logbuch
def qso_id(entry) -> str:
    return f"{entry.network}|{entry.callsign}|{entry.worked_at}"


def qso_dict(entry, at_qrz: bool) -> dict:
    return {"id": qso_id(entry), "callsign": entry.callsign, "worked_at": entry.worked_at, "name": entry.name,
            "city": entry.city, "country": entry.country, "talkgroup": int(entry.talkgroup or 0),
            "timeslot": int(entry.timeslot or 0), "network": entry.network, "room": entry.room, "qrz": at_qrz}


def _local(iso: str) -> datetime | None:
    try:
        at = datetime.fromisoformat(str(iso))
    except ValueError:
        return None
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return at.astimezone()


def logbook_stats(entries, *, now: datetime | None = None) -> dict:
    """Statistik über geloggte QSOs (neueste zuerst oder beliebig sortiert)."""
    now = (now or datetime.now().astimezone())
    ordered = sorted(entries, key=lambda e: e.worked_at)
    countries: dict[str, dict] = {}
    months: Counter = Counter()
    hours = [0] * 24
    weekdays = [0] * 7
    talkgroups: Counter = Counter()
    stations: Counter = Counter()
    names: dict[str, str] = {}
    networks: Counter = Counter()
    today = this_month = 0
    for entry in ordered:
        at = _local(entry.worked_at)
        stations[entry.callsign] += 1
        if entry.name:
            names[entry.callsign] = entry.name
        networks[entry.network or "dmr"] += 1
        if entry.talkgroup:
            talkgroups[(entry.network or "dmr", int(entry.talkgroup))] += 1
        country = str(entry.country or "").strip()
        if country:
            item = countries.setdefault(country, {"country": country, "qsos": 0, "stations": set(),
                                                  "first": entry.worked_at, "first_call": entry.callsign})
            item["qsos"] += 1
            item["stations"].add(entry.callsign)
        if at is None:
            continue
        months[at.strftime("%Y-%m")] += 1
        hours[at.hour] += 1
        weekdays[at.weekday()] += 1
        if at.date() == now.date():
            today += 1
        if (at.year, at.month) == (now.year, now.month):
            this_month += 1
    month_keys = []
    year, month = now.year, now.month
    for _ in range(12):
        month_keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    by_country = sorted(({"country": c["country"], "qsos": c["qsos"], "stations": len(c["stations"]),
                          "first": c["first"], "first_call": c["first_call"]} for c in countries.values()),
                        key=lambda c: (-c["qsos"], c["country"]))
    new_countries = sorted(by_country, key=lambda c: c["first"], reverse=True)[:8]
    return {
        "total": len(ordered), "stations": len(stations), "countries": len(countries),
        "today": today, "this_month": this_month,
        "first": ordered[0].worked_at if ordered else "", "last": ordered[-1].worked_at if ordered else "",
        "networks": dict(networks),
        "by_country": by_country,
        "new_countries": [{"country": c["country"], "first": c["first"], "callsign": c["first_call"]}
                          for c in new_countries],
        "by_month": [{"month": key, "qsos": months.get(key, 0)} for key in reversed(month_keys)],
        "by_hour": hours, "by_weekday": weekdays,
        "by_talkgroup": [{"network": net, "talkgroup": tg, "qsos": count}
                         for (net, tg), count in talkgroups.most_common(10)],
        "top_stations": [{"callsign": call, "name": names.get(call, ""), "qsos": count}
                         for call, count in stations.most_common(10)],
    }


class PositionCache:
    """Standorte gearbeiteter Stationen (aus QRZ.com), damit die Karte nach einem Neustart sofort steht."""

    def __init__(self, root: Path) -> None:
        self.path = Path(root) / "data" / POSITIONS_FILE
        self._lock = threading.Lock()
        self._data: dict[str, dict] | None = None

    def _load(self) -> dict[str, dict]:
        if self._data is None:
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw = {}
            self._data = {str(k).upper(): v for k, v in raw.items()
                          if isinstance(v, dict) and isinstance(v.get("lat"), (int, float))
                          and isinstance(v.get("lon"), (int, float))} if isinstance(raw, dict) else {}
        return self._data

    def get(self, callsign: str) -> dict | None:
        with self._lock:
            return self._load().get(callsign.upper())

    def put(self, items: dict[str, dict]) -> None:
        if not items:
            return
        with self._lock:
            data = self._load()
            data.update({k.upper(): v for k, v in items.items()})
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
                tmp.replace(self.path)
            except OSError as error:
                _log.warning("Standorte nicht gespeichert: %s", error)


def map_points(entries, info, cache: PositionCache, *, lookups: int = LOOKUPS_PER_CALL) -> dict:
    """Standorte für die Karte; startet höchstens ``lookups`` neue Abfragen (nicht blockierend)."""
    stations: dict[str, dict] = {}
    for entry in sorted(entries, key=lambda e: e.worked_at):
        call = entry.callsign.upper()
        item = stations.setdefault(call, {"callsign": call, "name": entry.name, "country": entry.country,
                                          "qsos": 0, "last": entry.worked_at})
        item["qsos"] += 1
        item["last"] = entry.worked_at
        item["name"] = entry.name or item["name"]
        item["country"] = entry.country or item["country"]
    own = None
    hint = ""
    configured = False
    if info is not None:
        try:
            position = info.own_position()
            if position is not None:
                own = {"lat": round(position[0], 4), "lon": round(position[1], 4), "locator": info.locator()}
            configured = bool(info.qrz_configured())
        except Exception as error:
            _log.info("Eigener Standort nicht lesbar: %s", error)
    if not configured:
        hint = "qrz"
    points, pending, found = [], 0, {}
    started = 0
    for call, item in stations.items():
        known = cache.get(call)
        if known is None and configured and info is not None:
            position = None
            try:
                position = info.position(call)
            except Exception:
                position = None
            if position is None and started < lookups:
                started += 1
            if position is not None:
                known = {"lat": round(float(position[0]), 4), "lon": round(float(position[1]), 4),
                         "grid": info.grid(call) if hasattr(info, "grid") else ""}
                found[call] = known
        if known is None:
            pending += 1
            continue
        points.append({**item, "lat": known["lat"], "lon": known["lon"], "grid": known.get("grid", "")})
    cache.put(found)
    return {"own": own, "points": points, "pending": pending if configured else 0,
            "stations": len(stations), "hint": hint}


# ---------------------------------------------------------------- Aufnahmen
def recording_items(root: Path, active: Path | None = None) -> list[dict]:
    from carendmr.digifunk.clips import CLIP_DIR, parse_clip
    from carendmr.digifunk.round_recorder import labels_path, list_recordings

    items = []
    for rec in list_recordings(root):
        kind = "round" if rec.title.startswith("Funkrunde") else "recording"
        items.append({"id": f"r:{rec.path.name}", "kind": kind, "title": rec.title,
                      "started": rec.started.isoformat(), "seconds": round(rec.seconds, 1),
                      "bytes": _size(rec.path), "labels": labels_path(rec.path).is_file(),
                      "active": active is not None and Path(active).name == rec.path.name})
    try:
        clips = [parse_clip(p) for p in (Path(root) / CLIP_DIR).glob("*.wav")]
    except OSError:
        clips = []
    for clip in sorted((c for c in clips if c is not None), key=lambda c: (c.started, c.path.name), reverse=True):
        items.append({"id": f"c:{clip.path.name}", "kind": "clip", "title": clip.station,
                      "talkgroup": clip.talkgroup, "started": clip.started.isoformat(),
                      "seconds": round(clip.seconds, 1), "bytes": _size(clip.path), "labels": False,
                      "active": False})
    return items


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def recording_path(root: Path, item_id: str) -> Path:
    """``r:Aufnahme_….wav`` / ``c:2026…_TG262.wav`` → Datei; nur bekannte Namen, keine Pfade."""
    from carendmr.digifunk.clips import CLIP_DIR, parse_clip
    from carendmr.digifunk.round_recorder import RECORD_DIR, parse_recording

    kind, _sep, name = str(item_id or "").partition(":")
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise _error("Diese Aufnahme gibt es nicht.", 404)
    if kind == "r":
        path = Path(root) / RECORD_DIR / name
        valid = parse_recording(path) is not None
    elif kind == "c":
        path = Path(root) / CLIP_DIR / name
        valid = parse_clip(path) is not None
    else:
        valid = False
    if not valid or not path.is_file():
        raise _error("Diese Aufnahme gibt es nicht mehr – Liste neu laden.", 404)
    return path


# ---------------------------------------------------------------- Abgleich mit dem Desktop
def parse_desktop_favorites(content: str) -> list[dict]:
    """Favoriten-Datei von CarenDMR Desktop (JSON-Liste oder CSV aus „Exportieren“)."""
    from carendmr.domain import FavoriteChannel

    text = str(content or "").lstrip("﻿").strip()
    if not text:
        raise _error("Die Datei ist leer.")
    if text.startswith("["):
        try:
            rows = json.loads(text)
        except ValueError:
            raise _error("Die Datei ist keine Favoriten-Datei (JSON nicht lesbar).") from None
    elif text.startswith("{"):
        raise _error("Das ist keine Favoriten-Liste des Desktops (vielleicht ein Paket? → Sicherung).")
    else:
        rows = list(csv.DictReader(io.StringIO(text)))
        if rows and "target" not in rows[0]:
            raise _error("Die CSV-Datei hat keine Spalte „target“ – bitte die Datei aus „Exportieren“ nehmen.")
    if not isinstance(rows, list):
        raise _error("Die Datei ist keine Favoriten-Liste.")
    result, seen = [], set()
    for row in rows[:DESKTOP_LIMIT]:
        if not isinstance(row, dict):
            continue
        try:
            fav = FavoriteChannel(target=int(str(row["target"]).strip()),
                                  timeslot=int(str(row.get("timeslot", 2) or 2).strip()),   # CSV: Text
                                  call_type=row.get("call_type", "group") or "group",
                                  default_name=row.get("default_name", row.get("name", "")) or "",
                                  custom_name=row.get("custom_name", "") or "").normalized()
        except (KeyError, TypeError, ValueError):
            continue
        key = (fav.target, fav.timeslot, fav.call_type)
        if key in seen:
            continue
        seen.add(key)
        result.append({"talkgroup": fav.target, "timeslot": fav.timeslot, "call_type": fav.call_type,
                       "name": fav.custom_name or fav.default_name})
    if not result:
        raise _error("In der Datei steht keine Gruppe.")
    return result


def compare_favorites(device: list[dict], pc: list[dict]) -> list[dict]:
    """Zeilen nebeneinander: Gerät links, PC rechts; Zustand same / names / device / pc."""
    def key(item):
        return int(item["talkgroup"]), int(item["timeslot"]), str(item["call_type"])

    pc_map = {key(i): i for i in pc}
    rows = []
    for item in device:
        other = pc_map.pop(key(item), None)
        if other is None:
            state = "device"
        elif (item.get("name") or "").strip() != (other.get("name") or "").strip() and other.get("name"):
            state = "names"
        else:
            state = "same"
        rows.append({"talkgroup": item["talkgroup"], "timeslot": item["timeslot"], "call_type": item["call_type"],
                     "device": item.get("name", ""), "pc": None if other is None else other.get("name", ""),
                     "state": state})
    for item in pc:
        if key(item) in pc_map:
            rows.append({"talkgroup": item["talkgroup"], "timeslot": item["timeslot"],
                         "call_type": item["call_type"], "device": None, "pc": item.get("name", ""), "state": "pc"})
    return rows


def desktop_export(channels) -> list[dict]:
    """DMR-Gruppen des Geräts im Format von ``favorites.local.json`` (Desktop „Importieren“)."""
    return [{"custom_name": "", "default_name": c.name, "target": int(c.talkgroup), "timeslot": int(c.timeslot),
             "call_type": c.call_type, "note": "", "position": i} for i, c in enumerate(channels)]


# ---------------------------------------------------------------- Schnittstelle
class StudioDesk:
    """Routen der Stufe 3; ``api`` ist die ``StudioApi`` (Antworten, Bridge)."""

    def __init__(self, api) -> None:
        self.api = api
        self._positions: PositionCache | None = None

    @property
    def desk(self) -> DeskBridge:
        bridge = self.api.bridge
        desk = getattr(bridge, "desk", None) if bridge is not None else None
        if desk is None:
            raise _error("Diese Funktion ist hier nicht verfügbar.", 503)
        return desk

    def routes(self) -> dict:
        return {"/logbook": self.logbook, "/logbook/stats": self.stats, "/logbook/map": self.map,
                "/logbook/adif": self.adif, "/recordings": self.recordings, "/recordings/file": self.recording_file,
                "/desktop/compare": self.desktop_compare, "/desktop/take": self.desktop_take,
                "/desktop/export": self.desktop_export}

    def call(self, work):
        return self.api.bridge.call(work)

    @staticmethod
    def params(request) -> dict:
        return {k: v[0] for k, v in urllib.parse.parse_qs(request.query).items() if v}

    def _note(self, text: str) -> dict | None:
        from carendmr.digifunk.studio_journal import entry_public

        care = getattr(self.api.bridge, "care", None)
        if care is None or not text:
            return None
        return entry_public(care.journal, care.journal.note(text, areas=()))

    # ------------------------------------------------------------ Logbuch
    def _books(self) -> dict:
        books = {}
        for book in self.desk.logbooks() or ():
            books.setdefault(getattr(book, "network", "dmr"), book)
        if not books:
            raise _error("Das Logbuch ist hier nicht verfügbar.", 503)
        return books

    def _entries(self, books: dict) -> tuple:
        first = next(iter(books.values()))
        return tuple(first.logged_qsos(LOG_LIMIT))       # ein Journal für alle Netze

    def _table(self) -> dict:
        books = self._books()
        entries = self._entries(books)

        def at_qrz(entry) -> bool:
            book = books.get(entry.network) or next(iter(books.values()))
            return bool(book.entry_qrz_logid(entry))

        first = next(iter(books.values()))
        return {"qsos": [qso_dict(e, at_qrz(e)) for e in entries], "limit": LOG_LIMIT,
                "qrz_ready": bool(first.qrz_ready()), "qrz_key": bool(first.qrz_has_key()),
                "udp": bool(first.udp_enabled())}

    def logbook(self, request, data):
        from carendmr.digifunk.logbook import LogbookError

        change, message = None, ""
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in LOG_ACTIONS:
                raise _error("Unbekannte Aktion.")
            wanted = str(data.get("id", ""))

            def work():
                books = self._books()
                entry = next((e for e in self._entries(books) if qso_id(e) == wanted), None)
                if entry is None:
                    raise _error("Dieses QSO gibt es nicht mehr – Liste neu laden.", 409)
                book = books.get(entry.network) or next(iter(books.values()))
                if action == "send_qrz":
                    book.send_qrz_entry(entry)
                    return entry, False
                return entry, book.delete_qso(entry, qrz=data.get("qrz") is True)

            try:
                entry, qrz_started = self.call(work)
            except LogbookError as error:
                raise _error(str(error)) from None
            when = _local(entry.worked_at)
            shown = f"{entry.callsign} ({when.strftime('%d.%m.%Y %H:%M') if when else entry.worked_at})"
            if action == "send_qrz":
                message = f"{shown} geht an QRZ.com …"
            else:
                message = f"Logbuch: QSO {shown} gelöscht" + (" – auch bei QRZ.com" if qrz_started else "")
                change = self._note(message)
        result = self.call(self._table)
        result["change"] = change
        result["message"] = message
        return self.api.json(result)

    def stats(self, request, data):
        entries = self.call(lambda: self._entries(self._books()))
        return self.api.json(logbook_stats(entries))

    def map(self, request, data):
        desk = self.desk
        if self._positions is None:
            self._positions = PositionCache(desk.root)
        entries = self.call(lambda: self._entries(self._books()))
        info = None
        if desk.station_info is not None:
            try:
                info = desk.station_info()
            except Exception:
                info = None
        return self.api.json(map_points(entries, info, self._positions))

    def adif(self, request, data):
        from carendmr.digifunk.web import Response

        books = self._books()
        path = next(iter(books.values())).adif_path
        if not path.is_file():
            raise _error("Noch kein QSO in der ADIF-Datei.", 404)
        return Response(file=path, content_type="text/plain; charset=utf-8", download_name=path.name)

    # ------------------------------------------------------------ Aufnahmen
    def _active(self) -> Path | None:
        desk = self.desk
        if desk.recorder is None:
            return None
        try:
            recorder = self.call(desk.recorder)
            return recorder.path if recorder is not None and recorder.active else None
        except Exception:
            return None

    def recordings(self, request, data):
        desk = self.desk
        change = None
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in RECORDING_ACTIONS:
                raise _error("Unbekannte Aktion.")
            path = recording_path(desk.root, str(data.get("id", "")))
            active = self._active()
            if active is not None and Path(active).name == path.name:
                raise _error("Diese Aufnahme läuft gerade – erst am Gerät beenden.", 409)
            from carendmr.digifunk.round_recorder import labels_path

            def remove():
                path.unlink(missing_ok=True)
                labels_path(path).unlink(missing_ok=True)

            self.call(remove)
            change = self._note(f"Aufnahme „{path.stem}“ gelöscht")
        items = recording_items(desk.root, self._active())
        return self.api.json({"items": items, "change": change})

    def recording_file(self, request, data):
        from carendmr.digifunk.round_recorder import labels_path
        from carendmr.digifunk.web import Response

        params = self.params(request)
        path = recording_path(self.desk.root, params.get("id", ""))
        if params.get("labels") == "1":
            labels = labels_path(path)
            if not labels.is_file():
                raise _error("Zu dieser Aufnahme gibt es keine Textmarken.", 404)
            return Response(file=labels, content_type="text/plain; charset=utf-8", download_name=labels.name)
        return Response(file=path, content_type="audio/wav",
                        download_name=path.name if params.get("download") == "1" else None)

    # ------------------------------------------------------------ Desktop
    def _device_groups(self) -> list[dict]:
        channels = self.api.bridge.favorites("dmr").favorites()
        return [{"talkgroup": int(c.talkgroup), "timeslot": int(c.timeslot), "call_type": c.call_type,
                 "name": c.name} for c in channels]

    def desktop_compare(self, request, data):
        if request.method != "POST":
            raise _error("POST erwartet.", 405)
        if "dmr" not in tuple(self.api.bridge.networks()):
            raise _error("Ohne DMR gibt es nichts abzugleichen.", 404)
        pc = parse_desktop_favorites(data.get("content"))
        device = self.call(self._device_groups)
        rows = compare_favorites(device, pc)
        counts = Counter(r["state"] for r in rows)
        return self.api.json({"rows": rows, "counts": dict(counts), "file_name": str(data.get("file_name", ""))[:80]})

    def desktop_take(self, request, data):
        from carendmr.digifunk.menu_services import MenuError

        if request.method != "POST":
            raise _error("POST erwartet.", 405)
        items = data.get("items")
        if not isinstance(items, list) or not items or len(items) > DESKTOP_LIMIT:
            raise _error("Nichts zum Übernehmen gewählt.")
        wanted = []
        for item in items:
            if not isinstance(item, dict):
                raise _error("Ungültige Daten.")
            from carendmr.digifunk.studio import _int

            talkgroup = _int(item.get("talkgroup"), "TG-Nummer")
            if not 0 < talkgroup < 100_000_000:
                raise _error("Ungültige TG-Nummer.")
            wanted.append((talkgroup, 1 if item.get("timeslot") == 1 else 2,
                           "private" if item.get("call_type") == "private" else "group",
                           str(item.get("name", "") or "").strip()[:40], item.get("rename") is True))
        holder = {"added": 0, "renamed": 0}

        def work():
            editor = self.api.bridge.favorites("dmr")
            for talkgroup, timeslot, call_type, name, rename in wanted:
                keys = [(c.talkgroup, c.timeslot, c.call_type) for c in editor.favorites()]
                if (talkgroup, timeslot, call_type) in keys:
                    if rename and name:
                        editor.rename(keys.index((talkgroup, timeslot, call_type)), name)
                        holder["renamed"] += 1
                    continue
                try:
                    editor.add(talkgroup, timeslot, call_type, name)
                    holder["added"] += 1
                except MenuError:
                    continue

        def text() -> str:
            parts = []
            if holder["added"]:
                parts.append(f"{holder['added']} übernommen")
            if holder["renamed"]:
                parts.append(f"{holder['renamed']} Namen vom PC")
            return "Gruppen DMR vom Desktop: " + (", ".join(parts) or "nichts geändert")

        change = self.api._journaled(("dmr",), text, work)
        return self.api.json({"added": holder["added"], "renamed": holder["renamed"], "change": change,
                              "message": text()})

    def desktop_export(self, request, data):
        from carendmr.digifunk.web import Response

        channels = self.call(lambda: self.api.bridge.favorites("dmr").favorites())
        body = json.dumps(desktop_export(channels), ensure_ascii=False, indent=2) + "\n"
        return Response(body, content_type="application/json; charset=utf-8",
                        download_name="DigiFunk_Gruppen_DMR.json")
