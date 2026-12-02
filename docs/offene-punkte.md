# CarenDMR – offene Punkte

Einzige Quelle für den Projektstand. Stand: 01.12.2026, Version 0.2.1.184.

Erledigtes steht im `CHANGELOG.md`, nicht hier. Ältere, ausführliche Fassungen
dieser Datei liegen in Git (z. B. Zweig `stand/0.2.1.159`, Commit 91d0ba5).
Arbeitsweise mit `main` und Sitzungen: `CLAUDE.md`, Abschnitt „Git".

## Stand in Kürze

- **Zielgerät der Box: Raspberry Pi 4B** (entschieden 29.11.2026); Zero 2 W ist
  kein Ziel mehr (zu wenig Leistung und RAM für Piper, Codec und Web).
- **`main` ist der einzige gültige Stand** (Desktop-Client, Box-Software, CAD in
  `hardware/`). Sicherungspunkte: Zweige `stand/0.2.1.103`, `stand/0.2.1.158`,
  `stand/0.2.1.159`.
- Box läuft am Pi: DMR Empfang/Senden, Tastenbetrieb mit Ansagen (Piper,
  espeak-ng als Rückfall), Autostart (systemd), Web-Verwaltung
  (`http://carendmr-box.local:8080`), Monitor, Kontakte, AGC, WLAN-Notweg per Datei.
- Box-Ton läuft über I2S (01.12.2026): MAX98357A + INMP441 (kurzes Modul), Overlay
  `googlevoicehat-soundcard`, Papagei-Test sauber. Verdrahtung in
  `hardware/box/VERDRAHTUNG_PI4B.md`.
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
       USB-Soundkarte über ihren Namen binden (hw-Nummer kann wechseln). Auch die
       I2S-Karte wechselt die Nummer ohne USB-Karte (01.12.2026: einmal `hw:1`, einmal
       nicht). Der gespeicherte Schlüssel (`stable_key` = Host-API + PortAudio-Name)
       enthält bei ALSA vermutlich „(hw:N,0)“ – am Pi prüfen, sonst Ton nach Neustart weg.
5. [ ] **Web**: Sprach-Codec-Seite, Update-Funktion, Sicherung wieder einspielen.
6. [ ] **Web-Favoriten**: Scrollposition nach Umsortieren halten (`window.scrollY`
       in `sessionStorage`, auch für ▲/▼ und Setzen/Leeren); kompakte Optik ggf.
       auch auf Station, FM, Audio.
7. [ ] **Selbsttest reparieren** (`carendmr/box/selftest.py`, vor dem nächsten
       Selbsttest): Tasten aus `keypad.local.json` statt alter fester Liste (die
       belegt GPIO19 = I2S-Wort-Takt als „Leiser“); Lautsprecher-Test über das in
       der Web-Verwaltung gewählte Gerät bzw. die I2S-Karte statt fest USB-Soundkarte;
       Vibration nicht fest GPIO16 (gehört jetzt dem Overlay), sondern aus der Konfiguration.
       Dabei Vorgabe `vibration_gpio` in Programm und `keypad.example.json` von 16 auf 7
       (Pin 26) – auf dem Pi bereits in `keypad.local.json` geändert. Außerdem: Kann die
       Box den Vibrations-GPIO nicht belegen, fehlt die Vibration still – Meldung ins
       Journal schreiben (`_make_vibration` in `carendmr/box/keypad/runner.py`).
