# CarenDMR 0.2.1.122

Tastenbetrieb der Box: Ansagen aufgeräumt.

- Beim Verbinden keine lange, überlagernde Funkkern-Ansage mehr. Die Box sagt
  kurz selbst Bescheid: „Platz 1, Papagei." und danach „Bereit.".
- Beim PTT ohne Verbindung keine Konsolen-Altlast („mit s prüfen, Enter") mehr,
  sondern „Noch nicht verbunden.".
- Favoriten werden nur mit Namen angesagt (nicht mehr „(9990)" mitgelesen).

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`.
