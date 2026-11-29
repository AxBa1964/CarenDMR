# CarenDMR 0.2.1.127

Audio-Feinschliff für die Box:

- Web-Verwaltung: Empfangslautstärke als Schieberegler Stufe 1–10 (wie an der
  Box), Mikrofon-Lautstärke als dB-Schieber – mit Live-Anzeige.
- Der 440-Hz-Diagnose-Ton beim Zurückschalten auf Empfang ist weg (stumm).
- Doppelton „zurück auf Empfang" klarer, Empfang dabei kurz gedämpft.

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`;
Web-Verwaltung über carendmr-box.local:8080.
