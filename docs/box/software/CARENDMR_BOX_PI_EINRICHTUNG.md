# CarenDMR.box – Raspberry Pi einrichten und Codec messen

Stand 0.2.1.93, Ton-Abschnitte aktualisiert 14.12.2026 (0.2.1.346).

> **Ton seit 01.12.2026 über I2S** (Verstärker MAX98357A + Mikrofon INMP441 an der
> GPIO-Leiste, Overlay `googlevoicehat-soundcard`, Karte `sndrpigooglevoi`).
> Die Box hat **keine USB-Soundkarte** mehr. Verdrahtung und Overlay:
> `hardware/box/VERDRAHTUNG_PI4B.md`. Die USB-Soundkarte steht hier nur noch als
> Rückfall für einen Versuchsaufbau. Bekannte Stolpersteine: Abschnitt 13.

Ziel dieses Schritts: Auf dem Raspberry Pi 4 läuft der
Sprach-Codec, und die Messung zeigt, wie viel Reserve bleibt. Konzept:
`docs/box/CARENDMR_BOX_KONZEPT.md`.

## 1. SD-Karte vorbereiten (am PC)

- Raspberry Pi Imager installieren (raspberrypi.com/software).
- Betriebssystem: **Raspberry Pi OS Lite (64-bit)**.
- In den Anpassungen des Imagers setzen: Gerätename `carendmr-box`, Benutzer
  und Kennwort, WLAN, **SSH einschalten**. Wo diese Einstellungen stehen,
  hängt von der Imager-Version ab.
- Karte in den Pi, Netzteil anschließen, etwa zwei Minuten warten.

## 2. Vom PC aus anmelden

```powershell
cd C:\ABDevelop\CarenDMR
ssh <benutzer>@carendmr-box.local
```

Alle weiteren Befehle laufen auf dem Pi.

## 3. Pakete und Quellcode

```bash
sudo apt update
sudo apt install -y git cmake ninja-build g++ libboost-dev python3-venv alsa-utils \
  libopus0 libportaudio2 swig python3-dev liblgpio-dev tmux
git clone https://github.com/AxBa1964/CarenDMR.git
cd CarenDMR
python3 -m venv .venv
.venv/bin/pip install -r requirements-box.txt
# GPIO (Tasten, Vibration) – nur auf dem Pi, braucht die oben installierten
# Pakete swig und liblgpio-dev:
.venv/bin/pip install lgpio gpiozero
```

Später aktualisieren: `cd ~/CarenDMR && git pull`.

## 4. Codec-Bridge bauen

```bash
cd ~/CarenDMR
./native/build_md380_dynarmic_linux.sh
```

Dauert auf dem Pi 4 etwa 20–40 Minuten (zwei Compiler gleichzeitig, damit 1 GB
RAM reicht; Lüfter läuft). Ergebnis: `native/libcarendmr_md380_bridge.so`.

## 5. Firmware laden und messen

```bash
cd ~/CarenDMR
.venv/bin/python main.py --codec-benchmark --setup-codec
```

`--setup-codec` lädt beim ersten Mal die MD380-Firmware (md380.org) und das
RAM-Abbild (md380tools) und prüft beide per SHA-256 – derselbe Weg wie
„Sprach-Codec einrichten“ unter Windows. Danach genügt:

```bash
.venv/bin/python main.py --codec-benchmark
```

Optionen: `--frames 3000` (60 s statt 30 s), `--wav datei.wav` (eigenes
Testsignal, 8000 Hz, mono, 16 Bit).

Bewertung (Kodieren + Dekodieren, 99-%-Wert, Anteil am 20-ms-Rahmen):

| Anteil | Bewertung |
|---|---|
| bis 25 % | gut – genug Reserve |
| bis 50 % | knapp – unter Last prüfen |
| darüber | zu langsam |

Bitte die komplette Ausgabe zurückmelden; sie kommt ins Konzept.

## 6. Ton und Mikrofon prüfen (I2S)

Verstärker, Lautsprecher und INMP441 nach `hardware/box/VERDRAHTUNG_PI4B.md`
anschließen. In `/boot/firmware/config.txt` die Zeile
`dtoverlay=googlevoicehat-soundcard` eintragen und neu starten. Dann:

```bash
aplay -l
arecord -l
arecord -D plughw:CARD=sndrpigooglevoi,DEV=0 -c 2 -r 48000 -f S32_LE -d 5 -V stereo /tmp/mic.wav
aplay -D plughw:CARD=sndrpigooglevoi,DEV=0 /tmp/mic.wav
```

