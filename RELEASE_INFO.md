# CarenDMR 0.2.1.144

Box: Piper (natuerliche Stimme) wird jetzt robust ausgewaehlt. Das piper-Kommando
wird aus dem venv genommen (der Dienst startet ohne aktiviertes venv, also ist
piper nicht im PATH), und ein kurzer Selbsttest beim Start prueft, ob Piper mit
dem Modell wirklich WAV erzeugt. Klappt das nicht, spricht die Box mit espeak-ng
weiter (nie stumm) und schreibt den Grund ins Log. Die Meldung "Piper-Stimmmodell
nicht gefunden" nennt jetzt den geprueften Pfad.

Hinweis: Der Modellpfad steht in config/keypad.local.json am Pi und muss auf echte
Dateien zeigen (docs/CARENDMR_BOX_PI_EINRICHTUNG.md Abschnitt 8.3).
