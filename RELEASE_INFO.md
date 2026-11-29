# CarenDMR 0.2.1.124

PTT im Tastenbetrieb: kurzer „jetzt sprechen"-Piep.

Beim Drücken von PTT ertönt ein kurzer Piep als Signal, ab wann man sprechen
kann – und zwar bevor das Mikrofon geöffnet wird, damit er nicht mitgesendet
wird. Zusätzlich die Vibration als taktile Bestätigung. Nicht sendebereit →
kein Piep, sondern „Noch nicht verbunden.".

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`.