Beide Listen müssen die Karte `sndrpigooglevoi` zeigen. **Die Kartennummer davor
(`card 1`, `card 2` …) ist nicht fest** – sie hängt davon ab, welche Karten (HDMI)
der Pi beim Start zuerst meldet. Überall den **Namen** verwenden, nie die Nummer
(siehe Abschnitt 13). Die Stimme ist nur links zu hören (L/R auf Masse), der
Rohpegel ist leise; die Box hebt ihn mit „Mikrofon-Lautstärke (dB)“ an.

Ohne CarenDMR alles auf einmal prüfen: `.venv/bin/python main.py --box-selftest`
(1 Lautsprecher, 2 Mikrofon, 3 Tasten, 4 Vibration; Dienst vorher stoppen).

*Rückfall Versuchsaufbau mit USB-Soundkarte (nicht in der gebauten Box):* Karte
einstecken, `arecord -l` zeigt ihren Namen (z. B. `Device`), Test mit
`arecord -D plughw:CARD=Device,DEV=0 -f S16_LE -r 8000 -c 1 -d 5 probe.wav`.

## 7. DMR funken (Papagei-Test)

Audiogeräte einmal in der Web-Verwaltung wählen (Karte `sndrpigooglevoi` als
Mikrofon und Lautsprecher), dann:

```bash
cd ~/CarenDMR
.venv/bin/python main.py --box --tg 9990
```

- Enter drücken = Sendung ein, sprechen, Enter = Sendung aus.
- Der Papagei (9990, automatisch Privatruf) spielt die Aufnahme zurück – so hört
  man sich echt über den Funk.
- Zahl eingeben wechselt die Talkgroup, `s` zeigt den Status, `q` beendet.

Alle nötigen Pakete sind in Schritt 3 oben enthalten (System: `libportaudio2`,
`swig`, `liblgpio-dev`; Python: `sounddevice`, `scipy`, `lgpio`, `gpiozero`).

## 8. GPIO-Tasten mit Sprachansagen testen (ab 0.2.1.118)

Die 12 Taster steuern die Box; jede Aktion wird angesagt. Belegung und GPIO-
Zuordnung stehen in `docs/box/CARENDMR_BOX_KONZEPT.md`.

### 8.1 Sprachausgabe installieren

Für den ersten Test genügt **espeak-ng** (robuste Stimme, sofort da):

```bash
sudo apt install -y espeak-ng
```

GPIO-Pakete (falls noch nicht aus Schritt 3): `.venv/bin/pip install gpiozero lgpio`.

### 8.2 Starten

```bash
cd ~/CarenDMR
git pull
.venv/bin/python main.py --box-keypad
```

- Die Box sagt „Box bereit. Tasten sind aktiv." und verbindet auf die Start-
  Talkgroup. Jetzt die echten Taster drücken:
  - **1–4** kurz: Hotlist-Platz wählen · lang: angesagten Favoriten dort speichern
  - **◀ ▶**: durch die Favoriten blättern (werden angesagt) · doppelt: wählen
  - **+ −**: lauter/leiser (wird angesagt)
  - **• Info**: „Wo bin ich" · lang: voller Status · doppelt: letzte Ansage wiederholen
  - **PTT** halten: senden
  - **X** und **Netz-Wechsel**: sagen noch „kommt im nächsten Schritt"
  - **◯ großer Kreis** 3 s: Herunterfahren
  - Die **Web-Verwaltung läuft immer** (ab dem Start der Box), erreichbar unter
    `http://carendmr-box.local:8080`. Änderungen an **Talkgroups/Favoriten** und an
    der Seite **Bedienung** (Signaltöne, Talkgroup-Ansage, Lautstärke-Stufen) wirken
    **sofort** nach dem Speichern. Audio, DMR-Station und das Ansagetempo wirken erst
    nach „System → Betrieb neu starten".
  - **◯ großer Kreis dreimal kurz** (klack-klack-klack): Die Box **sagt die Adresse an**
    (`carendmr-box.local:8080` und die IP) – praktisch ohne Blick auf den Bildschirm.
- Beenden mit **Strg+C**.

Audiogeräte vorher einmal in der Web-Verwaltung wählen (Karte `sndrpigooglevoi`). `--box`
und `--box-keypad` nicht gleichzeitig laufen lassen (die Soundkarte kann nur ein
Programm öffnen).

### 8.3 Optional: natürliche Stimme mit Piper

Für eine natürlichere Ansage statt espeak-ng:

```bash
.venv/bin/pip install piper-tts
mkdir -p ~/CarenDMR/voices && cd ~/CarenDMR/voices
# Deutsches Stimmmodell (thorsten, medium) herunterladen:
wget https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx
wget https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx.json
```

