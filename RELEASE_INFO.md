# CarenDMR 0.2.1.129

Behoben: Beim allerersten Senden nach dem Start verschluckte der Papagei den
Anfang der Aussendung (der zweite Durchgang war vollständig). Der Mikrofon-Eingang
braucht beim ersten Öffnen länger (ALSA/dmix-Kaltstart). Die Box wärmt ihn jetzt
beim Start einmal kurz auf, sodass der erste PTT sofort sauber aufnimmt.

Testen: auf dem Pi `git pull`, dann `.venv/bin/python main.py --box-keypad`;
am Papagei (Platz mit 9990) gleich beim ersten Durchgang sprechen.
