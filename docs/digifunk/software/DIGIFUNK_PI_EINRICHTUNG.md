# DigiFunk – Raspberry Pi 5 einrichten (Schritt 1: Grundlage und Codec)

Stand 04.12.2026. Konzept: `docs/digifunk/DIGIFUNK_KONZEPT.md`. Ausgangslage: Pi 5 (8 GB),
Raspberry Pi OS 64 Bit **mit Desktop**, Elecrow 7" zeigt den Desktop, Updates
installiert, IP im Heimnetz `192.168.68.86`.

Ziel dieses Schritts: Der Pi 5 heißt `digifunk`, ist per SSH erreichbar, hat den
CarenDMR-Quellcode, und der Sprach-Codec läuft (Messwert). **Es wird noch nichts
dauerhaft installiert** (kein Autostart, kein Dienst).

## Schnell: Einrichtung mit einem Befehl (ab 0.2.1.224)

Für einen neuen Pi 5 mit Raspberry Pi OS 64 Bit **mit Desktop** (Gerätename und
WLAN im Raspberry Pi Imager bzw. am Pi-Desktop einstellen; weitere Netze wie Handy-Hotspot oder
OV-WLAN ab 0.2.1.336 in DigiFunk unter Einstellungen → Einrichtung → WLAN). Im Terminal am Pi oder
per SSH, als normaler Benutzer (nicht mit `sudo`):

```bash
cd ~
curl -fsSL https://raw.githubusercontent.com/AxBa1964/CarenDMR/main/packaging/install_digifunk.sh -o install_digifunk.sh
bash install_digifunk.sh
```

Fehlt `curl`: `sudo apt install -y curl`. Das Skript erledigt System-Pakete,
Quellcode in `~/CarenDMR`, Python-Umgebung (mit PySide6), Codec-Bridge und
Autostart; `sudo` fragt nur für die System-Pakete nach dem Kennwort. Protokoll:
`~/digifunk-install.log`. Danach DigiFunk starten oder den Pi neu starten – die
**Ersteinrichtung** am Touchscreen führt durch Station, Sprach-Codec (Download)
und Audio.

Optionen: `--ohne-autostart`, `--bridge-neu` (Codec-Bridge neu bauen),
`--probelauf` (nur anzeigen, nichts ändern). Mehrfach aufrufen schadet nicht –
das ist auch der Weg, nach einem Update neue Python-Pakete aus
`requirements-digifunk.txt` nachzuinstallieren (das Update im Menü installiert nur
`requirements-box.txt` nach).

Die Abschnitte unten beschreiben den ersten Aufbau von Hand (Stand 04.12.) und
bleiben als Nachschlagewerk.

## Was auf dem DigiFunk-Pi NICHT gemacht wird

Diese Schritte aus der Box-Anleitung gehören nur zur CarenDMR-Box:

- kein Dienst `carendmr-box.service`, kein Autostart der Box
- kein `--box-zweig …`, kein Box-Update über die Web-Verwaltung
- kein WLAN-Hotspot / Einrichtungsmodus der Box
- keine Änderung an `/boot/firmware/cmdline.txt` (Cursor-Abschaltung für fb0)
- keine Framebuffer-Statusanzeige (beim Testen mit `--box` immer
  `CARENDMR_BOX_DISPLAY=0`, sonst malt sie über den Desktop)

## 1. Am Pi selbst (Terminal auf dem Desktop)

Gerätename setzen und SSH einschalten:

```bash
sudo raspi-config nonint do_hostname digifunk
sudo raspi-config nonint do_ssh 0
sudo reboot
```

(`do_ssh 0` bedeutet „SSH ein“.)

Tipp: Im Router für den Pi 5 eine feste IP eintragen, damit `192.168.68.86` bleibt.

## 2. Vom PC aus anmelden

```powershell
cd C:\ABDevelop\CarenDMR
ssh <benutzer>@digifunk.local
```

Klappt der Name nicht, die IP nehmen:

```powershell
cd C:\ABDevelop\CarenDMR
ssh <benutzer>@192.168.68.86
```

Alle weiteren Befehle laufen auf dem Pi.

## 3. Bestandsaufnahme (Ausgabe bitte zurückmelden)

