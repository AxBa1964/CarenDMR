# CarenDMR – offene Punkte

Einzige Quelle für den Projektstand. Stand: 06.12.2026, Version 0.2.1.226.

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
- Handbuch der Box: `docs/CARENDMR_BOX_HANDBUCH.md` (bei Änderungen an Tasten mitpflegen).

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

- [ ] **0.2.1.210 Sprachbefehle**: Pi 04.12. ok – „Talk Group neun neun neun null“ → 9990, alle
      Wörter 1,00, 0,88 s (mit zweitem Durchgang). Noch: übrige Befehle im `--box-voice-test`,
      „TG …“, „zwo“ am Ende; dann mit Caren ◀ + ▶ im Betrieb (Dienst läuft).
      `free -m` 04.12.: 726 MB belegt, 178 MB verfügbar, Swap 2 von 904 MB – reicht, knapp.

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

- [ ] **0.2.1.198 PTT antippen** (behoben, Pi-Test): Sendetaste mehrmals nur kurz
      antippen, danach TG wechseln → „Bereit.“, kein „Noch nicht verbunden“.
- [x] **0.2.1.197 Speicherleck**: Pi 03.12. ok – VmSize bleibt nach einmaligem Anstieg
      bei der ersten Sendung konstant (3,43 GB, über 3 weitere Sendungen gleich).
- [ ] **0.2.1.200 Lautstärke bei AGC** (behoben, Pi-Test): AGC an, +/− von 1 bis 10 –
      jede Stufe hörbar anders, Stationen trotzdem gleich laut, Stufe 10 nicht verzerrt?
      AGC aus: Lautstärke wie bisher.
- [ ] **0.2.1.201 Nummerneingabe**: X halten → „Talkgroup eingeben.“, 9931 = + + Platz 3
      Platz 1, PTT löscht, X loslassen →
      Name angesagt, neu in Favoriten, „Bereit.“; vorhandene TG nur wählen; X doppelt =
      Netz wechseln; X kurz = „Wer war das?“.
- [ ] **0.2.1.203 Haltezeit nach Ansage**: Neustart und Löschen – Rückfrage ganz
      anhören, danach noch loslassen können; erst 3 s nach Ansage-Ende wird ausgeführt.
- [ ] **0.2.1.202 Favorit löschen**: mit ◀/▶ eine TG ansagen, X + Info zusammen →
      Rückfrage; 3 s halten → „… gelöscht.“ + Vibration, Hotlist-Platz frei; früher
      loslassen → nichts.
- [ ] **0.2.1.199 Neustart-Griff**: Platz 1 + Kreis zusammen → Hinweis-Ansage; 3 s
      halten → „Die Box startet neu …“, Box kommt wieder; früher loslassen → nichts.
- [ ] **0.2.1.212 Verbindung** (gebaut, Pi-Test): PTT ohne Verbindung sagt Grund; WLAN/Router
      ziehen → nach ca. 30 s „Verbindung verloren. … Ich versuche es weiter.“, wieder
      einstecken → „Wieder verbunden: …“; falsches Kennwort → „Anmeldung abgelehnt“.
- [ ] **0.2.1.212 Testzweig**: `--box-zweig main` (Testversion), `--box-zweig stabil` (zurück).

## 2. Box-Software (zu bauen, nach „jetzt umsetzen")

Punkte 1–7 vom 02.12.2026 sind gebaut (0.2.1.188–196). Offen: FM-Senden erst nach
CarenFM-Freigabe (Abschnitt 4).

- [ ] **0.2.1.213 Update beim Start** (Pi-Test): 211/212 ok (Start-Ansage, „Ja“ → 212).
      Jetzt: nach Freigabe 213 Neustart → Update-Ansage **vor** dem Empfang, dann Empfang;
      ohne Update startet die Box normal; „Nein“; `free -m`.


## 3. Hardware

- [ ] **Mikrofon: Schwanenhals entfällt (Wunsch 02.12.2026)** → Mikrofonhalter mit
      Knickarm (`hardware/mikrofon/cad/README.md`) und Deckel
      `box2_deckel_mikrofonhalter.stl`. **Nutzer:** drucken, montieren, Papagei-Test;
      melden: Gelenk, Kappe, Brücken. Danach ggf. 33–47 Ω an Pin 12; 74HC125 nur bei Bedarf.
- [ ] **Mikrofongehäuse INMP441** (0.2.1.163–165) für den Schwanenhals: überholt.
- [ ] **Tastenfeld-Blende** drucken, Spiel der Kappen prüfen (`bezel_clear`).
- [ ] **Labor-Tastenplatte** (0.2.1.219, `hardware/labor/cad/README.md`): erst Prüfschablone
      drucken (Schalter, Drehgeber Ø7,5, LED Ø5,2), melden, dann Platte drucken; Plättchen 1–12 (0.2.1.222).
