#!/usr/bin/env bash
# Gerätebetrieb von DigiFunk einrichten oder entfernen (Konzept E11, Weg A1, 0.2.1.254).
#
# Nach dem Einschalten erscheint gleich DigiFunk, der Pi-Desktop ist nicht zu sehen.
# R1 + R6 zusammen 5 s halten (oder Strg+Alt+D) beendet DigiFunk und öffnet den Desktop.
#
# Aufruf als normaler Benutzer im Programmordner (sudo fragt einmal nach dem Kennwort):
#   bash packaging/digifunk_geraetebetrieb.sh einrichten   Sitzung „DigiFunk“ anlegen, einschalten
#   bash packaging/digifunk_geraetebetrieb.sh entfernen    zurück zur Pi-Sitzung (rpd-labwc)
#   bash packaging/digifunk_geraetebetrieb.sh status       nur anzeigen
#
# Systemdateien: /usr/local/bin/digifunk-session, /usr/share/wayland-sessions/digifunk.desktop,
# in /etc/lightdm/lightdm.conf nur die Zeile autologin-session (Sicherung daneben,
# lightdm.conf.digifunk-vorher). Ein- und ausschalten danach im Menü → System, ohne sudo.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
CONF=/etc/lightdm/lightdm.conf
BACKUP=/etc/lightdm/lightdm.conf.digifunk-vorher
SCRIPT=/usr/local/bin/digifunk-session
SESSION=/usr/share/wayland-sessions/digifunk.desktop
PI_SESSION=rpd-labwc

say() { printf '%s\n' "$*"; }
fail() { say "FEHLER: $*" >&2; exit 1; }
pyrun() { (cd "$ROOT" && "$PY" -c "$1"); }

current_session() {
    grep -E '^[[:space:]]*autologin-session[[:space:]]*=' "$CONF" 2>/dev/null | tail -n 1 | cut -d= -f2 | tr -d '[:space:]'
}

checks() {
    [ "$(id -u)" -ne 0 ] || fail "Bitte NICHT mit sudo starten, sondern als normaler Benutzer."
    [ -x "$PY" ] || fail "$PY fehlt – erst packaging/install_digifunk.sh ausführen."
    [ -f "$CONF" ] || fail "$CONF fehlt – erwartet wird Pi OS mit Desktop (lightdm)."
    [ -x /usr/bin/labwc-pi ] || fail "/usr/bin/labwc-pi fehlt – erwartet wird die Pi-Sitzung mit labwc."
}

status() {
    say "Programmordner:        $ROOT"
    say "Automatische Sitzung:  $(current_session || true)"
    [ -f "$SESSION" ] && say "Sitzung DigiFunk:      eingerichtet" || say "Sitzung DigiFunk:      fehlt"
    pyrun "from carendmr.digifunk.device_mode import DeviceMode; m = DeviceMode(); print('Gerätebetrieb:        ', 'ein' if m.enabled() else 'aus'); print('Autostart:            ', 'ein' if m.autostart.enabled() else 'aus')"
}

case "${1:-}" in
    einrichten)
        checks
        grep -qE '^[[:space:]]*autologin-user[[:space:]]*=' "$CONF" \
            || fail "Automatische Anmeldung ist aus. Erst einschalten: sudo raspi-config → System → Boot/Auto Login → Desktop Autologin."
        before="$(current_session || true)"
        [ -n "$before" ] || fail "In $CONF steht keine Zeile autologin-session=… – bitte melden, nichts geändert."
        say "== Sitzung „DigiFunk“ anlegen (sudo fragt evtl. nach dem Kennwort)"
        pyrun "from pathlib import Path; from carendmr.digifunk.device_mode import session_script; print(session_script(Path('$ROOT')), end='')" \
            | sudo tee "$SCRIPT" >/dev/null
        sudo chmod 755 "$SCRIPT"
        pyrun "from carendmr.digifunk.device_mode import session_desktop_entry; print(session_desktop_entry(), end='')" \
            | sudo tee "$SESSION" >/dev/null
        if [ "$before" != "digifunk" ] && [ ! -f "$BACKUP" ]; then
            sudo cp -p "$CONF" "$BACKUP"
            say "  Sicherung: $BACKUP"
        fi
        sudo sed -i -E 's/^([[:space:]]*autologin-session[[:space:]]*=).*/\1digifunk/' "$CONF"
        say "== Einschalten, Symbol auf den Desktop"
        pyrun "from carendmr.digifunk.device_mode import DeviceMode, install_icons; DeviceMode().enable(); [print('  Symbol:', p) for p in install_icons()]"
        say ""
        status
        say ""
        say "Fertig. Nach dem nächsten Neustart erscheint gleich DigiFunk."
        say "Zum Desktop: R1 + R6 zusammen 5 s halten. Aus: Menü → System → Gerätebetrieb."
        ;;
    entfernen)
        checks
        pyrun "from carendmr.digifunk.device_mode import DeviceMode; DeviceMode().disable()"
        back="$PI_SESSION"
        if [ -f "$BACKUP" ]; then
            saved="$(grep -E '^[[:space:]]*autologin-session[[:space:]]*=' "$BACKUP" | tail -n 1 | cut -d= -f2 | tr -d '[:space:]')"
            [ -n "$saved" ] && [ "$saved" != "digifunk" ] && back="$saved"
        fi
        say "== Automatische Anmeldung zurück auf „$back“ (sudo fragt evtl. nach dem Kennwort)"
        sudo sed -i -E "s/^([[:space:]]*autologin-session[[:space:]]*=).*/\\1$back/" "$CONF"
        sudo rm -f "$SESSION" "$SCRIPT"
        say ""
        status
        say ""
        say "Fertig. Nach dem nächsten Neustart startet wieder der Pi-Desktop, DigiFunk danach per Autostart."
        ;;
    status)
        status
        ;;
    *)
        sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
        exit 2
        ;;
esac
