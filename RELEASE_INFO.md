# CarenDMR 0.2.1.120

Tastenbetrieb der Box: Ansage und Empfang teilen sich die Soundkarte.

Der Empfang hält die USB-Soundkarte offen; ALSA lässt pro Karte nur ein Programm
gleichzeitig, darum konnte die Ansage nicht spielen, sobald die Box verbunden war.
`--box-keypad` nutzt jetzt das ALSA-Standardgerät, sodass eine dmix-Konfiguration
Ansage, Empfang und Senden mischt.

Einrichtung auf dem Pi: `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 8.4
(`/etc/asound.conf` mit dmix, dann in der Web-Verwaltung „default" als Lautsprecher
und Mikrofon wählen). Danach `git pull` und `.venv/bin/python main.py --box-keypad`.
