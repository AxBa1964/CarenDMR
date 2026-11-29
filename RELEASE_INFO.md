# CarenDMR 0.2.1.126

Web-Verwaltung ohne Konsolen-Wechsel starten.

- Großer Kreis dreimal kurz (klack-klack-klack) startet die Web-Verwaltung aus dem
  laufenden Tastenbetrieb heraus; die Box sagt die Adresse an. Funk und Verwaltung
  laufen gleichzeitig (dank dmix) – die Box muss nicht beendet werden.
- Favoriten-Änderungen aus der Web-Verwaltung wirken sofort (Live-Nachladen).
- Zum Zurücksetzen auf den normalen Betrieb in der Web-Verwaltung unter „System"
  neu starten (sauberer Dienst-Neustart kommt mit dem Autostart).

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`.
