# CarenDMR.box – eigenständiger DMR-Client auf dem Raspberry Pi (Konzept, Stand 27.11.2026)

Ziel: ein kleines Gerät ohne Bildschirm, das per WLAN ins Internet geht, sich bei
BrandMeister anmeldet und vollständig ohne PC DMR-Betrieb ermöglicht. Bedienung über
Tasten und PTT direkt an der Box (kein Drehknopf),
alle Rückmeldungen per Sprachausgabe. Verwaltung über eine Web-Oberfläche im
Heimnetz (wie bei der FRITZ!Box).

Umsetzung erst nach „jetzt umsetzen“. Bis dahin werden hier Wünsche gesammelt.

## Entschieden

- **Entwicklungsgerät: Raspberry Pi 4 Model B, 1 GB, mit Lüfter** (bestellt).
  Netzteil 5,1 V / 3 A USB-C (offizielles Netzteil empfohlen).
- **Zielgerät: Raspberry Pi 4 Model B** (entschieden 29.11.2026). Das Box-Gehäuse
  (`hardware/box/cad/`) ist für den Pi 4B konstruiert.
- **Raspberry Pi Zero 2 W: kein Ziel mehr** (entschieden 29.11.2026). Gründe:
  CPU (4 × A53, 1 GHz) grob 2,5–3-mal langsamer pro Kern, nur 512 MB RAM;
  Piper-Ansage am Pi 4 gemessen ca. 1,3 s, auf dem Zero geschätzt 4–5 s; das
  Box-Programm braucht am Pi 4 gemessen 18–45 % eines Kerns. Höchstens später als
  Experiment für eine abgespeckte Mini-Box (espeak oder vorab erzeugte Ansagen).
- **Option Raspberry Pi 5** (29.11.2026), nur falls der Pi 4B nicht reicht: deutlich
  schneller, eigener Ein/Aus-Taster (J2) – löst das Einschalten per Taste; dafür
  5 V/5 A-Netzteil, Aktivkühler und angepasste Gehäuse-Rückwand. Details in
  `docs/offene-punkte.md` (Ideen / später).
- **Betriebssystem: Raspberry Pi OS Lite, 64 Bit**, ohne Desktop.
- **Codec wie im Desktop-Client:** MD380-Emulation per dynarmic, Firmware wird
  **nicht** ausgeliefert, sondern bei der Einrichtung von der Box selbst
  heruntergeladen (gleiche Quellen und SHA-256 wie in `CLAUDE.md`).
  Grundlage für den ARM64-Build: Branch `feature/android-arm64-prototype`.
- **Der Raspberry Pi übernimmt alles, kein RP2040 in der Box.** Funktionstasten,
  PTT-Leiste und Vibrationsmodul hängen direkt an den
  GPIO-Pins des Pi. Quittungstöne kommen über den Box-Lautsprecher (kein PAM8302
  nötig). Tasten, Braille und Kappenformen wie im Tastenfeld-Konzept.
- Das RP2040-Tastenfeld (`docs/TASTENFELD_KONZEPT.md`) bleibt ein eigenes Gerät
  für den PC.
- **Verwaltung:** Web-Oberfläche im Heimnetz, kein Bildschirm an der Box.
- **Alles in einem Gehäuse:** Pi, I2S-Verstärker MAX98357A, Lautsprecher,
  I2S-Mikrofon INMP441, Tasten, PTT, Vibration – **keine USB-Soundkarte**
  (Ton über die GPIO-Leiste seit 01.12.2026, `hardware/box/VERDRAHTUNG_PI4B.md`). Headset wahlweise per USB oder Bluetooth.
  Ein Netzteil, ein Gerät.
- **Gerätename im Netz: `carendmr-box`**, Web-Verwaltung unter
  `http://carendmr-box.local`.
- **Web-Verwaltung über HTTP** (kein HTTPS) – nur im Heimnetz, Begründung unter
  „Sicherheit“.
- **Umfang: nur Betrieb.** Kein QRZ, kein Logbuch, kein ADIF, kein TG-Monitor,
  kein Audio-Benchmark, kein Audio-Labor, keine Last-Heard-Überwachung.

## Umfang der Box

| Enthalten | Nicht enthalten |
|---|---|
| BrandMeister-Anmeldung (Homebrew/MMDVM) | QRZ-Abfrage, QRZ-Karte |
| Empfang und Senden (PTT), TX-Zeitlimit | Logbuch, QSO-Sync, ADIF-UDP |
| Talkgroup-Favoriten (vorbelegt), Papagei 9990 als Privatruf | TG-Monitor, Monitoring |
| Lautstärke, Mikrofonpegel | Audio-Benchmark, Audio-Coach, Tuner |
| Sprachansagen (Status, Menü, Rufzeichen der Gegenstation) | Qt-Oberflächen |
| Codec-Einrichtung (Download) | |
| Web-Verwaltung, Update, Sicherung | |

Vorbelegte Talkgroups wie im Desktop-Client (`config/favorites.default.json`):
91 World-wide, 9990 Papagei (privat), 262 Deutschland, 2623 Niedersachsen/Bremen.

## Erreichbarkeit der Web-Oberfläche

Entschieden: **`http://carendmr-box.local`** (mDNS über Avahi auf der Box). Das
funktioniert ohne Router-Einstellung unter Windows 10/11, macOS und iOS; Android
im Test prüfen. Eine Adresse wie `carendmr.box` geht im Heimnetz nicht von allein,
weil die Box dort nicht der Namensdienst (DNS) ist.

Im **Einrichtungsmodus** spannt die Box ihr eigenes WLAN „CarenDMR-Box“ auf und ist
dort selbst Namensdienst; jede Adresse führt auf die Einrichtungsseite (Captive
Portal, öffnet sich auf dem Handy meist von selbst).

Zusätzlich sagt die Box ihre Adresse auf Tastendruck an
(„CarenDMR ist erreichbar unter carendmr minus box Punkt local, IP 192.168.178.42“).

## Einrichtungsmodus (Erststart / kein WLAN bekannt)

- Box startet ohne bekanntes WLAN → eigenes WLAN „CarenDMR-Box“ mit Kennwort
  (Kennwort steht auf dem Gehäuse, auch in Braille) → Ansage „Einrichtungsmodus“.
- Einrichtungsseite: Heim-WLAN wählen und Kennwort eingeben → Box verbindet sich
  und sagt die neue Adresse an.
- Manuell erreichbar über eine Tastenkombination an der Box (z. B. lang drücken
  beim Einschalten), falls das WLAN gewechselt werden muss.