```bash
hostname; uname -m; getconf PAGESIZE; grep PRETTY /etc/os-release; python3 --version; free -h; echo $XDG_SESSION_TYPE; aplay -l; arecord -l
```

Wichtig daraus: `aarch64`, Seitengröße (Pi 5: vermutlich 16384 – prüfen),
Debian-Version, Python-Version, Wayland/X11, vorhandene Tongeräte.

**Befund 04.12.2026:** Name `digifunk` und SSH waren schon vom Imager gesetzt
(Schritte 1–2 entfallen). `aarch64`, Seitengröße **16384**, Debian 13 (trixie),
Python 3.13.5, 7,9 GB RAM, 2 GB Swap. Ton: nur HDMI-Ausgänge, **kein Aufnahmegerät**
→ USB-Soundkarte/-Headset nötig.

Falls die Codec-Bridge mit 16-KB-Seiten nicht läuft: Der Pi 5 kann mit dem
4-KB-Kernel starten (`kernel=kernel8.img` in `/boot/firmware/config.txt`) – erst
nach Rücksprache, nicht vorsorglich.

## 4. Pakete und Quellcode

```bash
sudo apt update
sudo apt install -y git cmake ninja-build g++ libboost-dev python3-venv alsa-utils \
  libopus0 libportaudio2 swig python3-dev liblgpio-dev tmux
cd ~
git clone https://github.com/AxBa1964/CarenDMR.git
cd CarenDMR
python3 -m venv .venv
.venv/bin/pip install -r requirements-box.txt
.venv/bin/pip install lgpio gpiozero
```

Der Pi holt nur (`git clone`/`git pull`), er schreibt nie zurück nach GitHub.

## 5. Codec-Bridge bauen und messen

```bash
cd ~/CarenDMR
./native/build_md380_dynarmic_linux.sh
.venv/bin/python main.py --codec-benchmark --setup-codec
```

`--setup-codec` lädt beim ersten Mal Firmware und RAM-Abbild und prüft beide per
SHA-256 (wie bei der Box). Bitte die **komplette Ausgabe** zurückmelden – besonders
wichtig, weil der Pi 5 einen Kernel mit 16-KB-Seiten nutzt (Box: 4 KB).

**Messung 04.12.2026 (Pi 5, 16-KB-Seiten, Bridge läuft ohne Umstellung):**
Kodieren 99 % 1,78 ms, Dekodieren 99 % 0,62 ms, beide 2,40 ms = **12,0 %** des
20-ms-Rahmens, 51,8 → 53,5 °C – „gut“. Der 4-KB-Kernel ist nicht nötig.

## 6. Ton (vor dem ersten Funktest klären)

Der Pi 5 hat **keine Klinkenbuchse**. Für den ersten Test eine USB-Soundkarte oder
ein USB-Headset anstecken, dann:

```bash
arecord -l
aplay -l
```

Ausgabe zurückmelden; danach folgt der Papagei-Test (Schritt 2 der Einrichtung).

## Vor dem ersten Funktest: eigene Anmeldung

CarenDMR meldet sich mit der DMR-ID als Hotspot-Kennung bei BrandMeister an.
**Laufen zwei Geräte mit derselben DMR-ID gleichzeitig** (z. B. DigiFunk und der
Desktop-Client oder die eigene Test-Box), kommen sich die Anmeldungen in die
Quere. Eine eigene Hotspot-Kennung (DMR-ID + zweistelliges Suffix) kann CarenDMR
noch nicht (die Kennung wird auch als Absender-ID benutzt, die nur 7 Stellen
erlaubt). Bis das gebaut ist: **immer nur ein Gerät mit derselben DMR-ID
gleichzeitig verbinden.** Carens Box mit Carens eigener DMR-ID ist davon nicht
betroffen.

**Befund 04.12.2026:** Mit USB-Soundkarte am Pi flackerte das Display und ging
aus; mit einem stärkeren Netzteil läuft alles. → Für DigiFunk ein Netzteil mit
**5 V / 5 A** (offizielles 27-W-Netzteil des Pi 5) verwenden, weil Display und
Soundkarte am USB des Pi hängen.

