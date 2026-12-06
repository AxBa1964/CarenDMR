#!/bin/sh
# DigiFunk in der DigiFunk-Sitzung starten (Gerätebetrieb, Konzept E11, 0.2.1.254).
# Wird von der Sitzung „DigiFunk“ gestartet (/usr/local/bin/digifunk-session), nicht von Hand.
# Endet DigiFunk – Tastengriff R1 + R6, „Programm beenden“ oder Absturz –, startet
# danach der normale Pi-Desktop (Leiste, Desktop) aus /etc/xdg/labwc/autostart.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$ROOT/logs/digifunk-sitzung.log"
mkdir -p "$ROOT/logs"
stamp() { date '+%Y-%m-%d %H:%M:%S'; }

echo "$(stamp) DigiFunk-Sitzung: DigiFunk startet" >> "$LOG"
cd "$ROOT" && "$ROOT/.venv/bin/python" "$ROOT/main.py" --digifunk >> "$LOG" 2>&1
code=$?
echo "$(stamp) DigiFunk beendet (Code $code) – Pi-Desktop startet" >> "$LOG"
grep -v kanshi /etc/xdg/labwc/autostart | sh >> "$LOG" 2>&1