- Rückfall ohne Handy: USB-Stick mit `carendmr-box.local.json` (WLAN, Station);
  die Box liest ihn beim Einstecken ein und bestätigt per Ansage.

## Einrichtungsassistent (Web-App, entschieden 27.11.2026)

Beim ersten Aufruf der Web-App führt ein Assistent Schritt für Schritt durch die
Erstinstallation. Er ist **jederzeit abbrechbar**: Erledigte Schritte bleiben
gespeichert, beim nächsten Aufruf geht es an derselben Stelle weiter
(„Einrichtung fortsetzen“). Einzelne Schritte lassen sich überspringen, z. B. nur
FM ohne DMR. Später über „System → Einrichtung erneut starten“ wiederholbar.

1. **Verwaltungskennwort** festlegen.
2. **WLAN** (im Einrichtungsmodus): Heimnetz wählen, Kennwort.
3. **Netze wählen:** DMR, FM-Funknetz oder beide.
4. **DMR:** Rufzeichen, DMR-ID, Hotspot-Passwort, Server; Verbindungstest.
5. **Sprach-Codec (nur DMR):** Firmware herunterladen und prüfen.
6. **FM-Funknetz:** Rufzeichen (`DK7EE-TRX`), Key, Server, Port; Verbindungstest.
7. **Audio:** Lautsprecher-Probeton, Mikrofon-Probeaufnahme mit Wiedergabe.
8. **Favoriten je Netz:** Liste anlegen (aus Talkgroup-Katalog, Vorschlägen oder
   Import), Reihenfolge festlegen.
9. **FAV 1–4 je Netz:** aus der Favoritenliste belegen (darf leer bleiben).
10. **Zusammenfassung:** alles auf einer Seite, „Fertig“; die Box sagt
    „Einrichtung abgeschlossen“ an.

Barrierefrei wie die übrige Web-App: jeder Schritt eine Seite mit Überschrift
„Schritt 3 von 10“, Fehler als Text am Feld, „Zurück“, „Weiter“, „Überspringen“,
„Abbrechen“.

## Seiten der Web-Verwaltung

1. **Übersicht** – Verbindungsstatus (WLAN, BrandMeister), aktuelle Talkgroup,
   Version, Codec eingerichtet ja/nein.
2. **Station** – Rufzeichen, DMR-ID, Hotspot-Kennwort BrandMeister, Server
   (Vorgabe `master2.bm262.de`, Port 62031), Verbindungstest.
3. **WLAN** – Netzwerke suchen, verbinden, gespeicherte Netze verwalten.
4. **Sprach-Codec** – Firmware herunterladen bzw. eigene Dateien hochladen,
   Prüfung per SHA-256 (gleiche Logik wie `codec_setup_service.py`).
5. **Audio** – Ausgabe- und Eingabegerät, Lautstärke, Mikrofonpegel, Testton,
   Mikrofontest (Aufnahme und Wiedergabe), TX-Zeitlimit.
6. **Talkgroups** – Favoritenliste (vorbelegt), hinzufügen, entfernen, sortieren,
   Name für die Ansage; 9990 automatisch Privatruf (`channel_rules.py`).
7. **Bedienung** – Tastenbelegung (kurz/lang), Ansagegeschwindigkeit, Stimme,
   Ansage-Lautstärke.
8. **System** – Update suchen und installieren, Neustart, Herunterfahren,
   Einstellungen sichern/wiederherstellen (ohne Kennwörter), Protokoll für die
   Fehlersuche herunterladen, Verwaltungskennwort ändern.

Barrierefreiheit (ADR-0014 gilt auch hier): schlichtes, semantisches HTML,
jedes Feld mit Beschriftung, Überschriften-Struktur, Fehlermeldungen als Text am
Feld, ohne Maus bedienbar, getestet mit NVDA, VoiceOver und TalkBack. Seiten
funktionieren auch ohne JavaScript.

## Sicherheit

- Verwaltungskennwort wird bei der Einrichtung festgelegt; ohne Anmeldung nur die
  Übersicht (oder gar nichts) sichtbar.
- Kennwörter (BrandMeister, WLAN, Verwaltung) sind **nur schreibbar**: Die Seite
  zeigt nie ein gespeichertes Kennwort an, nur „gesetzt“.
- Zugangsdaten liegen auf der Box in `*.local.json`, Rechte nur für den
  CarenDMR-Dienst.
- Web-Oberfläche nur im lokalen Netz, keine Portfreigabe nötig.
- **HTTP im Heimnetz (entschieden).** HTTPS bräuchte ein selbst signiertes
  Zertifikat; die Browser-Warnungen sind für Blinde schwer zu bestätigen. Das WLAN
  selbst ist per WPA2/WPA3 verschlüsselt. Restrisiko: Ein anderes Gerät im selben
  Heimnetz könnte Eingaben mitlesen – vertretbar, weil Kennwörter nur selten
  eingegeben werden und nie angezeigt werden. Keine Portfreigabe ins Internet.
- Im Einrichtungsmodus ist das Box-WLAN „CarenDMR-Box“ mit Kennwort geschützt.
- Sicherungsdatei enthält keine Kennwörter.

## Bedienung an der Box

### 12-Tasten-Belegung (gebautes Layout, entschieden 29.11.2026)

Caren hat das Tastenfeld aus dem ersten Entwurf mit **12 Tasten** gebaut (nicht 13).
Alle Box-Funktionen passen über kurz/lang/doppelt darauf. Diese Belegung gilt für
die gebaute Box; die 13-Tasten-Variante weiter unten bleibt als Entwurf stehen.

