# CarenDMR – offene Punkte

Einzige Quelle für den Projektstand. Stand: 02.12.2026, Version 0.2.1.196.

Kurz halten: je Punkt höchstens drei Zeilen und ein Verweis. Erledigtes steht im
`CHANGELOG.md`, Hintergrund in `docs/NOTIZEN.md`, ältere Fassungen in Git.
Arbeitsweise mit `main` und Sitzungen: `CLAUDE.md`, Abschnitt „Git".

## Stand in Kürze

- **Zielgerät der Box: Raspberry Pi 4B** (29.11.2026); Zero 2 W ist kein Ziel mehr.
- **`main` ist der einzige gültige Stand.** Sicherungen: `stand/0.2.1.103`, `…158`, `…159`.
- Box läuft am Pi: DMR, Tasten mit Ansagen, Autostart, Web-Verwaltung
  (`http://carendmr-box.local:8080`), Monitor, Kontakte, AGC, WLAN-Notweg.
- Ton und Mikrofon über I2S (MAX98357A + INMP441, Overlay `googlevoicehat-soundcard`);
  Verdrahtung: `hardware/box/VERDRAHTUNG_PI4B.md`. Gehäuse `box2` montiert.
- Desktop: letztes Setup 0.2.1.92 unter dk7ee.de/download.

## 1. Tests am Pi (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …".

- [ ] **0.2.1.158**: AGC und Lautstärke bleiben nach Neustart; Ansagen bei AGC an
      passend laut (Stellschraube `ANN_TARGET_PEAK`).
- [ ] **0.2.1.150 AGC**: laute und leise Stationen rücken zusammen, ohne zu „pumpen".
- [ ] **0.2.1.143 Ein-Strom-Mixer**: kein verzerrter/„zeitlupiger" Empfang, keine
      stotternden Ansagen (hin-/herschalten, während einer Ansage umschalten).
- [ ] **Kurze Knackser** noch da? Sonst journal auf „underrun/xrun" prüfen.
- [ ] **Piper-Verzögerung** (ca. 1,3 s) erträglich? Sonst `de_DE-thorsten-low`.
- [ ] **0.2.1.148/149**: „Wer war das?" (X kurz), Web-Monitor, Kontakte-Update,
      Rufzeichen im Buchstabieralphabet.
- [ ] **WLAN-Hotspot + Setup-Seite** (0.2.1.155) beim nächsten frischen
      SD-Karten-Setup testen (Hinweise: `docs/NOTIZEN.md`, „WLAN“).
- [ ] Mit Caren am Papagei die beste Mikrofon-Lautstärke (dB) finden; Wert notieren.
- [ ] Feinschliff nach Gehör: Piep/Doppelton, Ducking, Abschalt-Wartezeit.
- [ ] Codec-Messwerte Pi 4 (`--codec-benchmark`) in `docs/CARENDMR_BOX_KONZEPT.md`.
- [ ] I2S: Rauschen in Pausen?
- [ ] **0.2.1.187**: + und − zusammen → „AGC eingeschaltet/ausgeschaltet“ mit 1×/2×
      Vibration; AGC bleibt nach Neustart (auch nach Lautstärke-Tasten);
      `--box-selftest` alle vier Punkte.

**Testreihe 03.12.2026** (Box stand bis dahin auf altem Zweig 0.2.1.167, jetzt `main`
0.2.1.196): ok sind 191 (Ton nach Neustarts), 190 (WLAN-Datei gelöscht, Ansage ohne
Warnung), 194 (Codec „bereit“), 195 (Suche meldet „aktuell“), 192 (Favoriten
verschieben), 196 (X lang → zurück zu DMR). Einmal nach `sudo reboot` nur Knacken,
nicht wiederholbar. Pi hat **1 GB RAM**.

- [ ] **195 „Update installieren“** echt testen, sobald 0.2.1.197 in `main` liegt.
- [ ] **189** Setup-Hotspot per Info + Kreis (zurückgestellt bis Fehler unten behoben).
- [ ] **188** Box ohne Station → Ansage mit Adresse, Station im Web eintragen.
- [ ] **193** Sicherung auf frischer Karte einspielen; dabei 194 „Herunterladen“.

## 1a. Fehler aus der Testreihe 03.12.2026 (vor allem anderen)

- [ ] **PTT-Hänger bei kurzem Antippen** (belegt per `py-spy dump`): `execute_live_voice_once`
      (`brandmeister/live_voice_transmit.py`) sammelt 12 AMBE-Wörter vor. Die 240 ms
      Vorlaufstille werden im Feeder erst zerlegt, wenn ein Mikrofonblock kommt; ohne
      Block nur 1 Frame + Ende. Das Vorsammeln verschluckt `pipeline_end`, die
      Hauptschleife (`encoded_queue.get()`, ca. Z. 414) wartet ewig und hält den
      `_operation_lock` des ConnectionManagers → jeder TG-Wechsel hängt in
      `disconnect`, Box meldet nur „Noch nicht verbunden“. Betrifft auch den Desktop.
      Lösung: Ende-Merker im Vorsammeln beachten, Vorlaufstille immer vollständig
      zerlegen (auch Rest > 1 Frame), Warten nur mit Zeitgrenze.
