# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 06.12.2026,
Version 0.2.1.254. Box für Caren, Desktop und FM: `docs/offene-punkte.md`.

Nur Offenes: je Punkt höchstens drei Zeilen und ein Verweis. Erledigtes steht im
`CHANGELOG.md`, Anforderungen in `docs/DIGIFUNK_KONZEPT.md`, Einrichtung in
`docs/DIGIFUNK_PI_EINRICHTUNG.md`, Entscheidungen in `docs/DECISIONS.md` (ADR-0021).

## Stand in Kürze

- Pi 5 (8 GB) mit Pi OS 64 Bit und Desktop, Ton über USB (Unitek), Codec läuft, Papagei ok.
- Code nur in `carendmr/digifunk/`; `carendmr/box/` wird nur benutzt, nicht geändert.
- Vorgehen: Software → Tischaufbau (Labor-Tastenplatte, läuft) → Gehäuse.

## 1. Pi-Tests (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …". Vorher `git pull`, Start `.venv/bin/python main.py --digifunk`.

- [ ] **0.2.1.215–218 Hauptansicht, Rest:** Leertaste als PTT, Ziffernfeld, Sprache umschalten,
      letzte TG nach Neustart.
- [ ] **0.2.1.221 Menüseiten:** Mikrofon-Test-Spitze, Lautsprecherwahl, Neustart/Herunterfahren
      (braucht `sudo` ohne Kennwort). Update suchen und installieren: Pi 06.12. ok.
- [ ] **0.2.1.223 Ersteinrichtung + Autostart:** Menü → System → Ersteinrichtung einmal durchgehen;
      Autostart ein, Pi neu starten – startet DigiFunk? (`~/.config/autostart/digifunk.desktop`)
- [ ] **0.2.1.224 Installationsskript:** am Pi einmal `bash packaging/install_digifunk.sh` – Ausgabe melden.
- [ ] **0.2.1.225 Bedienfeld, Rest:** Lernmodus, Tasten 5–7.
- [ ] **0.2.1.226 Drehregler/Startsperre:** im Menü Drehen wandert, kurz wählt, Doppelklick
      zurück; zweiter Start → „DigiFunk läuft schon“.
- [ ] **0.2.1.228 „Tasten belegen“, FAV:** je Taste eine Zeile „R1 | kurz: FAV 1 | lang: –“,
      Drehrichtung/Werkseinstellung klein unten; Lernmodus meldet „R2 · lang“; überall „FAV“.
- [ ] **0.2.1.229 Schieberegler:** Lautstärke/Mikrofon antippen/ziehen; Drehregler: markieren,
      Drücken (grüner Rand), Drehen stellt, Drücken = fertig.
- [ ] **0.2.1.234 AGC-Pegel:** AGC ein/aus bei gleicher Lautstärke ungefähr gleich laut? Lautstärke
      wirkt bei AGC an hörbar (Schieberegler)? Leise/laute Stationen gleich? Sonst Stellschraube
      `AGC_REFERENCE_RMS` in `digifunk/rx_output.py` (Startwert 2250) – „lauter/leiser“ melden.
- [ ] **0.2.1.235 Sprachassistent „Hey Digi“:** erst `bash packaging/install_digifunk.sh --sprache`
      (Vosk, Piper, Modelle), dann Menü → System → Einstellungen → ein. Weckwort und Sprechtaste
      („Sprachbefehl“ belegen, Taste V) probieren; Fehlauslösungen und Quittung melden (Pi-Abschnitt 10).
      Pi 06.12. (0.2.1.238): „Hey Digi“ + Befehl gehen auf 9990 und in den Pausen auf TG 91. Offen:
      Quittung per Sprache hörbar? Fehlauslösungen?
- [ ] **0.2.1.242 QSO loggen per Taste/Sprache:** Taste mit „QSO loggen“ belegen, drücken → Rückfrage → geloggt?
      „Hey Digi, QSO loggen“ – versteht Vosk „loggen“ (sonst „Logbuch“ probieren)? Bildschirmtastatur im Logbuch.
