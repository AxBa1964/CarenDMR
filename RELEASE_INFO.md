# CarenDMR 0.2.1.125

Tastenbetrieb der Box – anpassbar und bedienerfreundlicher:

- Doppelton „zurück auf Empfang" nach dem Loslassen von PTT (Einzel-Piep beim
  Senden, Doppelton beim Zurückschalten).
- Lautstärke in Stufen 1–10 statt krummer Prozente („Lautstärke 5.").
- Talkgroup-Ansage wählbar: Name und Nummer, nur Nummer oder nur Name.
- Einstellbar in `config/keypad.local.json` (Abschnitt „bedienung"); eine
  Bedien-Seite in der Web-Verwaltung folgt.

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`.
