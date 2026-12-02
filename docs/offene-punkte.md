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
- [ ] I2S: Rauschen in Pausen? **0.2.1.191**: Ton nach mehreren Neustarts noch da
      (Kartennummer wechselt; Gerät wird jetzt ohne „(hw:N,0)“ wiedergefunden)?
- [ ] **0.2.1.187**: `git pull`, dann + und − zusammen → „AGC eingeschaltet/
      ausgeschaltet“ mit 1×/2× Vibration; AGC bleibt nach Neustart (auch nach
      Lautstärke-Tasten); `--box-selftest` alle vier Punkte.

- [ ] **0.2.1.188**: Station vorübergehend umbenennen (`config/brandmeister.local.json`
      → `…bak.local.json`), Box neu starten → Ansage mit Adresse, Web erreichbar;
      Station eintragen → „Box startet“, Funk läuft, Anmeldung im Browser bleibt.

- [ ] **0.2.1.189**: Info + Kreis zusammen → Ansage, Hotspot „CarenDMR-Setup“, Seite
      `http://10.42.0.1:8080`; nochmal zusammen → Abbruch, zurück ins WLAN, TG neu
      verbunden? Danach Web-Verwaltung wieder erreichbar?

- [ ] **0.2.1.190**: einmal `sudo bash packaging/install_box_service.sh` (neue sudo-Regel),
      dann `carendmr-wlan.txt` auf die Karte → nach dem Start weg? Ansage ohne Warnung?

- [ ] **0.2.1.192**: Web-Favoriten mit langer Liste: ▲/▼ und Ziehen → Seite bleibt an
      derselben Stelle, Fokus auf dem verschobenen Favoriten (auch mit NVDA)?

- [ ] **0.2.1.193**: System → Sicherung speichern, auf frischer Karte einspielen →
      Favoriten/Hotliste/Audio da? Hinweis auf Passwort, danach Station eintragen.

- [ ] **0.2.1.194**: Web → Sprach-Codec: Zustand „bereit“? Auf einer Testkarte
      „Herunterladen und einrichten“ → bereit, nach „Betrieb neu starten“ Empfang ok.

- [ ] **0.2.1.195**: Web → System → „Nach Updates suchen“ / „Update installieren“
      (ersetzt `git pull` per SSH); Betrieb startet neu, Version in der Übersicht neu?
      Meldet es „lokale Änderungen“: `git status` am Pi zeigen.

- [ ] **0.2.1.196**: X lang → „Wechsle zu FM-Funknetz“; solange CarenFM nicht
      freigegeben ist: Ansage „FM-Anmeldung fehlgeschlagen … Zurück zu DMR“, DMR läuft
      wieder. Braucht `sudo apt install libopus0`.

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
