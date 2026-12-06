"""Neustart und Herunterfahren für DigiFunk (Qt-frei, 0.2.1.253).

Befund Pi 06.12.2026: Neustart/Herunterfahren im Menü taten nichts. Die Box-Fassung
(``carendmr/box/system_control.py``, unverändert) startet ``sudo systemctl …`` im
Hintergrund und meldet sofort Erfolg; verlangt ``sudo`` ein Kennwort, scheitert der
Befehl unbemerkt.

DigiFunk läuft in der Desktop-Sitzung. Deshalb zuerst ``systemctl reboot``/``poweroff``
ohne sudo (systemd-logind entscheidet über polkit, ob die angemeldete Sitzung das
darf), danach ``sudo -n`` (nie eine Kennwort-Abfrage). Jeder Versuch wird abgewartet
und ins Protokoll geschrieben; scheitern beide, sagt die Meldung warum.
"""
from __future__ import annotations

import logging
import subprocess
import sys
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

TIMEOUT_SECONDS = 20


class PowerError(RuntimeError):
    """Neustart/Herunterfahren nicht möglich (Klartext für die Oberfläche)."""


Runner = Callable[[list[str]], tuple[int, str]]


def _run(command: list[str]) -> tuple[int, str]:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS,
                              stdin=subprocess.DEVNULL)
    except FileNotFoundError as error:
        return 127, str(error)
    except subprocess.TimeoutExpired:
        return 124, "keine Antwort (Zeitüberschreitung)"
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)
    return done.returncode, (done.stderr or done.stdout or "").strip()


def attempts(verb: str) -> list[list[str]]:
    return [["systemctl", verb], ["sudo", "-n", "systemctl", verb]]


def power(verb: str, what: str, *, runner: Runner | None = None, platform: str | None = None) -> str:
    platform = platform or sys.platform
    if not platform.startswith("linux"):
        raise PowerError(f"{what} ist nur am Raspberry Pi möglich, nicht auf diesem Rechner.")
    runner = runner or _run
    errors: list[str] = []
    for command in attempts(verb):
        code, text = runner(command)
        _log.info("%s: %s → %s %s", what, " ".join(command), code, text)
        if code == 0:
            return f"{what} wird ausgeführt."
        errors.append(text or f"Fehler {code}")
    raise PowerError(f"{what} nicht möglich: {errors[-1]} (ohne sudo: {errors[0]}). "
                     "Siehe Pi-Anleitung, Abschnitt 16.")


def reboot(*, runner: Runner | None = None, platform: str | None = None) -> str:
    return power("reboot", "Neustart", runner=runner, platform=platform)


def shutdown(*, runner: Runner | None = None, platform: str | None = None) -> str:
    return power("poweroff", "Herunterfahren", runner=runner, platform=platform)
