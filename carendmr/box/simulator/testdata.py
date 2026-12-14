"""Testdaten für den ersten Simulatorstart (0.2.1.363).

Fehlt ``config/box_favorites.local.json``, legt der Simulator sie einmal an:
- DMR: die Favoriten des PC-Clients (``favorites.local.json``, sonst die Vorgabe
  ``favorites.default.json``: 91, 9990 Papagei privat, 262, 2623), die ersten vier
  auf den Plätzen 1–4.
- FM: TG 20 „Test“, TG 21 „Test 2“ und TG 9990 „Papagei“ auf den Plätzen 1–3 (eigener
  Testreflektor; der Reflektor legt Talkgroups beim ersten Gebrauch selbst an). Das
  geschieht auch, wenn die Datei schon da ist, aber noch keine FM-Favoriten enthält.
YSF braucht nichts: Ohne eigene Datei gelten dort 26200 Raum 63 und 99.

Vorhandene Favoriten werden nie verändert. Auf dem Pi läuft das nicht.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from carendmr.box.favorites import FAVORITES_FILE, BoxChannel, BoxFavoritesError, BoxFavoritesService

FM_TEST_TALKGROUPS = (BoxChannel(20, "Test"), BoxChannel(21, "Test 2"), BoxChannel(9990, "Papagei"))
PC_FAVORITE_FILES = ("favorites.local.json", "favorites.default.json")


def _pc_favorites(project_root: Path) -> list[BoxChannel]:
    for name in PC_FAVORITE_FILES:
        path = Path(project_root) / "config" / name
        if not path.is_file():
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items = raw.get("favorites", []) if isinstance(raw, dict) else raw
        channels = []
        for item in items if isinstance(items, list) else []:
            try:
                channels.append(BoxChannel.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
        if channels:
            return channels
    return []


def _seed_fm(service: BoxFavoritesService) -> int:
    for index, channel in enumerate(FM_TEST_TALKGROUPS):
        service.add_favorite("fm", channel)
        service.assign_hotlist("fm", index + 1, index)
    return len(FM_TEST_TALKGROUPS)


def seed_box_test_data(project_root: Path, *, say: Callable[[str], None] = print) -> bool:
    """Legt fehlende Box-Testfavoriten an. True, wenn etwas angelegt wurde."""
    exists = (Path(project_root) / "config" / FAVORITES_FILE).exists()
    service = BoxFavoritesService(project_root)
    if exists:
        if service.favorites("fm"):
            return False
        _seed_fm(service)
        say("Testdaten angelegt: FM TG 20, 21 und 9990 (Papagei) auf den Plätzen 1–3.")
        return True
    added = 0
    for channel in _pc_favorites(project_root):
        try:
            service.add_favorite("dmr", channel)
        except BoxFavoritesError:
            continue
        added += 1
    for slot in range(1, min(added, 4) + 1):
        service.assign_hotlist("dmr", slot, slot - 1)
    _seed_fm(service)
    say(f"Testdaten angelegt: {added} DMR-Favoriten aus dem PC-Client (Plätze 1–{min(added, 4)}), "
        "FM TG 20, 21 und 9990 (Papagei) auf den Plätzen 1–3. Ändern in der Web-Verwaltung "
        "http://localhost:8080.")
    return True
