"""Mehr zur gehörten Station (Qt-frei, 0.2.1.249).

Zeigt beim Empfang zusätzlich zu Name, Ort und Land (RadioID-Kontakte):

- **schon gearbeitet?** – aus dem Logbuch (``qso_history``, „QSO loggen“),
- **Entfernung und Richtung** – nur mit QRZ.com-Abfrage (XML-Zugang in
  ``config/qrz.local.json``, dieselbe Datei wie der Desktop) und eigenem Standort.

Es wird nur angezeigt, was vorliegt. Fehlt die Einrichtung für Entfernung/Richtung,
liefert ``hint`` einen kurzen Hinweis; liefert QRZ.com für eine Station keinen
Standort (je nach Datensatz/Abo), entfällt die Angabe ohne Hinweis.

Eigener Standort: Locator in ``config/digifunk_station.local.json``; ohne Eintrag
die Koordinaten aus der Station (BrandMeister-Einrichtung), falls vorhanden.
Das QRZ-Passwort wird nie angezeigt oder protokolliert.
"""
from __future__ import annotations

import json
import logging
import math
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

QRZ_FILE = "qrz.local.json"
STATION_FILE = "digifunk_station.local.json"
EARTH_RADIUS_KM = 6371.0
RETRY_SECONDS = 300.0       # QRZ.com nicht erreichbar: so lange nicht erneut fragen
PHOTO_MAX_BYTES = 2_000_000  # Profilbild höchstens so groß (QSO-Modus)
SETUP_CHECK_SECONDS = 10.0  # Einrichtung (Dateien) höchstens so oft neu lesen – die Anzeige fragt oft
COMPASS = {"de": ("N", "NO", "O", "SO", "S", "SW", "W", "NW"),
           "en": ("N", "NE", "E", "SE", "S", "SW", "W", "NW")}


class StationInfoError(ValueError):
    """Klartext für die Anzeige."""


