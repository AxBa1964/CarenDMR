#!/bin/sh
# Zeichen zum Ausschalten des DigiFunkPortable (0.2.1.447). Wird von install_portable_service.sh
# nach /usr/lib/systemd/system-shutdown/carendmr-portable.shutdown kopiert (@REPO@ ersetzt).
#
#   konsole   – beim Programmende (portable_run.sh, Exit 42): Konsole vom Display lösen, damit
#               „Gerät fährt herunter“ stehen bleibt statt Abschaltmeldungen und Flackern.
#   poweroff  – von systemd-shutdown ganz am Ende aufgerufen, wenn alle Dateisysteme nur noch
#   halt        lesbar eingehängt sind: grünes Bild „Jetzt ausschalten“ und Doppelton.
#   reboot    – nichts tun.
# Kein Python: Die Dateien legt das Programm beim Start fertig ab (carendmr/portable/farewell.py).

DIR="@REPO@/config/ausschalten"

konsole_loesen() {
  for vt in /sys/class/vtconsole/vtcon*; do
    [ -r "$vt/name" ] || continue
    if grep -qi "frame buffer" "$vt/name" 2>/dev/null; then
      echo 0 > "$vt/bind" 2>/dev/null || true
    fi
  done
}

case "${1:-}" in
  konsole)
    konsole_loesen
    ;;
  poweroff|halt)
    konsole_loesen
    if [ -r "$DIR/geraet" ] && [ -r "$DIR/bild.fb" ]; then
      FB="$(cat "$DIR/geraet")"
      case "$FB" in
        /dev/fb[0-9]*) [ -w "$FB" ] && cat "$DIR/bild.fb" > "$FB" 2>/dev/null ;;
      esac
    fi
    if [ -r "$DIR/ton.wav" ] && command -v aplay >/dev/null 2>&1; then
      aplay -q -D plughw:CARD=Device "$DIR/ton.wav" 2>/dev/null || aplay -q "$DIR/ton.wav" 2>/dev/null
    fi
    ;;
esac
exit 0
