"""Autostart von DigiFunk nach der Anmeldung am Pi-Desktop (Qt-frei).

Weg: Freedesktop-Autostart, Datei ``~/.config/autostart/digifunk.desktop``
(bzw. ``$XDG_CONFIG_HOME/autostart``). Diese Datei ändert keine Datei des
Desktops selbst; Ausschalten löscht nur sie. Ob die Desktop-Oberfläche des Pi
(Raspberry Pi OS mit Desktop) sie ausführt, wird am Pi geprüft (0.2.1.223).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

DESKTOP_FILE = "digifunk.desktop"
MARKER = "X-CarenDMR-DigiFunk=true"


class AutostartError(RuntimeError):
    """Autostart nicht möglich (Klartext für die Oberfläche)."""


def autostart_dir(environ=None) -> Path:
    env = os.environ if environ is None else environ
    base = env.get("XDG_CONFIG_HOME") or str(Path(env.get("HOME") or Path.home()) / ".config")
    return Path(base) / "autostart"


def autostart_path(environ=None) -> Path:
    return autostart_dir(environ) / DESKTOP_FILE


def _quote(value: str) -> str:
    """Exec-Argument nach Desktop-Entry-Spezifikation in Anführungszeichen."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'


def program_root() -> Path:
    """Programmordner mit ``main.py`` (Quellcode-Start)."""
    return Path(__file__).resolve().parents[2]


def desktop_entry(python: str, main_py: Path, workdir: Path) -> str:
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=DigiFunk",
        "Comment=DigiFunk nach der Anmeldung starten (CarenDMR)",
        f"Exec={_quote(python)} {_quote(str(main_py))} --digifunk",
        f"Path={workdir}",
        "Terminal=false",
        "X-GNOME-Autostart-enabled=true",
        MARKER,
        "",
    ])


class Autostart:
    def __init__(self, *, environ=None, python: str | None = None, root: Path | None = None,
                 platform: str | None = None) -> None:
        self.path = autostart_path(environ)
        self.root = Path(root) if root is not None else program_root()
        self.python = python or sys.executable
        self.platform = platform or sys.platform

    @property
    def supported(self) -> bool:
        return self.platform.startswith("linux")

    def enabled(self) -> bool:
        try:
            return MARKER in self.path.read_text(encoding="utf-8")
        except OSError:
            return False

    def enable(self) -> Path:
        if not self.supported:
            raise AutostartError("Autostart gibt es nur am Raspberry Pi (Linux).")
        main_py = self.root / "main.py"
        if not main_py.is_file():
            raise AutostartError(f"main.py nicht gefunden: {main_py}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(desktop_entry(self.python, main_py, self.root), encoding="utf-8")
        tmp.replace(self.path)
        return self.path

    def disable(self) -> None:
        """Löscht nur die eigene Datei, nie eine fremde gleichen Namens."""
        if self.path.is_file() and not self.enabled():
            raise AutostartError(f"{self.path} stammt nicht von DigiFunk – bitte von Hand prüfen.")
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass

    def set_enabled(self, enabled: bool) -> bool:
        if enabled:
            self.enable()
        else:
            self.disable()
        return self.enabled()
