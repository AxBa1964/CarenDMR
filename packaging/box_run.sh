#!/usr/bin/env bash
# Startscript der CarenDMR-Box (vom systemd-Dienst aufgerufen).
# Startet die Box; wird sie über die Aus-Taste beendet (Exit-Code 42), kommt
# erst JETZT – also NACHDEM die Box beendet ist – der Abschalt-Ton, dann poweroff.
set -u

# Ins Repo-Verzeichnis wechseln (dieses Script liegt in packaging/).
cd "$(dirname "$0")/.." || exit 1

export CARENDMR_BOX_MANAGED=1
PY=".venv/bin/python"

"$PY" main.py --box-keypad
code=$?

if [ "$code" -eq 42 ]; then
  # Box ist sauber beendet → jetzt der hörbare Abschalt-Ton, dann herunterfahren.
  "$PY" main.py --box-shutdown-signal || true
  sync
  sudo systemctl poweroff
  exit 0
fi

# Jeder andere Exit (Absturz) → Code weitergeben, systemd startet neu.
exit "$code"