# ------------------------------------------------------------------ Rechnen
def distance_bearing(own: tuple[float, float], other: tuple[float, float]) -> tuple[float, float]:
    """Großkreis-Entfernung in km und Richtung in Grad (0 = Nord) von ``own`` nach ``other``."""
    lat1, lon1 = map(math.radians, own)
    lat2, lon2 = map(math.radians, other)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    distance = 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))
    y = math.sin(dlon) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return distance, (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def compass(degrees: float, language: str = "de") -> str:
    names = COMPASS.get(language, COMPASS["de"])
    return names[int((degrees % 360 + 22.5) // 45) % 8]


def normalized_locator(text: str) -> str:
    """„jo52fi“ → „JO52FI“; ValueError mit Klartext bei ungültiger Eingabe."""
    from carendmr.application.station_settings_service import locator_to_latlon

    value = str(text or "").strip().upper().replace(" ", "")
    try:
        locator_to_latlon(value)
    except ValueError as error:
        raise StationInfoError(str(error)) from error
    return value


def locator_position(locator: str) -> tuple[float, float] | None:
    from carendmr.application.station_settings_service import locator_to_latlon

    try:
        return locator_to_latlon(str(locator or "").strip().upper())
    except ValueError:
        return None


# ---------------------------------------------------------------- Ergebnis
@dataclass(frozen=True)
class StationFacts:
    worked_at: str = ""                 # ISO-Zeit des letzten geloggten QSO, "" = noch nicht
    distance_km: float | None = None
    bearing: float | None = None
    hint: str = ""                      # "qrz" (Zugang fehlt) oder "locator" (eigener Standort fehlt)


def facts_text(facts: StationFacts, language: str) -> str:
    """Eine Zeile, z. B. „✓ gearbeitet 03.12.2026 · 412 km NO (47°)“."""
    from carendmr.digifunk.i18n import tr

    parts = []
    if facts.worked_at:
        try:
            when = datetime.fromisoformat(facts.worked_at).astimezone().strftime("%d.%m.%Y")
        except ValueError:
            when = ""
        parts.append(tr("sta.worked", language, date=when).strip())
    else:
        parts.append(tr("sta.new", language))
    if facts.distance_km is not None and facts.bearing is not None:
        parts.append(tr("sta.distance", language, km=int(round(facts.distance_km)),
                        direction=compass(facts.bearing, language), degrees=int(round(facts.bearing)) % 360))
    elif facts.hint:
        parts.append(tr(f"sta.hint_{facts.hint}", language))
    return " · ".join(parts)


# ------------------------------------------------------------------ QRZ-Abo
def parse_subscription(xml_bytes: bytes) -> str:
    """SubExp aus der QRZ-Anmeldeantwort: Datum, "non-subscriber" oder ""."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return ""
    node = root.find(".//{*}Session/{*}SubExp")
    return (node.text or "").strip() if node is not None else ""


def subscription_text(value: str | None, language: str) -> str:
    """Kurztext für die Einstellungen; "" wenn nichts zu sagen ist."""
    from carendmr.digifunk.i18n import tr

    if value is None:
        return tr("sta.qrz_sub_checking", language)
    if not value:
        return ""
    if value.lower() == "non-subscriber":
        return tr("sta.qrz_no_sub", language)
    try:
        date = datetime.strptime(" ".join(value.split()), "%a %b %d %H:%M:%S %Y")
    except ValueError:
        return tr("sta.qrz_sub_until", language, date=value)
    return tr("sta.qrz_sub_until", language, date=date.strftime("%d.%m.%Y"))


# ------------------------------------------------------------------ Dienst
class StationInfo:
    """Fakten zur gehörten Station; QRZ-Abfragen laufen im Hintergrund und werden gemerkt."""

    def __init__(self, project_root: Path, history, *,
                 lookup=None,
                 station_position: Callable[[], tuple[float, float] | None] | None = None,
                 run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.root = Path(project_root)
        self.history = history
        self.qrz_path = self.root / "config" / QRZ_FILE
        self.station_path = self.root / "config" / STATION_FILE
        self._lookup = lookup
        self._station_position = station_position or self._position_from_station
        self._run_async = run_async or (lambda job: threading.Thread(
            target=job, name="digifunk-qrz", daemon=True).start())
        self._lock = threading.Lock()
        self._positions: dict[str, tuple[float, float] | None] = {}
        self._grids: dict[str, str] = {}          # Locator aus QRZ.com (0.2.1.315)
        self._profiles: dict[str, object] = {}    # ganzes QRZ-Profil für den QSO-Modus (0.2.1.322)
        self._photos: dict[str, bytes | None] = {}
        self._pending: set[str] = set()
        self._retry_at: dict[str, float] = {}
        self._worked: dict[int, str] = {}
        self._setup: tuple[float, bool, tuple[float, float] | None] | None = None
        self._subscription: str | None = None     # QRZ-Abo-Stand (0.2.1.328)
        self._sub_pending = False

    # ------------------------------------------------------- Einrichtung
    def qrz_user(self) -> str:
        data = self._read(self.qrz_path)
        return str(data.get("username", "")).strip() if data.get("password") else ""

    def qrz_configured(self) -> bool:
        return bool(self.qrz_user())

    def set_qrz_login(self, username: str, password: str) -> None:
        """QRZ.com-Zugang speichern (andere Angaben der Datei bleiben erhalten)."""
        username = str(username or "").strip()
        if not username or not password:
            raise StationInfoError("QRZ.com-Benutzername und Passwort eintragen.")
        data = self._read(self.qrz_path)
        data.update(username=username, password=password,
                    own_callsign=str(data.get("own_callsign") or username).upper())
        self._write(self.qrz_path, data)
        self._lookup = None
        self._setup = None
        self._subscription = None
        with self._lock:
            self._positions.clear()
            self._retry_at.clear()
        _log.info("QRZ.com-Abfrage eingerichtet für %s", username)

    def clear_qrz_login(self) -> None:
        data = self._read(self.qrz_path)
        data.pop("password", None)
        self._write(self.qrz_path, data)
        self._lookup = None
        self._setup = None
        self._subscription = None

    # ------------------------------------------------------- QRZ-Abo (0.2.1.328)
    def qrz_subscription(self) -> str | None:
        """Abo-Stand laut QRZ.com: Datum, "non-subscriber" oder "" (unbekannt).

        None heißt: wird gerade abgefragt. Blockiert nie; ein Ergebnis gilt bis zum
        nächsten Ändern des Zugangs bzw. Programmende.
        """
        if not self.qrz_configured():
            return ""
        if self._subscription is not None:
            return self._subscription
        if not self._sub_pending:
            self._sub_pending = True
            self._run_async(self._fetch_subscription)
        return None

    def _fetch_subscription(self) -> None:
        result = ""
        try:
            from carendmr.qrz.service import QrzLookupService
            service = QrzLookupService(self.qrz_path)
            config = service._load_config()
            xml_bytes = service._post({"username": config.username,
                                       "password": config.password, "agent": "CarenDMR-0.2"})
            result = parse_subscription(xml_bytes)
        except Exception as error:  # Netz/Zugang – nur Art des Fehlers loggen, nie Zugangsdaten
            _log.info("QRZ.com: Abo-Stand nicht abrufbar (%s)", type(error).__name__)
        self._subscription = result
        self._sub_pending = False

    def locator(self) -> str:
        return str(self._read(self.station_path).get("locator", "")).strip().upper()

    def set_locator(self, text: str) -> str:
        """Eigenen Locator speichern; leer = wieder die Koordinaten der Station."""
        value = normalized_locator(text) if str(text or "").strip() else ""
        data = self._read(self.station_path)
        data["locator"] = value
        self._write(self.station_path, data)
        self._setup = None
        return value

    def own_position(self) -> tuple[float, float] | None:
        position = locator_position(self.locator())
        if position is not None:
            return position
        try:
            return self._station_position()
        except Exception:
            return None

    def _position_from_station(self) -> tuple[float, float] | None:
        from carendmr.application.station_settings_service import StationSettingsService

        config = StationSettingsService(self.root).load()
        lat, lon = float(config.latitude or 0.0), float(config.longitude or 0.0)
        return (lat, lon) if (lat, lon) != (0.0, 0.0) else None

    # ------------------------------------------------------------ Fakten
    def facts(self, callsign: str, source_id: int = 0) -> StationFacts:
        worked = self._worked_at(callsign, source_id)
        now = time.monotonic()
        if self._setup is None or now - self._setup[0] >= SETUP_CHECK_SECONDS:
            self._setup = (now, self.qrz_configured(), self.own_position())
        _checked, configured, own = self._setup
        if not configured:
            return StationFacts(worked_at=worked, hint="qrz")
        if own is None:
            return StationFacts(worked_at=worked, hint="locator")
        other = self._position(callsign)
        if other is None:
            return StationFacts(worked_at=worked)
        distance, bearing = distance_bearing(own, other)
        return StationFacts(worked_at=worked, distance_km=distance, bearing=bearing)

    def _worked_at(self, callsign: str, source_id: int) -> str:
        if self.history is None:
            return ""
        key = int(source_id or 0)
        if key in self._worked:
            return self._worked[key]
        worked = ""
        try:
            if key > 0:
                worked = self.history.last_worked_at(key)
            if not worked and callsign:
                for summary in self.history.list_station_summaries(callsign, limit=20):
                    if summary.callsign.upper() == callsign.upper() and summary.worked:
                        worked = max(worked, summary.worked_at or "")
        except Exception as error:
            _log.warning("Logbuch nicht lesbar: %s", error)
        if key > 0:
            self._worked[key] = worked
        return worked

    def grid(self, callsign: str) -> str:
        """Locator der Station aus QRZ.com, sonst "" (0.2.1.315).

        Nicht blockierend: Beim ersten Mal startet die Abfrage im Hintergrund, der
        Locator erscheint beim nächsten Aufruf. Ohne QRZ-Zugang immer "".
        """
        call = str(callsign or "").strip().upper()
        if not call or call.isdigit():
            return ""
        with self._lock:
            if call in self._grids:
                return self._grids[call]
        if not self.qrz_configured():
            return ""
        self._position(call)
        with self._lock:
            return self._grids.get(call, "")

    def profile(self, callsign: str):
        """QRZ.com-Profil der Station oder None (0.2.1.322, QSO-Modus).

        Nicht blockierend wie ``grid``: dieselbe Abfrage, die schon Entfernung und Richtung
        liefert (einmal je Rufzeichen und Programmlauf) – keine zusätzliche Last.
        """
        call = str(callsign or "").strip().upper()
        if not call or call.isdigit():
            return None
        with self._lock:
            if call in self._profiles:
                return self._profiles[call]
        if not self.qrz_configured():
            return None
        self._position(call)
        with self._lock:
            return self._profiles.get(call)

    def photo(self, callsign: str) -> bytes | None:
        """Profilbild (Bytes) aus QRZ.com; lädt im Hintergrund, bis dahin None."""
        call = str(callsign or "").strip().upper()
        profile = self.profile(call)
        url = str(getattr(profile, "image_url", "") or "").strip()
        if not url.startswith(("https://", "http://")):    # Pi 12.12.: auch http-Adressen von QRZ
            return None
        with self._lock:
            if call in self._photos:
                return self._photos[call]
            self._photos[call] = None           # läuft
        self._run_async(lambda: self._fetch_photo(call, url))
        return None

    def _fetch_photo(self, call: str, url: str) -> None:
        from urllib.request import Request, urlopen

        data = None
        try:
            request = Request(url, headers={"User-Agent": "CarenDMR"})
            with urlopen(request, timeout=10) as response:
                data = response.read(PHOTO_MAX_BYTES + 1)
            if len(data) > PHOTO_MAX_BYTES:
                _log.info("QRZ-Bild %s zu groß", call)
                data = None
            else:
                _log.info("QRZ-Bild %s geladen (%d Byte)", call, len(data))
        except Exception as error:
            _log.info("QRZ-Bild %s nicht ladbar (%s): %s", call, url, error)
        with self._lock:
            self._photos[call] = data or b""

    def position(self, callsign: str) -> tuple[float, float] | None:
        """Standort einer Station (Breite, Länge) aus QRZ.com oder None – nicht blockierend wie ``grid``.

        Für die Karte im DigiFunk Studio (0.2.1.339); dieselbe Abfrage wie Entfernung und Richtung.
        """
        return self._position(callsign)

    def forget_worked(self) -> None:
        """Nach „QSO loggen“: gearbeitet neu lesen."""
        self._worked.clear()

    def _position(self, callsign: str) -> tuple[float, float] | None:
        call = str(callsign or "").strip().upper()
        if not call or call.isdigit():
            return None
        with self._lock:
            if call in self._positions:
                return self._positions[call]
            if call in self._pending or time.monotonic() < self._retry_at.get(call, 0.0):
                return None
            self._pending.add(call)
        self._run_async(lambda: self._fetch(call))
        with self._lock:
            return self._positions.get(call)

    def _fetch(self, call: str) -> None:
        from carendmr.qrz.service import QrzLookupService, QrzNotFound

        position, final, grid = None, True, ""
        try:
            if self._lookup is None:
                self._lookup = QrzLookupService(self.qrz_path)
            profile = self._lookup.lookup(call)
            if not getattr(profile, "image_url", ""):
                _log.info("QRZ.com: kein Profilbild für %s gemeldet", call)
            with self._lock:
                self._profiles[call] = profile
            grid = str(getattr(profile, "grid", "") or "").strip().upper()
            if profile.latitude is not None and profile.longitude is not None:
                position = (float(profile.latitude), float(profile.longitude))
            elif profile.grid:
                position = locator_position(profile.grid)
        except QrzNotFound:
            _log.info("QRZ.com: %s nicht gefunden", call)
        except Exception as error:      # kein Netz, Anmeldung: später erneut versuchen
            _log.info("QRZ.com-Abfrage %s nicht möglich: %s", call, error)
            final = False
        with self._lock:
            if final:
                self._positions[call] = position
                self._grids[call] = grid
            else:
                self._retry_at[call] = time.monotonic() + RETRY_SECONDS
            self._pending.discard(call)

    # ------------------------------------------------------------- Dateien
    @staticmethod
    def _read(path: Path) -> dict:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _write(path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