- [ ] **0.2.1.243 Vorwarnung Sendezeit:** zum Test in `config/audio_send.local.json` am Pi
      `"tx_safety_limit_seconds": 30` setzen (danach wieder 300), DigiFunk neu starten, PTT halten → nach 20 s Doppelton und „noch 10 s“? Ton laut genug, stört er die Gegenstation?
- [ ] **0.2.1.244 Kurze Durchgänge:** auf einer belebten TG (z. B. 91) beobachten: tauchen kurz
      angetastete Durchgänge nicht mehr unter „Zuletzt gehört“ auf? Einstellung „unter 1/2/3 s/aus“ wirkt?
- [ ] **0.2.1.245 Rückruf:** Logbuch → Station markieren → „Privat anrufen“ / „Auf ihre TG“; „Station eingeben …“
      mit Rufzeichen (z. B. eigenes zweites Gerät) und mit DMR-ID. Kommt der Privatruf an? „zurück“ führt zum vorigen Kanal?
- [ ] **0.2.1.246 Rückruf per Sprache:** „Hey Digi, ruf Delta Oscar vier Alpha Delta Kilo“ (eigenes Zweitgerät),
      „… Rückruf“, „… zurück“. Versteht Vosk die ICAO-Wörter? Leiden andere Befehle (mehr Fehlerkennungen)?
- [ ] **0.2.1.247 Funkrunden:** Menü → Kachel „Funkrunden“ (ab 0.2.1.248), Testrunde in 7 Minuten mit 5 Min. Erinnerung anlegen.
      Kommt die Erinnerung, wird zur Uhrzeit umgeschaltet (nicht gesendet), führt „zurück“ zum vorigen Kanal?
      Pi-Uhrzeit vorher mit `timedatectl` prüfen.
- [ ] **0.2.1.248 Kachel Funkrunden / Aufzeichnen / Sprache:** Menü zeigt „Funkrunden“; Einstellungen → Sprache
      umschalten und zurück. Testrunde mit „Aufzeichnen: 30 Min.“ auf einer belebten TG: Erscheint
      „● Aufnahme“? Taste „Aufnahme“ beendet sie; WAV in `Mitschnitte/` anhören (Ton sauber, Pausen kurz).
      Auch selbst auf der Runden-TG senden: Ist die eigene Stimme in der WAV, Pegel passend zu den Gegenstationen?
- [ ] **0.2.1.249 Mehr zur Station:** Beim Empfang zweite Zeile „noch nicht gearbeitet“ + Hinweis; nach QSO loggen
      „✓ gearbeitet“. Logbuch → Einstellungen: QRZ-Abfrage und Locator eintragen → Entfernung/Richtung plausibel?
      Liefert QRZ.com mit deinem Abo den Standort?
- [ ] **0.2.1.250 Verbindungsüberwachung:** WLAN/Kabel 1 Minute trennen: nach ca. 30 s „Verbindung verloren …“
      mit Grund, Statuszeile „neuer Versuch in … s“; wieder verbinden → „Wieder verbunden: …“, Empfang geht?
- [ ] **0.2.1.251 Pakete:** Paket speichern/laden, Stick einstecken → „Weitergeben …“/„Holen …“ geht; Gerät
      sichern, laden → Neustart, Passwort bleibt; Paket in Carens Box „Sicherung einspielen“ → FAV da, FM bleibt?
- [ ] **0.2.1.252 Tastengriff zum Desktop:** R1 + R6 Pi 06.12. ok (Rückfrage, Desktop; vorher Massekabel ab).
      Offen nur noch: Strg+Alt+D an der USB-Tastatur.
- [ ] **0.2.1.253 Neustart/Herunterfahren:** Pi 06.12. (0.2.1.252): taten nichts. Jetzt mit Grund in der
      Meldung; ggf. Freigabe nach Pi-Anleitung Abschnitt 16.
- [ ] **0.2.1.254 Gerätebetrieb:** Pi 06.12.: nur DigiFunk, R1 + R6 → Desktop, Symbol, `status` ok.
      Offen: Schalter unter System aus → nach Neustart Pi-Desktop + Autostart? Wieder ein → nur DigiFunk?
