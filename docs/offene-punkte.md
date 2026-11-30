# CarenDMR – offene Punkte

Einzige Quelle für den Projektstand. Stand: 29.11.2026, Version 0.2.1.111.

## Stand

- 0.2.1.84–0.2.1.87: Architektur-Umbau abgeschlossen und nach `main` übernommen.
- 0.2.1.88: Vorbereitung Windows-Exe, Programm-/Datenordner, Packaging.
- 0.2.1.89: MD380-Firmware zur Laufzeit, Codec-Download, neue Bridge ohne Firmware.
  Codec-Download und Papagei-Test (9990) erfolgreich.
- 0.2.1.90: Ersteinrichtung mit Verbindungstest, Audio, Kontakte, vorbelegte Favoriten;
  9990 automatisch Privatruf; package_id-Migration.
- 0.2.1.91: Projektordner aufgeräumt, `build_setup.bat`, Setup verschlankt
  (164,5 MB statt 183), Erststart öffnet das Hauptfenster, Log-Rotation TG-Monitor.
- 0.2.1.92: Update-Prüfung auf Anfrage über `versionen.json` (Variante A).
- 0.2.1.93: CarenDMR.box Schritt 1 – Codec-Bridge für Linux/aarch64
  (`native/build_md380_dynarmic_linux.sh`) und `python main.py --codec-benchmark`;
  Probelauf unter Linux x86_64 erfolgreich (11 % eines 20-ms-Rahmens).
- 0.2.1.94: QSO-Verlauf sortiert bei gleicher Endzeit stabil (Testfehler unter
  Windows auf dem Laptop).
- 0.2.1.95: FM-Funknetz Schritt 1 – anmelden und empfangen (`--fm-listen`),
  `docs/FM_FUNKNETZ.md`; lokal gegen Test-Reflektor geprüft, echter Server noch offen.
- 0.2.1.97–0.2.1.103: CarenDMR-Box Web-Verwaltung (siehe unten).
- 0.2.1.104: Tastenfeld-Blende (CAD, STL); Tastenfeld-CAD auf diesen Zweig übernommen.
- 0.2.1.105: Box-Gehäuse für den Raspberry Pi 4B (`hardware/box/cad/`).
- 0.2.1.106: Box-Unterteil – Lüftungsschlitze gehen jetzt ganz durch die Wand.
- 0.2.1.107: Box-Deckel – Schwanenhals-Verstärkung stieß an die Auflagekante, jetzt frei.
- 0.2.1.108: Box-Neuentwurf – Prüfschablone für den Pi hinten links (`hardware/box/cad/box2.py`).
- 0.2.1.109: Box-Neuentwurf – Unterteil und Deckel (`box2_gehaeuse.py`), Ansichten zur Freigabe.
- 0.2.1.110: Box-Unterteil – keine schwebenden Regionen mehr (Bambu-Warnung).
- 0.2.1.111: Box-Deckel – Schwanenhals-Mutter (SW 14) von unten eingelassen.
- Setup 0.2.1.92 gebaut und als `CarenDMR-Setup-0.2.1.92.zip` unter
  dk7ee.de/download abgelegt; Projektseite dk7ee.de/carendmr.html bietet den
  Download direkt an, GitHub nur noch unten als Quellcode-Verweis.

## Nutzer-Handgriffe (offen)

- [x] 0.2.1.91 und 0.2.1.92 sind auf `main` (Commit 4a246f4); 0.2.1.93 am 27.11.2026
      nach `main` übernommen. Lokal: `git pull` auf `main`.
- [ ] `tests/test_release_zip.py` löschen.
- [ ] Alte `logs\tg_monitor.log` (ca. 245 MB) löschen.
- [ ] Alte `CarenDMR-Setup.exe`/`.zip` in `release\installer` löschen.
- [ ] `versionen.json`, Schlüssel `carendmr`: version 0.2.1.92, datum, neu,
      download `https://dk7ee.de/download/CarenDMR-Setup-0.2.1.92.zip`; hochladen.