Dann in `config/keypad.local.json` (aus `keypad.example.json` kopieren) den Pfad
eintragen:

```json
"tts": {
  "engine": "piper",
  "piper_model": "/home/<benutzer>/CarenDMR/voices/de_DE-thorsten-medium.onnx",
  "piper_config": "/home/<benutzer>/CarenDMR/voices/de_DE-thorsten-medium.onnx.json"
}
```

Fehlt Piper oder das Modell, spricht die Box automatisch mit espeak-ng weiter –
sie fällt nie stumm aus.

### 8.4 Ansage und Empfang gleichzeitig (`/etc/asound.conf`)

**Seit 0.2.1.143 ist kein dmix mehr nötig:** Empfang und Ansagen laufen über einen
gemeinsamen Tonstrom der Box-Software. In der Web-Verwaltung (Audio) einfach die
Karte `sndrpigooglevoi` als Lautsprecher **und** Mikrofon wählen. Eine neue Box
braucht **keine** `/etc/asound.conf`.

**Ältere Boxen** haben noch eine `/etc/asound.conf` aus der Zeit der USB-Soundkarte
(dmix/dsnoop mit fester Kartennummer `hw:1,0`). Das geht schief, sobald die
Kartennummer wandert – genau das ist am 14.12.2026 auf Carens Box passiert:
Die voiceHAT-Karte war nach einem Neustart `card 2`, `hw:1,0` war HDMI, die
Startansage blieb stumm. Prüfen:

```bash
cat /etc/asound.conf
aplay -l
```

Steht dort eine Nummer, durch den **Kartennamen** ersetzen und neu starten:

- `pcm "hw:1,0"` → `pcm "hw:CARD=sndrpigooglevoi,DEV=0"`
- `card 1` → `card sndrpigooglevoi`

```bash
sudo cp /etc/asound.conf /etc/asound.conf.bak
sudo sed -i 's/"hw:1,0"/"hw:CARD=sndrpigooglevoi,DEV=0"/g; s/card 1\b/card sndrpigooglevoi/' /etc/asound.conf
sudo reboot
```

Danach in der Web-Verwaltung (Audio) prüfen, dass Lautsprecher und Mikrofon
gewählt sind, Probeton abspielen und Papagei 9990 testen. Die Box sagt nach dem
Start „Box bereit. Tasten sind aktiv.“ (Protokoll: `~/CarenDMR/logs/box_keypad.log`).

## 9. Autostart beim Booten (systemd-Dienst)

