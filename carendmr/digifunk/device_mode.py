"""Gerätebetrieb ohne sichtbaren Pi-Desktop (Konzept E11, Weg A1, Qt-frei, 0.2.1.254).

Befund Pi 06.12.2026: lightdm meldet automatisch an (Sitzung ``rpd-labwc``), deren
Startskript ``/usr/bin/labwc-pi`` endet mit ``exec /usr/bin/labwc -m``. Mit ``-m``
ergänzen Dateien in ``~/.config/labwc`` die des Systems nur – Leiste und Desktop aus
``/etc/xdg/labwc/autostart`` starten immer. Deshalb eine eigene Sitzung „DigiFunk“:

- ``/usr/local/bin/digifunk-session`` (``session_script``) macht dasselbe wie
  ``labwc-pi``, gibt labwc aber statt ``/etc/xdg`` einen eigenen Ordner mit
  Verweisen auf alle Systemdateien außer ``autostart``. Dessen ``autostart`` startet
  nur ``kanshi`` (Bildschirm) und ``packaging/digifunk_kiosk.sh``.
- ``digifunk_kiosk.sh`` startet DigiFunk; endet es (Tastengriff R1 + R6, Beenden,
  Absturz), startet es den Pi-Desktop aus der Systemdatei – der Bildschirm bleibt
  nie leer.
- Ein- und ausgeschaltet wird nur über eine Datei im Benutzerordner
  (``flag_path``). Ist sie nicht da oder fehlt etwas, startet die Sitzung einfach
  ``/usr/bin/labwc-pi`` – den normalen Desktop. Der Schalter im Menü braucht so
  kein sudo; sudo nur einmal beim Einrichten (``packaging/digifunk_geraetebetrieb.sh``).

Gerätebetrieb und Autostart nach der Desktop-Anmeldung schließen sich aus: sonst
würde DigiFunk nach dem Wechsel zum Desktop sofort wieder starten.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from carendmr.digifunk.autostart import Autostart, _quote, program_root

SESSION_NAME = "digifunk"
SESSION_FILE = Path("/usr/share/wayland-sessions/digifunk.desktop")
SESSION_SCRIPT = Path("/usr/local/bin/digifunk-session")
LIGHTDM_CONF = Path("/etc/lightdm/lightdm.conf")
PI_SESSION_SCRIPT = "/usr/bin/labwc-pi"
SYSTEM_LABWC = "/etc/xdg/labwc"
FLAG_NAME = "geraetebetrieb"
ICON_FILE = "digifunk.desktop"
MARKER = "X-CarenDMR-DigiFunk=true"


class DeviceModeError(RuntimeError):
    """Gerätebetrieb nicht möglich (Klartext für die Oberfläche)."""


def _home(environ=None) -> Path:
    env = os.environ if environ is None else environ
    return Path(env.get("HOME") or Path.home())


def config_home(environ=None) -> Path:
    env = os.environ if environ is None else environ
    return Path(env.get("XDG_CONFIG_HOME") or _home(environ) / ".config")


def flag_path(environ=None) -> Path:
    return config_home(environ) / "digifunk" / FLAG_NAME


# ------------------------------------------------------------- Sitzung
def session_script(root: Path) -> str:
    """Inhalt von ``/usr/local/bin/digifunk-session`` (Programmordner fest eingetragen)."""
    root_text = str(root).replace("'", "'\\''")
    return f"""#!/bin/sh
# DigiFunk-Sitzung (CarenDMR, Konzept E11) – eingerichtet mit
#   bash packaging/digifunk_geraetebetrieb.sh einrichten
# Wie {PI_SESSION_SCRIPT}, aber ohne Leiste und Desktop: es startet nur DigiFunk.
# Gerätebetrieb aus oder etwas fehlt: normaler Pi-Desktop.
DIGIFUNK_ROOT='{root_text}'
FLAG="${{XDG_CONFIG_HOME:-$HOME/.config}}/digifunk/{FLAG_NAME}"
KIOSK="$DIGIFUNK_ROOT/packaging/digifunk_kiosk.sh"
if [ ! -f "$FLAG" ] || [ ! -f "$KIOSK" ] || [ ! -x "$DIGIFUNK_ROOT/.venv/bin/python" ] \\
        || [ ! -f {SYSTEM_LABWC}/autostart ] || [ ! -x /usr/bin/labwc ]; then
    exec {PI_SESSION_SCRIPT} "$@"
fi

# --- wie {PI_SESSION_SCRIPT} (Stand Pi OS 13, 06.12.2026)
[ -f /usr/bin/setup_env ] && . /usr/bin/setup_env
if [ -f "$HOME/.config/gtk-3.0/gtk.css" ] ; then
  rm "$HOME/.config/gtk-3.0/gtk.css"
  sync
fi
if [ ! -f "$HOME/.config/kanshi/config" ] ; then
  mkdir -p "$HOME/.config/kanshi"
  touch "$HOME/.config/kanshi/config"
fi
if command -v raspi-config >/dev/null 2>&1 && raspi-config nonint is_pi ; then
    export WLR_DRM_FORCE_LIBLIFTOFF=1
    if ! raspi-config nonint gpu_has_mmu ; then
        export WLR_RENDERER=pixman
    fi
fi

# --- eigener Systemordner für labwc: alles aus {SYSTEM_LABWC} außer autostart
BASE="${{XDG_RUNTIME_DIR:-$HOME/.cache}}/digifunk-xdg"
rm -rf "$BASE/labwc"
mkdir -p "$BASE/labwc"
for f in {SYSTEM_LABWC}/*; do
    name="${{f##*/}}"
    [ "$name" = autostart ] || ln -s "$f" "$BASE/labwc/$name"
