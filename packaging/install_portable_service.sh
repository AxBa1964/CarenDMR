#!/usr/bin/env bash
# Richtet den Autostart des DigiFunkPortable ein (systemd-Dienst carendmr-portable, 0.2.1.418).
# Aufruf auf dem Zero:  sudo bash packaging/install_portable_service.sh
# Box und DigiFunk bleiben unberührt (eigene Dienste).
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Bitte mit sudo starten: sudo bash packaging/install_portable_service.sh" >&2
  exit 1
fi

USER_NAME="${SUDO_USER:-$(id -un)}"
HOME_DIR="$(getent passwd "$USER_NAME" | cut -d: -f6)"
REPO="${HOME_DIR}/CarenDMR"
PYTHON="${REPO}/.venv/bin/python"
UNIT="/etc/systemd/system/carendmr-portable.service"

if [ ! -x "$PYTHON" ]; then
  echo "Python-Umgebung nicht gefunden: $PYTHON" >&2
  echo "Erst einrichten (docs/portable/software/PORTABLE_EINRICHTUNG.md) und erneut versuchen." >&2
  exit 1
fi
if [ ! -f "${REPO}/main.py" ]; then
  echo "CarenDMR nicht gefunden unter: $REPO" >&2
  exit 1
fi
if systemctl is-enabled carendmr-box.service >/dev/null 2>&1; then
  echo "Hinweis: carendmr-box ist hier auch eingeschaltet. Beide zusammen belegen dieselbe Soundkarte." >&2
  echo "Abschalten mit: sudo systemctl disable --now carendmr-box" >&2
fi

echo "Benutzer: $USER_NAME"
echo "Ordner:   $REPO"

chmod +x "${REPO}/packaging/portable_run.sh" 2>/dev/null || true

sed -e "s#@USER@#${USER_NAME}#g" \
    -e "s#@REPO@#${REPO}#g" \
    "${REPO}/packaging/carendmr-portable.service" > "$UNIT"

systemctl daemon-reload
systemctl enable carendmr-portable.service

# Herunterfahren aus dem Dienst („Stumm“ 3 s): nur „systemctl poweroff“ ohne Passwort.
SYSTEMCTL="$(command -v systemctl || echo /usr/bin/systemctl)"
SUDOERS="/etc/sudoers.d/carendmr-portable"
# Zeichen zum Ausschalten (0.2.1.447): Skript läuft ganz am Ende (Karte nur noch lesbar) und
# beim Programmende („konsole“: Konsole vom Display lösen).
HOOK="/usr/lib/systemd/system-shutdown/carendmr-portable.shutdown"
mkdir -p "$(dirname "$HOOK")"
sed -e "s#@REPO@#${REPO}#g" "${REPO}/packaging/portable_ausschalten.sh" > "$HOOK"
chown root:root "$HOOK"
chmod 0755 "$HOOK"
echo "Zeichen zum Ausschalten installiert: $HOOK"
# WLAN-Seiten (0.2.1.423): nmcli ohne Kennwort, falls polkit es dem Dienst verweigert.
NMCLI="$(command -v nmcli || echo /usr/bin/nmcli)"
SUDO_TMP="$(mktemp)"
cat > "$SUDO_TMP" <<SUDO
# DigiFunkPortable (automatisch von install_portable_service.sh erzeugt)
${USER_NAME} ALL=(root) NOPASSWD: ${SYSTEMCTL} poweroff
${USER_NAME} ALL=(root) NOPASSWD: ${SYSTEMCTL} reboot
${USER_NAME} ALL=(root) NOPASSWD: ${NMCLI}
${USER_NAME} ALL=(root) NOPASSWD: ${HOOK} konsole
SUDO
if visudo -cf "$SUDO_TMP" >/dev/null 2>&1; then
  install -m 0440 -o root -g root "$SUDO_TMP" "$SUDOERS"
  echo "sudoers-Regel installiert: $SUDOERS (systemctl poweroff/reboot, nmcli und Konsole lösen ohne Passwort)"
else
  echo "WARNUNG: sudoers-Regel war ungültig und wurde NICHT installiert." >&2
fi
rm -f "$SUDO_TMP"

echo
echo "Fertig. Der Dienst startet beim nächsten Einschalten automatisch."
echo "Jetzt sofort starten:   sudo systemctl start carendmr-portable"
echo "Anhalten:               sudo systemctl stop carendmr-portable"
echo "Status:                 systemctl status carendmr-portable"
echo "Laufende Ausgaben:      journalctl -u carendmr-portable -f"
echo "Autostart abschalten:   sudo systemctl disable --now carendmr-portable"
echo
echo "Vor --portable-tasten-test, --portable-touch-test oder --portable von Hand den Dienst anhalten."
