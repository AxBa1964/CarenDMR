"""Kontaktdaten (RadioID) für DigiFunk: DMR-ID → Rufzeichen, Name, Ort, Land.

Die Auflösung selbst macht der gemeinsame Funkkern (``ContactService``); er
liest ``data/contacts.db``. Dieser Baustein sorgt nur dafür, dass die Datenbank
da ist und aktuell bleibt: beim Start, wenn sie fehlt oder älter als eine Woche
ist, regelmäßig im laufenden Betrieb und auf Wunsch über das Menü. Der Download
läuft im Hintergrund, die Oberfläche blockiert nie. Qt-frei.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

MAX_AGE = timedelta(days=7)


@dataclass(frozen=True)
class ContactsState:
    count: int = 0
    updated_at: str = ""          # ISO-Zeit (UTC) der letzten Aktualisierung
    running: bool = False
    error: str = ""               # Grund des letzten Fehlschlags, sonst ""

    @property
    def loaded(self) -> bool:
        return self.count > 0


def _parse(stamp: str) -> datetime | None:
    try:
        value = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class ContactUpdater:
    def __init__(self, project_root: Path, *, service=None,
                 now: Callable[[], datetime] | None = None,
                 run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        if service is None:
            from carendmr.application.contact_service import ContactService

            service = ContactService(Path(project_root))
        self._service = service
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._run_async = run_async or self._thread
        self._lock = threading.Lock()
        self._running = False
        self._error = ""
        self._finished: list[ContactsState] = []

    @staticmethod
    def _thread(job: Callable[[], None]) -> None:
        threading.Thread(target=job, name="digifunk-contacts", daemon=True).start()

    def state(self) -> ContactsState:
        try:
            info = self._service.info()
            count, updated = int(info.record_count), str(info.updated_at)
        except Exception:  # beschädigte Datei: wie „nicht geladen“ behandeln
            count, updated = 0, ""
        with self._lock:
            return ContactsState(count, updated, self._running, self._error)

    def is_due(self) -> bool:
        state = self.state()
        if not state.loaded:
            return True
        stamp = _parse(state.updated_at)
        return stamp is None or self._now() - stamp >= MAX_AGE

    def start(self) -> bool:
        """Aktualisierung im Hintergrund starten; False, wenn sie schon läuft."""
        with self._lock:
            if self._running:
                return False
            self._running = True
            self._error = ""
        self._run_async(self._job)
        return True

    def start_if_due(self) -> bool:
        if self.state().running or not self.is_due():
            return False
        return self.start()

    def _job(self) -> None:
        error = ""
        try:
            count, _ = self._service.update()
            _log.info("Kontaktdaten aktualisiert: %s Einträge", count)
        except Exception as exc:  # Netz weg, RadioID nicht erreichbar …
            error = str(exc) or exc.__class__.__name__
            _log.warning("Kontaktdaten nicht aktualisiert: %s", error)
        with self._lock:
            self._running = False
            self._error = error
        finished = self.state()
        with self._lock:
            self._finished.append(finished)

    def take_finished(self) -> ContactsState | None:
        """Ergebnis einer beendeten Aktualisierung (einmalig) für die Anzeige."""
        with self._lock:
            return self._finished.pop(0) if self._finished else None


def format_updated(stamp: str) -> str:
    """ISO-Zeit → „04.12.2026“ in Ortszeit, sonst ""."""
    value = _parse(stamp)
    return value.astimezone().strftime("%d.%m.%Y") if value else ""
