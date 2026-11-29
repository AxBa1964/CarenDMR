# CarenDMR 0.2.1.119

Behoben: Beim Tastenbetrieb (`--box-keypad`) ließ sich die Sprachansage nicht
abspielen (ALSA-Fehler „AlsaOpen failed"), weil espeak-ng/Piper eine andere
Abtastrate liefern als die USB-Soundkarte unterstützt. Ansagen und Quittungston
werden jetzt vor der Ausgabe auf die Geräterate umgerechnet.

Testen auf dem Pi: `git pull`, dann `.venv/bin/python main.py --box-keypad`.