**Ton-Vorschlag (04.12.2026):** UGREEN-USB-Soundkarte (C-Media) wie beim ersten
Box-Aufbau: Elektret-Kapsel mit 3,5-mm-Stecker an die **rote** Buchse,
Verstärker PAM8302 an die **grüne** Buchse → Lautsprecher. Die Störungen bei der
Box kamen vom I2S-Mikrofon INMP441 am langen Kabel (Bit-Takt), nicht vom
analogen Weg über die Soundkarte. Kapselkabel kurz und geschirmt halten; das
USB-Kabel der Soundkarte (ca. 20 cm) ist digital und unkritisch – nur kürzen,
wenn es im Gehäuse stört.

Verstärker-Eingang (PAM8302 ist mono): **nur links (Spitze) → A+, Masse (Schaft) → A−**,
rechts (Ring) frei lassen. **Links und rechts nicht überbrücken:** Gibt ein Programm nur
links aus, schließt der stumme rechte Kanal das Signal fast kurz (Befund 04.12.2026:
Empfang etwa Faktor 100 leiser; seit 0.2.1.218 gibt CarenDMR Mono auf beiden Kanälen aus).

Verstärker-Strom: **Vin → Pin 2 (5 V)**, **Gnd → Pin 6**, SD an Vin (immer an).
Bild der Leiste: `hardware/digifunk/pinleiste_pi5.png` (Skript
`pinleiste_zeichnen.py` daneben). Vor dem Stecken herunterfahren.

Prüfen (Kartenname aus `arecord -l` einsetzen, bei der UGREEN bisher `Device`):

```bash
arecord -l
aplay -l
arecord -D plughw:CARD=Device,DEV=0 -f S16_LE -r 8000 -c 1 -d 5 probe.wav
aplay -D plughw:CARD=Device,DEV=0 probe.wav
```

Zu leise/zu laut: `alsamixer -c Device` (F4 = Aufnahme), danach `sudo alsactl store`.

**Befund 04.12.2026:** Prüfton laut, Aufnahme verständlich mit Mikrofon-Aufnahme
81 % (alsamixer). Feinabstimmung später in der DigiFunk-Software.

## 7. Qt (PySide6) prüfen – Grundlage der DigiFunk-Oberfläche

Nur ein Probelauf, ändert nichts an der Box-Software (`requirements-box.txt`
bleibt ohne Qt):

```bash
cd ~/CarenDMR
.venv/bin/pip install PySide6
.venv/bin/python -c "import PySide6, PySide6.QtWidgets; print(PySide6.__version__)"
```

Ausgabe zurückmelden. Bricht die Installation ab (kein fertiges Paket für
aarch64/Python 3.13): die letzten Zeilen schicken, dann wird der Weg über die
Debian-Pakete geprüft.

## 8. Erster Funktest am Papagei (Box-Konsole, nur zum Testen)

Station und Ton werden einmal über die Web-Verwaltung der Box eingetragen; sie
läuft nur, solange der Befehl läuft (kein Dienst):

```bash
cd ~/CarenDMR
.venv/bin/python main.py --box-web
```

Im Browser `http://digifunk.local:8080`: Verwaltungskennwort festlegen, dann nur
**DMR-Station** (direkt `master2.bm262.de`, Port 62031) und **Audio** (USB-Soundkarte
für Mikrofon und Lautsprecher). Hotspot/WLAN- und System-Seiten nicht benutzen.
Mit Strg+C beenden, dann:

```bash
cd ~/CarenDMR
.venv/bin/python main.py --box --tg 9990
```

Enter = Senden ein/aus, `s` Status, `q` Ende. **Vorher den Desktop-Client mit
derselben DMR-ID beenden** (siehe oben).

**Befund 04.12.2026:** Ohne `config/audio.local.json` nahm die Wiedergabe HDMI
(Standardgerät) → „Standard-Wiedergabegerät konnte nicht geöffnet werden“.
Lösung: in der Web-Verwaltung „USB Audio Device: - (hw:2,0)“ für beide wählen. Die
Soundkarte meldet sich in PipeWire als **Unitek Y-247A**. Danach: Senden läuft,
Papagei-Antwort zuerst nicht gehört, BrandMeister „Last Heard“ zeigte nichts.
**Ursache:** Der Windows-Dienst UDPProvider am PC war mit derselben DMR-ID
angemeldet. Mit `Stop-Service UDPProvider` kommt der Papagei am Pi 5 zurück –
**erster Funktest DigiFunk erfolgreich (04.12.2026)**. `--box` schreibt keine
Protokolldatei (nur Konsole).