- [ ] Neue `carendmr.html` per FTP hochladen und Download-Knopf prüfen.
- [ ] BrandMeister-Testpasswort ändern (wurde im Chat gezeigt).

## FM-Funknetz (Nutzer-Test)

- [x] Erster echter Test 27.11.2026 (Laptop): Anmeldung als `DK7EE-APP`
      erfolgreich (Protokoll 2.0, HMAC passt). Danach trennt der Server:
      „Software/Version nicht zugelassen: CarenDMR 0.2.1.95“ – der Reflektor
      prüft die Software-Angabe (NodeInfo `sw`/`swVer`) gegen eine Freigabeliste.
- [ ] **CarenFM wartet auf Antwort von Jens (DJ1JAY)**: welcher Name und welches
      Versionsformat für die Freischaltung. Code (0.2.1.96) fertig, Kennung „CarenFM“.
      Sobald die Antwort da ist: Name/Version in `fm_funknetz.local.json` eintragen
      (ggf. `software_version` noch einstellbar machen) und mit `--fm-listen` prüfen.
      Keine fremde Software-Kennung vortäuschen.
      (Der Monitor-Screenshot mit DK7EE-APP stammte von JayTRX, nicht von CarenFM.)
- [ ] Danach: Senden (zuerst Papagei TG 9990/9998), Einbindung in
      Hauptfenster/Easy/Box, FM-Favoriten, `libopus-0.dll` ins Windows-Setup.

## CarenDMR-Box: Web-Verwaltung (begonnen 0.2.1.97)

- [x] Gerüst, Verwaltungskennwort, Übersicht, DMR-Station mit Verbindungstest
      (`python main.py --box-web`).
- [x] Talkgroups/Favoriten je Netz mit Hotliste 1–4 und Import/Export (0.2.1.98).
- [x] Audio: Geräte, Probeton, Lautstärke/Mikrofonpegel (0.2.1.99).
- [x] FM-Funknetz: Zugang speichern und testen (0.2.1.100).
- [x] System: Kennwort ändern, Neustart/Herunterfahren, Sicherung (0.2.1.101).
- [x] Einrichtungsassistent als abbrechbare Schritt-Liste (0.2.1.101).
- [ ] Noch offen: WLAN-Einrichtung (im Einrichtungsmodus), Sprach-Codec-Seite,
      Update-Funktion, Sicherung wieder einspielen (Restore).
- [ ] Einrichtungsassistent (abbrechbar, Schritt für Schritt).
- [ ] Erst auf dem Pi testen; mDNS-Name carendmr-box.local einrichten.

## CarenDMR.box (nach Lieferung des Pi 4)

- [ ] Pi einrichten und Codec messen nach `docs/CARENDMR_BOX_PI_EINRICHTUNG.md`;
      Ausgabe von `--codec-benchmark` zurückmelden.
- [ ] Soundkarte und Mikrofonkapsel mit `arecord`/`aplay` prüfen.
- [ ] Danach Messung auf dem Zero 2 W (entscheidet über das Zielgerät).

## Tastenfeld: Blende über den Tasten (Vorschlag 29.11.2026)

Skizze: `docs/entwurf/blende_vorschlag.png`. Entschieden:
- Öffnungen je Tastengruppe (F1+F2, F3+F4, Beenden, ◀+▶, −+＋, Verbinden,
  Trennen, PTT); Kappe 18 + 2 × 0,8 Spiel, Kanten oben angefast.
- Größe wie die Tastenplatte (140 × 112), Neigung 7°.
- Orientierungsnoppe vorne Mitte auf die Blende.
- Befestigung 4 × M3 durch Blende und Tastenplatte in die vorhandenen
  Einschmelzmuttern; Schraubenlänge nennen, sobald die Höhe feststeht.
- CAD-Modell vom Zweig `claude/lucid-dirac-3b4o0u` auf den Arbeitszweig holen,
  neues Teil `blende` (STEP/STL) in `tastenfeld.py`. Druck Oberseite nach unten.
