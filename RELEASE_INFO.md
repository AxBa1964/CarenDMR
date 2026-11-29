# CarenDMR 0.2.1.123

Tastenbetrieb der Box: Verbinden wird jetzt zurückgemeldet.

- Beim Wählen eines Favoriten/Hotlist-Platzes sagt die Box „… verbinde." und nach
  ein, zwei Sekunden „Bereit.". Erst bei „Bereit." kann gesendet werden.
- Schon auf der gewählten Talkgroup verbunden → sofort „… bereit." (kein unnötiges
  Neu-Verbinden mehr).
- PTT-Vibration nur, wenn wirklich gesendet wird; sonst Ansage „Noch nicht verbunden.".

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`.