Damit die Box nach dem Einschalten von selbst startet (ohne SSH/Anmeldung) und
sich mit „Box bereit. Tasten sind aktiv." meldet, einmalig den Dienst einrichten:

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_box_service.sh
```

Der Installer legt `/etc/systemd/system/carendmr-box.service` an (mit deinem
Benutzer und Pfad) und aktiviert den Autostart. Als Startscript dient
`packaging/box_run.sh`: Wird die Box über die Aus-Taste beendet, spielt das Script
**nach dem Beenden** den Abschalt-Ton und fährt erst dann herunter – so kommt der
Ton zuverlässig, wenn die Box-Software schon aus ist.

Hast du den Dienst schon mit einer älteren Version eingerichtet, einfach erneut
`sudo bash packaging/install_box_service.sh` ausführen (aktualisiert die Datei).

Danach:

```bash
sudo systemctl start carendmr-box      # jetzt sofort starten
systemctl status carendmr-box          # läuft es?
journalctl -u carendmr-box -f          # laufende Ausgaben ansehen
```

Ab jetzt gilt:

- **Einschalten / Strom stecken** → Pi fährt hoch → Box startet automatisch und
  meldet sich per Ansage.
- **Großer Kreis 3 s** → Ansage „wird heruntergefahren, nach dem Ton Strom ziehen".
  Das Startscript sichert dann die Daten (`sync`) und spielt den **Abschalt-Ton**.
  **Ab dem Ton darf der Strom gezogen werden** – auch wenn die grüne Lampe noch
  kurz weiterblinkt (der Pi fährt dann nur noch aus; die Daten sind schon sicher).
  Beim nächsten Einschalten startet die Box wieder von selbst.
- **Web-Verwaltung → System → „Betrieb neu starten"** → nur die Box-Software
  startet neu (zurück in den normalen Tastenbetrieb), ohne den ganzen Pi neu zu
  booten. „Box neu starten" bootet den ganzen Pi.

Wichtig: Solange der Dienst läuft, **nicht** zusätzlich von Hand
`python main.py --box-keypad` starten (Soundkarte/Dienst wären doppelt belegt).
Zum Entwickeln/Testen den Dienst vorher stoppen: `sudo systemctl stop carendmr-box`.

Autostart wieder abschalten: `sudo systemctl disable carendmr-box`.

## 10. Statusanzeige auf einem HDMI-Display (ab 0.2.1.204, für Sehende)

Optional. Ist ein Bildschirm am HDMI-Ausgang angeschlossen (z. B. Elecrow 7"
Display-C, 1024×600, Touch über USB), zeigt die Box dort ohne Desktop und ohne
Browser: Netz (DMR/FM) und Verbindung, Talkgroup mit Name, **wer gerade spricht**
(grünes Band, rot beim eigenen Senden), die letzten Rufer, Lautstärkestufe, AGC,
Stumm, IP-Adresse und Uhrzeit. Ohne Bildschirm passiert nichts.

Einmalig (Pillow zeichnet das Bild; das Box-Update der Web-Verwaltung erledigt das
auch selbst):

```bash
cd ~/CarenDMR
git pull
.venv/bin/pip install -r requirements-box.txt
sudo systemctl restart carendmr-box
```

Die Anzeige schreibt direkt in `/dev/fb0`; der Box-Benutzer braucht dafür die
Gruppe `video` (bei Raspberry Pi OS Standard, prüfen mit `groups`).

Damit der blinkende Konsolen-Cursor nicht ins Bild malt: in
`/boot/firmware/cmdline.txt` **an das Ende derselben Zeile** (mit Leerzeichen)
`vt.global_cursor_default=0` anhängen und neu starten.

Ab 0.2.1.205 stehen oben die **Hotlist-Plätze 1–4**; **Antippen** eines Platzes
wirkt wie die Taste Platz 1–4 (mit Ansage). Der Touch wird als USB-Eingabegerät
gelesen (kein Treiber); dafür braucht der Box-Benutzer die Gruppe `input`
(Standard). Jeder Tipp steht mit Koordinaten im Log („Touch: Tipp bei …“) – liegt
er daneben, die Zeilen schicken. Nur den Touch abschalten:
`Environment=CARENDMR_BOX_TOUCH=0`.

Abschalten ohne Display-Abbau: in der Dienstdatei
`Environment=CARENDMR_BOX_DISPLAY=0` ergänzen. Meldungen der Anzeige stehen in
`logs/box_keypad.log` („Statusanzeige: …“).

## 11. Spracherkennung einrichten (ab 0.2.1.208)

Sprachbefehle: ◀ und ▶ zusammen halten, sprechen, loslassen (Befehle im
Handbuch `docs/box/CARENDMR_BOX_HANDBUCH.md`, Abschnitt 12). Offline mit Vosk und
dem kleinen deutschen Modell `vosk-model-small-de-0.15` (45 MB, Apache 2.0,
laut Hersteller ca. 300 MB Arbeitsspeicher im Betrieb).

```bash
cd ~/CarenDMR
git pull
.venv/bin/pip install vosk
mkdir -p voices && cd voices
wget https://alphacephei.com/vosk/models/vosk-model-small-de-0.15.zip
unzip vosk-model-small-de-0.15.zip
rm vosk-model-small-de-0.15.zip
cd ~/CarenDMR
```

Danach liegt das Modell in `~/CarenDMR/voices/vosk-model-small-de-0.15`
(Ordner `voices/` ist nicht im Repository). Ein anderer Ort geht über
`config/keypad.local.json`:

```json
"sprache": {
  "aktiv": true,
  "modell": "",
  "fester_wortschatz": true,
  "max_sekunden": 6,
  "min_sicherheit": 0.45
}
```

- `modell`: leer = `voices/vosk-model-small-de-0.15`.
- `fester_wortschatz`: `true` lassen. Ohne festen Wortschatz war die Erkennung
  im Test unbrauchbar.
- `min_sicherheit` (ab 0.2.1.209): Wörter **am Ende** mit geringerer Sicherheit
  (0 bis 1) werden verworfen – gegen Geräusche nach dem Sprechen, die als
  „eins“ erkannt wurden. Zu hoch, und ein richtiges letztes Wort geht verloren
  (ein „sieben“ hatte im Test nur 0,59).
- `aktiv: false` schaltet die Sprachbefehle ab (der Griff sagt dann
  „Spracherkennung ist ausgeschaltet.“).

**Testen ohne Funk** (Dienst vorher stoppen, sonst ist das Mikrofon belegt):

```bash
sudo systemctl stop carendmr-box
cd ~/CarenDMR
.venv/bin/python main.py --box-voice-test
```

Zeigt die Ladezeit des Modells, nimmt je Enter 4 Sekunden auf und zeigt den
erkannten Text, jedes Wort mit seiner Sicherheit (verworfene markiert), den
Befehl und die Erkennungszeit. Ab 0.2.1.210 zusätzlich je Aufnahme: Länge,
Spitze, Sprachpegel, ob ein Knackser am Anfang war und wie viel ausgewertet
wurde; die letzte Aufnahme liegt in `logs/voice_test_last.wav` (zum Nachhören,
z. B. `aplay logs/voice_test_last.wav`). Mit `--wav datei.wav` wird
eine Datei erkannt. Danach `sudo systemctl start carendmr-box`.

Bitte zurückmelden: Ladezeit, Erkennungszeit, welche Befehle nicht erkannt
wurden, und den Speicher während des Betriebs (`free -m`).


## 12. Fernwartung über Tailscale (ab 0.2.1.310)

Die Box startet Tailscale **nur** im Wartungsmodus, den die Benutzerin an der Box
auslöst (Platz 4 + großer Kreis 3 s halten, Handbuch Abschnitt 10). Sonst ist
Tailscale aus; beim Start der Box wird das zusätzlich erzwungen.

Einmalig einrichten (per SSH im Heimnetz):

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

`sudo tailscale up` zeigt einen Anmelde-Link. Im Browser mit dem eigenen
Tailscale-Konto bestätigen. **Wichtig:** `tailscale up` hier ohne weitere
Schalter aufrufen – die Box ruft später genau `tailscale up` auf, und Tailscale
verweigert den Aufruf, wenn bei der Anmeldung andere Schalter gesetzt wurden.

In der Tailscale-Verwaltung (login.tailscale.com, Seite „Machines“) bei der Box
den Ablauf des Schlüssels abschalten („Disable key expiry“), sonst ist die Box
nach einigen Monaten abgemeldet. Wo der Eintrag genau steht, bitte in der
Tailscale-Oberfläche nachsehen.

Danach die sudo-Regel erneuern (erlaubt dem Dienst nur `tailscale up` und
`tailscale down`) und Tailscale ausschalten:

```bash
cd ~/CarenDMR
sudo bash packaging/install_box_service.sh
sudo tailscale down
sudo systemctl restart carendmr-box
```

Prüfen: An der Box Platz 4 + Kreis 3 s halten → „Fernwartung bereit“. Dann am
eigenen PC (im Tailnet angemeldet) `http://<Tailscale-Name-der-Box>:8080/diagnose`
öffnen; Name und Adresse zeigt die Tailscale-Verwaltung. Die Box sagt
„Fernwartung verbunden mit …“. SSH geht während der Wartung ebenso über die
Tailscale-Adresse. Aus dem Tailnet weist die Web-Verwaltung jede Anfrage ab,
solange die Wartung nicht läuft.

