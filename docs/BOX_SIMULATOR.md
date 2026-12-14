# CarenDMR-Box-Simulator (PC)

Stand 0.2.1.360 (14.12.2026). Mit dem Simulator lässt sich die Bedienung der
CarenDMR-Box am Windows-PC testen, ohne Box-Hardware. Er startet **denselben
Box-Code wie auf dem Pi** (`run_box_keypad`), ersetzt wird nur die Hardware-Schicht
(`carendmr/box/hardware.py`):

| Box (Pi 4B) | Simulator (PC) |
|---|---|
| 12 Tasten an GPIO | Tastenfeld im Fenster und PC-Tastatur |
| Lautsprecher/Mikrofon über I2S (MAX98357A, INMP441) | Audiogeräte des PCs (wie das Hauptfenster) |
| Stimme Piper (thorsten) | Piper, wenn installiert, sonst Windows-Stimme, sonst nur Text |
| HDMI-Statusanzeige | Statusbild im Fenster (gleiches Bild, verkleinert) |
| Vibration | gelbes „Vibration“-Feld im Fenster |
| Herunterfahren (◯ lang) | beendet nur die Box-Software, der PC bleibt an |
| Neustart, WLAN-Hotspot, Fernwartung, Selbst-Update | im Simulator aus, die Box sagt „nicht verfügbar“ an |

Auf dem Pi ändert sich nichts: Ohne Hardware-Angabe nimmt `run_box_keypad` genau die
bisherigen Bausteine. `box-stabil` und der DigiFunk-Code sind nicht berührt.

## Starten

Vorher das CarenDMR-Hauptfenster schließen, weil beide dieselbe DMR-ID bei BrandMeister
anmelden würden.

```powershell
cd C:\ABDevelop\CarenDMR
.\start_box_sim.bat
```

Ohne Startskript geht es auch so:

```powershell
cd C:\ABDevelop\CarenDMR
.\.venv\Scripts\python.exe main.py --box-sim
```

Die Daten kommen aus dem normalen Projektordner: DMR-Station
(`brandmeister.local.json`, beim Nutzer über den UDPProvider), Audiogeräte aus
`config.json`, Box-Favoriten und Bedienung aus den `*.local.json` der Box. Die
Web-Verwaltung läuft unter http://localhost:8080. Wenn der Port belegt ist, meldet das
Fenster das, und die Box läuft trotzdem.

## Testdaten beim ersten Start

Fehlt `config\box_favorites.local.json`, legt der Simulator sie einmal an:

- **DMR:** die Favoriten des PC-Clients (`config\favorites.local.json`, sonst die Vorgabe
  91, 9990 Papagei privat, 262, 2623), die ersten vier auf den Plätzen 1–4.
- **FM:** TG 20 „Test“ auf Platz 1 (Test-Talkgroup des eigenen Testreflektors).
- **YSF:** braucht nichts, ohne eigene Datei gelten 26200 Raum 63 (Platz 1) und Raum 99 Echo (Platz 2).

Eine vorhandene Datei bleibt unberührt. Neu anlegen lassen: Datei löschen und den
Simulator neu starten. Ändern geht wie an der Box über die Web-Verwaltung
(http://localhost:8080, „Talkgroups“, auch „Aus BrandMeister übernehmen“).

## Bedienung

- **Kurz, lang, doppelt** ergeben sich wie an der Box aus der echten Drückzeit
  (Kreis lang = 3 s).
- **Kombinationen** (◀ + ▶ Sprachbefehl, + und − AGC, Info + ◯, X + Info …): mehrere
  PC-Tasten gleichzeitig halten, oder eine Box-Taste mit **Rechtsklick einrasten**
  (bleibt gedrückt, bis zum nächsten Rechtsklick).
- **PC-Tastatur:** 1–4 = Plätze, ← → = ◀ ▶, + / ↑ = lauter, − / ↓ = leiser, I = Info,
  X = X, K oder Enter = großer Kreis, Leertaste = PTT (halten).
- Das Protokoll rechts zeigt jede Ansage als Text (🔊) und Warnungen der Box.

## FM-Funknetz im Simulator (CarenFM, nur Empfang)

```powershell
cd C:\ABDevelop\CarenDMR
.\start_box_sim.bat --fm
```

`--fm` stellt das zweite Netz auf FM (X doppelt wechselt DMR ↔ FM). Als Zugang nimmt
er standardmäßig den eigenen Testreflektor `config\fm_testreflektor.local.json`
(digifunk.local:5300, TG 20, siehe `docs/FM_TESTREFLEKTOR.md`). Wenn diese Datei fehlt,
nimmt er `config\fm_funknetz.local.json`. Eine andere Datei geht mit `--fm-config`:

```powershell
cd C:\ABDevelop\CarenDMR
.\start_box_sim.bat --fm-config config\fm_funknetz.local.json
```

Die Box sendet im FM-Netz nicht. PTT sagt dort „Senden im FM-Funknetz ist noch nicht
freigegeben“. Damit hält der Simulator die Vorgaben des Funknetzes ein: kein VOX, kein
Selbstauftasten. Für Opus braucht Windows `libopus-0.dll` (MSYS2,
`C:\msys64\ucrt64\bin`), wie bei `--fm-listen`.

## Stimme wie auf der Box (optional)

Damit die Ansagen genau wie an der Box klingen: Piper installieren und das
Stimmmodell in den Ordner `voices` legen (er ist gitignored).

```powershell
cd C:\ABDevelop\CarenDMR
.\.venv\Scripts\python.exe -m pip install piper-tts
mkdir voices
Invoke-WebRequest https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx -OutFile voices\de_DE-thorsten-medium.onnx
Invoke-WebRequest https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx.json -OutFile voices\de_DE-thorsten-medium.onnx.json
```

Ohne Piper spricht die Windows-Sprachausgabe (deutsche Stimme, falls installiert).

## Grenzen

- Spracherkennung (◀ + ▶) nur, wenn Vosk und das Modell auch am PC eingerichtet sind.
  Sonst sagt die Box den Grund an.
- Der Ton geht über die PC-Geräte, nicht über I2S. Pegel und Klang der echten Box prüft
  weiter die Abnahme an der Box (`docs/CARENDMR_BOX_ABNAHME.md`).
- Ein Windows-Paket ohne Python (für Testende ohne Entwicklungsumgebung) gibt es noch
  nicht, siehe `docs/offene-punkte.md`.
- Die DigiFunk-Simulation kommt später, getrennt davon.

Code: `carendmr/box/simulator/` (Brücke `hardware.py`, Stimmen `voice.py`, Fenster
`window.py`, Start `run.py`), Tests `tests/test_box_simulator_021360.py`.
