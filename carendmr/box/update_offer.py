"""Update per Sprache und beim Start (0.2.1.211).

„Prüfe Update“ (oder die Prüfung beim Start) fragt ``BoxUpdater.check()``. Gibt
es eine neue Version auf ``box-stabil``, sagt die Box sie an – mit dem kurzen
Hinweissatz, falls einer hinterlegt ist – und merkt sich das Angebot. „Ja“
innerhalb von ``CONFIRM_SECONDS`` installiert, „Nein“ verwirft. Danach startet
der Box-Dienst neu (wie Web → System → Update).

Ohne Qt, ohne Audio; Updater, Neustart und Uhr sind injiziert – voll testbar.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from .updater import START_FETCH_TIMEOUT, BoxUpdater

CONFIRM_SECONDS = 300.0       # so lange gilt ein Angebot für „Ja“

HOW_TO_CONFIRM = "Zum Installieren die beiden Pfeiltasten halten und Ja sagen."
CHECKING = "Ich suche nach einem Update."
NOTHING_TO_CONFIRM = "Es gibt gerade kein Update zu bestätigen. Sage zuerst: prüfe Update."
DECLINED = "Gut, das Update wird nicht installiert."
INSTALLING = "Das Update wird installiert. Bitte die Box nicht ausschalten."
RESTARTING = "Update installiert. Die Box startet neu, das dauert etwa eine Minute."


def spoken_version(version: str) -> str:
    """„0.2.1.211“ → „0 Punkt 2 Punkt 1 Punkt 211“ (eindeutig vorgelesen)."""
    return " Punkt ".join(part for part in str(version).split(".") if part) or str(version)


class UpdateOffer:
    def __init__(
        self,
        updater_factory: Callable[[], object] | None = None,
        *,
        project_root=None,
        quick_factory: Callable[[], object] | None = None,
        restart: Callable[[], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
        confirm_seconds: float = CONFIRM_SECONDS,
    ) -> None:
        if updater_factory is None:
            updater_factory = lambda: BoxUpdater(project_root)  # noqa: E731
            if quick_factory is None:
                quick_factory = lambda: BoxUpdater(  # noqa: E731
                    project_root, fetch_timeout=START_FETCH_TIMEOUT)
        self._factory = updater_factory
        # Kurze Prüfung beim Start (0.2.1.213): GitHub nur wenige Sekunden abwarten.
        self._quick_factory = quick_factory or updater_factory
        self._restart = restart
        self._clock = clock
        self._confirm_seconds = float(confirm_seconds)
        self._offered_at: float | None = None
        self._lock = threading.Lock()

    @property
    def pending(self) -> bool:
        with self._lock:
            return self._pending_locked()

    def _pending_locked(self) -> bool:
        if self._offered_at is None:
            return False
        if self._clock() - self._offered_at > self._confirm_seconds:
            self._offered_at = None
            return False
        return True

    def check(self, *, quiet: bool = False, quick: bool = False) -> str:
        """Prüfen; Ansagetext zurück. ``quiet`` (beim Start): nur bei neuem Update ein Text.
        ``quick``: GitHub nur kurz abwarten (Start, vor dem Verbinden)."""
        try:
            info = (self._quick_factory if quick else self._factory)().check()
        except Exception as error:   # UpdateError oder Unerwartetes – nie den Funk stören
            with self._lock:
                self._offered_at = None
            return "" if quiet else f"Update-Prüfung nicht möglich. {error}"
        if not info.update_available:
            with self._lock:
                self._offered_at = None
            return "" if quiet else (
                f"Kein Update. Version {spoken_version(info.installed)} ist aktuell.")
        with self._lock:
            self._offered_at = self._clock()
        text = f"Ein Update auf Version {spoken_version(info.available)} ist verfügbar."
        note = (getattr(info, "note", "") or "").strip()
        if note:
            text += f" {note if note.endswith(('.', '!', '?')) else note + '.'}"
        return f"{text} {HOW_TO_CONFIRM}"

    def decline(self) -> str:
        with self._lock:
            had = self._pending_locked()
            self._offered_at = None
        return DECLINED if had else NOTHING_TO_CONFIRM

    def confirm(self, announce: Callable[[str], None]) -> None:
        """„Ja“: installieren und neu starten. Sagt jeden Schritt über ``announce`` an."""
        with self._lock:
            if not self._pending_locked():
                announce(NOTHING_TO_CONFIRM)
                return
            self._offered_at = None
        announce(INSTALLING)
        try:
            text = self._factory().install()
        except Exception as error:   # UpdateError oder Unerwartetes
            announce(f"Das Update ist fehlgeschlagen. {error} Die Box arbeitet mit dem "
                     "bisherigen Stand weiter.")
            return
        if not text.startswith("Update von"):
            announce(text)          # z. B. „Die Box ist aktuell …“
            return
        if "Achtung" in text:
            announce("Achtung: Die Box-Pakete konnten nicht nachinstalliert werden.")
        announce(RESTARTING)
        if self._restart is not None:
            self._restart()


__all__ = ["UpdateOffer", "spoken_version", "CONFIRM_SECONDS"]