| Taste | kurz | lang | doppelt |
|---|---|---|---|
| PTT | senden (halten) | – | – |
| 1–4 | Hotlist-Platz wählen | Favorit auf diesen Platz speichern | – |
| ▲ / ▼ Talk | blättern + ansagen | – | angesagten Favoriten wählen |
| + / − | lauter / leiser | – | – |
| **+ und − zusammen** | AGC ein/aus: „AGC eingeschaltet“ (1× Vibration) / „AGC ausgeschaltet“ (2×), gespeichert | – | – |
| • Info | „Wo bin ich“ (Netz, TG, Lautstärke) | voller Status (WLAN, Version, Web-Adresse) | letzte Ansage wiederholen |
| X | „Wer war das?“ (letzte Station) | **halten = Talkgroup-Nummer eingeben** (siehe unten) | Netz wechseln (DMR/FM) |
| ◯ großer Kreis | Empfang stumm/laut (nur RX; jede andere Taste hebt auf) | Herunterfahren (3 s) | dreimal: Web-Verwaltung ansagen |
| **Info und ◯ zusammen** | WLAN-Einrichtungs-Hotspot „CarenDMR-Setup“ öffnen (Funk so lange unterbrochen); nochmal zusammen = abbrechen | – | – |
| **Platz 1 und ◯ zusammen halten** | Box neu starten: beim Drücken „Neustart. Zum Bestätigen beide Tasten 3 Sekunden weiter halten.“, nach 3 s Neustart (wie `sudo reboot`); vorher loslassen = nichts | – | – |
| **X und Info zusammen halten** | Favorit löschen: beim Drücken „Favorit Testgruppe, 9931 löschen? Zum Bestätigen beide Tasten 3 Sekunden weiter halten.“, nach 3 s „Testgruppe gelöscht.“ + Vibration; vorher loslassen = nichts. Gelöscht wird der zuletzt mit ◀/▶ angesagte (oder per Nummer angelegte) Favorit, sonst der verbundene. Liegt er auf Platz 1–4, wird der Platz frei („Platz 2 ist jetzt frei.“); die Verbindung bleibt bis zum nächsten Wechsel. | – | – |

**Talkgroup-Nummer eingeben (0.2.1.201):** X halten → „Talkgroup eingeben.“ Solange X
gehalten wird, sind die anderen Tasten Ziffern: Platz 1–4 = 1–4, ◯ = 5, ◀ = 6, ▶ = 7,
− = 8, + = 9, Info = 0 (jede Ziffer wird angesagt, höchstens 7). PTT löscht die letzte
Ziffer (es wird nicht gesendet). X loslassen: vorhandener Favorit → wählen und
verbinden; neue Nummer → mit Namen aus der BrandMeister-Liste (sonst ohne) als
Favorit hinten anlegen (Zeitschlitz 2, Gruppe; 9990 privat) und verbinden. Danach
kann sie direkt mit Platz lang auf einen Hotlist-Platz. Ohne Ziffer = abgebrochen.
Nur im DMR-Netz.

- **Einschalten:** großer Kreis über die Hardware (GPIO3 / Pin 5 weckt den Pi aus
  dem Halt). Deshalb sollte der große Kreis an GPIO3 liegen.
- Tatsächliche Taste→GPIO-Zuordnung der gebauten Box (per `--box-selftest`
  aufgenommen, 29.11.2026):

  | Taste | GPIO | | Taste | GPIO |
  |---|---|---|---|---|
  | PTT | 4 | | ◀ links (zurück) | 6 |
  | Taste 1 | 17 | | ▶ rechts (vor) | 13 |
  | Taste 2 | 27 | | Info (•) | 23 |
  | Taste 3 | 22 | | X | 25 |
  | Taste 4 | 5 | | ◯ großer Kreis | 24 |
  | Laut (+) | 26 | | Leise (−) | 19 |

  Hinterlegt in `config/keypad.local.json` (Vorlage `keypad.example.json`).
  Offen: Der große Kreis liegt auf GPIO24, nicht GPIO3 – damit kann er die Box
  nicht aus dem Halt einschalten. Entweder auf GPIO3/Pin 5 umlegen oder zum
  Einschalten den Strom stecken.


- **Tastatur (entschieden 27.11.2026):** eigenständiger Client, jede Funktion mit
  eigener Taste, kein Drehknopf, keine externe PTT-Buchse.

  ```text
  [Ein/Aus]  [Info]   [Netz]   [Wer war das?]  [Wiederholen]
  [  1  ]    [  2  ]  [  3  ]  [  4  ]
  [  ◀  ]    [  ▶  ]  [  −  ]  [  +  ]
  [================== PTT ==================]
  ```

  | Taste | kurz | lang | doppelt |
  |---|---|---|---|
  | Ein/Aus | aus: Box startet · an: – | 3 s: herunterfahren mit Ansage | – |
  | Info | „Wo bin ich?“: Netz, Talkgroup, Lautstärke | voller Status: WLAN, Anmeldung, Web-Adresse, Version | – |
  | Netz | DMR ↔ FM-Funknetz wechseln, Ansage | – | – |
  | Wer war das? | zuletzt gehörte Station: Rufzeichen, Name, Talkgroup, vor wie vielen Sekunden | die letzten fünf Stationen | – |
  | Wiederholen | letzte Ansage wiederholen | – | – |
  | 1–4 | Hotlist-Platz wählen | 1,5 s: angesagten Favoriten speichern | – |
  | ◀ / ▶ | blättern, Eintrag ansagen | Reserve | angesagten Eintrag wählen |
  | − / + | Empfang leiser/lauter, Pegel ansagen | – | – |
  | PTT | senden, solange gedrückt | – | – |

  - Ein/Aus an **GPIO3**: Der Pi 4 startet aus dem heruntergefahrenen Zustand,
    wenn GPIO3 auf Masse gezogen wird (Overlay `gpio-shutdown`). Ganz stromlos nur
    durch Ziehen des Netzteils.
  - Jeder Tastendruck unterbricht eine laufende Ansage; PTT wirkt immer sofort.
  - Zusammen 13 Tasten + PTT, alle an GPIO des Pi.

### GPIO-Belegung (Vorschlag, Stand 28.11.2026 – vor dem Löten mit dem Lüfter abgleichen)

**Verdrahtung der gebauten Box mit Bildern: `hardware/box/VERDRAHTUNG_PI4B.md`.**

Tasten schalten gegen Masse (GND); der Pi nutzt interne Pull-ups
(`gpiozero`/`RPi.GPIO`, Pull-up, aktiv bei LOW). Angaben in BCM-Nummer und
physischem Pin der 40-poligen Leiste.

**Gelötet wird nach dem physischen Pin (erste Spalte).** Die BCM-Nummer braucht
nur die Software. Achtung: BCM-Nummer ≠ physischer Pin (z. B. BCM-GPIO20 liegt auf
physischem Pin 38, nicht auf Pin 20).

| Physischer Pin | Funktion | GPIO (BCM, für Software) |
|---|---|---|
| 5 | Ein/Aus | GPIO3 |
| 7 | PTT | GPIO4 |
| 11 | Taste 1 | GPIO17 |
| 13 | Taste 2 | GPIO27 |
| 15 | Taste 3 | GPIO22 |
| 29 | Taste 4 | GPIO5 |
| 31 | ◀ links (blättern) | GPIO6 |
| 33 | ▶ rechts (blättern) | GPIO13 |
| 35 | − leiser | GPIO19 |
| 37 | + lauter | GPIO26 |
| 16 | Info / Wo bin ich | GPIO23 |
| 18 | Netz (DMR/FM) | GPIO24 |
| 22 | Wer war das? | GPIO25 |
| 32 | Wiederholen | GPIO12 |
| 36 | Vibrationsmodul IN | GPIO16 |
| 38 | Verstärker PAM8302 SD (stumm, später) | GPIO20 |
| 9, 14, 25, 30, 34, 39 | Masse (GND) – frei nutzbar | – |