- [ ] **Verdrahtungsplan**: Kabelfarben wie gebaut nachtragen (Nutzer).
- [ ] **Einschalten per Taste**: geht nur über GPIO3/Pin 5; vorerst Stromstecker.
- [ ] **Wunsch: Display + Drehgeber für Sehende** – erst entscheiden; GPIO reicht nur
      mit Portexpander CJMCU-2317 (`docs/NOTIZEN.md`).
- [ ] **Entscheidung 03.12.: Gerät für Sehende wird ein eigenes Projekt** (Arbeitsname
      „Digitalfunk"): Pi 5 (8 GB vorhanden), Display im Gehäuse, alle Digitalmodi. CarenDMR-Box
      bleibt geschlossen, ohne Monitor. **Name 04.12.: DigiFunk** (Gerätename `digifunk`,
      Raspberry Pi OS 64-bit mit Desktop). Repo: vorerst CarenDMR (04.12.), Kern gemeinsam nutzen
      (Abhängigkeit statt Kopie). Anzeige 0.2.1.204/205 war Test, ist ohne Display inaktiv.
- [ ] **DigiFunk** (`docs/DIGIFUNK_KONZEPT.md`, `docs/DIGIFUNK_PI_EINRICHTUNG.md`): Pi 5
      eingerichtet, Codec 12 %, PySide6 6.10.1, Ton USB (Unitek), **Papagei ok 04.12.**
      **0.2.1.214 Hotspot-Kennung: Pi-Test ok 04.12.** – Pi (263219802) und PC/UDPProvider
      (2632198) gleichzeitig verified, Papagei antwortet. **Nächstes:** DigiFunk-Oberfläche
      (neue Sitzung, wartet auf „jetzt umsetzen“).
      **Vorgehen 04.12.:** Anforderungen gesammelt (Konzept), Software → Tischaufbau → Gehäuse.
- [ ] **0.2.1.215–218 DigiFunk-Hauptansicht**: Pi 04.12. ok – Anzeige (auch per SSH gestartet),
      Hotlist 1–4, Sprecher mit Dauer, Empfang laut und klar, **Papagei kommt zurück**.
      Noch: Leertaste als PTT, Ziffernfeld, Sprache umschalten, letzte TG nach Neustart.
      Nächstes: Tischaufbau (Plan unten).
- [ ] **0.2.1.223 DigiFunk Ersteinrichtung + Autostart** (eigene Bildschirmtastatur). **Nutzer am Pi:**
      Menü → System → Ersteinrichtung einmal durchgehen; Autostart einschalten, Pi neu starten –
      startet DigiFunk? (Weg: `~/.config/autostart/digifunk.desktop`, am Pi noch ungeprüft.)
      Mehrere Stationen (E7) später.
- [ ] **0.2.1.224 DigiFunk-Installationsskript** (`packaging/install_digifunk.sh`, Anleitung oben in
      `docs/DIGIFUNK_PI_EINRICHTUNG.md`). Hier echt durchgelaufen (ohne apt, Bridge vorgetäuscht).
      **Nutzer:** am vorhandenen Pi einmal `bash packaging/install_digifunk.sh` – Ausgabe melden.
- [ ] **0.2.1.221 DigiFunk-Menüseiten** (Favoriten, Audio mit Pegel/Mikrofon-Test, Tasten
      belegen, System mit Update/Neustart/Herunterfahren). **Nutzer: am Pi testen** – `git pull`,
      `--digifunk`, jede Seite einmal; melden: Mikrofon-Test-Spitze, Lautsprecherwahl,
      Neustart/Herunterfahren (braucht `sudo` ohne Kennwort), Update-Suche.
- [ ] **0.2.1.225 DigiFunk-Bedienfeld** (Tischaufbau, ohne RT95). **Nutzer am Pi:** `git pull`, dann
      `.venv/bin/python main.py --digifunk-gpio-test` – LEDs, jede Taste 1–12, Drehregler (rechts = +1?)
      melden. Danach `--digifunk`: Drehen blättert, Drücken = Menü, PTT oben/10, LEDs, Lernmodus.
      Pi 06.12.: Prüfwerkzeug ok für Tasten 1–8, Drehregler-Taste, Drehen (±1), beide LEDs, kein
      SPI-Fehler; 9–12 verkabelt. `--digifunk`: Drehen blättert, Senden mit Taste 9 + rote LED ok,
      Papagei + grüne LED ok; Menü per Drehregler war taub (→ 226). Noch: Lernmodus, Tasten 5–7.
- [ ] **0.2.1.226 Drehregler/Startsperre** (Pi-Test): Drehen markiert, Drücken verbindet; im Menü
      Drehen wandert, kurz wählt, Doppelklick/lang zurück; zweiter Start → „DigiFunk läuft schon“.
- [ ] **Wunsch 06.12.: Menü per Drehen erreichbar** (entschieden, wartet auf „jetzt umsetzen“) –
      Hauptansicht: Drehen läuft im Kreis durch „Menü“ und alle Favoriten (Menü → 91 → 9990 →
      262 → 2623 → Menü …); Drücken auf „Menü“ öffnet es, auf einer TG verbindet. Bisher nur lang/doppelt.
- [ ] **Fehler 06.12.: „Zurück“ springt aus Menüseiten gleich in die Hauptansicht** (wartet auf
      „jetzt umsetzen“) – z. B. System → Doppelklick → Hauptansicht statt Menü. Ursache: Menü schließt
      sich vor dem Öffnen der Seite (`open_menu`). Lösung: nach der Seite Menü wieder zeigen, Fokus auf
      dem Eintrag. Gilt auch für „Zurück“ per Touch und Esc. Regel: immer genau eine Ebene zurück.
- [ ] **Wunsch 06.12.: „Tasten belegen“ neu aufbauen** (wartet auf „jetzt umsetzen“) – Foto: Liste links
      gequetscht, Texte abgeschnitten („left 1 · lo“), „Drehrichtung“/„Werkseinstellung“ belegen rechts
      über die Hälfte. Neu: Liste über volle Breite, je Taste eine Zeile „R1“ | „kurz: Hotlist 1“ |
      „lang: –“; die zwei Knöpfe klein unten neben „Zurück“. **Namen L1–Lx, R1–Rx** (Nutzer 06.12.),
      auch im Lernmodus und in Meldungen; Mikrofon UP/DOWN bleiben ausgeschrieben.
- [ ] **Wunsch 06.12.: Schieberegler für Pegel** (wartet auf „jetzt umsetzen“) – Audio-Seite: Lautstärke
      und Mikrofon-Verstärkung zusätzlich zu +/− als Schieberegler auf dem blauen Balken (Touch: ziehen).
      Drehregler: Schieberegler markiert → Drücken = Wert ändern (Drehen stellt), Drücken = fertig.
      Gleiches Bedienelement wo immer ein Pegel eingestellt wird.
- [ ] **Wunsch 06.12.: „Hotlist 1–4“ heißt „FAV 1–4“** (wartet auf „jetzt umsetzen“) – Knöpfe auf der
      Seite Favoriten; einheitlich auch im Funktionskatalog „Tasten belegen“ und in Meldungen.
- [ ] **Wünsche 06.12. (Konzept B9, E11, E12, warten auf „jetzt umsetzen“):** Systeminfo-Seite statt
      Zahlen oben in „System“; Gerätebetrieb ohne Pi-Desktop + Tastengriff zum Desktop; Ansagen (Piper)
      und Sprachsteuerung „Hey Digi“ (Idee, Befehle sammeln).
- [ ] **Handmikrofon QHM-05 zurückgestellt** (06.12., zu fummelig): PTT über Taste 9/10. Stand der
      Messung und nächster Schritt (Pull-up 4,7–10 kΩ nach 3V3): Konzept, „Handmikrofon RT95“.
- **0.2.1.220 DigiFunk-Kontakte: Pi-Test ok 04.12.** Schritt in der Ersteinrichtung folgt mit dieser.
- **Entscheidung 04.12. (ergänzt 03.12.):** Box für Blinde funktioniert vollständig ohne
      Monitor. Ein Monitor ist nur Hilfe für den Betreuer vor Ort (prüfen ohne Rechner):
      optional, ohne Einbau-Display, keine aufwendige Oberfläche. Anzeige als eigener,
      nur zuhörender Baustein – später für „Digitalfunk“ (Pi 5) nutzbar; gemeinsamen Kern
      erst bei Projektstart als Paket herauslösen.
- [ ] **Wunsch 04.12.: Anzeige zeigt, was die Box sagt** – jede Ansage als Textfeld über der
      Statusmaske (Start, „Prüfe Update“, Status mit IP/WLAN/DMR …), nach der Ansage zurück.
      Am Ansager einhängen (`box/display/`); Speicher mit `free -m` prüfen. Neue Sitzung,
      wartet auf „jetzt umsetzen“.

## 4. FM-Funknetz

- [ ] **CarenFM wartet auf Jens (DJ1JAY)**: freigeschalteter Name/Versionsformat
      („Software/Version nicht zugelassen"). Danach `fm_funknetz.local.json`,
      `--fm-listen`. Keine fremde Software-Kennung vortäuschen.
- [ ] **Entscheidung 04.12.:** Anmeldename im FM-Funknetz ist für alle eigenen Varianten
      **CarenFM** (CarenDMR-Box, Desktop, später DigiFunk) – nur ein Name wird beantragt.
      Bei Jens klären, dass die Freigabe für alle Varianten gilt und wie die Version aussieht.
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
