"""Kanalpakete und Gerätesicherung (Qt-frei, 0.2.1.251).

**Kanalpaket** (zum Archivieren und Weitergeben, z. B. „Niedersachsen“, „Urlaub Bayern“):
DMR-Favoriten, die vier Hotlist-Plätze und die Funkrunden – **keine persönlichen Daten**.
Das Format ist zugleich eine Sicherung der CarenDMR-Box (``carendmr_box_backup: 1``,
Abschnitt ``favorites``): In Carens Box über die Web-Verwaltung → System → „Sicherung
einspielen“ übernimmt sie die DMR-Favoriten und die Hotlist (ihre FM-Favoriten, Station
und Audio bleiben); Funkrunden kennt die Box nicht, sie werden dort übergangen.
Umgekehrt liest DigiFunk auch eine Box-Sicherung als Paket (nur die DMR-Favoriten).

**Gerätesicherung** (nur für das eigene Gerät): zusätzlich Station (ohne Hotspot-Passwort),
DigiFunk-Einstellungen, Tastenbelegung und eigener Locator. Bewusst *ohne* Box-Kennung –
in Carens Box eingespielt, würde sonst ihre Station überschrieben.

Ablage im Datenordner unter ``Pakete/``. Weitergeben über einen USB-Stick (Ordner
``CarenDMR-Pakete`` auf dem Stick) oder einen Heimnetz-Ordner (vom System eingebunden,
Pfad in ``config/digifunk_pakete.local.json``). Vor dem Laden wird der aktuelle Stand
automatisch als Paket „Vorher …“ gesichert.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from carendmr.version import __version__

_log = logging.getLogger("carendmr.digifunk")

PACKAGE_DIR = "Pakete"
STICK_DIR = "CarenDMR-Pakete"
SETTINGS_FILE = "digifunk_pakete.local.json"
NETWORK = "dmr"                    # DigiFunk-Pakete enthalten die DMR-Favoriten
KIND_PACKAGE = "paket"
KIND_BACKUP = "sicherung"
# Dateien der Gerätesicherung (unter config/); die Station kommt gesondert ohne Passwort.
DEVICE_FILES = ("digifunk.local.json", "digifunk_tasten.local.json", "digifunk_station.local.json")
STATION_FILE = "brandmeister.local.json"
MAX_FILE_BYTES = 1_000_000


class PackageError(ValueError):
    """Klartext für die Anzeige."""


@dataclass(frozen=True)
class PackageInfo:
    path: Path
    name: str
    kind: str                # "paket" oder "sicherung"
    created: str             # ISO-Zeit
    favorites: int
    rounds: int

    @property
    def is_backup(self) -> bool:
        return self.kind == KIND_BACKUP


def safe_file_name(name: str) -> str:
    text = re.sub(r"[^\w\-]+", "_", str(name or ""), flags=re.UNICODE).strip("_")
    return text[:40] or "Paket"


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def parse_package(text: str) -> dict:
    """JSON-Text → Paket/Sicherung (DigiFunk oder Box); PackageError mit Klartext."""
    try:
        data = json.loads(text)
    except ValueError as error:
        raise PackageError("Die Datei ist kein gültiges Paket (kein JSON).") from error
    if not isinstance(data, dict):
        raise PackageError("Die Datei ist kein gültiges Paket.")
    if data.get("digifunk_backup") == 1:
        return data
    if data.get("carendmr_box_backup") == 1:
        section = (data.get("favorites") or {}).get(NETWORK) if isinstance(data.get("favorites"), dict) else None
        if not isinstance(section, dict) or not isinstance(section.get("favorites"), list):
            raise PackageError("Die Datei enthält keine DMR-Favoriten.")
        return data
    raise PackageError("Die Datei ist kein CarenDMR-Paket und keine Box-Sicherung.")


def describe(path: Path, data: dict) -> PackageInfo:
    backup = data.get("digifunk_backup") == 1
    favorites = data.get("favorites") if isinstance(data.get("favorites"), dict) else {}
    section = favorites.get(NETWORK) if isinstance(favorites.get(NETWORK), dict) else {}
    rounds = data.get("rounds") if isinstance(data.get("rounds"), list) else []
    name = str(data.get("name") or "").strip() or Path(path).stem
    return PackageInfo(Path(path), name, KIND_BACKUP if backup else KIND_PACKAGE,
                       str(data.get("created") or ""), len(section.get("favorites") or []), len(rounds))


class PackageService:
    def __init__(self, project_root: Path, favorites, rounds_store, *,
                 media_roots: tuple[Path, ...] = (Path("/media"),),
                 clock=datetime.now) -> None:
        self.root = Path(project_root)
        self.favorites = favorites            # BoxFavoritesService (gemeinsame Favoriten)
        self.rounds = rounds_store            # RoundsStore
        self.folder = self.root / PACKAGE_DIR
        self.settings_path = self.root / "config" / SETTINGS_FILE
        self.media_roots = tuple(media_roots)
        self._clock = clock

    # ------------------------------------------------------------- Bauen
    def _content(self, name: str) -> dict:
        from dataclasses import asdict

        rounds = [{**asdict(r), "days": list(r.days)} for r in self.rounds.load()]
        return {
            "carendmr_box_backup": 1,            # Carens Box liest den Abschnitt „favorites“
            "digifunk_package": 1,
            "name": str(name).strip()[:40],
            "version": __version__,
            "created": self._clock().isoformat(timespec="seconds"),
            "favorites": {NETWORK: {
                "favorites": [c.to_dict(NETWORK) for c in self.favorites.favorites(NETWORK)],
                "hotlist": [c.to_dict(NETWORK) if c else None for c in self.favorites.hotlist(NETWORK)],
            }},
            "rounds": rounds,
        }

    def save_package(self, name: str) -> PackageInfo:
        """Aktuellen Stand (Favoriten, Hotlist, Funkrunden) als Paket ablegen."""
        if not str(name or "").strip():
            raise PackageError("Bitte einen Namen für das Paket eingeben.")
        data = self._content(name)
        path = self._free_path(safe_file_name(name))
        _write_json(path, data)
        _log.info("Paket %s gespeichert: %s", name, path)
        return describe(path, data)

    def save_backup(self) -> PackageInfo:
        """Gerätesicherung: Paket + Station ohne Passwort + Einstellungen, Tasten, Locator."""
        stamp = self._clock()
        data = self._content(f"Sicherung {stamp:%d.%m.%Y %H:%M}")
        data.pop("carendmr_box_backup")          # nie in Carens Box einspielbar (Station!)
        data.pop("digifunk_package")
        data["digifunk_backup"] = 1
        config = self.root / "config"
        files = {}
        for file_name in DEVICE_FILES:
            content = _read_json(config / file_name)
            if content:
                files[file_name] = content
        station = _read_json(config / STATION_FILE)
        station.pop("password", None)
        if station:
            files[STATION_FILE] = station
        data["files"] = files
        path = self._free_path(f"Sicherung_{stamp:%Y-%m-%d_%H-%M}")
        _write_json(path, data)
        _log.info("Gerätesicherung gespeichert: %s", path)
        return describe(path, data)

    def _free_path(self, stem: str) -> Path:
        path = self.folder / f"{stem}.json"
        number = 2
        while path.exists():
            path = self.folder / f"{stem}_{number}.json"
            number += 1
        return path

    # ------------------------------------------------------------ Archiv
    def list(self) -> tuple[PackageInfo, ...]:
        items = []
        for path in sorted(self.folder.glob("*.json")) if self.folder.is_dir() else ():
            try:
                items.append(describe(path, parse_package(path.read_text(encoding="utf-8"))))
            except (OSError, PackageError) as error:
                _log.warning("Paket %s übersprungen: %s", path.name, error)
        return tuple(sorted(items, key=lambda i: (i.is_backup, i.name.casefold())))

    def remove(self, info: PackageInfo) -> None:
        if info.path.parent != self.folder:
            raise PackageError("Nur Pakete im eigenen Archiv können gelöscht werden.")
        info.path.unlink(missing_ok=True)

    # ------------------------------------------------------------- Laden
    def apply(self, info: PackageInfo) -> list[str]:
        """Paket laden (ersetzt Favoriten, Hotlist, Funkrunden) oder Sicherung einspielen.

        Vorher wird der aktuelle Stand als Paket „Vorher …“ gesichert. Rückgabe: was
        übernommen wurde (Klartext).
        """
        data = parse_package(info.path.read_text(encoding="utf-8"))
        self.save_package(f"Vorher {self._clock():%d.%m.%Y %H-%M}")
        done: list[str] = []
        section = data["favorites"][NETWORK] if isinstance(data.get("favorites"), dict) \
            and isinstance(data["favorites"].get(NETWORK), dict) else None
        if section is not None:
            self.favorites.import_network(NETWORK, json.dumps(section), replace_existing=True)
            done.append("Favoriten und Hotlist")
        if isinstance(data.get("rounds"), list):
            self.rounds.replace_all(data["rounds"])
            done.append("Funkrunden")
        if data.get("digifunk_backup") == 1:
            done.extend(self._restore_files(data.get("files") or {}))
        if not done:
            raise PackageError("Das Paket enthält nichts zum Laden.")
        _log.info("%s geladen: %s", info.name, ", ".join(done))
        return done

    def _restore_files(self, files: dict) -> list[str]:
        config = self.root / "config"
        done = []
        for file_name in DEVICE_FILES:
            if isinstance(files.get(file_name), dict):
                _write_json(config / file_name, files[file_name])
                done.append({"digifunk.local.json": "Einstellungen", "digifunk_tasten.local.json": "Tasten",
                             "digifunk_station.local.json": "Locator"}[file_name])
        station = files.get(STATION_FILE)
        if isinstance(station, dict) and station:
            merged = {k: v for k, v in station.items() if k != "password"}
            current = _read_json(config / STATION_FILE)
            if current.get("password"):
                merged["password"] = current["password"]     # Passwort bleibt, stand nie drin
            _write_json(config / STATION_FILE, merged)
            done.append("Station")
        return done

    # -------------------------------------------------- USB und Heimnetz
    def network_folder(self) -> str:
        return str(_read_json(self.settings_path).get("network_folder", "")).strip()

    def set_network_folder(self, text: str) -> str:
        value = str(text or "").strip()
        if value and not Path(value).is_absolute():
            raise PackageError("Bitte den vollständigen Pfad angeben, z. B. /mnt/funk.")
        data = _read_json(self.settings_path)
        data["network_folder"] = value
        _write_json(self.settings_path, data)
        return value

    def sticks(self) -> tuple[Path, ...]:
        """Eingesteckte USB-Sticks (Pi OS bindet sie unter /media/<Benutzer>/<Name> ein)."""
        found = []
        for base in self.media_roots:
            try:
                candidates = [p for user in base.iterdir() if user.is_dir() for p in user.iterdir()]
                candidates += [p for p in base.iterdir()]
            except OSError:
                continue
            for path in candidates:
                try:
                    if path.is_dir() and os.path.ismount(path) and os.access(path, os.W_OK):
                        found.append(path)
                except OSError:
                    continue
        return tuple(sorted(set(found)))

    def targets(self) -> list[tuple[str, Path]]:
        """Ziele/Quellen zum Weitergeben: (Anzeige, Ordner)."""
        targets = [(f"USB-Stick {stick.name}", stick / STICK_DIR) for stick in self.sticks()]
        folder = self.network_folder()
        if folder and Path(folder).is_dir():
            targets.append((f"Heimnetz {folder}", Path(folder)))
        return targets

    def export(self, info: PackageInfo, folder: Path) -> Path:
        folder = Path(folder)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / info.path.name
            shutil.copyfile(info.path, target)
            if hasattr(os, "sync"):
                os.sync()                                     # Stick sicher beschrieben
        except OSError as error:
            raise PackageError(f"Kopieren nicht möglich: {error}") from error
        _log.info("Paket %s exportiert nach %s", info.name, target)
        return target

    def importable(self, folder: Path) -> tuple[PackageInfo, ...]:
        """Pakete in einem Ordner (und für Sticks auch im Ordner CarenDMR-Pakete)."""
        folder = Path(folder)
        found = []
        for base in (folder, folder.parent) if folder.name == STICK_DIR else (folder,):
            if not base.is_dir():
                continue
            for path in sorted(base.glob("*.json")):
                try:
                    if path.stat().st_size > MAX_FILE_BYTES:
                        continue
                    found.append(describe(path, parse_package(path.read_text(encoding="utf-8"))))
                except (OSError, PackageError):
                    continue
        return tuple(found)

    def import_package(self, info: PackageInfo) -> PackageInfo:
        """Datei ins eigene Archiv kopieren (geprüft); laden ist ein eigener Schritt."""
        data = parse_package(info.path.read_text(encoding="utf-8"))
        path = self._free_path(info.path.stem)
        _write_json(path, data)
        _log.info("Paket %s importiert", info.name)
        return describe(path, data)