> **Überholt seit 0.2.1.164:** Diese Tabelle ist der 13-Tasten-Entwurf. Für die
> gebaute Box mit 12 Tasten gilt `hardware/box/VERDRAHTUNG_PI4B.md`. Dort ist der
> Ton auf I2S umgestellt (GPIO18/19/20/21 = Pin 12/35/38/40); „− leiser" liegt auf
> Pin 32 (GPIO12), der PAM8302 entfällt.

Belegt durch Hardware (nicht für Tasten verwenden):
- **Pin 4 (5 V) und Pin 6 (GND): Lüfter.**
- **Pin 2 (5 V): Verstärker VIN.**
- **Pin 20 (GND): Verstärker GND.**

- **Ein/Aus an GPIO3 (Pin 5)** ist bewusst gewählt: Der Pi 4 startet aus dem
  heruntergefahrenen Zustand, wenn GPIO3 gegen Masse gezogen wird (Overlay
  `gpio-shutdown`). Dieselbe Taste fährt im Betrieb (3 s halten) herunter.
- **Lüfter zuerst prüfen:** Viele Lüfter hängen nur an 5 V und GND, dann kein
  Konflikt. Belegt der Lüfter einen GPIO, diesen hier meiden.
- Jede Taste: ein Draht an ihren GPIO, ein gemeinsamer Draht an eine GND-Leiste.

### Verstärker PAM8302 (Lautsprecher) – überholt

> **Überholt seit 0.2.1.164 (30.11./01.12.2026):** Die gebaute Box nutzt den
> I2S-Verstärker MAX98357A an der GPIO-Leiste, keinen PAM8302 und keine
> Soundkarte. Gültig: `hardware/box/VERDRAHTUNG_PI4B.md`, Abschnitt 3.
> Der folgende Text bleibt nur als Entwicklungsgeschichte stehen.

- Eingang von der **grünen** Buchse der Soundkarte: Plus (Spitze+Ring) an **A+**,
  Masse (Schaft) an **A−**.
- **VIN** an 5 V (Pin 2, weil Pin 4 der Lüfter belegt), **GND** an Pin 20.
- **OUT+** und **OUT−** an den Lautsprecher – **OUT− nie an Masse** (Brückenausgang).
- **SD** (Stummschaltung): fürs Erste an **VIN** (Verstärker immer an). Später an den
  physischen **Pin 38** (BCM-GPIO20), damit die Box zwischen Tönen stummschaltet.
- Lautstärke grob am Trimmpoti, fein in der Software.

### Mikrofon gegen Brummen

- Hardware (größter Hebel): Kabel **kurz, verdrillt, geschirmt**, weg von Pi,
  Netzteil und Lüfter; Ferritkern hilft. Für die fertige Box geschirmtes Kabel.
- Software: Der DMR-/FM-Codec überträgt nur ~300–3400 Hz und schneidet 50/100-Hz-
  Brummen ohnehin. Die Sendebearbeitung von CarenDMR enthält zusätzlich einen
  Hochpass. **Zielkonflikt:** Sendebearbeitung aus = klarer, aber mehr Brummen;
  an = weniger Brummen, aber dumpfer. Entscheidung: aus lassen (klarer Klang) und
  das Brummen an der Quelle (geschirmtes Kabel) beseitigen.
- Pegel: Das INMP441 ist leise; angehoben wird mit „Mikrofon-Lautstärke (dB)“
  in der Web-Verwaltung (bis +24 dB), dazu der Eingangsgain des MD380-Encoders.
  (Früher, mit USB-Karte: ALSA-Capture per `amixer`.)

- **Quittung:** kurzer
  Vibrationsimpuls bei jedem Tastendruck, Quittung (hoch = OK, tiefer Doppelton +
  lange Vibration = Fehler) über Box-Lautsprecher und Vibrationsmodul.
- **Ansagen beim Einschalten:** „CarenDMR startet“ → „WLAN verbunden“ →
  „BrandMeister angemeldet, Talkgruppe Deutschland“. Fehler werden klar benannt
  („Kein WLAN – Einrichtungsmodus aktiv“).
- **Sprachausgabe:** Feste Texte (Menüpunkte, Statusmeldungen) als vorab erzeugte
  WAV-Dateien in guter Stimme; nur veränderliche Texte (Rufzeichen, Namen) live
  über espeak-ng bzw. Piper (auf dem Pi 4 ausreichend schnell).
- **Herunterfahren:** Ein/Aus 3 s halten → Ansage „Box fährt herunter“, damit
  die SD-Karte nicht beschädigt wird.

## Hardware

**Gültig für die gebaute Box:** Stückliste `docs/CARENDMR_BOX_STUECKLISTE.md`,
Verdrahtung `hardware/box/VERDRAHTUNG_PI4B.md`, Gehäuse `hardware/box/cad/README.md`
(`box2`) und Mikrofonhalter `hardware/mikrofon/cad/README.md`.

### Entwicklungsstand bis 30.11.2026 (überholt, nur Geschichte)

Die folgende Tabelle und „Audio-Verkabelung“ beschreiben den ersten Aufbau mit
USB-Soundkarte und PAM8302. Beides ist **nicht** in der Box verbaut.

| Teil | Zweck |
|---|---|
| Raspberry Pi 4 B, 1 GB, mit Lüfter | bestellt |
| Netzteil 5,1 V / 3 A, USB-C | Stromversorgung |
| microSD 16–32 GB (Markenkarte, A1) | System |
| USB-Soundkarte UGREEN Externe USB Soundkarte (Amazon B016CU2PEU, C-Media HS-100B, getrennte Buchsen Kopfhörer grün / Mikrofon rot, Mono-Mikrofon mit 3-poligem TRS-Stecker) – entschieden, beim Nutzer ggf. schon vorhanden (gekauft 02/2023) | Ein- und Ausgabe; Pi 4 hat keinen Mikrofoneingang |
| Verstärker PAM8302 (vorhanden/bestellt, 5 V, mono) | an den Kopfhörerausgang der Soundkarte |
| Lautsprecher Zuahaly 3 W / 8 Ω (vorhanden/bestellt) | Empfang, Ansagen, Quittungstöne |
| Erste Tests: BerryBase „USB Mini Mikrofon“ (Art. 125147) | Mikrofon direkt per USB, ohne Löten |
| Endausbau: Elektret-Kapsel 6 mm mit Anschlussdrähten (z. B. Amazon B00OK619WS, 3 Stück) + Kabel mit 3,5-mm-Stecker | im Gehäuse, an den Mikrofoneingang der Soundkarte; keine MAX9814/MAX4466-Module (Linepegel) |
| Taster Gateron Brown (13 Tasten: Ein/Aus, Info, Netz, Wer war das?, Wiederholen, 1–4, ◀, ▶, −, +) | an GPIO (Pull-up, gegen GND) |
| PTT-Leiste (2 Taster parallel) | ein GPIO |
| Vibrationsmodul DAOKAI 5 V | Quittung, ein GPIO |
| Headset (optional) | USB oder Bluetooth |

