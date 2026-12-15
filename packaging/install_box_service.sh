#!/usr/bin/env bash
# Richtet den Autostart der CarenDMR-Box ein (systemd-Dienst).
# Aufruf auf dem Pi:  sudo bash packaging/install_box_service.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Bitte mit sudo starten: sudo bash packaging/install_box_service.sh" >&2
  exit 1
fi

USER_NAME="${SUDO_USER:-$(id -un)}"
HOME_DIR="$(getent passwd "$USER_NAME" | cut -d: -f6)"
REPO="${HOME_DIR}/CarenDMR"
PYTHON="${REPO}/.venv/bin/python"
UNIT="/etc/systemd/system/carendmr-box.service"

if [ ! -x "$PYTHON" ]; then
  echo "Python-Umgebung nicht gefunden: $PYTHON" >&2
  echo "Erst einrichten (siehe docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md) und erneut versuchen." >&2
  exit 1
fi
if [ ! -f "${REPO}/main.py" ]; then
  echo "CarenDMR nicht gefunden unter: $REPO" >&2
  exit 1
fi

echo "Benutzer: $USER_NAME"
echo "Ordner:   $REPO"
echo "Python:   $PYTHON"

chmod +x "${REPO}/packaging/box_run.sh" 2>/dev/null || true

sed -e "s#@USER@#${USER_NAME}#g" \
    -e "s#@REPO@#${REPO}#g" \
    -e "s#@PYTHON@#${PYTHON}#g" \
    "${REPO}/packaging/carendmr-box.service" > "$UNIT"

systemctl daemon-reload
systemctl enable carendmr-box.service

# sudoers-Regel: Der Dienst läuft als "$USER_NAME" (nicht root) und braucht nmcli
# (WLAN-Onboarding: Hotspot, Verbinden) sowie systemctl (Neustart/Herunterfahren)
# OHNE Passwort – sonst scheitern diese Schritte im Hintergrund. Nur diese beiden
# Werkzeuge, validiert mit visudo. Dazu (0.2.1.190) das Löschen der WLAN-Datei
# auf der Boot-Partition – nur exakt diese zwei Befehle mit festen Pfaden, kein
# allgemeines rm (Pfade wie BOOT_WIFI_CANDIDATES in carendmr/box/wifi.py).
NMCLI="$(command -v nmcli || echo /usr/bin/nmcli)"
SYSTEMCTL="$(command -v systemctl || echo /usr/bin/systemctl)"
RM="/usr/bin/rm"
# Fernwartung (0.2.1.310): nur „tailscale up" und „tailscale down", ohne weitere Schalter.
TAILSCALE="$(command -v tailscale || echo /usr/bin/tailscale)"
SUDOERS="/etc/sudoers.d/carendmr-box"
SUDO_TMP="$(mktemp)"
cat > "$SUDO_TMP" <<EOF
# CarenDMR-Box (automatisch von install_box_service.sh erzeugt)
${USER_NAME} ALL=(root) NOPASSWD: ${NMCLI}, ${SYSTEMCTL}
${USER_NAME} ALL=(root) NOPASSWD: ${RM} -f -- /boot/firmware/carendmr-wlan.txt, ${RM} -f -- /boot/carendmr-wlan.txt
${USER_NAME} ALL=(root) NOPASSWD: ${TAILSCALE} up, ${TAILSCALE} down
EOF
if visudo -cf "$SUDO_TMP" >/dev/null 2>&1; then
  install -m 0440 -o root -g root "$SUDO_TMP" "$SUDOERS"
  echo "sudoers-Regel installiert: $SUDOERS (nmcli, systemctl, tailscale up/down, Löschen der WLAN-Datei ohne Passwort)"
else
  echo "WARNUNG: sudoers-Regel war ungueltig und wurde NICHT installiert." >&2
fi
rm -f "$SUDO_TMP"

echo
echo "Fertig. Der Dienst startet beim nächsten Booten automatisch."
echo "Jetzt sofort starten:   sudo systemctl start carendmr-box"
echo "Status ansehen:         systemctl status carendmr-box"
echo "Laufende Ausgaben:      journalctl -u carendmr-box -f"
echo "Autostart abschalten:   sudo systemctl disable carendmr-box"
echo
echo "Hinweis: Nicht gleichzeitig von Hand 'python main.py --box-keypad' starten,"
echo "solange der Dienst läuft (die Soundkarte/der Dienst wären doppelt belegt)."
