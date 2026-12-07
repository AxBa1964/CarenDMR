"""Einstellungen für YSF-Reflektoren (``config/ysf.local.json``).

YSF-Reflektoren brauchen keinen Key, nur das eigene Rufzeichen. Die Datei ist
trotzdem lokal (gitignored), weil sie Rufzeichen und Reflektor des Nutzers enthält.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .protocol import CALLSIGN_LENGTH, DEFAULT_PORT, OPTIONS_LENGTH

CONFIG_FILE = "ysf.local.json"
EXAMPLE_FILE = "ysf.example.json"
PLACEHOLDER_CALLSIGN = "RUFZEICHEN"
PLACEHOLDER_HOST = "REFLEKTOR-ADRESSE"
_CALLSIGN_RE = re.compile(r"^[A-Z0-9/-]{3,10}$")
_OPTIONS_RE = re.compile(r"^[ -~]*$")


class YsfConfigError(ValueError):
    """Die YSF-Konfiguration fehlt oder ist ungültig."""


@dataclass(frozen=True)
class YsfConfig:
    callsign: str
    host: str
    port: int = DEFAULT_PORT
    reflector_name: str = ""
    timeout_seconds: float = 10.0
    # DG-IDs für Multi-Stream-Reflektoren (``YSFO``), z. B. "63" oder "63;37"; leer = keine
    options: str = ""

    @property
    def display_name(self) -> str:
        return self.reflector_name or self.host

    def validate(self) -> None:
        callsign = self.callsign.strip().upper()
        if not callsign or callsign == PLACEHOLDER_CALLSIGN:
            raise YsfConfigError("Das Rufzeichen für YSF fehlt (z. B. DK7EE).")
        if len(callsign) > CALLSIGN_LENGTH or not _CALLSIGN_RE.match(callsign):
            raise YsfConfigError("Das Rufzeichen muss 3 bis 10 Zeichen (A–Z, 0–9, / oder -) haben.")
        host = self.host.strip()
        if not host or host.upper() == PLACEHOLDER_HOST:
            raise YsfConfigError("Die Adresse des YSF-Reflektors fehlt.")
        if not 1 <= self.port <= 65535:
            raise YsfConfigError("Der Port muss zwischen 1 und 65535 liegen.")
        if len(self.options) > OPTIONS_LENGTH or not _OPTIONS_RE.match(self.options):
            raise YsfConfigError(f"Die Optionen (DG-IDs) dürfen höchstens {OPTIONS_LENGTH} Zeichen haben.")
        if not 1.0 <= self.timeout_seconds <= 60.0:
            raise YsfConfigError("Die Wartezeit muss zwischen 1 und 60 Sekunden liegen.")


def config_path(project_root: Path) -> Path:
    return Path(project_root) / "config" / CONFIG_FILE


def load_ysf_config(project_root: Path) -> YsfConfig:
    path = config_path(project_root)
    if not path.is_file():
        raise YsfConfigError(
            f"{CONFIG_FILE} fehlt. Vorlage {EXAMPLE_FILE} im Ordner config kopieren, "
            "in ysf.local.json umbenennen und Rufzeichen und Reflektor eintragen."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise YsfConfigError(f"{CONFIG_FILE} ist nicht lesbar: {error}") from error
    if not isinstance(data, dict):
        raise YsfConfigError(f"{CONFIG_FILE} muss ein JSON-Objekt enthalten.")
    try:
        config = YsfConfig(
            callsign=str(data.get("callsign", "")).strip().upper(),
            host=str(data.get("host", "")).strip(),
            port=int(data.get("port", DEFAULT_PORT)),
            reflector_name=str(data.get("reflector_name", "") or "").strip(),
            timeout_seconds=float(data.get("timeout_seconds", 10.0)),
            options=str(data.get("options", "") or "").strip(),
        )
    except (TypeError, ValueError) as error:
        raise YsfConfigError(f"{CONFIG_FILE} enthält ungültige Werte: {error}") from error
    config.validate()
    return config