8. [ ] **Netzwechsel DMR ↔ FM** (X lang; sagt derzeit „Netzwechsel ist noch nicht
       eingerichtet"). FM-Empfang ja, FM-Senden erst nach CarenFM-Freigabe.
9. [ ] **Tastenkombination + und − zusammen = AGC an/aus** (Wunsch 02.12.2026, beim
       Testen aufgefallen): umschalten mit Ansage. Bisher keine Zwei-Tasten-Kombination
       in `carendmr/box/keypad/` (Gesten nur je Taste). Vorschlag: beide innerhalb ca.
       0,3 s gedrückt → Kombination, Einzelaktionen lauter/leiser entfallen; AGC
       umschalten und speichern wie die Web-Verwaltung (`BoxAudioSettings`,
       `set_agc_enabled`); Tests; Belegung in `docs/CARENDMR_BOX_KONZEPT.md`.
       Offen (Nutzer): Ansage „AGC an/aus“ oder „Automatische Lautstärke an/aus“?
       Vibration dazu (1× an, 2× aus)?

Hinweis WLAN (Befund am Pi): Das Heim-WLAN ist über **netplan** eingerichtet
(NM-Profil `netplan-wlan0-<SSID>`). Eigene Profile `carendmr-<SSID>` können daneben
bestehen; Umschalten trennt kurz – aktive Profile nicht über SSH löschen.

## 3. Hardware

- [ ] **I2S-Ton – Rest (Nutzer):** Wiedergabe und Aufnahme laufen (01.12.2026, Overlay
      `googlevoicehat-soundcard`, Vibration auf Pin 26/GPIO7 vibriert bei PTT – 02.12.2026,
      Papagei sauber). Noch
      prüfen: Rauschen in Pausen (sonst SD des Verstärkers
      an Pin 36/GPIO16, den das Overlay ohnehin schaltet), gewählter dB-Wert notieren,
      Ton nach Neustart (Kartennummer wechselt, siehe Abschnitt 2 Punkt 4).
      **Kein `--box-selftest`**, bis er repariert ist (Abschnitt 2).
- [ ] **Mikrofon: Schwanenhals entfällt (Wunsch 02.12.2026)** – Grund: Am ca. 50-cm-Kabel
      im Schwanenhals stört das INMP441 den Bit-Takt (Verstärker stumm). Gegenprobe
      02.12.: dasselbe gute Modul am langen Kabel → stumm; loses 60-cm-Einzelkabel am
      BCLK-Verteiler stört nicht → Ursache ist das Kabelbündel, nicht die Platine.
      Mit 10–20 cm Kabel läuft es. Ohne Mikrofon „schrappt“ der Ton am BCLK-Verteiler →
      **Widerstand 33–47 Ω direkt an Pin 12** (Quelle, vor dem Verteiler) einbauen.
      **Neuer Vorschlag:** kurzer Stiel (5–8 cm) auf dem Gehäuse, Gabel mit Querachse,
      Mikrofonkopf (vorhandenes Gehäuse `hardware/mikrofon/cad/`) nur in der Neigung
      verstellbar (z. B. 0–60°), Vorbild laut Nutzer Turner +3B (zweites Modell noch
      erfragen). Offen (Nutzer): Ort auf der Box, Höhe des Kopfes, Reibung oder Rasten
      (Rasten für Caren ertastbar). Kabel innen durch Stiel, Schlaufe an der Achse.
      Puffer 74HC125 nur noch, falls auch kurz Probleme bleiben.
      Achtung beim Anschließen: SCK und SD am 02.12. vertauscht → 0 % Pegel.
      **Entwurf laut Skizze Nutzer (02.12.2026, vor „jetzt umsetzen“):** Halter **mit
      der Deckelplatte neu gedruckt**. Unterer Arm ca. **5 cm** starr schräg nach oben,
      dort **Knickgelenk** (begrenzt nach oben/unten), oberer Arm ca. **6 cm** mit
      Mikrofonkopf am Ende (gesamt ca. 11 cm; Kabel reicht). Kopf nimmt das Modul
      **wie es ist** auf: Platine + gelbe Abstandshalter + **6 schwarze Einzel-Dupont-
      Stecker** (3 je Seite), ca. 17–18 mm unter der Platine; **kein Löten**.
      Vorschlag Claude: Arme und Kopf als **Halbschalen** (M3 in Einschmelzmuttern),
      Kabel eingelegt statt gefädelt; Kabel durch die Achsmitte; Neigebereich ca.
      −15…+45°; Kopf vorn offen mit Schaumstoff. Prüfschablone für den Kopf zuerst.
      Gemessen (Nutzer): Platine **Ø14 mm**, Stiftreihen **8 mm** (Stiftmitte–Stiftmitte).
      Entschieden (Nutzer): Arm zeigt **zur Vorderseite** (Tasten). Gelenk mit **Reibung**
      (stufenlos): M4-Achse, Rändelmutter mit Klemmteil, Gummischeibe/O-Ring zwischen
      den Flächen; Rückfall feine Verzahnung (ca. 5°).
      **Deckel (Nutzer 02.12.2026):** neuer Deckel **identisch zum jetzigen** aus
      `box2_gehaeuse.py` – 6 Schraublöcher (4 Ecken + 2 vorne, passend zu den
      eingesetzten Einschmelzmuttern), Lautsprecher-Gitter, Lüftungslöcher –, nur die
      Schwanenhals-Aufnahme entfällt; dort der Halter fest angesetzt. Durchführung so
      groß, dass die **6 Einzel-Dupont-Stecker (je ca. 2,5 × 2,5 × 14 mm) samt Kabel**
      durchpassen – Stecker werden nicht abgeschnitten.
      **Stand 0.2.1.182:** Prüfschablone passt (Nutzer). Kopf, Arme (Halbschalen),
      Kappe fertig (`hardware/mikrofon/cad/mikrofonhalter.py`, README, STL in `out/stl`).
      **Nutzer:** drucken, Gelenk (M4 × 30, Rändelmutter, 2 Gummischeiben Ø12 × 1)
      und Kappe prüfen. **Stand 0.2.1.183:** neuer Deckel
      `hardware/box/cad/out/stl/box2_deckel_mikrofonhalter.stl` (sonst identisch zum
      Deckel, Durchführung 13 × 11, 2 Einschmelzmuttern M3 für den Fuß). Nutzer:
      drucken, Halter montieren, Kabel einlegen, Papagei-Test.
- [ ] **Mikrofongehäuse INMP441** (0.2.1.163–0.2.1.165, `hardware/mikrofon/cad/`,
      README mit Druck und Montage; Mutter von oben, Platinensitz als Ring
      `mic_ring`, alles ohne Stützen). Stand 01.12.2026: zusammengebaut, Klangtest
      offen. Offen: **Schaumstoff** offenporig, ca. 3 mm, Scheibe Ø21,5 (Kappe innen
      21,9). Für die Box ein neues Modul **ohne Stiftleiste**, Litzen direkt in die
      Lötaugen; am Pi-Ende Dupont-Crimpstecker 2,54.
- [ ] **Box-Gehäuse `box2`** (`hardware/box/cad/box2_gehaeuse.py`, README): Pi 4B
      hinten links, Anschlüsse von außen (Rückwand USB-C, 2 × Micro-HDMI, A/V; links
      4 × USB, Ethernet), Pi von vorne einschieben, Platz für MAX98357A,
      Schwanenhals-Mutter (SW 14) von unten eingelassen (0.2.1.111; wird durch den
      Sockel des Mikrofon-Stiels ersetzt, siehe oben). Prüfschablone
      passt (30.11.2026). **Offen:** Ansichten in `hardware/box/cad/ansichten/`
      prüfen, dann Druckfreigabe. Das alte `box_gehaeuse.py` (Pi gespiegelt) ist
      überholt.
- [ ] **Tastenfeld-Blende** drucken, aufsetzen, Spiel der Kappen prüfen (sonst
      `bezel_clear` in `hardware/keypad/cad/tastenfeld.py` ändern). Schrauben
      4 × M3 × 10 Zylinderkopf.
- [ ] **Verdrahtungsplan ergänzen (Nutzer):** Kabelfarben, VCC des Vibrationsmoduls
      und benutzte GND-Pins wie gebaut in `hardware/box/VERDRAHTUNG_PI4B.md`.
- [ ] **Einschalten per Taste**: großer Kreis liegt auf GPIO24 und kann die Box nicht
      aus dem Halt wecken (bräuchte GPIO3/Pin 5). Vorerst Einschalten per Stromstecker.
- [ ] **Wunsch: Display + Drehdrückschalter für Sehende** (umschaltbar, zusätzlich zu
      Tasten/Ansagen; widerspricht bisher „kein Bildschirm, kein Drehknopf" im
      Box-Konzept – erst entscheiden).
      Teile vorhanden: Seengreat „2inch LCD Display CTP" Rev1.1 (SPI-LCD + kapazitiver
      Touch über I2C) und Drehgeber-Modul (GND, +, SW, DT, CLK; + an 3,3 V).
      GPIO-Bilanz reicht nicht (ca. 30 > 26 nutzbar, I2S belegt zusätzlich
      GPIO18–21). Lösung: 12 Tasten über I2C-Portexpander **CJMCU-2317 (MCP23017)**
      (VCC 3,3 V, A0–A2 an GND, RESET an 3,3 V, GPA7/GPB7 nicht als Eingang,
      + 1 Interrupt-Pin); Touch an einem Zusatz-I2C-Bus per Overlay (z. B. i2c3).
      Display-Controller und Touch-Chip vorher im Datenblatt prüfen.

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
- Alte Parallel-Zweige sind vollständig in `main` übernommen und könnten gelöscht
  werden: `claude/zen-thompson-f7hq48`, `claude/focused-wright-cyhxwh`,
  `ccr-4ba6abf0-m14s9e`, `ccr-d52f5009-z7n7e5`; bei `claude/relaxed-cray-mnol1i`
  und `claude/blissful-faraday-qigm4s` stehen die Notizen hier (Display/Portexpander,
  Digitalnetze); `claude/lucid-dirac-3b4o0u` erst nach
  Übernahme des `KeypadService`.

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
