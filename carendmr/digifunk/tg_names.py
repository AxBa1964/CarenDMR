"""Talkgroup-Namen für DigiFunk (Qt-frei, Pi-Rückmeldung 07.12.2026, 0.2.1.279).

Ein Favorit trägt seinen Namen selbst („TG 91 World-wide“); bei einer eingetippten TG,
„Hinwechseln“ oder dem Spektrum kommt der Name aus dem BrandMeister-Verzeichnis
(``/v2/talkgroup``, wie Box und Desktop). Bisher las DigiFunk diese Liste nur, geladen hat
sie allein Carens Box – auf dem Pi fehlte sie, also stand nur „TG 91“ da.

- Liste: ``config/bm_talkgroups.local.json`` (dasselbe Format wie die Box,
  ``box/talkgroup_names.py`` – dort nur gelesen, nicht geändert).
- Laden beim Start im Hintergrund, wenn sie fehlt oder älter als 7 Tage ist; von Hand unter
  Einstellungen → Einrichtung → „TG-Liste aktualisieren“.
- Ohne Internet: die mitgelieferte ``config/talkgroups.json`` (Desktop-Verzeichnis).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from carendmr.box.talkgroup_names import MAX_AGE_SECONDS, NAMES_FILE, _default_fetch

_log = logging.getLogger("carendmr.digifunk")

CATALOG_FILE = "talkgroups.json"
DOWNLOAD_TIMEOUT = 20.0


@dataclass(frozen=True)
class NamesState:
    count: int = 0
    updated_at: float = 0.0        # Unix-Zeit der Datei, 0 = keine BM-Liste
    running: bool = False
    error: str = ""

    @property
    def loaded(self) -> bool:
        return self.count > 0 and self.updated_at > 0


@dataclass(frozen=True)
class NamesFinished:
    count: int
    error: str = ""


def _run_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, name="digifunk-tg-names", daemon=True).start()


class TalkgroupBook:
    """``cached(tg)`` → Name oder "" (nie eine Ausnahme, nie ein Download)."""

    def __init__(self, project_root: Path, *, fetch: Callable[[float], dict] | None = None,
                 clock: Callable[[], float] = time.time,
                 run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        config = Path(project_root) / "config"
        self.path = config / NAMES_FILE
        self.catalog_path = config / CATALOG_FILE
        self._fetch = fetch or _default_fetch
        self._clock = clock
        self._run_async = run_async or _run_thread
        self._lock = threading.Lock()
        self._names: dict[str, str] = {}
        self._mtime: float | None = None
        self._catalog: dict[str, str] | None = None
        self._running = False
        self._error = ""
        self._finished: NamesFinished | None = None

    # ------------------------------------------------------------ lesen
    def _bm_names(self) -> dict[str, str]:
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            return {}
        if mtime != self._mtime:
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._names = {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
            except (OSError, ValueError):
                self._names = {}
            self._mtime = mtime
        return self._names

    def _catalog_names(self) -> dict[str, str]:
        if self._catalog is None:
            names: dict[str, str] = {}
            try:
                for item in json.loads(self.catalog_path.read_text(encoding="utf-8")):
                    if isinstance(item, dict) and item.get("call_type", "group") == "group":
                        name = " ".join(str(item.get("name", "")).split())
                        if name:
                            names[str(int(item.get("target", 0)))] = name
            except (OSError, ValueError, TypeError):
                pass
            self._catalog = names
        return self._catalog

    def cached(self, talkgroup: int) -> str:
        try:
            key = str(int(talkgroup))
        except (TypeError, ValueError):
            return ""
        with self._lock:
            name = self._bm_names().get(key, "") or self._catalog_names().get(key, "")
        return " ".join(str(name).split())

    def search(self, text: str, limit: int = 30) -> list[tuple[int, str]]:
        """TG suchen (DigiFunk Studio, 0.2.1.337): Nummer beginnt mit … oder Name enthält …"""
        query = " ".join(str(text or "").split()).lower()
        if not query:
            return []
        with self._lock:
            names = dict(self._catalog_names())
            names.update(self._bm_names())
        found = []
        for key, name in names.items():
            if not key.isdigit():
                continue
            name = " ".join(str(name).split())
            if key.startswith(query) or query in name.lower():
                found.append((int(key), name))
        found.sort(key=lambda item: (not str(item[0]).startswith(query), len(str(item[0])), item[0]))
        return found[:max(1, int(limit))]

    def state(self) -> NamesState:
        with self._lock:
            names = self._bm_names()
            count = len(names) or len(self._catalog_names())
            return NamesState(count=count, updated_at=float(self._mtime or 0.0) if names else 0.0,
                              running=self._running, error=self._error)

    # ------------------------------------------------------------ laden
    def is_due(self) -> bool:
        try:
            return self._clock() - self.path.stat().st_mtime > MAX_AGE_SECONDS
        except OSError:
            return True

    def start_if_due(self) -> bool:
        return self.is_due() and self.start()

    def start(self) -> bool:
        """BM-Liste im Hintergrund laden; False = läuft schon."""
        with self._lock:
            if self._running:
                return False
            self._running = True
        self._run_async(self._load)
        return True

    def _load(self) -> None:
        error = ""
        count = 0
        try:
            raw = self._fetch(DOWNLOAD_TIMEOUT)
            if not isinstance(raw, dict) or not raw:
                raise ValueError("BrandMeister lieferte keine Talkgroup-Liste.")
            names = {str(int(str(k).strip())): " ".join(str(v).split())
                     for k, v in raw.items() if str(k).strip().isdigit()}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
            count = len(names)
        except Exception as error_:          # ohne Internet: alte Liste bzw. mitgelieferte
            error = str(error_) or type(error_).__name__
            _log.warning("Talkgroup-Liste nicht geladen: %s", error)
        with self._lock:
            self._running = False
            self._error = error
            self._finished = NamesFinished(count, error)

    def take_finished(self) -> NamesFinished | None:
        with self._lock:
            finished, self._finished = self._finished, None
        return finished
