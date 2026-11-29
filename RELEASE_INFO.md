# CarenDMR 0.2.1.121

Tastenbetrieb der Box: Ansagen sauber synchronisiert.

- Beim Senden (PTT) keine Sprachansage mehr (wurde sonst vom Mikrofon mit
  aufgenommen und mitgesendet). Rückmeldung bei PTT-Start und -Ende per Vibration.
- Während einer Ansage wird der Empfang kurz stummgeschaltet (Ducking), damit die
  Ansage klar zu hören ist; danach wieder aufgemacht.

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`.