- [ ] **0.2.1.241 Kachel-Menü:** Menü als 4×2 Kacheln mit Symbolen, Kopfzeile mit Status. Drehen wandert
      Kachel für Kachel, Drücken öffnet; Pfeil hoch/runter springt eine Reihe. Lesbar, Farben ok?
- [ ] **0.2.1.240 Logbuch:** Menü → Logbuch: Station wählen, „QSO loggen“ – steht in
      `data/digifunk_qsos.adi`? UDP an das Logbuchprogramm im Heimnetz und QRZ.com (Schlüssel unter
      Logbuch-Einstellungen) ankommen? Pi-Abschnitt 11.
- [ ] **0.2.1.230 Systeminfo:** WLAN mit Signal, Speicher, Karte, CPU-Temperatur, Laufzeit,
      Pi-Modell, Pi OS stimmen? Zurück → Seite System.

## 2. Fehler (nach „jetzt umsetzen")

Zurzeit keine.

## 3. Wünsche (nach „jetzt umsetzen")

- [ ] **Sprachassistent, später (06.12.):** Befehle erweitern nach dem Pi-Test; openWakeWord nur,
      falls Vosk am Pi zu oft fehlauslöst (offiziell nur Englisch, Lizenz/Py 3.13/ARM64 vorher prüfen).
- [ ] Mehrere Stationen am Gerät umschaltbar (Konzept E7).

## 4. Tischaufbau und Hardware

- [ ] **Labor-Tastenplatte** (0.2.1.219, `hardware/labor/cad/README.md`): erst Prüfschablone
      drucken (Schalter, Drehgeber Ø7,5, LED Ø5,2), melden, dann Platte; Plättchen 1–12 (0.2.1.222).
- [ ] **Handmikrofon QHM-05 zurückgestellt** (06.12., zu fummelig): PTT über Taste 9/10. Nächster
      Schritt (Pull-up 4,7–10 kΩ nach 3V3): Konzept, „Handmikrofon RT95“. RT95-Ziffernfeld zum Schluss.
- [ ] Gehäuse mit Display (nach dem Tischaufbau).

## Ideen / später

- Alle Digitalmodi (Konzept), FM über CarenFM (siehe `docs/offene-punkte.md`, Abschnitt 3).

### Ideensammlung 06.12.2026 – Gesamtliste nach Nutzen und Aufwand

Ziel: „richtig guter DMR-Client“, später weitere digitale Sprachbetriebsarten. Reihenfolge =
Vorschlag (Nutzen hoch und Aufwand klein zuerst); Nummern bleiben fest, Erledigtes fällt heraus. Bewertung Claude: **Nutzen / Aufwand**;
(N) = Idee Nutzer, (C) = Ergänzung Claude. Analysen A…: `docs/DIGIFUNK_IDEEN_ANALYSE.md`.

3. [ ] **Rufzeichen suchen und melden** (N) – hoch / klein–mittel: live melden über den Last-Heard-Feed ja,
       Vergangenheit nein (nur eigenes Mitschreiben); „angemeldet“ nur für Hotspot/Relais. Analyse A3.
4. [ ] **Sperrliste** für Rufzeichen/IDs (C) – mittel / klein: Störer, Baken stumm und nicht im Logbuch.
5. [ ] **Automatischer Serverwechsel** (C) – hoch / mittel: Ausweichen auf master1; Passwort/statische TGs dort
       per Pi-Test prüfen. Voraussetzung Verbindungsüberwachung (0.2.1.250). Analyse A5.
6. [ ] **Mitschnitte** (N) – hoch / mittel: v. a. „letzten Durchgang nochmal“; Ringspeicher mit Löschfrist.
       Baustein vorhanden (Aufnahme der Funkrunden, 0.2.1.248). Weitergabe rechtlich klärt der Nutzer.
7. [ ] **Klangregler für den Empfang** (C) – mittel / klein: Höhen/Tiefen für Verständlichkeit an kleinen
       Lautsprechern; nur DigiFunk-Ausgabe (`digifunk/rx_output.py`).
