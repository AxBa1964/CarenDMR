"""Systeminfo von DigiFunk (Qt-frei, Konzept E12, Wunsch 06.12.2026).

Sammelt die Angaben für die Seite Menü → System → Systeminfo. Jede Angabe
wird einzeln gelesen; was nicht lesbar ist (z. B. am PC statt am Pi), wird
als „unbekannt“ gezeigt, nie als Fehler. Dateipfade und Befehle lassen sich
für Tests ersetzen.
"""
from __future__ import annotations

import platform
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from carendmr.box.codec_benchmark import cpu_temperature_c
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.menu_services import host_name, ip_address

PROCESS_START = time.monotonic()
COMMAND_TIMEOUT = 2.0
WIFI_CACHE_SECONDS = 10.0   # nmcli nicht bei jedem Auffrischen (alle 2 s) aufrufen


def run_command(args: list[str]) -> str:
    """Befehl kurz ausführen, Ausgabe zurück; fehlt er oder klemmt er: ""."""
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=COMMAND_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def wifi_status(command: Callable[[list[str]], str] = run_command) -> str:
    """„HeimNetz (78 %)“ über NetworkManager, sonst SSID per ``iwgetid``, sonst ""."""
    output = command(["nmcli", "-t", "-f", "active,ssid,signal", "dev", "wifi"])
    for line in output.splitlines():
        # nmcli -t trennt mit „:“ und schützt „:“ im Namen als „\\:“.
        parts = line.replace("\\:", "\0").split(":")
        if len(parts) >= 3 and parts[0] == "yes":
            ssid = parts[1].replace("\0", ":")
            signal = parts[2]
            return f"{ssid} ({signal} %)" if signal.isdigit() else ssid
    return command(["iwgetid", "-r"])


def memory_text(meminfo: Path = Path("/proc/meminfo"), language: str = "de") -> str:
    """„612 MB frei von 8.048 MB“ (MemAvailable), sonst ""."""
    try:
        values = {}
        for line in meminfo.read_text(encoding="ascii").splitlines():
            name, _, rest = line.partition(":")
            values[name] = int(rest.split()[0])     # kB
        free, total = values["MemAvailable"] // 1024, values["MemTotal"] // 1024
    except (OSError, ValueError, KeyError, IndexError):
        return ""
    return tr("info.free_of", language, free=f"{_number(free, language)} MB",
              total=f"{_number(total, language)} MB")


def disk_text(path: Path, language: str = "de") -> str:
    """„21,4 GB frei von 29,1 GB“ für den Datenträger des Datenordners, sonst ""."""
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return ""
    gb = 1024 ** 3
    return tr("info.free_of", language, free=f"{_decimal(usage.free / gb, language)} GB",
              total=f"{_decimal(usage.total / gb, language)} GB")


def os_name(os_release: Path = Path("/etc/os-release")) -> str:
    try:
        for line in os_release.read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return f"{platform.system()} {platform.release()}".strip()


def device_model(model: Path = Path("/proc/device-tree/model")) -> str:
    try:
        return model.read_text(encoding="utf-8", errors="replace").strip("\0 \n")
    except OSError:
        return ""


def uptime_seconds(proc_uptime: Path = Path("/proc/uptime")) -> float | None:
    try:
        return float(proc_uptime.read_text(encoding="ascii").split()[0])
    except (OSError, ValueError, IndexError):
        return None


def format_duration(seconds: float | None, language: str = "de") -> str:
    """„2 Tg 3:05 h“ bzw. „3:05 h“ bzw. „12 min“."""
    if seconds is None:
        return ""
    minutes = int(seconds) // 60
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    day_word = "Tg" if language == "de" else "d"
    if days:
        return f"{days} {day_word} {hours}:{minutes:02d} h"
    if hours:
        return f"{hours}:{minutes:02d} h"
    return f"{minutes} min"


def qt_version() -> str:
    try:
        import PySide6
        from PySide6.QtCore import qVersion

        return f"PySide6 {PySide6.__version__} (Qt {qVersion()})"
    except Exception:
        return ""


def _number(value: int, language: str) -> str:
    text = f"{value:,}"
    return text.replace(",", ".") if language == "de" else text


def _decimal(value: float, language: str) -> str:
    text = f"{value:.1f}"
    return text.replace(".", ",") if language == "de" else text


@dataclass
class SystemInfo:
    """Liefert die Zeilen der Seite Systeminfo als (Bezeichnung, Wert)."""

    version: str
    data_dir: Path
    log_path: Path | None = None
    command: Callable[[list[str]], str] = run_command
    proc: Path = Path("/proc")
    os_release: Path = Path("/etc/os-release")
    thermal: Path = Path("/sys/class/thermal/thermal_zone0/temp")
    _wifi: tuple[float, str] | None = None

    def wifi(self) -> str:
        now = time.monotonic()
        if self._wifi is None or now - self._wifi[0] >= WIFI_CACHE_SECONDS:
            self._wifi = (now, wifi_status(self.command))
        return self._wifi[1]

    def rows(self, language: str = "de") -> list[tuple[str, str]]:
        unknown = tr("sys.unknown", language)
        temp = cpu_temperature_c(self.thermal)
        rows = [
            ("sys.version", self.version),
            ("sys.host", host_name()),
            ("sys.ip", ip_address()),
            ("info.wifi", self.wifi()),
            ("info.memory", memory_text(self.proc / "meminfo", language)),
            ("info.disk", disk_text(self.data_dir, language)),
            ("info.temperature", f"{_decimal(temp, language)} °C" if temp is not None else ""),
            ("info.uptime", format_duration(uptime_seconds(self.proc / "uptime"), language)),
            ("info.runtime", format_duration(time.monotonic() - PROCESS_START, language)),
            ("info.device", device_model(self.proc / "device-tree" / "model")),
            ("info.os", os_name(self.os_release)),
            ("info.python", platform.python_version()),
            ("info.qt", qt_version()),
            ("info.data_dir", str(self.data_dir)),
        ]
        if self.log_path is not None:
            rows.append(("sys.log", str(self.log_path)))
        return [(tr(key, language), value or unknown) for key, value in rows]
