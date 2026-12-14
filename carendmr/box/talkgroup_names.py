"""Talkgroup-Namen für die Box aus dem BrandMeister-Verzeichnis (0.2.1.201).

Bei der Nummerneingabe (X halten) soll eine neue Talkgroup mit ihrem Namen in
die Favoriten. BrandMeister liefert unter ``/v2/talkgroup`` alle Talkgroups als
``{"Nummer": "Name", …}`` (dieselbe Quelle wie ``TalkgroupCatalogService`` am
Desktop). Die Box speichert die Liste in ``config/bm_talkgroups.local.json`` und
lädt sie höchstens einmal pro Woche neu. Ohne Internet gilt die alte Liste;
gibt es keine, bleibt der Name leer (Ansage dann nur mit Nummer).
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

from carendmr.application.talkgroup_catalog_service import BRANDMEISTER_TALKGROUP_URL
from carendmr.version import __version__

NAMES_FILE = "bm_talkgroups.local.json"
MAX_AGE_SECONDS = 7 * 24 * 3600
DOWNLOAD_TIMEOUT = 10.0

_log = logging.getLogger("carendmr.box.talkgroup_names")


def _default_fetch(timeout: float) -> dict:
    request = Request(BRANDMEISTER_TALKGROUP_URL,
                      headers={"User-Agent": f"CarenDMR/{__version__}", "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8-sig"))


class TalkgroupNames:
    def __init__(self, project_root: Path, *, fetch: Callable[[float], dict] | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._path = Path(project_root) / "config" / NAMES_FILE
        self._fetch = fetch or _default_fetch
        self._clock = clock

    def _read(self) -> dict:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _stale(self) -> bool:
        try:
            return self._clock() - self._path.stat().st_mtime > MAX_AGE_SECONDS
        except OSError:
            return True

    def _refresh(self) -> dict:
        raw = self._fetch(DOWNLOAD_TIMEOUT)
        if not isinstance(raw, dict) or not raw:
            raise ValueError("BrandMeister lieferte keine Talkgroup-Liste.")
        names = {str(int(str(k).strip())): " ".join(str(v).split())
                 for k, v in raw.items() if str(k).strip().isdigit()}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)
        return names

    def cached(self, talkgroup: int) -> str:
        """Name aus der gespeicherten Liste, ohne Download (Statusanzeige) – oder ""."""
        return str(self._read().get(str(int(talkgroup)), "")).strip()

    def lookup(self, talkgroup: int) -> str:
        """Name der Talkgroup oder "" (nie eine Ausnahme)."""
        names = self._read()
        if not names or self._stale():
            try:
                names = self._refresh()
            except Exception as error:  # ohne Internet: alte Liste oder leer
                _log.warning("Talkgroup-Liste nicht geladen: %s", error)
        return str(names.get(str(int(talkgroup)), "")).strip()

    # ------------------------------------------- Auswahl in der Web-Verwaltung (0.2.1.350)
    def catalog(self) -> dict:
        """Ganze Liste ``{"Nummer": "Name"}``; lädt nach, wenn sie fehlt oder älter als eine Woche ist.

        Ohne Internet gilt die gespeicherte Liste (oder ``{}``). Nie eine Ausnahme.
        """
        names = self._read()
        if not names or self._stale():
            try:
                names = self._refresh()
            except Exception as error:
                _log.warning("Talkgroup-Liste nicht geladen: %s", error)
        return names

    def stored(self) -> dict:
        """Gespeicherte Liste ohne Download (oder ``{}``)."""
        return self._read()

    def refresh_now(self) -> int:
        """Liste sofort neu laden (Knopf in der Web-Verwaltung). Gibt die Anzahl zurück.

        Fehler (kein Internet, leere Antwort) gehen als Ausnahme an den Aufrufer;
        die gespeicherte Liste bleibt dann unverändert.
        """
        return len(self._refresh())

    def stored_at(self) -> float | None:
        """Zeitpunkt der gespeicherten Liste (Unix-Zeit) oder ``None``."""
        try:
            return self._path.stat().st_mtime
        except OSError:
            return None


SEARCH_LIMIT = 200


def search_talkgroups(names: dict, query: str, *, limit: int = SEARCH_LIMIT) -> tuple[list[tuple[int, str]], int]:
    """Sucht in der BrandMeister-Liste.

    Nur Ziffern: Talkgroups, deren Nummer so beginnt (``262`` → Deutschland mit allen
    Untergruppen). Sonst: Name enthält den Text (Groß-/Kleinschreibung egal), oder die
    Nummer enthält ihn. Ergebnis nach Nummer sortiert, höchstens ``limit`` Treffer,
    dazu die Gesamtzahl der Treffer.
    """
    text = " ".join(str(query or "").split())
    if not text:
        return [], 0
    hits: list[tuple[int, str]] = []
    if text.isdigit():
        prefix = str(int(text)) if text.strip("0") else text
        for key, name in names.items():
            if str(key).startswith(prefix):
                hits.append((int(key), str(name)))
    else:
        needle = text.casefold()
        for key, name in names.items():
            if needle in str(name).casefold() or needle in str(key):
                hits.append((int(key), str(name)))
    hits.sort()
    return hits[:limit], len(hits)
