# CarenDMR – offene Punkte (Box für Caren, Desktop, FM, DigiFunkPortable)

Quelle für den Projektstand von CarenDMR. Stand: 30.12.2026, Version 0.2.1.448.
DigiFunk (Gerät für Sehende, Pi 5) hat eine eigene Liste: `docs/offene-punkte-digifunk.md`.

Nur Offenes: je Punkt höchstens drei Zeilen und ein Verweis. Erledigtes steht im
`CHANGELOG.md`, Entscheidungen in `docs/kern/DECISIONS.md`, Hintergrund in `docs/kern/NOTIZEN.md`.
Arbeitsweise mit `main` und Sitzungen: `CLAUDE.md`, Abschnitt „Git".
Was wo liegt (je Baustein): `docs/DOKU_UEBERSICHT.md`.

## Stand in Kürze

- **Zielgerät der Box: Raspberry Pi 4B** (29.11.2026). Box läuft: DMR, Tasten mit Ansagen,
  Autostart, Web-Verwaltung (`http://carendmr-box.local:8080`), Kontakte, AGC, WLAN-Notweg.
- Ton und Mikrofon über I2S (MAX98357A + INMP441); Verdrahtung `hardware/box/VERDRAHTUNG_PI4B.md`.
  Gehäuse `box2` montiert. Handbuch `docs/box/CARENDMR_BOX_HANDBUCH.md` (bei Tastenänderungen mitpflegen).
- **Pi-Tests der Box bis 0.2.1.213 am 06.12.2026 geschlossen** (Nutzer: Box ist gerade nicht
  aufgebaut). Fehler, die beim nächsten Einsatz auffallen, neu unter 1 eintragen.
- Desktop: letztes Setup 0.2.1.92 unter dk7ee.de/download. Sicherungszweige `stand/0.2.1.103`, `…158`, `…159`.

## 1. Box: Fehler und Wünsche (nach „jetzt umsetzen")

- [ ] **YSF in der Box (0.2.1.353) an der Box testen:** X doppelt → „Netz YSF, Deutschland, Raum 63“?
      Platz 2 = Echo (Raum 99): PTT, eigene Stimme zurück? Info, X kurz, Web „Talkgroups → YSF“, Bedienung
      „zweites Netz“ (Abnahme D2). Kurzanleitung (PDF) ist seit 0.2.1.374 auf YSF-Stand.

- [ ] **Wunsch 04.12.: Anzeige zeigt, was die Box sagt** – jede Ansage als Textfeld über der
      Statusmaske, nach der Ansage zurück. Am Ansager einhängen (`box/display/`); `free -m` prüfen.
- [ ] **Fernwartung (0.2.1.310) am Pi testen:** Tailscale einrichten (`docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md` 12),
      Platz 4 + Kreis, Diagnose-Seite, Zeitlimits. **Schritt 2 offen:** Sprechverbindung Browser ↔ Box über
      Tailscale ohne BM (HTTPS per `tailscale serve`, Caren mit PTT, Funk aus).
- [ ] FM-Senden an der Box erst nach CarenFM-Freigabe (Abschnitt 3).
- [ ] **Box-Simulator (0.2.1.363) am Windows-PC testen:** `.\start_box_sim.bat`, Tasten, Ansagen, PTT, Statusbild;
      mit `--fm` FM-Empfang über den Testreflektor (`docs/box/software/BOX_SIMULATOR.md`).
      **Offen:** Windows-ZIP für Jens (0.2.1.372) am PC bauen und ausprobieren:
      `.\packaging\build_box_sim.ps1`, dann ZIP entpacken und „CarenFM-Simulator starten.bat“
      (`docs/box/software/CARENFM_SIMULATOR_ANLEITUNG.md`).

## 2. Box-Hardware

- [ ] **Mikrofon: Schwanenhals entfällt (Wunsch 02.12.2026)** → Mikrofonhalter mit Knickarm
      (`hardware/mikrofon/cad/README.md`), Deckel `box2_deckel_mikrofonhalter.stl`. **Nutzer:** drucken,
      montieren, Papagei-Test. Danach ggf. 33–47 Ω an Pin 12; 74HC125 nur bei Bedarf.