### Audio-Verkabelung (überholt, USB-Soundkarte)

- Soundkarte steckt per kurzem USB-Kabel (oder Winkeladapter) am Pi im Gehäuse.
- Kopfhörerausgang → PAM8302 (A+ an Signal, A− an Masse) → Lautsprecher.
  PAM8302 an 5 V des Pi, SD-Pin an GPIO (stumm, wenn nichts ausgegeben wird).
  Lautstärke per Trimmpoti grob begrenzen, fein in der Software.
- Mikrofonkapsel an den Mikrofoneingang (die Soundkarte liefert die
  Speisespannung für Elektret). Kapsel vorne hinter Lochgitter, in Gummi gelagert,
  mit Abstand zu Lüfter und Lautsprecher.
- Nicht den analogen 3,5-mm-Ausgang des Pi 4 nutzen (rauscht).
- Keine Handy-Mikrofone mit 4-poligem Stecker (CTIA/TRRS) an den 3-poligen
  Mikrofoneingang der Soundkarte – Pinbelegung passt nicht.
- Nach dem Anstecken prüfen: `lsusb` und `arecord -l` zeigen die Soundkarte.
- Zu prüfen: Brummen/Pfeifen durch gemeinsame 5-V-Versorgung (Klasse-D-Verstärker
  und USB-Soundkarte). Abhilfe bei Bedarf: Ferrit, kurzes geschirmtes Kabel,
  Masse sternförmig.
- Alternative: Audio-Aufsteckplatine mit WM8960 (Mikrofone und Verstärker an Bord,
  z. B. Waveshare WM8960 Audio HAT) – kompakter, aber Treiber muss bei
  Kernel-Updates passen. Zunächst USB-Soundkarte.

### Audio-Wege

- **Eingebaut:** Lautsprecher und Mikrofon im Gehäuse. Beim Senden ist der
  Lautsprecher stumm (Halbduplex), daher keine Rückkopplung.
- **USB-Headset:** wird beim Einstecken erkannt und automatisch genutzt, Ansage
  „Headset verbunden“; beim Abziehen zurück auf eingebaut.
- **Bluetooth-Headset:** Kopplung über die Web-Verwaltung (Seite Audio).
  Freisprechprofil (HFP) mit 8 bzw. 16 kHz reicht, weil DMR
  ohnehin nur 8 kHz überträgt. Zu testen: zusätzliche Verzögerung, und dass
  Bluetooth und WLAN auf dem Pi 4 denselben Funkchip teilen – WLAN möglichst auf
  5 GHz.
- **Geräusche im Gehäuse:** Lüfter nur temperaturgesteuert, Mikrofon entkoppelt
  und weit weg vom Lüfter montieren; beim Mikrofontest prüfen.

## Software-Aufbau

- Neue Oberfläche `carendmr/box/` neben `ui_qt/`, **ohne Qt**:
  - Box-Dienst (systemd), startet über `bootstrap.py` / `build_radio_core()` und
    bedient den Funk nur über den `OperatingController`.
  - Eingabe: `KeypadService` mit austauschbarer Quelle – GPIO an der Box,
    USB-CDC beim RP2040-Tastenfeld am PC. Beide liefern dieselben Tastenereignisse
    (`KEY n DOWN/UP/LONG`), die Bedienlogik ist für beide gleich.
  - Ausgabe: Linux-Variante von `SpeechOutput` (`accessibility/speech.py`).
  - Web-Verwaltung: kleiner HTTP-Server im selben Prozess oder als eigener Dienst;
    ändert Einstellungen nur über die bestehenden Application-Services
    (`station_settings_service`, `favorite_service`, `codec_setup_service`,
    `audio_setup_service` …).
- Abhängigkeiten auf der Box abspecken: kein PySide6, matplotlib, librosa.
  Zu prüfen: `ipc/channel_control.py` nutzt QtNetwork; `scipy` wird in
  Audio-Diensten für Resampling/Filter verwendet.
- Kein eigener UDPProvider auf der Box: direkt zu master2, Port 62031.
- Updates: zunächst per Web-Seite (Paket von dk7ee.de, Prüfung per SHA-256);
  später ggf. fertiges SD-Karten-Abbild zum Download.

## Ablage im Repository (entschieden)

Gleiches Repository `AxBa1964/CarenDMR`, weil die Box Domain, Application-Services,
BrandMeister, Audio und Vocoder unverändert mitnutzt. Ein eigenes Repository würde
diesen Kern verdoppeln.

```text
carendmr/box/                       Python: Box-Oberfläche ohne Qt
  app.py                            Start, Ablauf, Menü
  gpio_input.py                     Tasten, PTT, Vibration
  speech_linux.py                   Sprachausgabe (espeak-ng/Piper, WAV-Ansagen)
  web/                              Web-Verwaltung (Seiten, Vorlagen)
box/                                Pi-spezifisch, kein Python-Paket
  install.sh                        Einrichtung auf Raspberry Pi OS Lite
  systemd/carendmr-box.service      Autostart
  hotspot/                          Einrichtungsmodus (eigenes WLAN, Captive Portal)
  sounds/                           vorab erzeugte Ansagen (WAV)
native/build_md380_dynarmic_linux_arm64.sh   Bridge für den Pi
requirements-box.txt                schlanke Abhängigkeiten (ohne PySide6 u. a.)
tests/test_box_*.py                 Tests der Box (laufen auch unter Windows)
```

- Windows-Build und Setup bleiben unberührt; `carendmr/box/` wird dort nicht
  gestartet.
- Entwicklung auf eigenem Zweig `feature/carendmr-box`, Versionen weiter im
  Schema 0.2.1.x mit CHANGELOG-Eintrag.
