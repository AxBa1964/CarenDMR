#!/usr/bin/env bash
# Startscript des DigiFunkPortable (vom systemd-Dienst carendmr-portable aufgerufen, 0.2.1.418).
# Startet --portable. „Stumm“ 3 s halten beendet das Programm mit Exit-Code 42 –
# dann Daten sichern und herunterfahren. Jeder andere Fehler-Exit: systemd startet neu.
set -u

cd "$(dirname "$0")/.." || exit 1

# Verwalteter Modus wie bei der Box: Das Programm fährt nicht selbst herunter, sondern
# beendet sich mit 42; das Herunterfahren übernimmt dieses Script.
export CARENDMR_BOX_MANAGED=1
PY=".venv/bin/python"

"$PY" main.py --portable
code=$?

if [ "$code" -eq 42 ]; then
  sync
  sync
  sudo systemctl poweroff
  exit 0
fi

exit "$code"