## 9. Eigene Hotspot-Kennung (ab 0.2.1.214)

Damit DigiFunk und der PC (UDPProvider) gleichzeitig angemeldet sein können:

```bash
cd ~/CarenDMR
git pull
.venv/bin/python main.py --box-web
```

In **DMR-Station** als DMR-ID die 9-stellige Kennung eintragen, z. B. `263219802`
(DMR-ID 2632198 + Zusatz 02; Zusatz im BrandMeister-Selfcare frei wählen, keiner
doppelt). Kennwort leer lassen = bleibt. Speichern, Strg+C, dann Papagei-Test
(Abschnitt 8) – diesmal mit laufendem UDPProvider am PC.

## 10. Sprachassistent „Hey Digi“ (ab 0.2.1.235)

Offline-Spracherkennung (Vosk, Modell `vosk-model-small-de-0.15`) und Quittung per
Sprache (Piper, Stimme thorsten; ohne Piper spricht espeak-ng). Einmal einrichten:

```bash
cd ~/CarenDMR
git pull
bash packaging/install_digifunk.sh --sprache
```

Modelle liegen danach in `~/CarenDMR/voices/` (nicht im Repository). Danach in DigiFunk:
**Menü → System → Einstellungen**:

- **Sprachassistent: ein/aus** (Vorgabe aus).
- **Weckwort „Hey Digi“: ein/aus.** Ein: DigiFunk hört über das Mikrofon der Audio-Seite
  (Elektret an der USB-Soundkarte) mit. „Hey Digi, Lautstärke achtzig“ führt sofort aus;
  nur „Hey Digi“ → kurzer Ton und Anzeige „Ich höre …“, dann den Befehl sprechen (bis 5 s).
- **Beim Empfang zuhören: ein/aus** (Vorgabe ein, ab 0.2.1.239) – siehe unten.
- **Quittung: Anzeige / Sprache / Anzeige und Sprache.**
- Ohne Weckwort: eine Taste mit **„Sprachbefehl“** belegen (Menü → Tasten belegen),
  an der Tastatur **V**. Drücken, dann sprechen; eine Sprechpause beendet den Befehl.

Zugehört wird **nie während des Sendens** (PTT schließt das Mikrofon sofort) und nicht
während der Mikrofon-Test läuft. Die Sprechtaste gibt vor der Aufnahme ebenfalls den kurzen Ton.

**Beim Empfang (ab 0.2.1.239, „wie im Auto“):** DigiFunk kennt den Ton, den es gerade abspielt,
und rechnet ihn aus dem Mikrofon heraus (Echo-Unterdrückung, Paket `livekit` – kommt mit
`install_digifunk.sh --sprache`). Bleibt danach die eigene Stimme übrig, wird der Empfang
sofort leiser (Absenken auf 15 %), solange man spricht und der Befehl läuft. Beim Empfang
muss die Befehlserkennung „hey digi“ deutlich hören, sonst bleibt DigiFunk still (Gespräche
im Raum sollen nichts umschalten). Geht der Befehl im Funk unter: „Hey Digi“ sagen, Ton
abwarten, dann den Befehl bei leisem Empfang. Fehlt `livekit` oder ist „Beim Empfang
zuhören“ aus, pausiert das Weckwort beim Empfang wie bisher (Einstellungen zeigt „Echo-
Unterdrückung fehlt“). Probe vorab mit Testsätzen und nachgebildetem Raumhall (nicht am Pi):
6 von 6 Befehlen beim laufenden Empfang erkannt; von 6 Gegenproben schaltete keine etwas
um, zwei gaben nur den Ton.

