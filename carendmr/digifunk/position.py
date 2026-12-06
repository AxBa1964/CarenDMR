"""Standort an BrandMeister (Qt-frei, Idee 19, 0.2.1.264).

Die Anmeldung (RPTC) überträgt Breite, Länge und ein Ortsfeld schon immer
(``brandmeister/protocol.py``) – bisher meist 0,0, weil DigiFunk keinen Weg zum
Eintragen hatte. Hier trägt man den **Maidenhead-Locator** ein; gespeichert werden
wie in der Desktop-Ersteinrichtung ``location`` = Locator und Breite/Länge = Mitte
des Locator-Felds (6 Zeichen ≈ 5 × 2,5 km – kein genauer Hausstandort).

- Leer = Standort nicht senden (0,0, Ortsfeld leer).
- Geändert werden nur diese drei Werte in ``config/brandmeister.local.json``.
- Gilt ab der nächsten Anmeldung; sicher nach einem Neustart von DigiFunk (die
  Empfangsverbindung wird wiederverwendet).

**Nicht belegt** (Analyse A19): ob BrandMeister aus dem Gerätestandort selbst eine
APRS-Meldung macht. Pi-Test: Standort eintragen, auf aprs.fi nachsehen.
"""
from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

_log = logging.getLogger("carendmr.digifunk")

CONFIG_FILE = "brandmeister.local.json"


class PositionError(ValueError):
    """Klartext für die Anzeige."""


class StationPosition:
    def __init__(self, project_root: Path) -> None:
        from carendmr.brandmeister.config import BrandMeisterConfigStore

        self.store = BrandMeisterConfigStore(Path(project_root) / "config" / CONFIG_FILE)

    def _load(self):
        try:
            return self.store.load()
        except ValueError:
            return None

    @property
    def available(self) -> bool:
        return self._load() is not None

    def current(self) -> tuple[str, float, float] | None:
        """(Locator oder Ortsfeld, Breite, Länge) – None, wenn nichts gesendet wird."""
        config = self._load()
        if config is None:
            return None
        lat, lon = float(config.latitude or 0.0), float(config.longitude or 0.0)
        if (lat, lon) == (0.0, 0.0):
            return None
        return str(config.location or "").strip().upper(), lat, lon

    def locator(self) -> str:
        current = self.current()
        return current[0] if current is not None else ""

    def set_locator(self, text: str) -> tuple[float, float] | None:
        """Locator speichern (leer = nicht senden); Rückgabe: (Breite, Länge) oder None."""
        from carendmr.application.station_settings_service import locator_to_latlon

        config = self._load()
        if config is None:
            raise PositionError("Zuerst die Station einrichten.")
        value = str(text or "").strip().upper().replace(" ", "")
        if not value:
            self.store.save(replace(config, location="", latitude=0.0, longitude=0.0))
            _log.info("Standort: wird nicht mehr gesendet")
            return None
        try:
            lat, lon = locator_to_latlon(value)
        except ValueError as error:
            raise PositionError(str(error)) from None
        self.store.save(replace(config, location=value, latitude=lat, longitude=lon))
        _log.info("Standort: %s (%.4f, %.4f)", value, lat, lon)
        return lat, lon
