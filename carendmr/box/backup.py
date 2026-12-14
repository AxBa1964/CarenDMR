"""Sicherung der Box-Einstellungen – ohne Kennwörter und Keys.

Enthält Favoriten aller Netze (DMR, YSF ab 0.2.1.353, FM), DMR-Station (ohne Hotspot-Passwort),
FM-Zugang (ohne Key) und die Audio-Lautstärken. Zum Übertragen auf eine
andere Box oder nach einer Neuinstallation.

Einspielen (0.2.1.193, ``restore_backup``): Favoriten werden ersetzt, Audio
übernommen; Station und FM werden übernommen, das vorhandene BrandMeister-
Passwort und der FM-Key bleiben dabei erhalten (sie stehen nie in der Sicherung).
"""
from __future__ import annotations

import json
from pathlib import Path

from carendmr.version import __version__


def build_backup(project_root: Path) -> dict:
    root = Path(project_root)
    backup: dict = {"carendmr_box_backup": 1, "version": __version__}

    from carendmr.box.ysf_favorites import NETWORKS, BoxFavorites

    favorites = BoxFavorites(root)
    backup["favorites"] = {
        network: {
            "favorites": [c.to_dict(network) for c in favorites.favorites(network)],
            "hotlist": [c.to_dict(network) if c else None for c in favorites.hotlist(network)],
        }
        for network in NETWORKS
    }

    from carendmr.box.audio_settings import BoxAudioSettings

    audio = BoxAudioSettings(root)
    backup["audio"] = {
        "output_volume_percent": audio.output_volume_percent(),
        "microphone_gain_percent": audio.microphone_gain_percent(),
        "tx_input_gain_db": audio.tx_input_gain_db(),
        "agc_enabled": audio.agc_enabled(),
    }

    station = _read_json(root / "config" / "brandmeister.local.json")
    if station:
        station.pop("password", None)
        backup["station"] = station

    fm = _read_json(root / "config" / "fm_funknetz.local.json")
    if fm:
        fm.pop("auth_key", None)
        backup["fm"] = fm

    return backup


def backup_json(project_root: Path) -> str:
    return json.dumps(build_backup(project_root), ensure_ascii=False, indent=2) + "\n"


def _read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


class BackupError(ValueError):
    """Sicherung kann nicht eingespielt werden (Klartext für die Web-Seite)."""


STATION_FILE = ("config", "brandmeister.local.json")
FM_FILE = ("config", "fm_funknetz.local.json")


def parse_backup(text: str) -> dict:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise BackupError(f"Die Datei ist kein gültiges JSON: {error.msg}.") from error
    if not isinstance(data, dict) or data.get("carendmr_box_backup") != 1:
        raise BackupError("Das ist keine Sicherung der CarenDMR-Box.")
    return data


def restore_backup(project_root: Path, data: dict) -> list[str]:
    """Spielt eine Sicherung ein; gibt die übernommenen Teile (Klartext) zurück."""
    root = Path(project_root)
    restored: list[str] = []

    favorites = data.get("favorites")
    if isinstance(favorites, dict):
        from carendmr.box.ysf_favorites import NETWORKS, BoxFavorites

        service = BoxFavorites(root)
        for network in NETWORKS:
            section = favorites.get(network)
            if isinstance(section, dict) and isinstance(section.get("favorites"), list):
                service.import_network(network, json.dumps(section), replace_existing=True)
        restored.append("Favoriten")

    audio = data.get("audio")
    if isinstance(audio, dict):
        from carendmr.box.audio_settings import BoxAudioSettings

        settings = BoxAudioSettings(root)
        settings.save(
            output_volume_percent=audio.get("output_volume_percent", settings.output_volume_percent()),
            microphone_gain_percent=audio.get("microphone_gain_percent", settings.microphone_gain_percent()),
            tx_input_gain_db=audio.get("tx_input_gain_db", settings.tx_input_gain_db()),
            agc_enabled=bool(audio.get("agc_enabled", settings.agc_enabled())),
        )
        restored.append("Audio")

    station = data.get("station")
    if isinstance(station, dict) and station:
        _merge_keep_secret(root.joinpath(*STATION_FILE), station, "password")
        restored.append("DMR-Station")

    fm = data.get("fm")
    if isinstance(fm, dict) and fm:
        _merge_keep_secret(root.joinpath(*FM_FILE), fm, "auth_key")
        restored.append("FM-Zugang")

    if not restored:
        raise BackupError("Die Sicherung enthält nichts zum Einspielen.")
    return restored


def _merge_keep_secret(path: Path, values: dict, secret: str) -> None:
    """Schreibt ``values``; ein vorhandenes Geheimnis (Passwort/Key) bleibt stehen."""
    current = _read_json(path)
    merged = {k: v for k, v in values.items() if k != secret}
    if current.get(secret):
        merged[secret] = current[secret]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def has_secret(project_root: Path, which: str) -> bool:
    """Ist nach dem Einspielen ein Passwort/Key vorhanden? (für den Hinweis)"""
    root = Path(project_root)
    if which == "station":
        return bool(_read_json(root.joinpath(*STATION_FILE)).get("password"))
    return bool(_read_json(root.joinpath(*FM_FILE)).get("auth_key"))
