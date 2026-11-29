# CarenDMR 0.2.1.139

Logging und Verbindungs-Stabilität:

- Logdatei logs/box_keypad.log (rotierend) + Ausgabe ins journal
  (journalctl -u carendmr-box): Verbindungsversuche, Bereitschaft/Timeout, Fehler.
- Behoben: Boot-Wettlauf zwischen Start-Verbindung und Tasten-Verbinden
  (Verbindungen jetzt serialisiert). Eine fehlerhafte Aktion legt keine Taste
  mehr lahm.

Testen: git pull, Betrieb neu starten; Logs mit
  journalctl -u carendmr-box -f   bzw.   tail -f ~/CarenDMR/logs/box_keypad.log