Fehlersuche: Sagt die Box „Fernwartung konnte nicht starten“, steht der Grund im
Log (`logs/box_keypad.log` oder `journalctl -u carendmr-box`). Häufig: nicht
angemeldet (`sudo tailscale up` erneut) oder sudo-Regel fehlt (Installskript
erneut ausführen).

## 13. Bekannte Stolpersteine (Stand 14.12.2026)

Gesammelt bei der Vorbereitung der Übergabe an Caren (15.12.2026):

| Zeichen | Ursache | Abhilfe |
|---|---|---|
| Keine Startansage nach Neustart, Box sonst bereit | `/etc/asound.conf` zeigt auf eine Kartennummer (`hw:1,0`), die voiceHAT-Karte ist aber z. B. `card 2` | Kartenname statt Nummer, Abschnitt 8.4 |
| Anmeldung bei BrandMeister klappt nicht (14.12.2026 auf Carens Box) | in der Web-Verwaltung stand eine **9-stellige** ID (Box war noch auf 0.2.1.213); gelöst mit der **7-stelligen DMR-ID** des Rufzeichens | DMR-Station → DMR-ID (7 Stellen) eintragen, „Verbindung testen“ |
| Box zeigt alte Version oder „nicht auf box-stabil“ | Box steht nach einem Test noch auf `main` | `main.py --box-zweig stabil` (Handbuch, Abschnitt 11) |

Freigegeben für Caren: **0.2.1.350** (14.12.2026, Zweig `box-stabil`, per
`tools/box_freigeben.py`). Abnahme vor der Übergabe:
`docs/box/CARENDMR_BOX_ABNAHME.md`.