- [ ] **Tastenfeld-Blende** drucken, Spiel der Kappen prüfen (`bezel_clear`).
- [ ] **Einschalten per Taste**: geht nur über GPIO3/Pin 5; vorerst Stromstecker.
- [ ] **Nach bestandener Pilotphase: Platinen-Layout (KiCad)** für die Box statt freier Verdrahtung
      (Hardware-Blatt `docs/box/hardware/HARDWARE_BOX.md`, Abschnitt „Weg zur Platine“; Grundlage `hardware/box/VERDRAHTUNG_PI4B.md`, Stückliste `docs/box/hardware/CARENDMR_BOX_STUECKLISTE.md`).
      Kabelfarben und Innenfotos des Prototyps werden nicht erfasst (Nutzer 14.12.2026).

## 2a. Doku (nach Phase 2, 0.2.1.375)

- [ ] Benutzerhandbuch PC-Client und Handbuch DigiFunk schreiben (fehlen noch, `docs/DOKU_UEBERSICHT.md`).
- [ ] Lücken in den Hardware-Blättern füllen (dort als „offen“ markiert): DigiFunk-Stückliste mit Bezugsquellen,
      microSD und Lautsprecher-Modell, Soundkarte UGREEN oder Unitek; Stückliste Pico-Tastenfeld.

## 3. FM-Funknetz