Befehle (deutsch): „Talkgroup neun eins“, „T G zwei sechs zwei“, „Papagei“, Name eines
Favoriten, „Favorit eins“ … „vier“ (= FAV 1–4), „Lautstärke achtzig“ (bis zehn zählt
zehnfach: „Lautstärke acht“ = 80 %; „acht Prozent“ = 8 %), „lauter“, „leiser“, „stumm“,
„Ton an“, „A G C ein/aus“ bzw. „Automatik ein/aus“, „wer war das“, „wo bin ich“, „Hilfe“,
„abbrechen“.

**Weckwort-Probe (06.12.2026, gesprochene Testsätze, nicht am Pi):** Vosk schreibt „Hey Digi“
ohne festen Wortschatz als „heidi“ – 9 von 9 Weckwort-Sätzen erkannt, 0 von 10 Gegenproben
ausgelöst („Hallo Dieter …“, „Digitalfunk macht Spaß“, „Kennst du die Diggi-Sendung?“).
Mit festem Wortschatz löste dagegen fast jeder Satz aus; darum wird das Weckwort frei
gesucht und erst der Befehl mit festem Wortschatz erkannt.

**Am Pi (Sprachtest 06.12.2026, Elektret-Mikrofon):** „heidi“ kam nie; Vosk schrieb „hey d“,
„hey d g“, „hey die g“, „hey digital“, „hey digi“ (unsicher) oder „handy“. Seit 0.2.1.237 gilt
darum jeder Satz mit „hey/hei/hi“ + d-Laut (nicht „hey du …“, „hey, die Diagnose …“) oder
„handy“ als **Weckwort-Kandidat**. Bestätigt wird er erst durch die Befehlserkennung: Nur ein
gültiger Befehl wird ausgeführt; nur „Hey Digi“ → „Ich höre …“; sonst bleibt DigiFunk still
(keine Meldung bei Fehlauslösung). „A G C“ bzw. „Automatik“ nur mit „ein“ oder „aus“.
Seit 0.2.1.238 zählen auch „hey idee“, „hey g“, „herr d“ und kurze Silben wie „a d“ (diese nur
als „Hey Digi“ allein, wenn die Befehlserkennung „digi“ hört).
Löst es zu oft aus: Weckwort aus und Sprechtaste nutzen.

**Quittung per Sprache (ab 0.2.1.238):** Der Empfang hält die USB-Soundkarte während der ganzen
Verbindung offen; ein eigener Wiedergabestrom bekam „Device unavailable“ (Protokoll
„Quittung nicht gesprochen“). Die Ansage wird darum in den offenen Empfangs-Ausgang gemischt –
auch bei „Stumm“, mit der eingestellten Lautstärke (mindestens 30 %). Ohne Verbindung spielt sie
direkt. Seit 0.2.1.239 auch während eines Empfangs (der Empfang wird dabei abgesenkt).
Protokoll: `logs/digifunk.log` (Zeilen „Sprachassistent bereit“, „Weckwort: hört zu/pausiert“,
„Weckwort-Kandidat gehört“, „… ohne Befehl verworfen“, „Sprachbefehl: …“, „Absenken: eigene
Sprache beim Empfang“, „Echo-Unterdrückung bereit“ bzw. „… nicht verfügbar“). Gesprochenes ohne Weckwort kommt nicht ins Protokoll.

**Sprachtest (ab 0.2.1.236):** prüft genau den Weg von DigiFunk, ohne zu funken. DigiFunk
vorher beenden (das Mikrofon geht nur einmal auf), dann:

```bash
cd ~/CarenDMR
.venv/bin/python main.py --digifunk-sprachtest
```

Angezeigt werden alle paar Sekunden der Mikrofon-Pegel, jeder gehörte Satz mit Sicherheit
je Wort und „Weckwort: Kandidat/nein“, nach dem Weckwort der erkannte Befehl mit der
Quittung, die DigiFunk zeigen würde (ausgeführt wird nichts). „Hey Digi“ erscheint z. B. als
„hey d“ oder „handy“ – das ist richtig. Ende mit Strg+C.
(`--box-voice-test` ist der Test der Box: Er kennt „Hey Digi“ nicht und macht daraus „t g“.)

## 11. Logbuch: ADIF und QRZ.com (ab 0.2.1.240)

