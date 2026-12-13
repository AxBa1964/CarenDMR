"""Name im Heimnetz (``digifunk.local``) nach einem WLAN-Wechsel wiederherstellen (0.2.1.340).

Den Namen ``<Gerätename>.local`` meldet am Pi der Dienst avahi. Beim Wechsel des WLANs
(Pi 13.12.2026: Minimaus24 → Handy-Hotspot → zurück) hielt avahi die eigene, noch
nachhallende Meldung für ein fremdes Gerät („Host name conflict, retrying with
digifunk-2“) und blieb bei ``digifunk-2.local`` – das Studio war unter
``digifunk.local`` nicht mehr erreichbar. ``sudo systemctl restart avahi-daemon`` half
(von Axel bestätigt).

Dieses Modul (Qt-frei) liest den gemeldeten Namen ohne besondere Rechte:

1. aus dem Prozesstitel ``avahi-daemon: running [digifunk-2.local]`` (``/proc``),
2. sonst über D-Bus (``gdbus``, ``org.freedesktop.Avahi.Server.GetHostNameFqdn``).

Weicht er vom Gerätenamen ab, wird avahi neu gestartet (``systemctl``, abgelehnt →
einmal ``sudo -n``, nie eine Kennwort-Abfrage). Höchstens ``MAX_RESTARTS`` Versuche je
Stunde: Heißt wirklich ein zweites Gerät ``digifunk``, hilft kein Neustart – dann bleibt
der Name, wie avahi ihn vergibt, und das Gerät zeigt ihn an.
"""
from __future__ import annotations

import re
import socket
import subprocess
import time
from pathlib import Path
from typing import Callable, Sequence

MAX_RESTARTS = 3               # je Stunde
RESTART_WINDOW = 3600.0
SETTLE_SECONDS = 4.0           # nach dem Neustart: avahi meldet sich neu an
COMMAND_TIMEOUT = 20
_RUNNING = re.compile(r"avahi-daemon: running \[([^\]]+)\]")
_FQDN = re.compile(r"'([^']+)'")
_DENIED = ("access denied", "not authorized", "interactive authentication", "permission denied")

CommandResult = tuple[int, str, str]
Runner = Callable[[Sequence[str]], CommandResult]


def _default_runner(args: Sequence[str]) -> CommandResult:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=COMMAND_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, "", str(error)
    return result.returncode, result.stdout, result.stderr


def name_from_proc(proc: Path = Path("/proc")) -> str:
    """Gemeldeter Name aus dem Prozesstitel von avahi („…: running [digifunk.local]“)."""
    try:
        entries = list(proc.iterdir())
    except OSError:
        return ""
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            text = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        found = _RUNNING.search(text)
        if found:
            return found.group(1).strip()
    return ""


def name_from_dbus(run: Runner) -> str:
    code, out, _err = run(["gdbus", "call", "--system", "--dest", "org.freedesktop.Avahi",
                           "--object-path", "/", "--method",
                           "org.freedesktop.Avahi.Server.GetHostNameFqdn"])
    if code != 0:
        return ""
    found = _FQDN.search(out)
    return found.group(1).strip() if found else ""


class MdnsGuard:
    """Prüft den gemeldeten Namen und startet avahi bei ``…-2.local`` neu."""

    def __init__(self, *, runner: Runner | None = None, hostname: Callable[[], str] | None = None,
                 proc: Path = Path("/proc"), clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._run = runner or _default_runner
        self._hostname = hostname or socket.gethostname
        self._proc = proc
        self._clock = clock
        self._sleep = sleep
        self._restarts: list[float] = []
        self.name = ""                 # zuletzt gemeldeter Name, "" = unbekannt (kein avahi)

    def expected(self) -> str:
        return f"{self._hostname().split('.')[0]}.local".lower()

    def current(self) -> str:
        name = name_from_proc(self._proc) or name_from_dbus(self._run)
        self.name = name
        return name

    def _restart(self) -> bool:
        args = ["systemctl", "restart", "avahi-daemon"]
        code, out, err = self._run(args)
        if code != 0 and any(word in (err or out).lower() for word in _DENIED):
            code, out, err = self._run(["sudo", "-n", *args])
        return code == 0

    def check(self) -> str:
        """Im Hintergrund aufrufen. Liefert "ok", "fixed", "conflict" oder "" (kein avahi)."""
        name = self.current()
        if not name:
            return ""
        if name.lower() == self.expected():
            return "ok"
        now = self._clock()
        self._restarts = [t for t in self._restarts if now - t < RESTART_WINDOW]
        if len(self._restarts) >= MAX_RESTARTS:
            return "conflict"
        self._restarts.append(now)
        if not self._restart():
            return "conflict"
        self._sleep(SETTLE_SECONDS)
        name = self.current()
        if not name:
            return ""
        return "fixed" if name.lower() == self.expected() else "conflict"