- Start zum Testen: `python main.py --box`.

## Messplan Codec (vor weiterer Hardware)

Umgesetzt in 0.2.1.93: `native/build_md380_dynarmic_linux.sh` und
`python main.py --codec-benchmark`; Anleitung `docs/CARENDMR_BOX_PI_EINRICHTUNG.md`.
Probelauf Linux x86_64: 2,2 ms (99 %) für Kodieren + Dekodieren = 11 % des Rahmens.
Messwerte Pi 4: noch nachzutragen. Zero 2 W: nicht mehr geplant.

1. Bridge für Linux ARM64 bauen (Grundlage Android-ARM64-Build).
2. Test-WAV kodieren und dekodieren, Zeit pro 20-ms-Sprachrahmen messen,
   getrennt für Kodieren und Dekodieren, mit CPU-Last und Temperatur.
3. Auf dem Pi 4 (Zero 2 W entfällt). Ziel: deutlich unter 20 ms pro Rahmen mit Reserve
   für Netzwerk, Audio und Sprachausgabe.

## Offen

- Web-Technik: nur Python-Standardbibliothek oder kleines Framework.
- Tastenbelegung im Betrieb mit Caren testen (siehe „Bedienung an der Box“).
- Gehäuse (3D-Druck, Bambu Lab H2S): Tastenfeld-Gehäuse nach hinten erweitert,
  CAD in `hardware/box/cad/` (`box2`, Pi 4B; Mikrofon auf dem Deckel,
  Mikrofonhalter in `hardware/mikrofon/cad/`).
- GPIO-Belegung: Vorschlag steht oben; beim Löten mit dem Lüfter abgleichen und
  bestätigen. (Erledigt: Ton läuft seit 01.12.2026 über I2S, siehe Verdrahtung.)
- Soll die Web-Verwaltung später auch Gegenstationen anzeigen (aktuell: nein,
  kein Monitoring)?

## FM-Funknetz zusätzlich (Stand 27.11.2026)

Ziel: dieselbe Box wahlweise im BrandMeister-DMR-Netz oder im FM-Funknetz
(SvxLink/SvxReflector). Hardware und Bedienung bleiben gleich (Mikrofon,
Lautsprecher, PTT, Talkgroup-Wahl, Ansagen).

Recherche (Quellen: SvxLink `src/svxlink/reflector/ReflectorMsg.h`,
FUNKAMATEUR-Ergänzung zu FA 2/26 „HamLink und Latry“, Latry-Projektseite):

- Zugang für Apps: Host `fm-funknetz.de`, **Port 5308** (nicht 5300),
  Rufzeichen mit Zusatz (Beispiel im Artikel: `DL1YBL-APP`), persönliches
  Passwort vom Netzbetreiber, Talkgroup z. B. 262 (Deutschland).
- Protokoll: TCP für Steuerung, UDP für Sprache. Anmeldung per
  Challenge/Response mit HMAC-SHA1 (Passwort geht nicht im Klartext über das Netz).
  Nachrichten u. a. `SelectTG` (106), `TgMonitor` (107), `TalkerStart/Stop`
  (104/105), Heartbeat auf TCP und UDP.
- Aktuelle SvxLink-Quellen sprechen Protokoll **3.0** mit TLS und
  Client-Zertifikaten (Zertifikatsanfrage, vom Reflektor-Admin signiert); ältere
  Version 2 mit Passwort. Welche Version das FM-Funknetz verlangt: offen.
- Sprach-Codec: **Opus** – frei, ohne Firmware-Emulation; auf dem Pi über
  `libopus` verfügbar. Deutlich einfacher als der DMR-Codec.
- Vorbild: **Latry** (YO6SAY), quelloffen unter GPLv3, C++/Qt
  (github.com/s1lviu/Latry) – Lizenz passt zu CarenDMR; Protokoll in Python
  nachbauen.
- Betrieb: nach PTT ca. 1 s warten, bis die Relais aufgetastet haben.

### Zusammenfassung DMR + FM (entschieden 27.11.2026)

**PC-Client CarenDMR**
- Zwei Netze: BrandMeister (DMR) und FM-Funknetz (SvxReflector). Immer nur eins
  aktiv, Umschalten im Programm, Ansage des aktiven Netzes.
- Einstellungen getrennt je Netz: DMR (Rufzeichen, DMR-ID, Hotspot-Passwort,
  Server) und FM (Rufzeichen `DK7EE-APP`, Key, Server, Port).
- **Zwei Favoritenlisten:** eine für DMR, eine für FM.
- QRZ, Logbuch, ADIF und QSO-Sync bleiben und gelten für **beide** Netze; das
  Netz wird im QSO vermerkt (ADIF: DMR bzw. FM).
- Besonderheit FM: Der Reflektor meldet das Rufzeichen des **Knotens**. Spricht
  jemand über ein Relais, erscheint das Relais-Rufzeichen, nicht der Sprecher.
  QRZ-Abfrage und Log-Vorschlag nur bei Personen-Rufzeichen; Zusätze wie `-APP`
  oder `-TRX` werden für QRZ abgeschnitten.

**CarenDMR-Box**
- Ebenfalls DMR und FM-Funknetz, abgespeckt (kein QRZ, kein ADIF, kein Logbuch).
- **Favoritenliste und Hotliste** (je Netz eine eigene):
  - Die **Favoritenliste** (beliebig lang, feste Reihenfolge) wird bei der
    Ersteinrichtung im Web-Tool angelegt und dort gepflegt.
  - Die **Hotliste** hat 4 Plätze auf den **Tasten 1–4**. Kurz drücken = diese
    Talkgroup wählen.
  - **Pfeiltasten links/rechts** blättern die Favoritenliste in ihrer Reihenfolge
    durch; jeder Eintrag wird angesagt (Name, Nummer, Position). Blättern wählt
    noch nicht.
  - **Doppelklick** auf einen Pfeil (zweimal schnell) **wählt** den zuletzt
    angesagten Eintrag – ohne weiterzublättern. Bestätigung mit eigenem Ton
    (anders als der Blätterton), Vibration und Ansage „Deutschland, 262 gewählt“.
  - Technik: Nach einem Klick wartet die Box kurz (Vorgabe 400 ms, im Web-Tool
    einstellbar 250–800 ms), ob ein zweiter folgt. Erst dann wird geblättert und
    angesagt.
  - Nebenwirkung: Wer schnell blättern will, darf nicht schneller als das
    Doppelklick-Fenster drücken, sonst wird gewählt. Mit Caren testen; bei Bedarf
    Fenster verkürzen.
  - **Taste 1–4 lang drücken** übernimmt den gerade angesagten Favoriten auf diesen
    Platz; Quittungston (+ Vibration) und Ansage bestätigen
    („Taste 2: Deutschland, 262 gespeichert“).
  - **Keine Vorbelegung:** Die Box startet mit leerer Hotliste. Favoritenliste und
    FAV 1–4 (je Netz) werden im Einrichtungsassistenten der Web-App belegt und
    sind später jederzeit änderbar – im Web oder per Taste lang drücken.
  - Leerer Platz: Ansage „Platz 2 ist frei. Zum Belegen einen Favoriten ansagen
    lassen und Taste 2 lang drücken.“
  - Im Assistenten als Vorschlag anklickbar (nicht vorbelegt): DMR 91, 9990
    (Papagei, privat), 262, 2623; FM 20 (Testarea), 9990, 9998.
  - Hotliste wird sofort gespeichert und übersteht Neustarts.
  - Offen: Dauer „lang drücken“ (Vorschlag 1,5 s).
