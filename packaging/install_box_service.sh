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
  echo "Erst einrichten (siehe docs/CARENDMR_BOX_PI_EINRICHTUNG.md) und erneut versuchen." >&2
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

echo
echo "Fertig. Der Dienst startet beim nächsten Booten automatisch."
echo "Jetzt sofort starten:   sudo systemctl start carendmr-box"
echo "Status ansehen:         systemctl status carendmr-box"
echo "Laufende Ausgaben:      journalctl -u carendmr-box -f"
echo "Autostart abschalten:   sudo systemctl disable carendmr-box"
echo
echo "Hinweis: Nicht gleichzeitig von Hand 'python main.py --box-keypad' starten,"
echo "solange der Dienst läuft (die Soundkarte/der Dienst wären doppelt belegt)."