- [ ] **Speicherleck je Sendung → OOM-Kill** (12:04, `total-vm` 79 GB, `pgtables` 151 MB):
      gemessen VmSize 4,48 GB → 7,02 GB nach **einer** Sendung (+2,5 GB, RSS +57 MB),
      TG-Wechsel +0,13 GB. **Auch reiner Empfang:** jeder fremde Durchgang +384 MB
      VmSize (RSS +3 MB) – der Empfang legt je Stream einen frischen
      `Md380DynarmicReceiveVocoder` an (`receive_service.py` decoder_factory).
      Gemeinsame Ursache: jede Init ruft `md380_init()` neu. Jede Sendung legt einen Encoder an
      (`parrot_test_service.py` → `create_transmit_encoder`), dessen Init ruft in der
      Bridge `md380_init()` neu auf (`native/md380_dynarmic_bridge.cpp`); vermutlich
      wird dabei jedes Mal eine neue dynarmic-Instanz angelegt und die alte nicht
      freigegeben (Upstream-Quelle in `native/vendor` prüfen). Lösung: Emulator
      einmal je Prozess initialisieren bzw. alte Instanz freigeben.
- [ ] **Wunsch**: „Noch nicht verbunden“ soll Grund und Ort sagen (kein Internet, Server
      antwortet nicht, Anmeldung abgelehnt, Aufbau läuft …).
- [ ] **Wunsch**: Verlorene Verbindung selbst neu aufbauen und ansagen.

## 2. Box-Software (zu bauen, nach „jetzt umsetzen")

Punkte 1–7 vom 02.12.2026 sind gebaut (0.2.1.188–196). Offen: FM-Senden erst nach
CarenFM-Freigabe (Abschnitt 4).


## 3. Hardware

- [ ] **Mikrofon: Schwanenhals entfällt (Wunsch 02.12.2026)** → Mikrofonhalter mit
      Knickarm (`hardware/mikrofon/cad/README.md`) und Deckel
      `box2_deckel_mikrofonhalter.stl`. **Nutzer:** drucken, montieren, Papagei-Test;
      melden: Gelenk, Kappe, Brücken. Danach ggf. 33–47 Ω an Pin 12; 74HC125 nur bei Bedarf.
- [ ] **Mikrofongehäuse INMP441** (0.2.1.163–165) für den Schwanenhals: überholt.
- [ ] **Tastenfeld-Blende** drucken, Spiel der Kappen prüfen (`bezel_clear`).
- [ ] **Verdrahtungsplan**: Kabelfarben wie gebaut nachtragen (Nutzer).
- [ ] **Einschalten per Taste**: geht nur über GPIO3/Pin 5; vorerst Stromstecker.
- [ ] **Wunsch: Display + Drehgeber für Sehende** – erst entscheiden; GPIO reicht nur
      mit Portexpander CJMCU-2317 (`docs/NOTIZEN.md`).

## 4. FM-Funknetz

- [ ] **CarenFM wartet auf Jens (DJ1JAY)**: freigeschalteter Name/Versionsformat
      („Software/Version nicht zugelassen"). Danach `fm_funknetz.local.json`,
      `--fm-listen`. Keine fremde Software-Kennung vortäuschen.
- [ ] Danach: Senden, Box-Netzwechsel, `libopus-0.dll` ins Setup; Test nur TG 20,
      Papageien 9990/9998; Protokollversion beim Betreiber klären.

## 5. Desktop-Client und Release (Nutzer)

- [ ] Exe 0.2.1.92 testen: QRZ-Karte, „Nach Updates suchen", Papagei 9990 privat.
- [ ] `versionen.json` (Schlüssel `carendmr`) auf 0.2.1.92 und hochladen.
- [ ] Neue `carendmr.html` per FTP hochladen, Download-Knopf prüfen.
- [ ] **BrandMeister-Testpasswort ändern** (wurde früher im Chat gezeigt).
- [ ] Lokal aufräumen: `tests/test_release_zip.py`, `logs\tg_monitor.log`, alte Setups.
- [ ] Tastenfeld am PC: `KeypadService` liegt auf `claude/lucid-dirac-3b4o0u`.

## Offene Entscheidungen

- Sendewerte des Nutzers (Mikrofon 74 %, Profil „Eigene") als Vorgabe?
- Git-Historie bereinigen (alte Bridge-DLL mit Firmware)?
- Exe verkleinern (QRZ-Karte im Browser statt QtWebEngine)?
- Display/Drehgeber für Sehende (siehe 3)?
- Alte Zweige löschen (Liste: `docs/NOTIZEN.md`)?

## Ideen / später

- Weitere Digitalnetze, Kandidat Nr. 1 YSF/C4FM (`docs/NOTIZEN.md`).
- **Option Raspberry Pi 5**, nur falls der Pi 4B nicht reicht (`docs/NOTIZEN.md`).
- Mini-Box auf dem Zero 2 W als Experiment.
- Easy-Oberfläche für das Tastenfeld umbauen.
- Vision Box: eigenständiger DMR-Client für Blinde und Sehende.
- Quelltext-Tests schrittweise durch Verhaltenstests ersetzen.
- Android-Prototyp (`feature/android-arm64-prototype`) an Laufzeit-Firmware anpassen.
- DVSI-Stick (`UsbAmbeEncoder`) als Codec-Alternative.
- Modulationsvergleich: eigener AMBE-Loopback gegen TG-Referenz.
- `ROADMAP.md` (Stand 0.2.1.87) aktualisieren oder auf diese Datei verweisen.