- Kappe 7 hoch, Plättchen 2 hoch.
- [x] Gemessen 14 mm → Blende 6 hoch; umgesetzt in 0.2.1.104
      (`hardware/keypad/cad/out/stl/blende.stl`), Schrauben 4 × M3 × 10 Zylinderkopf.
- [ ] Blende drucken, aufsetzen, Spiel der Kappen prüfen (sonst `bezel_clear` ändern).
- [ ] Zweige zusammenführen: `KeypadService` und Tests (0.2.1.93 auf
      `claude/lucid-dirac-3b4o0u`) fehlen noch auf diesem Zweig; die Versionsnummern
      0.2.1.93–0.2.1.96 sind auf beiden Zweigen doppelt vergeben.

## Box-Gehäuse für Raspberry Pi 4B (Wunsch 29.11.2026, noch nicht umgesetzt)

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

## Box-Gehäuse Neuentwurf (Wunsch 30.11.2026, noch nicht umgesetzt)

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

## Tests in der installierten Exe 0.2.1.92

- [ ] QRZ-Karte (QtWebEngine) funktioniert nach dem Verschlanken noch.
- [ ] „Nach Updates suchen“ (Menü Programm bzw. Strg+Umschalt+U in Easy).
- [ ] Papagei 9990 wird automatisch auf Privatruf gestellt.

## Offene Entscheidungen

- Sollen die Sendewerte des Nutzers (Mikrofon 74 %, Sprachbearbeitung aus,
  Profil „Eigene“) die Vorgabe für neue Installationen werden?
- Git-Historie bereinigen (alte `carendmr_md380_bridge.dll` mit eingebauter Firmware
  ist noch in der Historie)?
- Exe weiter verkleinern (nur auf Wunsch): QRZ-Karte im externen Browser statt
  QtWebEngine (~200 MB), scipy/matplotlib prüfen.

## Ideen / später

- Bedien-Tastenfeld für Caren (USB-CDC): Konzept in `docs/TASTENFELD_KONZEPT.md`;
  CarenDMR-Seite: Qt-freier `KeypadService`, Belegung `config/keypad.local.json`.
- Easy-Oberfläche für das Tastenfeld umbauen.
- CarenDMR.box: eigenständiger Client auf dem Raspberry Pi (Pi 4 bestellt, Ziel ggf.
  Zero 2 W), Web-Verwaltung im Heimnetz, nur Betrieb (kein QRZ/Logbuch/Monitoring).
  Konzept in `docs/CARENDMR_BOX_KONZEPT.md`. Bestellt (27.11.2026): Pi 4 mit Lüfter,
  UGREEN-Soundkarte, Elektret-Kapseln. Erster Schritt: Codec-Messung auf ARM64.
- FM-Funknetz (SvxReflector, Opus) zusätzlich zu DMR in Box und Client: getrennte
  Einstellungen und Favoriten je Netz, QRZ/ADIF im PC-Client für beide Netze,
  Box ohne QRZ/ADIF, Favoriten-Import/-Export im Web. Details im Box-Konzept. Zugang erhalten (27.11.2026), Rufzeichen `DK7EE-APP`/`DK7EE-TRX`; Test nur in
  TG 20, Papageien TG 9990/9998;
  erlaubte Protokollversion (2 oder 3 mit Zertifikat) beim Netzbetreiber klären.
- Quelltext-Tests schrittweise durch Verhaltenstests ersetzen; Tests kennzeichnen,
  die echte Audio-/Netzwerkgeräte brauchen.
- Android-Prototyp (Branch `feature/android-arm64-prototype`, muss an die
  Laufzeit-Firmware ab 0.2.1.89 angepasst werden).
- Optional DVSI-Stick (`UsbAmbeEncoder`) als Codec-Alternative.
- Modulationsvergleich: eigener AMBE-Loopback gegen TG-Referenz.
- `ROADMAP.md` ist auf Stand 0.2.1.87 und sollte aktualisiert oder auf diese Datei
  verweisen.
