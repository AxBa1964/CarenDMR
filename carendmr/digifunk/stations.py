"""Mehrere Stationen am Gerät (Konzept E7, 0.2.1.329) – Qt-frei.

Ein DigiFunk-Gerät kann mehreren Funkamateuren gehören (z. B. einem Paar). Jede
Station hat ihren eigenen BrandMeister-Zugang und ihre eigenen Listen; Audio,
Tasten, Anzeige und Server bleiben gemeinsam.

Je Station:
- aus ``config/brandmeister.local.json`` nur ``IDENTITY_KEYS`` (Rufzeichen, DMR-ID,
  Gerätezusatz, Hotspot-Kennwort, Standort) – Server und Technik bleiben gemeinsam;
- die Dateien ``CONFIG_FILES`` (YSF, QRZ, Locator, Meine Gruppen, Funkfreunde,
  Ausguck) und ``DATA_FILES`` (ADIF-Datei, Logbuch).

Die Stationsliste steht in ``config/digifunk_stationen.local.json`` (enthält
Kennwörter, daher ``.local.json``). Die Dateien der nicht aktiven Stationen liegen
in ``config/stationen/<id>/`` bzw. ``data/stationen/<id>/``.

Umgeschaltet wird **beim Start**, bevor der Funkkern läuft: ``request_switch``
merkt sich die Wunsch-Station, DigiFunk startet neu, ``apply_pending`` tauscht die
Dateien. So schreibt kein laufender Dienst dazwischen.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

STATIONS_FILE = "digifunk_stationen.local.json"
BRANDMEISTER_FILE = "brandmeister.local.json"
IDENTITY_KEYS = ("callsign", "dmr_id", "hotspot_suffix", "password", "latitude", "longitude", "location")
CONFIG_FILES = (
    "ysf.local.json",                       # YSF-Rufzeichen
    "qrz.local.json",                       # QRZ-Abfrage (eigenes Konto)
    "qrz_logbook.local.json",               # QRZ-Logbuch-Schlüssel
    "digifunk_station.local.json",          # eigener Locator
    "box_favorites.local.json",             # Meine Gruppen (DMR)
    "digifunk_ysf_favorites.local.json",    # Meine Gruppen (YSF)
    "digifunk_funkfreunde.local.json",      # Funkfreunde
    "digifunk_beobachten.local.json",       # Ausguck
)
DATA_FILES = ("digifunk_qsos.adi", "digifunk_logbuch.jsonl", "digifunk_ysf_historie.json")
_CALLSIGN = re.compile(r"^[A-Z0-9]{1,3}[0-9][A-Z0-9]{0,4}[A-Z]$")


class StationError(ValueError):
    """Klartext für die Anzeige."""


@dataclass(frozen=True)
class Station:
    id: str
    callsign: str
    dmr_id: int
    hotspot_suffix: int = 0

    def label(self) -> str:
        """„DK7EE · 2632198-02“ (Zusatz nur, wenn gesetzt)."""
        suffix = f"-{self.hotspot_suffix:02d}" if self.hotspot_suffix else ""
        return f"{self.callsign} · {self.dmr_id}{suffix}"


def normalize_callsign(text: str) -> str:
    value = str(text or "").strip().upper()
    if not _CALLSIGN.match(value):
        raise StationError("Rufzeichen ist ungültig.")
    return value


def parse_dmr_id(text: str) -> tuple[int, int]:
    """„2632198“ → (2632198, 0); „263219802“ (mit Gerätezusatz) → (2632198, 2)."""
    digits = str(text or "").strip().replace("-", "").replace(" ", "")
    if not digits.isdigit():
        raise StationError("Die DMR-ID besteht nur aus Ziffern.")
    if len(digits) == 7:
        return int(digits), 0
    if len(digits) == 9:
        suffix = int(digits[7:])
        if not 1 <= suffix <= 99:
            raise StationError("Der Gerätezusatz muss zwischen 01 und 99 liegen.")
        return int(digits[:7]), suffix
    raise StationError("DMR-ID mit 7 Ziffern, mit Gerätezusatz 9 Ziffern.")


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


class StationBook:
    def __init__(self, project_root: Path) -> None:
        self.root = Path(project_root)
        self.config = self.root / "config"
        self.path = self.config / STATIONS_FILE
        self.bm_path = self.config / BRANDMEISTER_FILE

    # ------------------------------------------------------------ Datei
    def _load(self) -> dict:
        data = _read_json(self.path)
        stations = [s for s in data.get("stations", ()) if isinstance(s, dict) and s.get("id")]
        if not stations:
            live = _read_json(self.bm_path)
            if not live.get("callsign") or not live.get("dmr_id"):
                return {"active": "", "pending": "", "stations": []}
            stations = [{"id": "1", **{k: live[k] for k in IDENTITY_KEYS if k in live}}]
            data = {"active": "1", "pending": "", "stations": stations}
        data["stations"] = stations
        if data.get("active") not in {s["id"] for s in stations}:
            data["active"] = stations[0]["id"]
        data.setdefault("pending", "")
        return data

    def _save(self, data: dict) -> None:
        _write_json(self.path, data)

    @staticmethod
    def _station(raw: dict) -> Station:
        return Station(str(raw["id"]), str(raw.get("callsign") or ""), int(raw.get("dmr_id") or 0),
                       int(raw.get("hotspot_suffix") or 0))

    # ------------------------------------------------------------ Lesen
    def stations(self) -> tuple[Station, ...]:
        return tuple(self._station(s) for s in self._load()["stations"])

    def active_id(self) -> str:
        return self._load()["active"]

    def active(self) -> Station | None:
        data = self._load()
        return next((self._station(s) for s in data["stations"] if s["id"] == data["active"]), None)

    def pending_id(self) -> str:
        return str(self._load().get("pending") or "")

    # ------------------------------------------------------------ Ändern
    def _check_unique(self, data: dict, callsign: str, dmr_id: int, suffix: int, skip: str = "") -> None:
        for raw in data["stations"]:
            if raw["id"] != skip and str(raw.get("callsign")) == callsign \
                    and int(raw.get("dmr_id") or 0) == dmr_id and int(raw.get("hotspot_suffix") or 0) == suffix:
                raise StationError("Diese Station gibt es schon.")

    def add(self, callsign: str, dmr_id_text: str, password: str) -> Station:
        call = normalize_callsign(callsign)
        dmr_id, suffix = parse_dmr_id(dmr_id_text)
        if not str(password or "").strip():
            raise StationError("Das Hotspot-Kennwort fehlt.")
        data = self._load()
        self._check_unique(data, call, dmr_id, suffix)
        number = max((int(s["id"]) for s in data["stations"] if str(s["id"]).isdigit()), default=0) + 1
        raw = {"id": str(number), "callsign": call, "dmr_id": dmr_id, "hotspot_suffix": suffix,
               "password": str(password).strip()}
        data["stations"].append(raw)
        if not data["active"]:
            data["active"] = raw["id"]
        self._save(data)
        return self._station(raw)

    def update(self, station_id: str, callsign: str, dmr_id_text: str, password: str = "") -> Station:
        """Rufzeichen/DMR-ID/Kennwort ändern (leeres Kennwort = bleibt). Aktive → auch live."""
        call = normalize_callsign(callsign)
        dmr_id, suffix = parse_dmr_id(dmr_id_text)
        data = self._load()
        raw = next((s for s in data["stations"] if s["id"] == station_id), None)
        if raw is None:
            raise StationError("Station nicht gefunden.")
        self._check_unique(data, call, dmr_id, suffix, skip=station_id)
        raw.update(callsign=call, dmr_id=dmr_id, hotspot_suffix=suffix)
        if str(password or "").strip():
            raw["password"] = str(password).strip()
        if station_id == data["active"]:
            self._write_identity(raw)
        self._save(data)
        return self._station(raw)

    def remove(self, station_id: str) -> None:
        data = self._load()
        if station_id == data["active"]:
            raise StationError("Die aktive Station kann nicht gelöscht werden.")
        before = len(data["stations"])
        data["stations"] = [s for s in data["stations"] if s["id"] != station_id]
        if len(data["stations"]) == before:
            raise StationError("Station nicht gefunden.")
        if data.get("pending") == station_id:
            data["pending"] = ""
        self._save(data)
        for folder in (self._config_folder(station_id), self._data_folder(station_id)):
            shutil.rmtree(folder, ignore_errors=True)

    def request_switch(self, station_id: str) -> None:
        """Wechsel beim nächsten Start (DigiFunk startet danach neu)."""
        data = self._load()
        if station_id not in {s["id"] for s in data["stations"]}:
            raise StationError("Station nicht gefunden.")
        data["pending"] = "" if station_id == data["active"] else station_id
        self._save(data)

    # ------------------------------------------------------------ Umschalten
    def _config_folder(self, station_id: str) -> Path:
        return self.config / "stationen" / station_id

    def _data_folder(self, station_id: str) -> Path:
        return self.root / "data" / "stationen" / station_id

    def _pairs(self, station_id: str):
        for name in CONFIG_FILES:
            yield self.config / name, self._config_folder(station_id) / name
        for name in DATA_FILES:
            yield self.root / "data" / name, self._data_folder(station_id) / name

    def _write_identity(self, raw: dict) -> None:
        from carendmr.brandmeister.config import BrandMeisterConfig

        live = _read_json(self.bm_path)
        if not live:
            raise StationError("BrandMeister-Zugang fehlt – erst die Station einrichten.")
        for key in IDENTITY_KEYS:
            if key in raw:
                live[key] = raw[key]
            elif key in ("latitude", "longitude"):
                live[key] = 0.0
            elif key == "location":
                live[key] = ""
        try:
            BrandMeisterConfig.from_dict(live).validate()
        except (KeyError, TypeError, ValueError) as error:
            raise StationError(f"Zugang ungültig: {error}") from error
        _write_json(self.bm_path, live)

    def apply_pending(self) -> Station | None:
        """Beim Start: gewünschten Wechsel ausführen. Gibt die neue Station zurück (sonst None)."""
        data = self._load()
        target = str(data.get("pending") or "")
        if not target or target == data["active"]:
            if target:
                data["pending"] = ""
                self._save(data)
            return None
        raw_target = next((s for s in data["stations"] if s["id"] == target), None)
        if raw_target is None:
            data["pending"] = ""
            self._save(data)
            return None
        current = data["active"]
        # 1. Zugang der bisherigen Station sichern (kann über „Einrichtung“ geändert worden sein)
        live = _read_json(self.bm_path)
        raw_current = next((s for s in data["stations"] if s["id"] == current), None)
        if raw_current is not None and live:
            raw_current.update({k: live[k] for k in IDENTITY_KEYS if k in live})
        # 2. Zugang der neuen Station prüfen und eintragen (vor dem Dateitausch – bei Fehler bleibt alles)
        self._write_identity(raw_target)
        # 3. Dateien der bisherigen Station wegräumen, die der neuen holen (fehlt eine: neu beginnen)
        for live_path, stored in self._pairs(current):
            if live_path.exists():
                stored.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(live_path, stored)
            elif stored.exists():
                stored.unlink()
        for live_path, stored in self._pairs(target):
            if stored.exists():
                live_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(stored, live_path)
            elif live_path.exists():
                live_path.unlink()
        data["active"] = target
        data["pending"] = ""
        self._save(data)
        return self._station(raw_target)