done
cat > "$BASE/labwc/autostart" <<'EOF'
# DigiFunk-Sitzung: Umgebung für alle Programme wiederherstellen
if [ -n "$DIGIFUNK_XDG_CONFIG_DIRS" ]; then
    export XDG_CONFIG_DIRS="$DIGIFUNK_XDG_CONFIG_DIRS"
else
    unset XDG_CONFIG_DIRS
fi
grep kanshi {SYSTEM_LABWC}/autostart | sh
sh "$DIGIFUNK_KIOSK" &
EOF
export DIGIFUNK_KIOSK="$KIOSK"
export DIGIFUNK_XDG_CONFIG_DIRS="${{XDG_CONFIG_DIRS:-}}"
export XDG_CONFIG_DIRS="$BASE"
exec /usr/bin/labwc -m "$@"
"""


def session_desktop_entry() -> str:
    """Inhalt von ``/usr/share/wayland-sessions/digifunk.desktop``."""
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=DigiFunk",
        "Comment=DigiFunk ohne Pi-Desktop (CarenDMR, Gerätebetrieb)",
        f"Exec={SESSION_SCRIPT}",
        MARKER,
        "",
    ])


def autologin_session(text: str) -> str:
    """Wert von ``autologin-session=`` (nicht auskommentiert) aus lightdm.conf, sonst ""."""
    found = ""
    for line in text.splitlines():
        match = re.match(r"\s*autologin-session\s*=\s*(\S*)\s*$", line)
        if match:
            found = match.group(1)
    return found


# ------------------------------------------------------- Desktop-Symbol
def desktop_dir(environ=None) -> Path:
    """Desktop-Ordner laut ``user-dirs.dirs`` (z. B. ~/Desktop oder ~/Schreibtisch)."""
    home = _home(environ)
    try:
        text = (config_home(environ) / "user-dirs.dirs").read_text(encoding="utf-8")
    except OSError:
        text = ""
    match = re.search(r'^XDG_DESKTOP_DIR="([^"]+)"', text, re.MULTILINE)
    if match:
        value = match.group(1).replace("$HOME", str(home))
        if value.startswith("/") and Path(value) != home:
            return Path(value)
    return home / "Desktop"


def applications_dir(environ=None) -> Path:
    env = os.environ if environ is None else environ
    return Path(env.get("XDG_DATA_HOME") or _home(environ) / ".local" / "share") / "applications"


def icon_entry(python: str, root: Path) -> str:
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=DigiFunk",
        "Comment=DigiFunk starten (CarenDMR)",
        f"Exec={_quote(python)} {_quote(str(root / 'main.py'))} --digifunk",
        f"Path={root}",
        f"Icon={root / 'carendmr' / 'digifunk' / 'icons' / 'digifunk.svg'}",
        "Terminal=false",
        "Categories=AudioVideo;HamRadio;",
        MARKER,
        "",
    ])


def install_icons(*, environ=None, python: str | None = None, root: Path | None = None) -> list[Path]:
    """Symbol auf den Desktop und ins Pi-Menü legen (fremde Dateien gleichen Namens bleiben)."""
    root = Path(root) if root is not None else program_root()
    text = icon_entry(python or sys.executable, root)
    written: list[Path] = []
    for folder in (desktop_dir(environ), applications_dir(environ)):
        path = folder / ICON_FILE
        if path.exists():
            try:
                if MARKER not in path.read_text(encoding="utf-8"):
                    continue
            except OSError:
                continue
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)          # Starter auf dem Desktop müssen ausführbar sein
        written.append(path)
    return written


# ---------------------------------------------------------- Schalter
class DeviceMode:
    def __init__(self, *, environ=None, platform: str | None = None, autostart: Autostart | None = None,
                 session_file: Path = SESSION_FILE, lightdm_conf: Path = LIGHTDM_CONF) -> None:
        self.flag = flag_path(environ)
        self.platform = platform or sys.platform
        self.autostart = autostart or Autostart(environ=environ)
        self.session_file = Path(session_file)
        self.lightdm_conf = Path(lightdm_conf)

    @property
    def supported(self) -> bool:
        return self.platform.startswith("linux")

    def installed(self) -> bool:
        """Sitzung „DigiFunk“ eingerichtet und für die automatische Anmeldung gewählt."""
        try:
            conf = self.lightdm_conf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        return self.session_file.is_file() and autologin_session(conf) == SESSION_NAME

    def enabled(self) -> bool:
        return self.flag.is_file()

    def enable(self) -> None:
        if not self.supported:
            raise DeviceModeError("Den Gerätebetrieb gibt es nur am Raspberry Pi.")
        if not self.installed():
            raise DeviceModeError("Erst einmal einrichten: bash packaging/digifunk_geraetebetrieb.sh "
                                  "einrichten (Pi-Anleitung, Abschnitt 17).")
        self.flag.parent.mkdir(parents=True, exist_ok=True)
        self.flag.write_text("ein\n", encoding="utf-8")
        if self.autostart.enabled():
            self.autostart.disable()      # sonst startet DigiFunk nach dem Desktop-Wechsel neu

    def disable(self, *, restore_autostart: bool = True) -> None:
        try:
            self.flag.unlink()
        except FileNotFoundError:
            pass
        if restore_autostart and self.autostart.supported:
            self.autostart.enable()       # normaler Desktop: DigiFunk wie bisher nach der Anmeldung

    def set_enabled(self, enabled: bool) -> bool:
        if enabled:
            self.enable()
        else:
            self.disable()
        return self.enabled()