- Web-Verwaltung: Einstellungen für DMR und FM, Favoriten beider Netze bearbeiten,
  **importieren und exportieren** (Datei-Format offen, z. B. JSON wie
  `favorites.local.json`).
- Rufzeichen FM: `DK7EE-TRX`.

Vorschlag zur Umsetzung (später):

- Zweiter Netz-Adapter neben `carendmr/brandmeister/`, z. B.
  `carendmr/svxreflector/`; der `OperatingController` bedient beide gleich.
- Immer **nur ein Netz aktiv**, Umschalten per Menü („Netz: DMR / FM“),
  getrennte Favoriten je Netz, Ansage des aktiven Netzes.
- **Keine Kopplung** zwischen DMR und FM (kein Gateway) – das wäre eine
  Netzkopplung mit eigenen Regeln der Netzbetreiber.
- Zuerst im Windows-Client testbar, dann in der Box.

Vor der Umsetzung zu klären:

- **Zugang erhalten** (Mail des FM-Funknetz-Admin-Teams, 27.11.2026). Nach Korrektur
  vergeben: **`DK7EE-APP`** und **`DK7EE-TRX`** (das zuerst genannte `DO1DPL-TRX`
  war falsch). **Entschieden:** `DK7EE-TRX` für die **Box**, `DK7EE-APP` für den
  **PC-Client CarenDMR**. So sind Box und PC in den Web-Monitoren des FM-Funknetzes
  getrennt erkennbar, und beide können gleichzeitig angemeldet sein (der Reflektor
  erlaubt pro Rufzeichen nur eine Verbindung).
  Betriebsregeln aus der Mail:
  - Erste Tests **nicht** in TG 2, 262, 777 u. ä., sondern in **TG 20 „Testarea“**.
  - Modulation prüfen über die Sprachpapageien **TG 9990 und TG 9998** und
    https://lh.fm-funknetz.de/parrot_widget.html – nicht in laufenden QSOs fragen.
  - Jede Aussendung ist auch über weitreichende Relais per HF hörbar; nie „Test,
    Test“ ohne Rufzeichen.
  - Regeln: https://fm-funknetz.de/rules/ (Verstöße → Sperrung);
    svxlink.conf-Hilfe: https://fm-funknetz.de/zugangseinrichtung/ (beide Seiten
    aus der Cloud-Umgebung nicht abrufbar, HTTP 404).
  - Freischaltung kann bis zu 60 Minuten dauern.
  - Für CarenDMR: Papagei-Talkgroups 9990/9998 und Test-TG 20 als Vorgabe-Favoriten
    für FM; TG 2/262/777 erst nach erfolgreichem Test. Passwort später nur in `config/fm_funknetz.local.json` (gitignored),
  nie in Chat oder Repository.
- Beim Netzbetreiber nachfragen, ob ein eigener Client (Box)
  zugelassen ist, welches Rufzeichen-Suffix und welche Protokollversion
  (2 oder 3 mit Zertifikat) gilt.
- Wiki `wiki.fm-funknetz.de` war aus der Cloud-Umgebung nicht erreichbar –
  Regeln und Talkgroup-Liste dort nachlesen.


## GPIO-Tastensteuerung – Software-Konzept (vorgelegt 29.11.2026)

Ziel: Caren bedient die Box blind nur über die 12 Tasten; jede Aktion wird
angesagt. Qt-frei und ohne echte Hardware testbar (GPIO und Sprachausgabe hinter
austauschbaren Schnittstellen). Grundlage: das entschiedene 12-Tasten-Layout und
die gemessene GPIO-Zuordnung (oben).

### Bausteine (neues Paket `carendmr/box/keypad/`)

1. **Tastenquelle** (`ButtonSource`): liefert nur „Taste X gedrückt/losgelassen"
   mit Zeitstempel. Umsetzung `GpioButtonSource` über `gpiozero` (Pull-up, aktiv
   bei LOW, `bounce_time=0.05`). Für Tests `FakeButtonSource` (eingespielte Events).
2. **Gestenerkennung** (`GestureRecognizer`): macht aus Drücken/Loslassen + Uhr die
   Gesten **kurz**, **lang**, **lang-3s** (nur großer Kreis) und **doppelt**. Uhr
   ist injizierbar (Tests mit simulierter Zeit, keine echten Wartezeiten).
3. **Steuerung** (`KeypadController`): Tabelle `(Taste, Geste) -> Aktion`. Ruft die
   vorhandene `BoxOperation` (Verbinden/PTT/Status), `BoxFavoritesService`
   (Hotliste/Blättern), die Lautstärke (`AudioSendService.output_volume_percent`),
   den Ansager und `system_control` (Herunterfahren).
4. **Ansager** (`Announcer`): Sprachausgabe in eigenem Thread, unterbrechbar
   (jeder Tastendruck stoppt die laufende Ansage), plus kurze Quittungstöne und
   optional Vibration (GPIO16). TTS hinter einer Schnittstelle; Tests nutzen ein
   Fake-Backend, das nur die Texte sammelt.
5. **Betriebsart** `python main.py --box-keypad`: kopflos (Empfang + Tasten +
   Ansagen, keine Konsole), per systemd beim Booten gestartet. `--box` bleibt der
   Konsolen-Testmodus für Sehende.

### Gestenregeln (in `config/keypad.local.json` einstellbar)