Menü → **Logbuch** zeigt die zuletzt gehörten Stationen. Station wählen, **„QSO loggen“**,
Rückfrage mit „Ja“ bestätigen. Jedes geloggte QSO steht in `~/CarenDMR/data/digifunk_qsos.adi`
(z. B. per USB-Stick in jedes Logbuchprogramm einlesen). Geloggt wird nur, wenn das Rufzeichen
der Gegenstation bekannt ist (Kontaktdaten aktuell?).

Schneller: eine Taste mit **„QSO loggen“** belegen (Menü → Tasten) oder „Hey Digi, QSO loggen“ sagen
(ab 0.2.1.242) – das loggt die zuletzt gehörte Station; dieselbe Station wird nicht zweimal in 5 Minuten geloggt.

Unter **Logbuch → Logbuch-Einstellungen** (Eingabe über die Bildschirmtastatur oder eine USB-Tastatur):

- **ADIF per UDP:** UDP-Empfänger auf den PC mit dem Logbuchprogramm stellen, z. B.
  `192.168.1.20:2237`, dann einschalten. Im Logbuchprogramm den WSJT-X-UDP-Empfang auf
  diesen Port einstellen. UDP meldet nur „gesendet“ – ob es ankam, zeigt das Logbuchprogramm.
- **QRZ.com:** „QRZ-Schlüssel eingeben“ – den API Access Key aus QRZ.com (Logbook → Settings).
  Er wird nur in `config/qrz_logbook.local.json` gespeichert. Der Upload läuft im Hintergrund;
  danach zeigt die Liste „QRZ ✓“. Fehlgeschlagenes mit **„An QRZ.com senden“** nachholen.

Protokoll: `logs/digifunk.log`, Zeile „Logbuch: QSO mit … geloggt (UDP: …, QRZ: …)“.

**Rückruf (ab 0.2.1.245):** In der Logbuch-Liste eine Station markieren, dann **„Privat anrufen“**
(Privatruf an ihre DMR-ID) oder **„Auf ihre TG …“**. **„Station eingeben …“** nimmt ein Rufzeichen
(über die Kontaktdaten; mehrere DMR-IDs → Auswahl) oder direkt eine DMR-ID. Gesendet wird erst mit
PTT. Die Hauptansicht zeigt „☎ DO4ADK“ und „zurück: …“; die Taste **„zurück“** (L1 lang, Esc) führt
zum vorigen Kanal. Frei belegbar: **„Rückruf (privat)“** ruft die zuletzt gehörte Station.
Nicht jeder Hotspot der Gegenstation nimmt Privatrufe an.

Per Sprache (ab 0.2.1.246): **„Hey Digi, ruf Delta Oscar vier Alpha Delta Kilo“** (ICAO-Alphabet,
Ziffern einzeln) oder **„… ruf zwei sechs zwei eins zwei drei vier“** (DMR-ID), **„Hey Digi, Rückruf“**
(zuletzt gehörte Station) und **„Hey Digi, zurück“**. Ohne Rückfrage – gesendet wird erst mit PTT.
Rufzeichen in der Quittung werden buchstabiert gesprochen.

**Mehr zur Station (ab 0.2.1.249):** Unter dem Empfang steht eine zweite Zeile: **„✓ gearbeitet
03.12.2026“** (aus dem Logbuch, „QSO loggen“) oder **„noch nicht gearbeitet“**, dazu **Entfernung und
Richtung**, z. B. „480 km S (196°)“. Land, Name und Ort kommen wie bisher aus den Kontaktdaten.
Entfernung/Richtung braucht zweierlei unter **Logbuch → Logbuch-Einstellungen**:

- **„QRZ-Abfrage einrichten“** – QRZ.com-Benutzername und -Passwort (XML-Abfrage, dieselbe Datei
  `config/qrz.local.json` wie der Desktop; das Passwort wird nie angezeigt). Das ist **nicht** der
  API-Schlüssel fürs QRZ-Logbuch.
- **„Eigener Locator“** – z. B. `JO62QM`; leer lassen, wenn in der Station schon ein Standort steht.

Fehlt eins davon, zeigt die Zeile einen kurzen Hinweis statt der Entfernung. Liefert QRZ.com für eine
Station keinen Standort (je nach Datensatz und QRZ-Abo), fehlt die Angabe ohne Hinweis.

## 12. Funkrunden (ab 0.2.1.247)

