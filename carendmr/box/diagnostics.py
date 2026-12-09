"""Diagnose-Angaben der Box für die Web-Verwaltung (0.2.1.310, Fernwartung).

Liest Laufzeit, Temperatur, Speicher, WLAN-Signal und die letzten Log-Zeilen.
Alle Quellen sind injizierbar (Pfade, Kommando-Runner), damit das ohne echten
Pi testbar ist. Was fehlt, erscheint als „unbekannt" – nie als Fehler.
"""
from __future__ import annotations

import shutil
from collections import deque
from pathlib import Path
from typing import Callable

from carendmr.version import __version__

Runner = Callable[[list[str]], str]

UNKNOWN = "unbekannt"
LOG_RELATIVE = Path("logs") / "box_keypad.log"
LOG_LINES = 80


def _read(path: Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def uptime_text(proc_uptime: Path = Path("/proc/uptime")) -> str:
    raw = _read(proc_uptime).split()
    try:
        seconds = int(float(raw[0]))
    except (IndexError, ValueError):
        return UNKNOWN
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days} Tg. {hours} Std. {minutes} Min."
    if hours:
        return f"{hours} Std. {minutes} Min."
    return f"{minutes} Min."


def temperature_text(zone: Path = Path("/sys/class/thermal/thermal_zone0/temp")) -> str:
    raw = _read(zone).strip()
    try:
        return f"{int(raw) / 1000:.1f} °C".replace(".", ",")
    except ValueError:
        return UNKNOWN


def memory_text(meminfo: Path = Path("/proc/meminfo")) -> str:
    values: dict[str, int] = {}
    for line in _read(meminfo).splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            values[key.strip()] = int(parts[0])
    total, free = values.get("MemTotal"), values.get("MemAvailable")
    if not total or free is None:
        return UNKNOWN
    return f"{free // 1024} MB frei von {total // 1024} MB"


def disk_text(path: Path) -> str:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return UNKNOWN
    gb = 1024 ** 3
    return f"{usage.free / gb:.1f} GB frei von {usage.total / gb:.1f} GB".replace(".", ",")


def wifi_text(run: Runner) -> str:
    """WLAN-Name mit Signalstärke aus ``nmcli`` (z. B. „Heimnetz, Signal 72 %")."""
    out = run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "device", "wifi"])
    for line in out.splitlines():
        # nmcli maskiert „:" im Netznamen als „\:".
        parts = line.replace("\\:", "\0").split(":")
        if len(parts) >= 3 and parts[0] == "yes":
            ssid = parts[1].replace("\0", ":")
            return f"{ssid}, Signal {parts[2]} %"
    return UNKNOWN


def ip_text(run: Runner) -> str:
    addresses = run(["hostname", "-I"]).split()
    return ", ".join(addresses) if addresses else UNKNOWN


def log_tail(project_root: Path, lines: int = LOG_LINES) -> str:
    path = Path(project_root) / LOG_RELATIVE
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            return "".join(deque(handle, maxlen=lines))
    except OSError:
        return ""


def log_file(project_root: Path) -> str:
    """Ganzes aktuelles Log zum Herunterladen (max. 1 MB, rotiert)."""
    return _read(Path(project_root) / LOG_RELATIVE)


def _default_runner(command: list[str]) -> str:
    from carendmr.box.keypad.status_info import _default_runner as run

    return run(command)


def collect(project_root: Path, *, runner: Runner | None = None,
            radio: tuple[str, str] | None = None,
            proc: Path = Path("/proc"),
            thermal: Path = Path("/sys/class/thermal/thermal_zone0/temp")) -> list[tuple[str, str]]:
    """Alle Diagnose-Zeilen (Bezeichnung, Wert) für die Web-Seite."""
    run = runner or _default_runner
    rows = [
        ("CarenDMR-Version", __version__),
        ("Laufzeit seit Start", uptime_text(Path(proc) / "uptime")),
        ("CPU-Temperatur", temperature_text(thermal)),
        ("Arbeitsspeicher", memory_text(Path(proc) / "meminfo")),
        ("Speicherkarte", disk_text(Path(project_root))),
        ("WLAN", wifi_text(run)),
        ("IP-Adressen", ip_text(run)),
    ]
    if radio is not None:
        state, message = radio
        rows.append(("Funk", state or UNKNOWN))
        if message:
            rows.append(("Letzte Funkmeldung", message))
    return rows
