"""Lokale Konfiguration für den BrandMeister-Login."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


DEFAULT_PACKAGE_ID = "MMDVM_MMDVM_HS_Hat"
#: Größte persönliche DMR-ID (7 Stellen). Eine 9-stellige Eingabe ist
#: DMR-ID + zweistelliger Gerätezusatz (BrandMeister-Hotspot-Kennung).
MAX_RADIO_ID = 9_999_999
MIN_HOTSPOT_ID_WITH_SUFFIX = 100_000_000
LEGACY_PACKAGE_IDS = {"MMDVM_HS_Hat"}


@dataclass(frozen=True, slots=True)
class BrandMeisterConfig:
    host: str
    port: int
    dmr_id: int
    password: str
    callsign: str
    latitude: float = 0.0
    longitude: float = 0.0
    location: str = ""
    description: str = "CarenDMR Digital Voice Client"
    frequency_hz: int = 0
    url: str = ""
    software_id: str = "20260728_CarenDMR"
    package_id: str = "MMDVM_MMDVM_HS_Hat"
    timeout_seconds: float = 5.0
    #: Gerätezusatz 1–99 (0 = keiner). Angemeldet wird dann mit
    #: ``dmr_id * 100 + hotspot_suffix`` (z. B. 263219802), gesendet weiter
    #: mit der 7-stelligen ``dmr_id`` als Absender. So können mehrere Geräte
    #: mit derselben DMR-ID gleichzeitig bei BrandMeister angemeldet sein.
    hotspot_suffix: int = 0

    @property
    def hotspot_id(self) -> int:
        """Anmeldekennung bei BrandMeister (RPTL/RPTK/RPTC/Ping, Repeater-ID)."""
        if self.hotspot_suffix:
            return self.dmr_id * 100 + self.hotspot_suffix
        return self.dmr_id

    def validate(self) -> None:
        if not self.host.strip():
            raise ValueError("Der BrandMeister-Servername fehlt.")
        if not 1 <= self.port <= 65535:
            raise ValueError("Der UDP-Port muss zwischen 1 und 65535 liegen.")
        if not 1 <= self.dmr_id <= 0xFFFFFFFF:
            raise ValueError("Die DMR-ID muss eine positive Zahl sein.")
        if not 0 <= self.hotspot_suffix <= 99:
            raise ValueError("Der Gerätezusatz muss zwischen 01 und 99 liegen.")
        if self.hotspot_suffix and self.dmr_id > MAX_RADIO_ID:
            raise ValueError(
                "Mit Gerätezusatz muss die DMR-ID 7-stellig sein."
            )
        if not self.password:
            raise ValueError("Das BrandMeister-Hotspot-Passwort fehlt.")
        callsign = self.callsign.strip().upper()
        if not callsign:
            raise ValueError("Das Rufzeichen fehlt.")
        if len(callsign) > 8:
            raise ValueError("Das Rufzeichen darf höchstens 8 Zeichen haben.")
        if not -90.0 <= self.latitude <= 90.0:
            raise ValueError("Der Breitengrad muss zwischen -90 und 90 liegen.")
        if not -180.0 <= self.longitude <= 180.0:
            raise ValueError("Der Längengrad muss zwischen -180 und 180 liegen.")
        if self.frequency_hz < 0 or self.frequency_hz > 999_999_999:
            raise ValueError("Die Frequenz muss zwischen 0 und 999999999 liegen.")
        if not re.fullmatch(r"\d{8}_.+", self.software_id):
            raise ValueError(
                "Die Software-ID muss dem BrandMeister-Format "
                "JJJJMMTT_Name entsprechen, zum Beispiel 20260728_CarenDMR."
            )
        if not self.package_id.startswith("MMDVM"):
            raise ValueError(
                "Die Package-ID muss für BrandMeister mit MMDVM beginnen."
            )
        if self.timeout_seconds <= 0:
            raise ValueError("Das Zeitlimit muss größer als null sein.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BrandMeisterConfig":
        dmr_id, hotspot_suffix = split_hotspot_id(
            int(data["dmr_id"]), int(data.get("hotspot_suffix", 0) or 0)
        )
        config = cls(
            host=str(data["host"]),
            port=int(data.get("port", 62031)),
            dmr_id=dmr_id,
            password=str(data["password"]),
            callsign=str(data["callsign"]).upper(),
            latitude=float(data.get("latitude", 0.0)),
            longitude=float(data.get("longitude", 0.0)),
            location=str(data.get("location", "")),
            description=str(data.get("description", "CarenDMR Digital Voice Client")),
            frequency_hz=int(data.get("frequency_hz", 0)),
            url=str(data.get("url", "")),
            software_id=str(data.get("software_id", "20260728_CarenDMR")),
            package_id=str(data.get("package_id", "MMDVM_MMDVM_HS_Hat")),
            timeout_seconds=float(data.get("timeout_seconds", 5.0)),
            hotspot_suffix=hotspot_suffix,
        )
        config.validate()
        return config


def split_hotspot_id(dmr_id: int, hotspot_suffix: int = 0) -> tuple[int, int]:
    """Teilt eine 9-stellige Hotspot-Kennung in DMR-ID und Gerätezusatz.

    ``263219802`` → ``(2632198, 2)``. Kürzere Werte bleiben unverändert.
    Eine 9-stellige Kennung mit Zusatz ``00`` ist ungültig.
    """
    if dmr_id >= MIN_HOTSPOT_ID_WITH_SUFFIX and not hotspot_suffix:
        radio_id, suffix = divmod(dmr_id, 100)
        if radio_id > MAX_RADIO_ID:
            raise ValueError("Die DMR-ID darf höchstens 9 Stellen haben (7 + Gerätezusatz).")
        if suffix == 0:
            raise ValueError("Der Gerätezusatz der Hotspot-Kennung muss zwischen 01 und 99 liegen.")
        return radio_id, suffix
    return dmr_id, hotspot_suffix


class BrandMeisterConfigStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> BrandMeisterConfig:
        if not self.path.exists():
            raise ValueError(
                f"Die Datei '{self.path}' fehlt. Bitte kopieren Sie "
                "'config/brandmeister.example.json' nach "
                "'config/brandmeister.local.json' und tragen Sie Ihre Daten ein."
            )
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(
                "Die BrandMeister-Konfiguration ist nicht lesbar."
            ) from exc
        if not isinstance(data, dict):
            raise ValueError(
                "Die BrandMeister-Konfiguration muss ein JSON-Objekt sein."
            )
        if data.get("package_id") in LEGACY_PACKAGE_IDS:
            # 0.2.1.91: Mit dieser alten Vorgabe lehnt BrandMeister die direkte
            # Anmeldung ab; einmalig korrigieren und speichern.
            data["package_id"] = DEFAULT_PACKAGE_ID
            try:
                config = BrandMeisterConfig.from_dict(data)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    f"Die BrandMeister-Konfiguration ist ungültig: {exc}"
                ) from exc
            self.save(config)
            return config
        try:
            return BrandMeisterConfig.from_dict(data)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"Die BrandMeister-Konfiguration ist ungültig: {exc}"
            ) from exc

    def save(self, config: BrandMeisterConfig) -> None:
        config.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(config.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)
