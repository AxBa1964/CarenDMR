"""System des DigiFunkPortable: Version, Update, Neustart (0.2.1.422, Axel 25.12.2026).

Update wie beim DigiFunk: „Update suchen“ fragt GitHub, „Einspielen“ holt den neuen Stand (nur
Vorspulen, nie Überschreiben – ``carendmr.box.updater.BoxUpdater``, hier mit Zweig ``main``, weil
es für das Portable keinen Freigabezweig gibt) und startet das Programm danach selbst neu.

Neu starten geht über Exit-Codes an ``packaging/portable_run.sh``: 43 = Programm neu starten
(systemd startet den Dienst neu), 44 = Gerät neu starten. 42 (Ausschalten) bleibt wie bisher.
Alle Aufrufe laufen im Hintergrund; die Seite zeigt nur den letzten Stand als Text.

Seit 0.2.1.430 merkt sich ``ending``, warum das Programm endet („restart“, „update“, „reboot“) –
die Anzeige zeigt dann sofort die passende Meldung (``pages.NOTICES``).
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.portable")

RESTART_EXIT_CODE = 43
REBOOT_EXIT_CODE = 44
UPDATE_BRANCH = "main"


class ExitRequest:
    """Merkt sich, womit das Programm enden soll, und beendet die Hauptschleife."""

    def __init__(self) -> None:
        self.event = threading.Event()
        self.code = 0

    def request(self, code: int) -> None:
        self.code = int(code)
        self.event.set()


class PortableSystem:
    def __init__(self, project_root: Path, exit_request: ExitRequest | None = None, *,
                 updater=None, run: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.root = Path(project_root)
        self._exit = exit_request
        self._updater = updater
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._lock = threading.Lock()
        self.busy = False
        self.message = ""
        self.update_ready = False      # neue Version gefunden → „Einspielen“ aktiv
        self.ending = ""               # Grund fürs Beenden → Meldung auf dem Display (0.2.1.430)

    # ----------------------------------------------------------- Anzeige
    @staticmethod
    def version() -> str:
        from carendmr.version import __version__

        return __version__

    def lines(self) -> tuple[tuple[str, str], ...]:
        return (("Version", self.version()), ("Stand", self.message or "-"))

    # ----------------------------------------------------------- Update
    def _get_updater(self):
        if self._updater is None:
            from carendmr.box.updater import BoxUpdater

            self._updater = BoxUpdater(self.root, branch=UPDATE_BRANCH)
        return self._updater

    def _start(self, text: str, job: Callable[[], None]) -> bool:
        with self._lock:
            if self.busy:
                return False
            self.busy, self.message = True, text

        def wrapped() -> None:
            try:
                job()
            except Exception as error:      # UpdateError und alles Unerwartete als Klartext
                self.message = f"Nicht möglich: {error}"[:120]
                _log.warning("Portable-System: %s", error)
            finally:
                self.busy = False
        self._run(wrapped)
        return True

    def check_update(self) -> bool:
        def job() -> None:
            info = self._get_updater().check()
            self.update_ready = bool(info.update_available)
            self.message = (f"Neu: {info.available}" if info.update_available
                            else f"Aktuell ({info.installed})")
        return self._start("Suche Update ...", job)

    def install_update(self) -> bool:
        if not self.update_ready:
            return False

        def job() -> None:
            text = self._get_updater().install()
            _log.info("Update: %s", text)
            self.update_ready = False
            if text.startswith("Update von"):
                self.message = "Installiert - startet neu ..."
                self.restart_app(reason="update")
            else:
                self.message = text[:120]
        return self._start("Spiele Update ein ...", job)

    # ----------------------------------------------------------- Neustart
    def restart_app(self, reason: str = "restart") -> None:
        _log.info("Programm-Neustart angefordert")
        self.ending = reason
        if self._exit is not None:
            self._exit.request(RESTART_EXIT_CODE)

    def reboot(self) -> None:
        _log.info("Geräte-Neustart angefordert")
        self.ending = "reboot"
        if self._exit is not None:
            self._exit.request(REBOOT_EXIT_CODE)
