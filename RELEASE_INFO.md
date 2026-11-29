# CarenDMR 0.2.1.118

GPIO-Tastensteuerung der Box, Schritt 2 – jetzt auf dem Pi testbar:

- Sprachansagen (`Announcer`), unterbrechbar, mit Quittungston und Vibration.
  Stimme: Piper (natürlich), espeak-ng als automatischer Rückfall – die Box
  fällt nie stumm aus.
- Echte Aktionen: Hotlist wählen/speichern, Favoriten durchblättern und wählen,
  Lautstärke, „Wo bin ich", voller Status, PTT, Herunterfahren.
- Kopfloser Betrieb `python main.py --box-keypad`: echte Taster + Ansagen.
  Von Hand gestartet; Autostart beim Booten folgt in 0.2.1.120.
- Tasten-Konfiguration `config/keypad.local.json` (Vorlage `keypad.example.json`).

Testanleitung für den Pi in `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` (Abschnitt 8).
