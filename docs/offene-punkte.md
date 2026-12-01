# CarenDMR – offene Punkte

Einzige Quelle für den Projektstand. Stand: 01.12.2026, Version 0.2.1.164.

Erledigtes steht im `CHANGELOG.md`. Die ausführliche Fassung dieser Datei bis
0.2.1.159 liegt in Git (Sicherungszweig `stand/0.2.1.159`).

## Stand in Kürze

- **Zielgerät der Box: Raspberry Pi 4B** (entschieden 29.11.2026); Zero 2 W ist
  kein Ziel mehr (zu wenig Leistung und RAM für Piper, Codec und Web).
- **`main` = 0.2.1.160**: Desktop-Client (Windows/macOS) und CarenDMR-Box (Pi 4B) in
  einem Stand, dazu CAD für Tastenfeld, Blende und Box-Gehäuse (`hardware/`).
- Sicherungspunkte (Zweige): `stand/0.2.1.103` (altes main), `stand/0.2.1.158`
  (Box-Software), `stand/0.2.1.159` (Software + Gehäuse).
- Arbeitsweise: Entwicklung auf dem Arbeitszweig; ein am Pi bestätigter Stand
  wird nach `main` übernommen und bekommt einen neuen `stand/…`-Zweig.
- Box läuft am Pi: DMR Empfang/Senden, Tastenbetrieb mit Ansagen (Piper,
  espeak-ng als Rückfall), Autostart (systemd), Web-Verwaltung
  (`http://carendmr-box.local:8080`), Monitor, Kontakte, AGC, WLAN-Notweg per Datei.
- Desktop: letztes Setup 0.2.1.92 unter dk7ee.de/download.

## 1. Tests am Pi (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …".

- [ ] **0.2.1.158**: AGC und Lautstärke bleiben nach Neustart erhalten; Ansagen bei
      AGC an passend laut (Stellschraube `ANN_TARGET_PEAK`).
- [ ] **0.2.1.150 AGC**: laute und leise Stationen rücken zusammen, ohne zu „pumpen".
- [ ] **0.2.1.143 Ein-Strom-Mixer**: kein verzerrter/„zeitlupiger" Empfang, keine
      stotternden Ansagen mehr (hin-/herschalten, Papagei → TG 91, während einer
      Ansage umschalten).
- [ ] **Kurze Knackser** beim Senden/Empfangen noch vorhanden? Falls ja: journal auf
      „underrun/xrun" prüfen; sonst RX-Ausgabe-Blockgröße im Code erhöhen.
- [ ] **Piper-Verzögerung** (ca. 1,3 s je Ansage) erträglich? Sonst kleineres Modell
      `de_DE-thorsten-low` oder feste Ansagen vorab erzeugen.
- [ ] **0.2.1.148/149**: „Wer war das?" (X kurz), Web-Monitor, Kontakte-Update
      (automatisch, Standard wöchentlich), Rufzeichen im Buchstabieralphabet.
- [ ] **WLAN-Hotspot + Setup-Seite** (`http://10.42.0.1:8080`, 0.2.1.155): beim
      nächsten frischen SD-Karten-Setup testen, danach Reboot-Persistenz des neuen
      WLANs. Nicht `--force` am laufenden Gerät (Aussperr-Gefahr) und Onboarding nicht
      parallel zum laufenden Dienst starten (vorher `sudo systemctl stop carendmr-box`).
- [ ] Mit Caren am Papagei die beste Mikrofon-Lautstärke (dB) finden.
- [ ] Feinschliff nach Gehör: Piep/Doppelton-Lautstärke, Ducking-Stärke,
      Abschalt-Wartezeit.
