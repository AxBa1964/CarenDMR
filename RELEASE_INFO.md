# CarenDMR 0.2.1.151

Box: WLAN-Onboarding Stufe 1 (Bausteine, noch nicht automatisch beim Boot).
Neue, von Hand startbare Kommandos auf der Box:

- python main.py --box-wifi-status  – zeigt den Netz-Status, ändert nichts.
- python main.py --box-wifi-hotspot – öffnet den Einrichtungs-Hotspot
  „CarenDMR-Setup" (nur wenn kein WLAN aktiv ist) und sagt die Anleitung an.
- python main.py --box-wifi-hotspot-stop – schließt den Hotspot wieder.

Alles über NetworkManager (nmcli). Gefahrlos testbar; es wird nichts automatisch
umgeschaltet.