**Menü → Kachel „Funkrunden“** (bis 0.2.1.247: Favoriten → „Funkrunden …“): Runde anlegen mit Name, Talkgroup, Zeitschlitz, Wochentagen und
Uhrzeit. DigiFunk **erinnert** vorher (aus, 5, 10, 15 oder 30 Minuten) und **schaltet zur Uhrzeit auf
die TG um** (abschaltbar: „nur erinnern“). **Gesendet wird nie automatisch.** Läuft gerade eine
Sendung, wartet die Umschaltung bis danach; bis 10 Minuten nach Beginn wird noch umgeschaltet.
Die Taste **„zurück“** (oder „Hey Digi, zurück“) führt zum Kanal vor der Runde. Meldungen erscheinen
20 Sekunden in der Hauptansicht und werden bei Rückmeldung „Sprache“ auch gesprochen.

**Aufzeichnen (ab 0.2.1.248):** In der Runde „Aufzeichnen“ auf 30, 60, 90 oder 120 Minuten stellen.
Ab Beginn der Runde wird für diese Zeit aufgenommen – nur der Empfang auf der TG der Runde und die
eigenen Durchgänge, solange DigiFunk auf dieser TG steht. Lange Pausen werden auf 1 Sekunde gekürzt.
Die Hauptansicht zeigt „● Aufnahme, noch N Min.“; eine Taste mit **„Aufnahme“** belegen (Menü →
Tasten) beendet sie vorzeitig, Programmende schließt sie ebenfalls ab. Die Datei liegt im Datenordner
unter `Mitschnitte/Funkrunde_<Datum>_<Uhrzeit>_<Name>.wav` (8 kHz, mono, ca. 1 MB je Minute Ton).
Ohne jeden Ton bleibt keine Datei liegen.

Die **Sprache der Oberfläche** steht seit 0.2.1.248 unter **Menü → Einstellungen** (oberster Knopf).

Gespeichert in `config/digifunk_runden.local.json`. Uhrzeit des Pi prüfen:

```bash
timedatectl
```

## 13. Verbindungsüberwachung (ab 0.2.1.250)

Antwortet der BrandMeister-Server 30 Sekunden nicht, meldet DigiFunk **„Verbindung verloren“** mit
Grund (Internet, Server, Anmeldung, Station) – angezeigt und bei Quittung „Sprache“ auch gesprochen –
und verbindet **selbst neu**: nach 5, 10, 20, 30, 60 Sekunden, danach jede Minute, immer mit dem
gewählten Kanal. Die Statuszeile zeigt „Fehler · neuer Versuch in … s“. Klappt es, kommt
„Wieder verbunden: …“. Protokoll: `logs/digifunk.log` („Verbindung verloren“, „Neu verbinden, Versuch …“).

Test ohne Eingriff am Router: WLAN bzw. Netzwerkkabel für eine Minute trennen, dann wieder verbinden.

## 14. Kanalpakete und Sicherung (ab 0.2.1.251)

**Menü → Favoriten → „Pakete …“.**

- **Als Paket speichern …** – Name eingeben (z. B. „Niedersachsen“, „Urlaub Bayern“). Das Paket enthält
  DMR-Favoriten, Hotlist (FAV 1–4) und Funkrunden, **keine** persönlichen Daten. So lassen sich mehrere
  Regionen vorbereiten und mit **Laden** wechseln. Vor jedem Laden legt DigiFunk automatisch
  „Vorher …“ an – ein versehentliches Laden lässt sich so rückgängig machen.
- **Gerät sichern** – zusätzlich Station (ohne Passwort), Einstellungen und Tasten. Nur für dieses
  Gerät bzw. ein Ersatzgerät; nach dem Laden einer Sicherung startet DigiFunk neu. Das vorhandene
  Passwort bleibt erhalten.
- Archiv im Datenordner unter `Pakete/`.

**Weitergeben … / Holen …**

- **USB-Stick:** einstecken, er erscheint automatisch unter `/media/<Benutzer>/<Name>`. DigiFunk legt
  dort den Ordner `CarenDMR-Pakete` an; beim Holen werden auch Dateien direkt im Stick-Hauptordner
  gefunden. Vor dem Abziehen ein paar Sekunden warten.