- **lang** ab 0,7 s; **lang-3s** = 3,0 s (nur großer Kreis, Herunterfahren).
- **doppelt** = zweiter Druck binnen 0,35 s.
- Tasten **mit** Doppel-Funktion warten diese 0,35 s, bevor „kurz" auslöst; Tasten
  **ohne** lösen „kurz" sofort beim Loslassen aus (flüssige Bedienung).
- **PTT** läuft nie über die Gestenerkennung: Drücken = Senden an, Loslassen =
  Senden aus, sofort (halbduplex: TX schließt RX, wie gehabt).
- Beim langen Drücken bestätigt ein kurzer Ton + Vibration, dass die Geste erkannt
  wurde (z. B. Favorit gespeichert).

### Funktionsbelegung (aus dem 12-Tasten-Layout)

| Taste (GPIO) | kurz | lang | doppelt |
|---|---|---|---|
| PTT (4) | senden, solange gehalten | – | – |
| 1 (17) 2 (27) 3 (22) 4 (5) | Hotlist-Platz wählen + verbinden, Ansage | Favorit auf diesen Platz speichern (Ton+Vibration) | – |
| ◀ (6) | in der Favoritenliste zurück, Eintrag ansagen | – | angesagten Favoriten wählen + verbinden |
| ▶ (13) | in der Favoritenliste vor, Eintrag ansagen | – | angesagten Favoriten wählen + verbinden |
| + (26) | lauter, neuen Pegel ansagen | – | – |
| − (19) | leiser, neuen Pegel ansagen | – | – |
| • Info (23) | „Wo bin ich": Netz, Talkgroup, Lautstärke | voller Status: WLAN/IP, Web-Adresse, Version | letzte Ansage wiederholen |
| X (25) | „Wer war das?": letzte Station (Rufzeichen, Name, TG, vor wie viel Sekunden) | halten: Talkgroup-Nummer eingeben (0.2.1.201) | Netz wechseln DMR ↔ FM, Ansage (FM vorerst nur Empfang; bis 0.2.1.200 X lang) |
| ◯ großer Kreis (24) | Empfang stumm/laut (nur RX; jede andere Taste hebt auf) | 3 s: Herunterfahren mit Ansage | dreimal: Web-Verwaltung ansagen |
| Info + ◯ zusammen | WLAN-Einrichtungs-Hotspot öffnen / abbrechen (0.2.1.189) | – | – |
| Platz 1 + ◯ zusammen halten (3 s) | Box neu starten (0.2.1.199) | – | – |
| X + Info zusammen halten (3 s) | angesagten Favoriten löschen, Hotlist-Platz frei (0.2.1.202) | – | – |

### Sprachausgabe (entschieden 29.11.2026: Piper, mit espeak-ng als Rückfall)

- **Piper** (neuronale TTS, offline): natürliche deutsche Stimme, beliebiger Text
  inkl. Zahlen/Rufzeichen. Deutsches Stimmmodell (`.onnx` + `.onnx.json`, de_DE)
  wird bei der Pi-Einrichtung geladen (nicht im Repo – zu groß), Pfad in
  `config/keypad.local.json`.
- **Rückfall `espeak-ng`** (per `apt`): Findet der Ansager Piper oder das
  Stimmmodell nicht, spricht die Box trotzdem – nur roboterhafter. So fällt sie
  nie stumm aus. Das TTS-Backend ist austauschbar (`PiperVoice`, `EspeakVoice`,
  `FakeVoice` für Tests).
- Rechenlast: Piper synthetisiert kurze Sätze auf dem Pi 4 in ~1 s neben dem
  Codec. Ansagen vorab rendern und zwischenspeichern (feste Sätze als WAV), damit
  wiederkehrende Ansagen sofort kommen; dynamische (TG-Nummer, Rufzeichen) live.
- Ausgabe über dieselbe I2S-Karte (`sndrpigooglevoi`) wie der Empfang, in einem
  gemeinsamen Tonstrom (seit 0.2.1.143); Ansage mischt sich kurz
  über den Empfang (halbduplex-Monitor). Jeder Tastendruck unterbricht eine Ansage.

### Neu zu erfassende Daten

- **„Wer war das?"**: kleiner Ringpuffer der letzten Stationen aus den vorhandenen
  RX-Ruf-Ereignissen (wie `observe_audio_test_call_activity` sie bereits sieht):
  Rufzeichen, Name, Talkgroup, Zeitpunkt.
- **Voller Status**: Rufzeichen der Station buchstabiert (seit 0.2.1.352), WLAN-SSID und IP (`iwgetid`, `hostname -I`), Web-Adresse
  `carendmr-box.local`, Version, Anmeldestatus.
- **Lautstärke**: Schritte von z. B. 10 %, Grenzen 0–400 %, speichern.
- **Netz wechseln**: DMR-Empfang und FM-Empfang umschalten. **FM-Senden bleibt
  gesperrt, bis CarenFM freigegeben ist** (keine fremde Software-Kennung).

### Autostart und Ausschalten

- systemd-Dienst `carendmr-box.service`: startet `--box-keypad` beim Booten, startet
  nach Absturz neu.
- **Offenes Hardware-Thema**: der große Kreis liegt auf GPIO24, nicht GPIO3 – damit
  kann er die Box nicht aus dem Halt **einschalten**. Herunterfahren funktioniert;
  Einschalten vorerst durch Stromstecken, oder Taster auf GPIO3/Pin 5 umlegen
  (Overlay `gpio-shutdown`). Vor dem Umlöten mit der Lüfter-Belegung abgleichen.

### Tests (ohne Hardware, ohne Ton)

- Gestenerkennung mit simulierter Uhr und eingespielten Events (kurz/lang/lang-3s/
  doppelt, auch Abgrenzung kurz vs. doppelt, PTT halten).
- Dispatch: je `(Taste, Geste)` wird die erwartete Controller-Methode aufgerufen
  (Spion-Objekt).
- Ansager mit Fake-TTS-Backend (sammelt Texte); kein Audio, kein GPIO.

### Schrittplan

- **0.2.1.117**: Gestenerkennung + `KeypadController` + Dispatch-Tabelle +
  `FakeButtonSource`-Tests (keine Hardware, kein Ton).
- **0.2.1.118**: Ansager (espeak-ng) + Quittungston/Vibration; „Wo bin ich",
  voller Status, Lautstärke; Blättern + Hotlist wählen/speichern.
- **0.2.1.119**: „Wer war das?" aus RX-Ereignissen; Netz-Wechsel (Empfang);
  FM-Senden als offen markiert bis CarenFM.
- **0.2.1.120**: kopfloser `--box-keypad` + systemd-Autostart + Herunterfahren mit
  Ansage; Test auf dem Pi.