- [ ] Codec-Messwerte Pi 4 (`--codec-benchmark`) in `docs/CARENDMR_BOX_KONZEPT.md`
      nachtragen (dort noch „offen").

## 2. Box-Software (zu bauen, nach „jetzt umsetzen")

Vorgeschlagene Reihenfolge:

1. [ ] **Web-Verwaltung ohne DMR-Station**: frische Karte → Admin-Web trotzdem
       anbieten, damit die komplette Einrichtung von außen geht.
2. [ ] **Tastengriff für erneuten Hotspot** (anderes WLAN nachtragen). Vorschlag
       „◀/▶ dreimal" (keine Zusatzverzögerung); Alternative „Info dreimal kurz"
       (Info kurz würde ca. 0,35 s träger).
3. [ ] **WLAN-Datei sicher löschen**: `carendmr-wlan.txt` auf bootfs (FAT, root)
       wird vom Dienst-Benutzer evtl. nicht gelöscht → „Schon verbunden" wiederholt
       sich und das Passwort bleibt im Klartext. Lösung: eng begrenztes `sudo rm`.
4. [ ] **Audio-Gerät**: Web-Audio zeigt beim Öffnen die gespeicherte Auswahl (prüfen);
       USB-Soundkarte über ihren Namen binden (hw-Nummer kann wechseln).
5. [ ] **Web**: Sprach-Codec-Seite, Update-Funktion, Sicherung wieder einspielen.
6. [ ] **Web-Favoriten**: Scrollposition nach Umsortieren halten (`window.scrollY`
       in `sessionStorage`, auch für ▲/▼ und Setzen/Leeren); kompakte Optik ggf.
       auch auf Station, FM, Audio.
7. [ ] **Netzwechsel DMR ↔ FM** (X lang; sagt derzeit „Netzwechsel ist noch nicht
       eingerichtet"). FM-Empfang ja, FM-Senden erst nach CarenFM-Freigabe.

Hinweis WLAN (Befund am Pi): Das Heim-WLAN ist über **netplan** eingerichtet
(NM-Profil `netplan-wlan0-<SSID>`). Eigene Profile `carendmr-<SSID>` können daneben
bestehen; Umschalten trennt kurz – aktive Profile nicht über SSH löschen.

## 3. Hardware

- [ ] **Box-Gehäuse Neuentwurf `box2`** (Pi hinten links, Anschlüsse außen, I2S-Verstärker
      innen; `hardware/box/cad/box2_gehaeuse.py`): Ansichten prüfen, dann Druckfreigabe.
      Das erste Gehäuse (`box_gehaeuse.py`) hatte den Pi gespiegelt und wird ersetzt.
      Einzelheiten unten in „Box-Gehäuse (Verlauf)".
- [ ] **Tastenfeld-Blende** drucken, aufsetzen, Spiel der Kappen prüfen (sonst
      `bezel_clear` in `hardware/keypad/cad/tastenfeld.py` ändern). Schrauben
      4 × M3 × 10 Zylinderkopf.
- [ ] **Audio über I2S statt USB-Soundkarte (entschieden 30.11.2026)**. Stand 0.2.1.164:
      Verdrahtungsplan aktualisiert (`hardware/box/VERDRAHTUNG_PI4B.md`), Vorgabe
      „leiser" = GPIO12 im Programm. **Nächster Schritt (Nutzer): Stufe 1** – Taste
      „leiser" auf Pin 32, MAX98357A anschließen, Overlay, Test (Plan Abschnitt 10);
      Mikrofon bleibt vorerst an der USB-Soundkarte. Danach Stufe 2 (INMP441).
      Ursprüngliche Notiz: Grund: Im Podest ist kein Platz für Soundkarte,
      Klinkenstecker und PAM8302. Neu: I2S-Verstärker **MAX98357A** (DAC + Verstärker,
      treibt den Lautsprecher) und I2S-MEMS-Mikrofon **INMP441**. Entfallen: UGREEN-
      Soundkarte, PAM8302, Klinkenkabel, Rasthalterung der Karte.
      Belegung (eine I2S-Schnittstelle des Pi, Takt gemeinsam):
      | Signal | GPIO | Pin | MAX98357A | INMP441 |
      |---|---|---|---|---|
      | Bit-Takt | GPIO18 | 12 | BCLK | SCK |
      | Wort-Takt | GPIO19 | 35 | LRC | WS |
      | Daten zum Verstärker | GPIO21 | 40 | DIN | – |
      | Daten vom Mikrofon | GPIO20 | 38 | – | SD |
      | Versorgung | – | 2 (5 V) / 1 (3,3 V) | VIN an 5 V | VDD an 3,3 V |
      | Kanal | – | – | – | L/R an GND (links) |
      **Konflikt (Belegung wie gebaut, `hardware/box/VERDRAHTUNG_PI4B.md`):** Taste
      „− leiser" liegt auf **GPIO19 / Pin 35** = I2S-Wort-Takt. Vorschlag: auf **GPIO12 /
      Pin 32** (frei) umlöten; Software `DEFAULT_GPIO` und `keypad.local.json` anpassen.
      Der geplante Stumm-Pin des Verstärkers (SD an GPIO20) entfällt, weil GPIO20 jetzt
      das Mikrofon ist → SD an VIN lassen oder einen anderen freien GPIO nehmen
      (z. B. GPIO7 / Pin 26).
      Vor der Umsetzung prüfen (nicht raten):
      - Device-Tree-Overlay für Wiedergabe **und** Aufnahme auf einer I2S-Schnittstelle:
        Kandidat `googlevoicehat-soundcard` (für MAX98357A + I2S-Mikrofone gebaut),
        sonst eigenes Overlay. Am Pi mit `aplay -l` / `arecord -l` bestätigen.
      - INMP441 liefert 24 Bit in 32-Bit-Rahmen, nur ein Kanal; Pegel und Gleichanteil
        messen, ggf. Hochpass in der Software; Mikrofon-dB-Regler neu einstellen.
      - MAX98357A: Kanalwahl/Mono-Mischung über den SD-Pegel und Verstärkung über den
        GAIN-Pin laut Datenblatt prüfen; keine Hardware-Lautstärke → Lautstärke bleibt
        in der Software (wie bisher Stufen 1–10).
      - **Mikrofon an der Spitze des 40-cm-Schwanenhalses:** I2S-Takt über 40 cm
        dünne Leitung kann stören. Erst auf dem Steckbrett mit 40 cm Kabel testen
        (Masse-Ader zwischen den Signalen, Leitungen verdrillt). Alternative:
        kürzerer Hals oder Mikrofon im Gehäuse (dann Lüfter-Abstand beachten).
      Reihenfolge: (1) Steckbrett-Test am Pi (Overlay, `aplay`/`arecord`, Papagei);
      (2) Software und Verdrahtungsplan (Pin-Umzug, Audio-Gerät über Namen, Doku);
      (3) Gehäuse neu: Soundkarten-Halterung weg, Halter für MAX98357A, Kabel zum
      Schwanenhals. Gehäuse-Fehler (Pi gespiegelt) auf `claude/zen-thompson-f7hq48`
      vorher übernehmen.
- [ ] **Verdrahtungsplan ergänzen** (`hardware/box/VERDRAHTUNG_PI4B.md`, 0.2.1.163):
      Kabelfarben, VCC des Vibrationsmoduls und benutzte GND-Pins wie gebaut
      nachtragen (Nutzer).
- [ ] **Wunsch: Mikrofongehäuse am Schwanenhals für INMP441** (Konzept 01.12.2026,
      noch nicht umgesetzt). Modul: rund Ø14 mit zwei Abflachungen auf 12 mm,
      6 Lötaugen (SCK, WS, L/R, SD, VDD, GND), Schallloch mittig (Bottom-Port).
      Schwanenhals-Ende M10×1, Gewinde ca. 10 mm, Mutter 5 dick, SW14, Bohrung Ø6,5.
      Konzept: Zylinder ca. Ø21 × 22 mm, zweiteilig.
      Unterteil: Sechskanttasche SW14,3 × 5,3 unten (Mutter eingepresst), darüber
      Kabelraum (Ø ca. 15, ca. 7 hoch). Darauf die Auflage für die Platine: zwei
      Bogenstege an den runden Kanten, damit die Lötaugen frei bleiben, und eine
      Form mit Abflachungen (14,5 / 12,5), damit sich das Modul nicht verdreht.
      Kappe: Lochgitter vorne, Schaumstoffscheibe als Windschutz, Dichtring um das
      Schallloch, der auch die Platine andrückt, Steckpassung mit Rastwulst.
      Tastmarke (Rille) vorne für Caren. Das Gehäuse wird auf den Hals geschraubt und
      kontert gegen dessen Hülse. Drähte direkt angelötet, keine Stiftleiste.
      L/R am Modul an GND, also 5 Adern durch den Hals.
      Vorher messen: Platinendicke, Bauteilhöhe Rückseite, Länge und Ø der
      Endhülse, Gewindelänge über der Mutter. Erst Prüfschablone drucken.
      **Konflikt:** INMP441 ist digital (I2S) und passt nicht an die USB-Soundkarte.
      Am Pi braucht es GPIO18 (Pin 12), GPIO19 (Pin 35, derzeit „− leiser“) und
      GPIO20 (Pin 38, derzeit PAM8302 SD). Zwei Tasten bzw. Leitungen müssten
      umziehen, dazu ein Overlay und Software, weil Aufnahme und Wiedergabe dann
      auf zwei Geräten mit getrennten Takten laufen. 40 cm I2S durch den Hals ist
      machbar, aber ungeprüft (SCK mit GND-Ader daneben).
      Alternative: dasselbe Gehäuse mit einem Einsatz für die geplante 6-mm-Elektretkapsel
      an der Soundkarte, ohne Pin- und Softwareänderung.
- [ ] **Einschalten per Taste**: großer Kreis liegt auf GPIO24 und kann die Box nicht
      aus dem Halt wecken (bräuchte GPIO3/Pin 5). Vorerst Einschalten per Stromstecker.
- [ ] **Wunsch: Display + Drehdrückschalter für Sehende** (umschaltbar, zusätzlich zu
      Tasten/Ansagen; widerspricht bisher „kein Bildschirm, kein Drehknopf" im
      Box-Konzept – erst entscheiden).
      Teile vorhanden: Seengreat „2inch LCD Display CTP" Rev1.1 (SPI-LCD + kapazitiver
      Touch über I2C: TP_INT, TP_SDA, TP_SCL, TP_RST, LCD_BL, LCD_CS, LCD_DC, LCD_RST,
      MOSI, SCK, GND, VCC) und Drehgeber-Modul (GND, +, SW, DT, CLK; + an 3,3 V).
      GPIO-Bilanz: ca. 17 geplant + Display 10 + Drehgeber 3 = 30 > 26 nutzbar.
      Lösung: 12 Tasten über I2C-Portexpander **CJMCU-2317 (MCP23017)** (VCC 3,3 V,
      A0–A2 an GND, RESET an 3,3 V, GPA7/GPB7 nicht als Eingang, + 1 Interrupt-Pin);
      Ein/Aus (GPIO3) und PTT direkt → ca. 20 belegt. Touch nicht an I2C1 (GPIO3 =
      Ein/Aus), sondern Zusatzbus per Overlay (z. B. i2c3); Pull-ups prüfen (ggf.
      4,7 kΩ an 3,3 V). Display-Controller und Touch-Chip vorher im Datenblatt prüfen.

## Box-Gehäuse (Verlauf, vom Gehäuse-Zweig übernommen)

### Erstes Box-Gehäuse (0.2.1.105–0.2.1.107, ersetzt durch den Neuentwurf)

Grund: Der Pico reicht nicht, die Box läuft auf dem Pi 4B; das Tastenfeld-Gehäuse
ist dafür zu klein. Wünsche des Nutzers:
- Tastenplatte, Blende und Grundgehäuse vorne unverändert übernehmen
  (Breite 145, vorne 20 hoch, Schräge 7°, Platte 140 × 112).
- Hinten mehr Platz: Pi 4B im Gehäuse verschraubt (Aufnahmen/Abstandshalter).
- USB-Soundkarte liegt innen; USB-, HDMI-Buchsen usw. werden nicht nach außen geführt.
- Nach außen nur das USB-C-Stromkabel (mit Zugentlastung).
- Antworten 29.11.2026: Pi mit Lüfter 23 hoch (Unterseite Platine bis Lüfter);
  Soundkarte mit Klinkensteckern 80 × 26,6 × 12,5, USB-Kabel 140 flexibel,
  gerader USB-A-Stecker; PAM8302 24 × 15,5 × 3; SD-Karte über abgeschraubten
  Deckel; Ethernet bleibt innen (nur WLAN); Mikrofon an Schwanenhals mit
  M10×1-Feingewinde (Bohrung Ø6,5 für das Kabel), Halter vorne Mitte im
  Podestdeckel, verstärkt.
- Vorschlag (Skizze `docs/entwurf/box_gehaeuse_vorschlag.png`): Podest 95 statt
  45 tief (gesamt ca. 211), Höhe 52 bleibt; Pi links flach, USB-C/HDMI nach
  hinten, GPIO nach vorne; USB-A-Stecker rechts, darüber Lautsprecher unter dem
  Deckel; Soundkarte unter dem hinteren Teil der Tastenplatte; Lochgitter über
  dem Lüfter und Lüftungsschlitze.
- Geklärt 29.11.2026: Schwanenhals 40 cm, Muttern dabei (Deckel kräftig
  verstärken). USB-C-Stromkabel mit geradem Stecker (ca. 30 Platz hinter dem Pi,
  Podest dadurch ca. 105 tief). Lautsprecher, Vibrationsmodul und Soundkarte
  werden geklebt (keine Halterungen). Lochgitter für den Lautsprecher wie beim
  ersten Gehäuse.
- Kabeldurchführung: Öffnung für den USB-C-Stecker (12 × 6) und Kabelklemme (Kabel Ø4).
- Soundkarte wird geklemmt (nicht geklebt): Halterung mit Rastnasen.
- [x] Umgesetzt in 0.2.1.105: `hardware/box/cad/` (README mit Druck, Schrauben, Montage).
- [x] Gedruckt 29.11.2026 (ca. 4 h). **Fehler in 0.2.1.105/106:**
  - Pi-Lochbild gespiegelt statt um 180° gedreht: Mit GPIO nach vorne passt der
    Pi nicht (USB-Seite stößt links an die Wand); er passt nur verkehrt herum
    (GPIO nach hinten).
  - Abstände um den Pi ab der Außenwand (2,5) statt ab der Innenfläche
    (Wand + Auflagekante = 5,5) gerechnet: 3 mm weniger Platz als geplant,
    SD-Karte kaum erreichbar.
  - Lüftungsschlitze innen verschlossen (in 0.2.1.106 behoben).
- Korrektur-Vorschlag (noch nicht umgesetzt): Pi richtig gedreht – GPIO vorne,
  USB-C hinten, USB/Ethernet links, SD-Karte rechts mit 15 mm Platz ab Innenwand;
  USB-C-Öffnung und Klemme nach rechts; Lautsprecher links über dem USB-Stecker,
  Lüftergitter über den Pi; Schlitze rechts und hinten. Vorher Prüfschablone
  (dünne Bodenplatte mit Säulen und Umriss) zum Anprobieren drucken.
- [ ] Rückfragen: Länge des USB-A-Steckers am Soundkarten-Kabel; Bestätigung der Lage.
- Neu 30.11.2026: Podest mit Soundkarte, Klinkensteckern, PAM8302 und Lautsprecher
  übervoll (Foto). Vorschlag statt USB-Soundkarte: Ton und Mikrofon über **I2S**
  direkt am Pi – I2S-Verstärker MAX98357A (treibt den Lautsprecher, ersetzt
  Soundkarten-Ausgang und PAM8302) und I2S-MEMS-Mikrofon INMP441 an der Spitze
  des Schwanenhalses (dünne Leitungen durch die Bohrung). Belegt GPIO18/19/20/21
  (Pins 12, 35, 38, 40). Vergleich Morsetrainer: dort Pico-PWM → MAX98306,
  nur Ausgabe. Gehäuse erst nach dieser Entscheidung neu konstruieren.
- [ ] Entscheidung Audio (I2S oder Soundkarte). Tastenbelegung/Verdrahtung macht der
      Nutzer in der Box-Implementierung, hier nur das Gehäuse.
- [ ] Danach „jetzt umsetzen“.

### Box-Gehäuse Neuentwurf `box2` (0.2.1.108–0.2.1.111 auf dem Gehäuse-Zweig)

Das bisherige Box-Gehäuse (0.2.1.105–0.2.1.107) wird ersetzt. Tastenteil vorne
(Tastenplatte, Blende, Layout, Schräge) bleibt unverändert. Wünsche:
- Pi 4B in die **hintere linke Ecke**, Anschlüsse **von außen erreichbar**:
  Rückwand USB-C (Strom), 2 × Micro-HDMI (und A/V-Buchse); linke Wand 4 × USB und
  Ethernet. Lochbild und Anschlusslagen nach offizieller Maßzeichnung.
- Pi sicher befestigt, Lüftungsschlitze diesmal richtig (ganz durch).
- Gehäuse insgesamt kleiner (keine USB-Soundkarte mehr, kein USB-C-Kabel innen,
  keine Kabelklemme).
- Audio über I2S (Teile kommen 01.12.2026): Platz für den Verstärker; Mikrofon
  sitzt am Schwanenhals (Halter im Deckel bleibt).
- Geklärt 30.11.2026: USB/Ethernet stehen 3 mm über die Platinenkante; A/V-Buchse
  bekommt eine Öffnung; innen nur MAX98357A (geklebt wie bisher die Module);
  Podesthöhe 45 statt 52. Podest ca. 75–80 tief, Wände an den Anschlüssen auf
  ca. 2 mm ausgedünnt, Pi wird schräg eingesetzt. Vor dem großen Druck eine
  Prüfschablone (Säulen + Anschlussöffnungen) zum Anprobieren.
- [x] Prüfschablone umgesetzt (0.2.1.108): `hardware/box/cad/out/stl/box2_pruefschablone.stl`.
- [x] Schablone gedruckt 30.11.2026: passt, Bohrungen passen, alle Öffnungen
      sitzen (Fotos). Werte aus box2.py übernehmen.
- Wandstärke: 3 mm statt 5,5 (die 5,5 waren Wand 2,5 + Auflagekante 3 über die
  volle Höhe). Oben am Tastenplatten-Sitz 2,5 (Platte 140, außen 145 bleibt),
  Auflage für Platte und Deckel als schmale, unten angeschrägte Leiste,
  an den Anschlüssen 2 mm.
- Montage-Wunsch 30.11.2026: Kabel (Tasten usw.) außerhalb an den Pi stecken,
  dann den Pi **von vorne** (Tastenbereich, Tastenplatte abgenommen) unter der
  Podest-Vorderwand nach hinten schieben und dort festschrauben. Daher:
  - Podest-Vorderwand unten weit offen (Höhe ≥ Pi mit Lüfter 23 + Luft,
    Breite für Pi + 3 mm USB-Überstand + Kabel).
  - Keine Säulen im Schiebeweg: Deckelschrauben in Halter an den Wänden oben
    (hängend, unten angeschrägt), keine Dome vom Boden; nur die Pi-Säulen
    (5 hoch) stehen am Boden.
  - Pi am Ende 3 mm nach links in die Öffnungen der linken Wand schieben.
  - Stabilität trotz Öffnung: Steg über der Öffnung als L-Profil mit Rippe,
    Ecken der Öffnung gerundet, Deckel mit Schrauben direkt am Steg neben dem
    Schwanenhals (Deckel trägt als Platte mit). Schwanenhals bleibt 40 cm.
    Druck: 4 Wandlinien, 25 % Füllung für Unterteil und Deckel.
- [x] Unterteil und Deckel konstruiert (0.2.1.109), Ansichten in
      `hardware/box/cad/ansichten/`.
- [ ] Nutzer prüft die Ansichten (ggf. STL in Bambu Studio drehen), dann Druckfreigabe.
- Schwanenhals geliefert (01.12.2026): Gewinde M10×1 nur **20 mm** lang, Mutter
  Schlüsselweite **14**. Der Deckel ist an der Stelle mit Verstärkung zu dick
  (8,5 mm + zwei Muttern passen nicht auf 20 mm); Deckeldruck abgebrochen.
  Vorschlag des Nutzers: untere Mutter als Sechskant (SW 14) in die Verstärkung
  einlassen; über der Mutter nur eine dünne Deckelschicht.
- Mutter 5 hoch; Schwanenhals hat einen Anschlag über dem Gewinde (sitzt oben
  auf dem Deckel, keine obere Mutter). Plan: Verstärkung bleibt 8,5 gesamt, von
  unten Sechskant-Tasche SW 14 + 0,3, 5,5 tief; darüber 3 mm Deckel.
  Gewinde belegt 3 + 5 = 8 mm.
- [x] Umgesetzt in 0.2.1.111 (`box2_deckel.stl`).

## 4. FM-Funknetz

- [ ] **CarenFM wartet auf Antwort von Jens (DJ1JAY)**: welcher Name und welches
      Versionsformat freigeschaltet werden. Anmeldung als `DK7EE-APP` klappt
      (Protokoll 2.0), der Reflektor trennt aber: „Software/Version nicht zugelassen".
      Danach Name/Version in `fm_funknetz.local.json` eintragen (ggf.
      `software_version` einstellbar machen) und mit `--fm-listen` prüfen. Keine fremde
      Software-Kennung vortäuschen.
- [ ] Danach: Senden im FM-Funknetz, Box-Netzwechsel (siehe 2.7), `libopus-0.dll`
      ins Windows-Setup. Test nur in TG 20, Papageien TG 9990/9998; erlaubte
      Protokollversion (2, oder 3 mit Zertifikat) beim Netzbetreiber klären.

## 5. Desktop-Client und Release (Nutzer)

- [ ] Tests in der installierten Exe 0.2.1.92: QRZ-Karte (QtWebEngine), „Nach Updates
      suchen" (Menü Programm bzw. Strg+Umschalt+U in Easy), Papagei 9990 automatisch
      Privatruf.
- [ ] `versionen.json` (Schlüssel `carendmr`): version 0.2.1.92, datum, neu,
      download `https://dk7ee.de/download/CarenDMR-Setup-0.2.1.92.zip`; hochladen.
- [ ] Neue `carendmr.html` per FTP hochladen und Download-Knopf prüfen.
- [ ] **BrandMeister-Testpasswort ändern** (wurde früher im Chat gezeigt).
- [ ] Aufräumen lokal: `tests/test_release_zip.py`, alte `logs\tg_monitor.log`
      (ca. 245 MB), alte `CarenDMR-Setup.exe`/`.zip` in `release\installer` löschen.
- [ ] Tastenfeld am PC (Easy): Qt-freier `KeypadService`, Easy-Anbindung und
      `tests/test_keypad_02193.py` liegen nur auf Zweig `claude/lucid-dirac-3b4o0u`
      (Code-Teil von 0.2.1.93, Nummern dort doppelt vergeben). Übernehmen, wenn das
      Tastenfeld am PC gebraucht wird.

## Offene Entscheidungen

- Sollen die Sendewerte des Nutzers (Mikrofon 74 %, Sprachbearbeitung aus,
  Profil „Eigene") die Vorgabe für neue Installationen werden?
- Git-Historie bereinigen (alte `carendmr_md380_bridge.dll` mit eingebauter Firmware
  ist noch in der Historie)?
- Exe weiter verkleinern (nur auf Wunsch): QRZ-Karte im externen Browser statt
  QtWebEngine (~200 MB), scipy/matplotlib prüfen.
- Display/Drehgeber für Sehende an der Box (siehe 3)?
- Mikrofon am Schwanenhals: INMP441 über I2S (Pins umlegen, Software) oder
  Elektretkapsel an der USB-Soundkarte (siehe 3)?
- Alte Parallel-Zweige (`claude/zen-thompson-f7hq48`, `claude/relaxed-cray-mnol1i`,
  `claude/blissful-faraday-qigm4s`) sind vollständig übernommen und könnten gelöscht
  werden; `claude/lucid-dirac-3b4o0u` erst nach Übernahme des `KeypadService`.

## Ideen / später

- Weitere Digitalnetze (Analyse 29.11.2026, keine Entscheidung):
  - YSF/C4FM-Reflektoren (UDP 42000, nur Rufzeichen): DN-Modus nutzt AMBE+2 wie DMR
    → vorhandene MD380-Bridge reicht; Bridge-Räume oft mit WIRES-X/BM verbunden.
    Kleinster Aufwand, Kandidat Nr. 1.
  - M17 (UDP 17000, nur Rufzeichen): Codec 2, quelloffen, ohne Firmware.
  - NXDN (AMBE+2) und P25 (IMBE) technisch möglich, in DE wenig Verkehr.
  - D-STAR (DExtra 30001, DPlus 20001, DCS 30051): älterer AMBE-Codec, den die
    MD380-Bridge nicht kann → nur mit DVSI-Stick; REF/DPlus braucht
    Gateway-Registrierung.
  - WIRES-X direkt nicht möglich (Yaesu-Hardware), nur über YSF-Brücken.
  - Peanut: geschlossenes Netz von PA7LIM, kein Fremdclient vorgesehen.
- Easy-Oberfläche für das Tastenfeld umbauen.
- **Option Raspberry Pi 5** (nur falls der Pi 4B nicht reicht, Stand 29.11.2026):
  4 × Cortex-A76 2,4 GHz (grob 2–3-mal schneller), eigener Ein/Aus-Taster mit
  Anschluss J2 für einen externen Taster → großer Kreis könnte die Box auch
  einschalten. Nachteile: Netzteil 5 V/5 A empfohlen, Aktivkühler nötig, teurer,
  Anschlüsse anders angeordnet (USB/Ethernet getauscht) → Gehäuse-Rückwand und
  Kabelöffnung anpassen. Lochbild vor dem Umbau nachmessen. Software sollte laufen
  (gleiche ARM64-Architektur); Codec-Bridge einmal per `--codec-benchmark` prüfen.
  Anlass zum Wechsel: Ansage-Verzögerung oder Knackser auf dem Pi 4B nicht lösbar,
  oder Einschalten per Taste gewünscht.
- Mini-Box auf dem Zero 2 W als Experiment (abgespeckt: espeak oder vorab erzeugte
  Ansagen); vorher `--codec-benchmark` auf dem Zero messen.
- Vision Box: eigenständiger DMR-Client für beide Welten – Barrierefreiheit (Caren)
  und Komfort/History (Sehende); funkt überall mit WLAN oder Handy-Hotspot.
- Quelltext-Tests schrittweise durch Verhaltenstests ersetzen; Tests kennzeichnen,
  die echte Audio-/Netzwerkgeräte brauchen.
- Android-Prototyp (Zweig `feature/android-arm64-prototype`, muss an die
  Laufzeit-Firmware ab 0.2.1.89 angepasst werden).
- Optional DVSI-Stick (`UsbAmbeEncoder`) als Codec-Alternative.
- Modulationsvergleich: eigener AMBE-Loopback gegen TG-Referenz.
- `ROADMAP.md` ist auf Stand 0.2.1.87 und sollte aktualisiert oder auf diese Datei
  verweisen.
