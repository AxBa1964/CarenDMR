"""Box-Betriebsart: DMR funken ohne Qt (``python main.py --box``).

Baut den vorhandenen Funkkern (`bootstrap.build_radio_core`) auf und bedient ihn
nur über den `OperatingController`. Empfang läuft automatisch, Senden über die
Tastatur (später über GPIO). Für den Papagei-Test: ``--box --tg 9990``.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from carendmr.application.channel_rules import required_call_type

READY_TIMEOUT_SECONDS = 12.0


class BoxOperationError(RuntimeError):
    """Betrieb nicht möglich (Klartext für die Konsole)."""


class BoxOperation:
    """Dünne, testbare Hülle um den Funkkern für die Box."""

    def __init__(self, project_root: Path, *, core=None, say: Callable[[str], None] = print) -> None:
        self.project_root = Path(project_root)
        if core is None:
            from carendmr.bootstrap import build_radio_core

            core = build_radio_core(self.project_root)
        self._core = core
        self.controller = core.controller
        self._say = say
        self._transmitting = False
        events = getattr(core, "events", None)
        if events is not None and hasattr(events, "subscribe"):
            try:
                events.subscribe(self._on_event)
            except Exception:
                pass
        self.talkgroup: int | None = None
        self.timeslot = 2
        self.call_type = "group"

    @property
    def transmitting(self) -> bool:
        return self._transmitting

    def _on_event(self, event) -> None:
        """Zeigt Fehler- und Warnmeldungen des Funkkerns in der Konsole."""
        level = getattr(getattr(event, "level", None), "name", "")
        message = getattr(event, "message", None) or str(event)
        if level in ("ERROR", "WARNING"):
            self._say(f"[{level}] {message}")

    def _ready(self) -> bool:
        try:
            return bool(self.controller.snapshot().can_transmit)
        except Exception:
            return False

    def connect(self, talkgroup: int, timeslot: int = 2, call_type: str = "group",
                *, wait_seconds: float | None = None) -> bool:
        call_type, notice = required_call_type(int(talkgroup), call_type)
        self.controller.connect(int(talkgroup), int(timeslot), call_type)
        self.talkgroup, self.timeslot, self.call_type = int(talkgroup), int(timeslot), call_type
        if notice:
            self._say(notice)
        extra = " (Privatruf)" if call_type == "private" else ""
        # Die Anmeldung läuft im Hintergrund; auf Sendebereitschaft warten.
        timeout = READY_TIMEOUT_SECONDS if wait_seconds is None else wait_seconds
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._ready():
                self._say(f"Verbunden mit Talkgroup {talkgroup}{extra}. "
                          "Empfang läuft, bereit zum Senden.")
                return True
            time.sleep(0.2)
        self._say(f"Mit Talkgroup {talkgroup}{extra} verbunden, aber die Funkverbindung ist "
                  "noch nicht aktiv. Prüfe Station, Server und Netz (Verbindungstest in der "
                  "Web-Verwaltung). Mit „s“ den Status ansehen.")
        return False

    def start_tx(self) -> None:
        if self._transmitting:
            return
        if not self._ready():
            self._say("Senden geht erst, wenn die Verbindung aktiv ist. "
                      "Kurz warten, mit „s“ den Status prüfen und erneut Enter.")
            return
        self.controller.start_ptt()
        self._transmitting = True
        self._say("Sendung läuft – jetzt sprechen.")

    def stop_tx(self) -> None:
        if not self._transmitting:
            return
        self.controller.stop_ptt()
        self._transmitting = False
        self._say("Sendung beendet.")

    def toggle_tx(self) -> None:
        self.stop_tx() if self._transmitting else self.start_tx()

    def status(self) -> None:
        snapshot = self.controller.snapshot()
        state = getattr(snapshot.state, "name", str(snapshot.state))
        tg = self.talkgroup if self.talkgroup is not None else "–"
        self._say(f"Netz DMR, Talkgroup {tg}, Zustand {state}, "
                  f"{'sendet' if self._transmitting else 'empfängt'}.")

    def close(self) -> None:
        try:
            if self._transmitting:
                self.stop_tx()
        finally:
            try:
                self.controller.disconnect(wait_timeout=5.0)
            except Exception:
                pass


def default_talkgroup(project_root: Path) -> int:
    from carendmr.config import ConfigError, load_config

    try:
        config = load_config(Path(project_root) / "config" / "config.json")
        return int(config["dmr"]["default_talkgroup"])
    except (ConfigError, KeyError, TypeError, ValueError):
        return 9990  # Papagei als sicherer Rückfall


HELP = "Enter = Senden ein/aus · Zahl = Talkgroup wählen · s = Status · q = Ende"


def run_box_operation(
    project_root: Path,
    *,
    talkgroup: int | None = None,
    reader: Callable[[], str] | None = None,
    say: Callable[[str], None] = print,
) -> int:
    """Konsolen-Betrieb. Rückgabe 0 = sauber beendet."""
    from carendmr.application.station_settings_service import StationSettingsService

    station = StationSettingsService(project_root)
    try:
        station.load()
    except Exception:
        say("Die DMR-Station ist noch nicht eingerichtet. "
            "Bitte zuerst in der Web-Verwaltung (python main.py --box-web) ausfüllen.")
        return 2

    try:
        operation = BoxOperation(project_root, say=say)
    except Exception as error:
        say(f"Funkkern konnte nicht gestartet werden: {error}")
        return 2

    target = int(talkgroup) if talkgroup else default_talkgroup(project_root)
    try:
        operation.connect(target)
    except Exception as error:
        say(f"Verbindung fehlgeschlagen: {error}")
        operation.close()
        return 2

    say(HELP)
    read = reader or (lambda: input("> "))
    try:
        while True:
            try:
                line = read().strip()
            except (EOFError, KeyboardInterrupt):
                break
            if line == "q":
                break
            try:
                if line == "":
                    operation.toggle_tx()
                elif line in ("s", "?"):
                    operation.status()
                elif line.isdigit():
                    operation.connect(int(line))
                else:
                    say(HELP)
            except Exception as error:  # nie wegen eines Bedienfehlers abstürzen
                say(f"Fehler: {error}")
    finally:
        operation.close()
        say("Betrieb beendet.")
    return 0
