# CarenDMR-Box-Simulator (PC)

Stand 0.2.1.363 (14.12.2026). Mit dem Simulator lässt sich die Bedienung der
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
- **FM:** TG 20 „Test“, 21 „Test 2“, 9990 „Papagei“ auf den Plätzen 1–3. Fehlen sie in einer
  vorhandenen Datei, werden sie angehängt und auf freie Plätze gelegt.
- **YSF:** braucht nichts, ohne eigene Datei gelten 26200 Raum 63 (Platz 1) und Raum 99 Echo (Platz 2).

Vorhandene Favoriten bleiben unberührt. Neu anlegen lassen: Datei löschen und den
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

## FM im Simulator: Testreflektor mit Senden

```powershell
cd C:\ABDevelop\CarenDMR
.\start_box_sim.bat --fm
```

`--fm` stellt das zweite Netz auf FM (X doppelt wechselt DMR ↔ FM). Als Zugang nimmt
er standardmäßig den eigenen Testreflektor `config\fm_testreflektor.local.json`
(digifunk.local:5300, siehe `docs/kern/FM_TESTREFLEKTOR.md`). Wenn diese Datei fehlt, nimmt er
`config\fm_funknetz.local.json`. Eine andere Datei geht mit `--fm-config`.

**Senden (PTT) nur gegen den Testreflektor:** Der Simulator sendet in FM nur, wenn der
Reflektor im Heimnetz liegt (private Adresse oder localhost). Gegen fm-funknetz.de und jede
öffentliche Adresse bleibt FM nur Empfang, wie auf der echten Box. Auch dann gelten die
Vorgaben des Funknetzes:

- Gesendet wird nur, solange PTT gedrückt ist. Es gibt kein VOX und kein Selbstauftasten.
- Ein Durchgang dauert höchstens 120 Sekunden.
- Der Pegel liegt 6 dB unter der DMR-Mikrofonverstärkung („Mikrofon-Lautstärke (dB)“).

**Talkgroups:** Der SvxReflector legt eine TG beim ersten Gebrauch selbst an. Am Reflektor
muss dafür nichts eingestellt werden. Die Testdaten belegen die FM-Plätze 1–3 mit TG 20
„Test“, TG 21 „Test 2“ und TG 9990 „Papagei“ (Echo auf dem Pi, Dienst `carendmr-fm-echo` ab 0.2.1.361, spielt
jede Sendung bis 60 s eine Sekunde nach dem Ende zurück). Die eigene Sendung schickt der Reflektor nicht an den Sender zurück. Zum
Selbsthören braucht es deshalb den Papagei oder eine zweite Station
(`--fm-listen --fm-config …` mit DK7EE-SENDER).

**Messwerte je Sendung:** Nach jedem Loslassen von PTT steht im Protokoll rechts eine
Zeile wie

```text
📏 FM gesendet: 4,2 s, 210 Rahmen, Spitze -9,8 dBFS, Mittel -27,3 dBFS (PTT losgelassen).
```

Dieselben Werte schreibt der Simulator in `logs\fm_tx_messwerte.csv` (Semikolon, für Excel), mit denselben
Spalten wie der Dashboard-Export `http://digifunk.local:8096/api/durchgaenge.csv`. „Pakete“ sind hier die
gesendeten Rahmen, „verloren“ bleibt leer, weil das nur der Reflektor sieht.

Gemessen wird, was tatsächlich gesendet wurde, also nach Pegel und Begrenzung. Die Spitze
ist 20·log10(max|x|/32768), das Mittel ist der RMS-Wert in dBFS. Wurde begrenzt, steht die
Zahl der begrenzten Werte dabei. Mögliche Gründe fürs Ende sind „PTT losgelassen“,
„Zeitlimit 120 Sekunden“ und „Verbindung unterbrochen“. Die gleiche Messung macht der
Testreflektor auf der Empfangsseite (`docs/kern/FM_TESTREFLEKTOR.md`). Das Prüfprotokoll für
Jens steht in `docs/kern/FM_PRUEFPROTOKOLL.md`, die Client-Prüfungen dazu in
`tests/test_carenfm_senden_021367.py`.

Für Opus braucht Windows `libopus-0.dll` (MSYS2, `C:\msys64\ucrt64\bin`), wie bei `--fm-listen`.

## Windows-ZIP für FM-Prüfer (ohne Python)

Für Prüfer wie das FM-Funknetz (Jens, DJ1JAY) baut ein eigenes Skript den Simulator als
tragbaren Ordner mit Exe:

```powershell
cd C:\ABDevelop\CarenDMR
.\packaging\build_box_sim.ps1
```

Ergebnis ist `release\CarenDMR-Box-Simulator-<Version>.zip` (SHA-256 in der Ausgabe). Das Skript
prüft wie das Setup, dass die Bridge keine Firmware enthält, nimmt Opus (`libopus-0.dll`) aus MSYS2
mit, lässt Hauptfenster, DigiFunk und QtWebEngine weg und bricht ab, wenn `*.local.json` oder
Firmware-Dateien im Paket landen würden. Dazu legt es die Start-Datei „CarenFM-Simulator
starten.bat“ und die gestaltete Anleitung `CarenFM-Anleitung.pdf` (aus `docs/box/software/CarenFM-Simulator_Anleitung.pdf`,
erzeugt mit `packaging/make_carenfm_anleitung.py`, Bilder mit `packaging/make_carenfm_screenshots.py`).

Die Start-Datei ruft `--nur-fm --fm-config config\fm_funknetz.local.json` auf. Die Box startet
dann gleich im FM-Netz und braucht keine DMR-Station. Die Daten liegen neben der Exe im Ordner
`daten`, nicht in `%LOCALAPPDATA%\CarenDMR`. Gegen fm-funknetz.de bleibt FM nur Empfang. Den
Zugang trägt der Prüfer in der Web-Verwaltung (http://localhost:8080, „FM-Funknetz“) ein.

Am Quellcode geht dasselbe so:

```powershell
cd C:\ABDevelop\CarenDMR
.\start_box_sim.bat --nur-fm
```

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
  weiter die Abnahme an der Box (`docs/box/CARENDMR_BOX_ABNAHME.md`).
- Für Testende ohne Entwicklungsumgebung gibt es ab 0.2.1.372 ein Windows-ZIP ohne Python,
  siehe unten „Windows-ZIP für FM-Prüfer“.
- Die DigiFunk-Simulation kommt später, getrennt davon.

Code: `carendmr/box/simulator/` (Brücke `hardware.py`, Stimmen `voice.py`, Fenster
`window.py`, Start `run.py`), Tests `tests/test_box_simulator_021363.py`.
