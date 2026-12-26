#!/usr/bin/env bash
# Startscript des DigiFunkPortable (vom systemd-Dienst carendmr-portable aufgerufen, 0.2.1.418).
# Startet --portable. Menü „Ausschalten“ beendet das Programm mit Exit-Code 42 –
# dann Daten sichern und herunterfahren. Jeder andere Fehler-Exit: systemd startet neu.
set -u

cd "$(dirname "$0")/.." || exit 1

# Verwalteter Modus wie bei der Box: Das Programm fährt nicht selbst herunter, sondern
# beendet sich mit 42; das Herunterfahren übernimmt dieses Script.
export CARENDMR_BOX_MANAGED=1
PY=".venv/bin/python"

"$PY" main.py --portable
code=$?

# Zeitstempel im Journal (0.2.1.430): zeigt, wie lange Programm-Ende und Herunterfahren dauern
# (journalctl -b -1 -o short-precise).
echo "Programm beendet mit Code $code"

if [ "$code" -eq 42 ]; then
  echo "Herunterfahren beginnt"
  # 0.2.1.447: Konsole vom Display lösen – „Gerät fährt herunter“ bleibt stehen, kein Flackern.
  # Das Zeichen zum Ausschalten (grünes Bild + Doppelton) kommt erst ganz am Ende aus
  # /usr/lib/systemd/system-shutdown/, wenn die Karte nur noch lesbar eingehängt ist.
  sudo -n /usr/lib/systemd/system-shutdown/carendmr-portable.shutdown konsole 2>/dev/null || true
  sync
  sync
  sudo systemctl poweroff
  exit 0
fi

# Einstellungen → System (0.2.1.422): 43 = Programm neu starten (systemd startet den Dienst
# nach 5 s neu, weil der Exit-Code nicht 0 ist), 44 = Gerät neu starten.
if [ "$code" -eq 44 ]; then
  sync
  sudo -n systemctl reboot || exit 1
  exit 0
fi

exit "$code"