- **Heimnetz:** einen Netzwerkordner muss das System einbinden (z. B. `/mnt/funk`), dann unter
  „Heimnetz-Ordner einrichten“ den vollständigen Pfad eintragen. Ordner prüfen:

```bash
ls /media/$USER
```

**Carens Box:** Ein Paket (nicht die Gerätesicherung) passt in die Box: Web-Verwaltung → System →
„Sicherung einspielen“, Datei wählen. Übernommen werden nur DMR-Favoriten und Hotlist; FM, Station,
Audio und Passwort der Box bleiben. Danach „Betrieb neu starten“. Eine Gerätesicherung lehnt die Box ab.

## 15. Zum Desktop wechseln (ab 0.2.1.252)

**R1 und R6 zusammen 5 Sekunden halten** (an der Tastatur **Strg+Alt+D**). Es kommt die Rückfrage
„Zum Desktop wechseln?“ – „Nein“ ist vorausgewählt, mit dem Drehregler auf „Ja“ drehen und drücken.
DigiFunk beendet dann ein laufendes Senden und schließt sich; der Pi-Desktop ist frei für die Wartung.
Zurück zu DigiFunk: Pi neu starten (Autostart) oder im Terminal:

```bash
cd ~/CarenDMR
.venv/bin/python main.py --digifunk
```

## 16. Neustart und Herunterfahren aus dem Menü (ab 0.2.1.253)

Menü → System → „Neustart (Gerät)“ / „Herunterfahren“ versucht zuerst `systemctl` ohne sudo
(geht, wenn die angemeldete Desktop-Sitzung das darf), dann `sudo -n` (ohne Kennwort-Abfrage).
Geht beides nicht, steht der Grund in der Meldung und in `logs/digifunk.log`.

Prüfen, ob sudo ohne Kennwort geht (Ausgabe `ok` = geht):

```bash
cd ~/CarenDMR
sudo -n true && echo ok
```

Kommt stattdessen „a password is required“, nur diese zwei Befehle ohne Kennwort freigeben:

```bash
cd ~/CarenDMR
command -v systemctl
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl reboot, /usr/bin/systemctl poweroff" | sudo tee /etc/sudoers.d/digifunk-power
sudo chmod 440 /etc/sudoers.d/digifunk-power
sudo visudo -c
```

`command -v systemctl` muss `/usr/bin/systemctl` zeigen (sonst den Pfad in der Zeile anpassen);
`visudo -c` muss „parsed OK“ melden.

## 17. Gerätebetrieb ohne Desktop (ab 0.2.1.254)

Nach dem Einschalten erscheint gleich DigiFunk, der Pi-Desktop ist nicht zu sehen. Voraussetzung:
automatische Anmeldung am Desktop (bei DigiFunk Standard). **Einmal einrichten** (sudo fragt nach
dem Kennwort; legt auch das DigiFunk-Symbol auf den Desktop):

```bash
cd ~/CarenDMR
git pull
bash packaging/digifunk_geraetebetrieb.sh einrichten
sudo reboot
```

- **Zum Desktop:** R1 + R6 (Gehäuse: F1 + F9) zusammen 5 s halten (oder Strg+Alt+D), Rückfrage mit „Ja“. Auch
  „Programm beenden“ oder ein Absturz führen zum Desktop – der Bildschirm bleibt nie leer.
- **Zurück zu DigiFunk:** Symbol „DigiFunk“ auf dem Desktop doppelt antippen, oder Pi neu starten.
- **Ein/aus:** Menü → System → „Gerätebetrieb (ohne Desktop)“, gilt ab dem nächsten Einschalten.
  Aus = normaler Pi-Desktop, DigiFunk startet danach per Autostart.
- **Ganz entfernen** (stellt die Pi-Sitzung `rpd-labwc` wieder her):

```bash
cd ~/CarenDMR
bash packaging/digifunk_geraetebetrieb.sh entfernen
```

- Stand anzeigen: `bash packaging/digifunk_geraetebetrieb.sh status`. Protokoll der Sitzung:
  `logs/digifunk-sitzung.log`. Notfall ohne Bildschirm: per SSH `entfernen` ausführen, dann
  `sudo reboot`.