8. [ ] **Nachtbetrieb** (C) – mittel / klein: leiser zu fester Uhrzeit; Display dimmen (Weg am Pi-Display prüfen).
9. [ ] **Verbindungsanzeige als Ampel** (C) – mittel / klein: Ping/Latenz/Paketverlust.
10. [ ] **Statistik und Diplome** (C) – mittel / mittel: Länder (aus den Kontakten), Sendezeit, QSO-Zahl,
        Ansage „neues Land!“.
11. [ ] **Rauschunterdrückung beim Senden** (C) – mittel / mittel: WebRTC-Rauschunterdrückung aus `livekit`
        (für die Echo-Unterdrückung schon im Projekt); Sendeweg ist gemeinsamer Code → vorsichtig, abschaltbar.
12. [ ] **„Wasserfall“ über Favoriten** (N) – mittel / mittel: Aktivitäts-Zeitleiste je Favoriten-TG
        (kein HF-Spektrum bei DMR).
13. [ ] **Scanner über Favoriten** (N) – mittel / mittel: nur ein Sprachstrom je Zeitschlitz; Empfehlung
        Aktivität aus dem Last-Heard-Feed zeigen und hinspringen. Analyse A13.
14. [ ] **Themes „im Stil von“ Icom/Yaesu** (N) – mittel / mittel: Farben/Anordnung, keine Logos oder Markennamen.
15. [ ] **Menü: Nummernliste (Yaesu-Art)** (N) – gering–mittel / klein: zweite Ansicht neben den Kacheln,
        passt zu Ansagen.
16. [ ] **DMR-SMS**, für Caren vorgelesen (C) – mittel / hoch, wahrscheinlich machbar; Textformat bei BM
        unklar. Erst nur empfangen und Rohdaten mitschreiben. Analyse A16.
17. [ ] **Verwaltung über Web-App** (N) – mittel / hoch: eigenes Teilprojekt (Server, Kennwort, nur Heimnetz,
        keine Zugangsdaten im Browser); passt zu E11.
18. [ ] **Bluetooth-Headset mit PTT-Taste** (C) – mittel / hoch: Bluetooth am Pi, Tonqualität im
        Headset-Betrieb und PTT-Taste unklar.
19. [ ] **Position/APRS** (C) – gering / klein: Standort geht schon bei der Anmeldung mit (Vorgabe 0,0);
        ob BM daraus APRS macht, ist offen – Pi-Test aprs.fi. Analyse A19.
20. [ ] **Weitere Betriebsarten** (C) – mittel / sehr hoch: zuerst **M17** (freier Codec2, keine
        Firmware-Emulation); FM/SvxReflector teils vorhanden (`carendmr/svxreflector`); YSF/D-STAR viel
        Aufwand (D-STAR: Codec-Frage wie DMR).

Ohne Nummer (Aufgabe Nutzer): eigene, schönere Kachel-Symbole – `carendmr/digifunk/icons/<name>.png`
legen, ersetzt das SVG.

Leitlinie: Barrierefreiheit (Ansagen, Sprachsteuerung), Update aus dem Menü und Bedienung ohne
Codeplug sind der Vorsprung gegenüber anderen Geräten – bei jeder neuen Funktion mitdenken.

## Zurückgestellt (nur auf ausdrückliche Nachfrage)

Bewusst auf später verschoben (Nutzer). Bei „offene Punkte“ / „nächste Schritte“ **nicht** mit
aufzählen, nur nennen, wie viele hier stehen. Behandeln erst, wenn der Nutzer danach fragt.

- [ ] **Desktop-Symbol fragt nach** (06.12., 0.2.1.254): Antippen zeigt „Execute / Execute in Terminal /
      Open / Cancel“, „Execute“ startet DigiFunk. Kommt vom Dateimanager (`pcmanfm-pi`), auch ohne
      Ausführbar-Recht. Möglicher Weg: Einstellung `quick_exec` (libfm) – gilt aber für alle Dateien;
      am Pi erst prüfen, ob es sie gibt.