- [ ] **CarenFM wartet auf Jens (DJ1JAY)**: freigeschalteter Name/Versionsformat
      („Software/Version nicht zugelassen"). Danach `fm_funknetz.local.json`, `--fm-listen`.
      Keine fremde Software-Kennung vortäuschen. Name **CarenFM** gilt für alle Varianten (ADR-0023).
- [ ] FM-Senden gegen den Testreflektor erproben: im Box-Simulator eingebaut (0.2.1.363, `.\start_box_sim.bat --fm`),
      Platz 3 = Echo TG 9990 (Dienst `carendmr-fm-echo`): eigene Stimme zurück? (`docs/box/software/BOX_SIMULATOR.md`).
- [ ] Danach: Senden, Box-Netzwechsel, `libopus-0.dll` ins Setup; Test nur TG 20,
      Papageien 9990/9998; Protokollversion beim Betreiber klären.

## 4. Desktop-Client und Release (Nutzer)

- [ ] `versionen.json` (Schlüssel `carendmr`) auf 0.2.1.92 und hochladen.
- [ ] Neue `carendmr.html` per FTP hochladen, Download-Knopf prüfen.
- [ ] **BrandMeister-Testpasswort ändern** (wurde früher im Chat gezeigt).
- [ ] Lokal aufräumen: `tests/test_release_zip.py`, `logs\tg_monitor.log`, alte Setups.
- [ ] Tastenfeld am PC: `KeypadService` liegt auf `claude/lucid-dirac-3b4o0u`.
- [ ] **Fehler Favoriten-CSV-Import (Desktop), gefunden 12.12.:** `FavoriteService.import_csv` liest Zeitschlitz
      und TG als Text → jede Zeile wird still übersprungen („0 Favoriten importiert“). JSON-Import geht. Der
      Abgleich im DigiFunk Studio liest CSV richtig (0.2.1.339). Korrektur nach „jetzt umsetzen“.
- [ ] **macOS-Referenzhash mbelib neu erfassen** (seit 0.2.1.293 eigener Rauschgenerator): am Mac
  im Projektordner `python3 -m pytest tests/test_vocoder_native.py -rs` – die Skip-Zeile nennt
  „gemessen: …“; diesen Wert als `"Darwin"` in `SILENCE_PCM_SHA256` (`tests/test_vocoder_native.py`) eintragen.

## 5. YSF/C4FM (`docs/kern/YSF.md`)

- [ ] **Nutzer: Empfang am echten Reflektor testen** (0.2.1.270): `config\ysf.local.json`
      anlegen, `--ysf-listen`; melden, ob Ansage und Ton passen (DN) und ob FICH-Fehler auftreten.
- [ ] Danach: VW-Empfang (IMBE). Senden, Reflektorliste, DigiFunk und Box (0.2.1.353) sind eingebaut.

## 6. DigiFunkPortable (Handgerät, `docs/portable/`)

- [ ] **Pi-Test 0.2.1.421 (Nutzer): Internet-Automatik** – zu Hause `sudo bash packaging/install_portable_internet.sh`,
      dann WLAN abschalten → oben „LTE“, DMR wieder verbunden; WLAN an → „WLAN“ (`PORTABLE_EINRICHTUNG.md`, Abschnitt 9).
      Klappt pppd nicht: `--pruefen`-Ausgabe schicken; Rückweg `--entfernen`. PWRKEY-Start nach dem Einschalten prüfen.
- [ ] **Pi-Test 0.2.1.422 (Nutzer):** Einstellungen → Klang/Verbindung/System, Update suchen/einspielen, Neustart
      (vorher `install_portable_service.sh` erneut für die reboot-/nmcli-Regel; Abschnitt 10).
      0.2.1.423: WLAN suchen, Kennwort tippen, speichern, Rangfolge, löschen (Abschnitt 11).
      0.2.1.424: LTE-Seite, Modus Automatisch/Nur WLAN/Nur LTE (Abschnitt 12, Internet-Skript erneut ausführen).
      0.2.1.425: Ansagen Aus/Wesentlich/Alles (Klang).
      0.2.1.426: Betrieb (Sendezeit, Vorwarnung, Serverwechsel, Display aus), Tasten F1–F4, Mikrofontest (Abschnitt 13).
      0.2.1.430: Meldung beim Ausschalten/Neustart/Update; Dauer des Herunterfahrens messen (Abschnitt 14,
      vorher beide Install-Skripte erneut ausführen).
      0.2.1.431: Nur LTE → WLAN-Seite → „WLAN einschalten“ verbindet wieder; Fehlermeldung unten auf Deutsch.
      0.2.1.432: Menü Favoriten/Klang/Verbindung/Einstellungen. 0.2.1.433: Einstellungen → Touch kalibrieren (Abschnitt 15).
      0.2.1.434: Stumm-Feld, OK zweimal, Empfang extra, Version oben (Abschnitt 16).
- [ ] **Pi-Test 0.2.1.448 (Axel):** `install_portable_internet.sh` erneut, dann Balken hinter „LTE“, LTE-Seite →
      „LTE prüfen“, Wechsel WLAN → LTE mit Eintrag in `logs/box_keypad.log` (Abschnitt 24). Ungeprüft: `+++`/ATH
      und `REPORT` von chat mit dem A7670E.
- [ ] **LTE über USB + Hotspot am Gerät testen (Axel, Software seit 0.2.1.436):** Kabel nur D+/D-/Masse,
      `install_portable_internet.sh` erneut, dann `--usb`; Hotspot über LTE-Seite (Abschnitt 17).
      Ungeprüft: Modul am USB, usb0-Adresse, PPP über RX/TX nach `--usb` als Rückweg.
- [ ] **Pi-Test 0.2.1.442 (Axel):** Mikrofon → Klangprofil „Warm“/Höhen mit Papagei prüfen; Empfang Tiefen/Höhen
      ±12; Rauschfilter ohne Aussetzer (Protokoll „Rauschfilter zu langsam“?); QSO-Knopf und Maske
      (vorher `qrz.local.json` vom DigiFunk kopieren, Abschnitt 20).
- [ ] **Pi-Test 0.2.1.439 (Axel):** 20 Lautstärkestufen, Ansagen laut, Tiefen/Höhen, Mikrofon-Seite mit
      Rauschfilter (`pip install livekit`), Station (Standort, QRZ-Schlüssel, Freunde melden), Rückruf,
      Funkfreund-Band, Sperrliste, Ampel, Nachts dunkler (Abschnitt 18).
- [ ] **Pi-Test 0.2.1.440 (Axel): DigiFunk Studio am Portable** – `pip install segno`, Einstellungen → Studio →
      Einschalten → Code zeigen, QR scannen bzw. `http://digifunk-portable.local:8090/studio/`. Prüfen: Cockpit
      zieht nach, Gruppe wählen, Lautstärke/Stumm, Einstellungen, Gerät (LTE-Modus), WLAN, Logbuch/ADIF,
      Funkfreunde, Sperrliste; über LTE nicht erreichbar; Funk ruckelt nicht (Abschnitt 19).
      0.2.1.441: Tasten (F1–F4 im Bild belegen), Sicherung (sichern, Vorschau, laden), Cockpit ohne Scrollen.
      0.2.1.444: Einstellungen → Studio → „Kennwort“, Neustart → im Browser noch angemeldet?
      0.2.1.446: Studio-Tasten kurz/lang/zusammen, Aufnahmen, YSF wählen.
      Offen fürs Studio: Akku-Anzeige (wenn es eine Messung gibt).
- [ ] **Pi-Test 0.2.1.443 (Axel): Ruf-Hinweis** – auf einer TG hören, eine zweite Station ruft deine DMR-ID
      privat → Seite „Anruf“, Doppelpiep, Ansage (Ansagen nicht „aus“); Ja ruft zurück, Nein/30 s → Funkseite
      (Abschnitt 21). Ungeprüft: kommt der Privatruf an, wenn du zuletzt an einem anderen Gerät gesendet hast?
- [ ] **Pi-Test 0.2.1.445 (Axel):** Tasten (F lang speichert, OK lang Aufnahme, + und − zusammen AGC, ◀ und ▶
      zusammen DMR/YSF), Einstellungen → Tasten mit Ansichten; Aufnahme (REC oben, Datei in `Mitschnitte`, beide
      Seiten hörbar?); YSF: Reflektor suchen, Raum wählen, Senden/Empfang; QSO-Bild groß (Abschnitt 22).
      Studio-Seiten für Tasten/Aufnahmen/YSF folgen im Studio-Thread.
- [ ] **Pi-Test 0.2.1.447 (Axel):** `install_portable_service.sh` erneut; Ausschalten → bleibt rot stehen, dann
      grün „Jetzt ausschalten“ + Doppelton? Bleibt Grün stehen oder wird es danach weiß? QSO-Maske: Texte im Knopf (Abschnitt 23).
- [ ] **Später (Axel 26.12., „wirklich hinten“):** Beleuchtung wirklich abschalten (Treiber prüfen).
      Nicht fürs Portable: Runden, Spektrum, Sprachassistent, Web-Verwaltung,
      Bluetooth (UART gehört dem LTE).
- [ ] **Pi-Test 0.2.1.419 (Nutzer):** neue Bedienung – ◀/▶ blättern, OK verbindet (8 s), unten „TG eingeben“
      und „Zuletzt gehört“, Menü mit Einstellungen (Mikrofon, Lautstärke, AGC, Töne, Ansagen) und
      Ausschalten (zweimal tippen). 0.2.1.420: kein PTT-Feld mehr (unten zwei breite Knöpfe), Lautstärke
      zeigt die Zahl, Töne bei „Leise“ halb so laut wie vorher gehört (`PORTABLE_EINRICHTUNG.md`, Abschnitt 6).
- [ ] **Mikrofon steht auf +24 dB = Höchstwert**, damit „einigermaßen laut“ (Axel). Keine Reserve: Aufnahmepegel
      der Soundkarte am Gerät prüfen (`amixer`), danach Regler wieder senken.
- [ ] **Entwurf 4 prüfen und drucken (Axel, 0.2.1.435):** Pi liegend, Akku + IP5328P hochkant, Laden über
      Micro-USB durch die rechte Wand, Deckel flach + 45°-Fase, Bügel mit Einschmelzmutter M5, runder
      Lautsprecher Ø 56,7 im Deckel mit 4 Klemmen (`hardware/portable/cad/entwurf4/`). Deckel und
      `klemmen_lautsprecher.3mf` drucken; passende Klemmensorte (dünn/dick) am Lautsprecherrand wählen.
      Montagebügel (0.2.1.438, PETG, verstärkt): `buegel`, `buegel_fuesse`, `buegel_kleinteile` drucken, 2 × M5 × 20
      DIN 933; prüfen: Füße rasten ein, Winkel hält bei 45°.
- [ ] **Pi-Test 0.2.1.400 (Nutzer):** Ansagen aus (Vorgabe), Doppelpiep beim Verbinden, tiefer Ton bei
      Abriss (z. B. WLAN aus), Menü „Ansagen: Ein/Aus“ – bleibt nach Neustart.
- [ ] **Autostart einrichten und prüfen (Nutzer, 0.2.1.418):** `sudo bash packaging/install_portable_service.sh`,
      Start nach dem Einschalten, Menü „Ausschalten“ fährt herunter (`PORTABLE_EINRICHTUNG.md`, Abschnitt 8).
- [ ] **Nächste Gehäusefassung – Tasten klemmen (Axel 24.12.):** Kappenkopf steckt nur 3,3 mm in der Blende,
      der Gateron fährt 4,0 mm → beim Drücken verlässt der Kopf die Öffnung ganz und hakt beim Zurückfedern an
      der scharfen Hinterkante. Abhilfe: Kopf länger als der Hub (≈ 5 mm) oder Hubbegrenzung, dazu Fase 45°
      ≈ 1 mm an der Rückseite jeder Öffnung. DigiFunk nutzt dieselben Maße – dort prüfen.
      Erledigt 0.2.1.416: Ausschnitt 16,2 statt 15,2 (Axel); Vorderschale neu drucken und berichten.
- [ ] **Strom IP5328P prüfen (Nutzer):** nach einmal Laden ohne Kabel starten? Schalter aus → nach 32 s
      schläft die IP5328P (Last < 300 mW): weckt Schalter-ein sie, oder braucht es den Taster? Ladekabel
      abziehen im Betrieb → startet der Zero neu (Datenblatt: Ausgang fällt kurz auf 0 V)?
- [ ] **Tisch-Prototyp (Nutzer, vor dem Gehäuse):** Stufen 1–4 nach `docs/portable/hardware/VERDRAHTUNG_PORTABLE.md`
      (PTT, Lautsprecher, LTE mit AT-Test, Akku/Schalter – Neustart beim Laden?).
- [ ] LTE A7670X (Waveshare-HAT) per Draht an UART (`disable-bt`, PPP; PWRKEY-Start prüfen, Steckleiste entfernen), 90°-OTG-Stecker andersherum.
- [ ] **Prototyp Entwurf 3 zusammenbauen (Nutzer, Teile gedruckt 24.12.):** `docs/portable/hardware/ZUSAMMENBAU_ENTWURF3.md`
      – zuerst Schritt 0 (linke Tastenspalte gegen den Zero, ≈ 3 mm Überstand), Clips rasten?
      Offen: Lade-LEDs der IP5328P von außen nicht sichtbar. Später: Unterschale mit Hinterwand, Frontplatte und
      Deckel einzeln (Axel 24.12.), danach ggf. Pi 4.

## Offene Entscheidungen

- Sendewerte des Nutzers (Mikrofon 74 %, Profil „Eigene") als Vorgabe?
- Git-Historie bereinigen (alte Bridge-DLL mit Firmware)?
- Exe verkleinern (QRZ-Karte im Browser statt QtWebEngine)?
- Alte Zweige löschen (Liste: `docs/kern/NOTIZEN.md`)?

## Ideen / später

- Weitere Digitalnetze nach YSF/C4FM: M17 (Nutzer-Entscheidung 06.12.2026, `docs/kern/NOTIZEN.md`).
- Easy-Oberfläche für das Tastenfeld umbauen.
- Quelltext-Tests schrittweise durch Verhaltenstests ersetzen.
- Android-Prototyp (`feature/android-arm64-prototype`) an Laufzeit-Firmware anpassen.
- DVSI-Stick (`UsbAmbeEncoder`) als Codec-Alternative.
- Modulationsvergleich: eigener AMBE-Loopback gegen TG-Referenz.

## Zurückgestellt (nur auf ausdrückliche Nachfrage)

Vom Nutzer auf später verschoben – bei „offene Punkte“ nicht aufzählen, nur die Anzahl nennen (CLAUDE.md).

- (zurzeit nichts)
