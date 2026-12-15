"""Zugangsdaten für das FM-Funknetz (``config/fm_funknetz.local.json``).

Der Key steht nur in der lokalen Datei (gitignored) und wird nie ausgegeben.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .protocol import MAX_MONITOR_TALKGROUPS as MAX_MONITOR_TGS

CONFIG_FILE = "fm_funknetz.local.json"
EXAMPLE_FILE = "fm_funknetz.example.json"
PLACEHOLDER_KEY = "KEY_VOM_NETZBETREIBER"
PLACEHOLDER_CALLSIGN = "RUFZEICHEN-APP"
DEFAULT_HOST = "fm-funknetz.de"
DEFAULT_PORT = 5308  # Port für Apps laut FUNKAMATEUR 2/26; Relais nutzen 5300
DEFAULT_TALKGROUP = 20  # „Testarea“ laut FM-Funknetz-Admin-Team
# Software-Kennung in der NodeInfo; beim FM-Funknetz als „CarenFM“ beantragt. Seit 0.2.1.370 fest
# (Vorgabe FM-Funknetz: keine falsche Softwarekennung) – ein Eintrag in der Datei wird ignoriert.
# Einzige Stelle für den Namen; ob er allgemeiner wird (Box, PC, DigiFunk), ist noch offen (Axel 14.12.).
SOFTWARE_NAME = "CarenFM"
DEFAULT_SOFTWARE_NAME = SOFTWARE_NAME
# Vorgabe FM-Funknetz: höchstens 30 mitgehörte Talkgroups (TgMonitor).
MAX_MONITOR_TALKGROUPS = MAX_MONITOR_TGS
# Fremde Programme dürfen nicht vorgetäuscht werden.
FOREIGN_SOFTWARE_NAMES = {"svxlink", "latry", "hamlink", "qsolink", "qso link", "svxconnect", "svxportal"}


class FmConfigError(ValueError):
    """Die FM-Funknetz-Konfiguration fehlt oder ist ungültig."""


@dataclass(frozen=True)
class FmFunknetzConfig:
    callsign: str
    auth_key: str = field(repr=False)
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    talkgroup: int = DEFAULT_TALKGROUP
    monitor_talkgroups: tuple[int, ...] = ()
    timeout_seconds: float = 10.0
    software_name: str = DEFAULT_SOFTWARE_NAME
    node_location: str = ""  # Nodeinfo „nodeLocation“, z. B. Ort; leer = weglassen

    def validate(self) -> None:
        callsign = self.callsign.strip()
        if not callsign or callsign.upper() == PLACEHOLDER_CALLSIGN:
            raise FmConfigError("Das Rufzeichen für das FM-Funknetz fehlt (z. B. DK7EE-APP).")
        if len(callsign) > 20:
            raise FmConfigError("Das Rufzeichen darf höchstens 20 Zeichen haben.")
        if not self.auth_key or self.auth_key == PLACEHOLDER_KEY:
            raise FmConfigError("Der Key vom FM-Funknetz fehlt.")
        if not self.host.strip():
            raise FmConfigError("Der Server fehlt.")
        if not 1 <= self.port <= 65535:
            raise FmConfigError("Der Port muss zwischen 1 und 65535 liegen.")
        if not 1 <= self.talkgroup <= 0xFFFFFFFF:
            raise FmConfigError("Die Talkgroup muss eine positive Zahl sein.")
        if any(not 1 <= tg <= 0xFFFFFFFF for tg in self.monitor_talkgroups):
            raise FmConfigError("Mitgehörte Talkgroups müssen positive Zahlen sein.")
        if len(set(self.monitor_talkgroups)) > MAX_MONITOR_TALKGROUPS:
            raise FmConfigError(
                f"Höchstens {MAX_MONITOR_TALKGROUPS} mitgehörte Talkgroups "
                f"(Vorgabe FM-Funknetz), eingetragen sind {len(set(self.monitor_talkgroups))}."
            )
        name = self.software_name.strip()
        if name.casefold() in FOREIGN_SOFTWARE_NAMES:
            raise FmConfigError(
                f"„{name}“ ist ein anderes Programm. CarenDMR meldet sich nur als "
                f"{SOFTWARE_NAME} an."
            )
        if name != SOFTWARE_NAME:
            raise FmConfigError(
                f"Der Software-Name ist fest „{SOFTWARE_NAME}“ (so beim FM-Funknetz angemeldet)."
            )
        if len(self.node_location.strip()) > 64:
            raise FmConfigError("Der Standort darf höchstens 64 Zeichen haben.")
        if not 1.0 <= self.timeout_seconds <= 60.0:
            raise FmConfigError("Die Wartezeit muss zwischen 1 und 60 Sekunden liegen.")


def config_path(project_root: Path) -> Path:
    return Path(project_root) / "config" / CONFIG_FILE


def load_fm_config(project_root: Path, path: Path | None = None) -> FmFunknetzConfig:
    """Liest den Zugang; ``path`` wählt eine andere Datei (z. B. Testreflektor)."""
    if path is not None:
        path = Path(path)
        if not path.is_absolute():
            path = Path(project_root) / path
        if not path.is_file():
            raise FmConfigError(f"{path} fehlt (Anleitung: docs/kern/FM_TESTREFLEKTOR.md).")
    else:
        path = config_path(project_root)
    if not path.is_file():
        raise FmConfigError(
            f"{CONFIG_FILE} fehlt. Vorlage {EXAMPLE_FILE} im Ordner config kopieren, "
            "in fm_funknetz.local.json umbenennen und Rufzeichen und Key eintragen."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise FmConfigError(f"{path.name} ist nicht lesbar: {error}") from error
    if not isinstance(data, dict):
        raise FmConfigError(f"{CONFIG_FILE} muss ein JSON-Objekt enthalten.")
    try:
        config = FmFunknetzConfig(
            callsign=str(data.get("callsign", "")).strip().upper(),
            auth_key=str(data.get("auth_key", "")).strip(),
            host=str(data.get("host", DEFAULT_HOST)).strip(),
            port=int(data.get("port", DEFAULT_PORT)),
            talkgroup=int(data.get("talkgroup", DEFAULT_TALKGROUP)),
            monitor_talkgroups=tuple(int(tg) for tg in data.get("monitor_talkgroups", [])),
            timeout_seconds=float(data.get("timeout_seconds", 10.0)),
            software_name=SOFTWARE_NAME,  # fest, Dateieintrag zählt nicht
            node_location=str(data.get("node_location", "")).strip(),
        )
    except (TypeError, ValueError) as error:
        raise FmConfigError(f"{CONFIG_FILE} enthält ungültige Werte: {error}") from error
    config.validate()
    return config


def fm_draft(project_root: Path) -> dict:
    """Aktuelle FM-Werte fürs Formular (ohne den Key im Klartext)."""
    path = config_path(project_root)
    data: dict = {}
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = raw
        except (OSError, json.JSONDecodeError):
            data = {}
    return {
        "callsign": str(data.get("callsign", "")),
        "host": str(data.get("host", DEFAULT_HOST)),
        "port": int(data.get("port", DEFAULT_PORT) or DEFAULT_PORT),
        "talkgroup": int(data.get("talkgroup", DEFAULT_TALKGROUP) or DEFAULT_TALKGROUP),
        "software_name": SOFTWARE_NAME,
        "monitor_talkgroups": list(data.get("monitor_talkgroups", [])),
        "key_set": bool(data.get("auth_key")),
    }


def save_fm_config(
    project_root: Path, *, callsign: str, auth_key: str, host: str, port: int,
    talkgroup: int, software_name: str = DEFAULT_SOFTWARE_NAME,
    monitor_talkgroups: tuple[int, ...] = (),
) -> None:
    """Prüft die Werte und schreibt ``fm_funknetz.local.json``.

    Ist ``auth_key`` leer, bleibt der gespeicherte Key erhalten.
    """
    path = config_path(project_root)
    existing = fm_draft(project_root)
    key = auth_key.strip()
    if not key:
        current = {}
        if path.is_file():
            try:
                current = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                current = {}
        key = str(current.get("auth_key", "")).strip() if isinstance(current, dict) else ""
    location = ""
    if path.is_file():
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                location = str(stored.get("node_location", "")).strip()
        except (OSError, json.JSONDecodeError):
            location = ""
    config = FmFunknetzConfig(
        callsign=callsign.strip().upper(), auth_key=key, host=host.strip(),
        port=int(port), talkgroup=int(talkgroup), software_name=software_name.strip(),
        monitor_talkgroups=tuple(int(tg) for tg in monitor_talkgroups),
        node_location=location,
    )
    config.validate()
    payload = {
        "callsign": config.callsign,
        "auth_key": config.auth_key,
        "host": config.host,
        "port": config.port,
        "talkgroup": config.talkgroup,
        "monitor_talkgroups": list(config.monitor_talkgroups),
        "timeout_seconds": config.timeout_seconds,
        "software_name": config.software_name,
        "node_location": config.node_location,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
