# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 06.12.2026,
Version 0.2.1.249. Box für Caren, Desktop und FM: `docs/offene-punkte.md`.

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

- [ ] **Konzept E11 (06.12.):** Gerätebetrieb ohne Pi-Desktop + Tastengriff zum Desktop.
      Claude klärt erst den Weg und stellt ihn vor.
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
(N) = Idee Nutzer, (C) = Ergänzung Claude.

1. [ ] **Konfigurationspakete** (N) – hoch / mittel: Station, Favoriten, Tasten, Einstellungen als eine
       Datei exportieren/importieren (Sicherung, Zweitgerät, Carens Box) – Passwort nie im Paket.
3. [ ] **Rufzeichen suchen und melden** (N) – hoch / klein–mittel, z. B. DO4ADK.
       Analyse 06.12.: Der Last-Heard-Feed (`tg_monitor/activity_service.py`, Socket.IO
       `api.brandmeister.network/lh`, „join everything“) liefert jede Aussendung mit Quell-ID → lokal nach
       Rufzeichen/ID filtern und melden geht. **Kein Abruf der Vergangenheit** (API v2 ohne Last-Heard);
       einen Verlauf gibt es nur, wenn DigiFunk selbst mitschreibt. „Angemeldet ohne Sprechen“ nur für den
       Hotspot/das Relais: API `GET /device/byCall` (ohne Schlüssel) mit `last_seen`, `status`,
       `lastKnownMaster`; Bedeutung von `status` nicht dokumentiert. Vorbild: n8acl/bm_monitor (GPL-3.0).
       Pi-Test: Feed „everything“ dauerhaft (Last, Datenmenge); `status`-Werte mitschreiben.
4. [ ] **Sperrliste** für Rufzeichen/IDs (C) – mittel / klein: Störer, Baken stumm und nicht im Logbuch.
5. [ ] **Automatischer Serverwechsel** (C) – hoch / mittel.
       Analyse 06.12.: **DigiFunk merkt einen Verbindungsverlust heute nicht selbst** – kein Link-Timeout,
       kein Verbindungswächter (beides gibt es nur in Carens Box: `box/connection_watch.py`,
       `box/keypad/runner.py:507`; die Box verbindet nur zum selben Master neu). Bekannte Master im Code:
       master1 und master2.bm262.de (`brandmeister/masters.py`). Hotspot-Passwort hängt an der DMR-ID
       (SelfCare); ob es auf allen Mastern gilt, ist nicht belegt. Statische TGs werden laut BM-News
       (07.07.2022) auf alle Master repliziert – genannt sind Relais, Hotspots nicht belegt.
       Vorschlag: zuerst den Wächter in DigiFunk (neu verbinden, Anzeige), dann Ausweichen nur auf master1.
       Pi-Test: mit demselben Passwort an master1 anmelden; kommen statische/dynamische TGs an?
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
13. [ ] **Scanner über Favoriten** (N) – mittel / mittel.
        Analyse 06.12.: Eine Verbindung trägt je Zeitschlitz nur einen Sprachstrom. Mehrere statische TGs
        gehen offiziell nur per BM-API mit API-Schlüssel (`POST /device/{id}/talkgroup`); das
        Options-Paket RPTO (DMRGateway) sendet CarenDMR nicht, ob BM es auswertet, ist nicht belegt.
        Empfehlung: **Scanner über den Last-Heard-Feed** – Aktivität auf Favoriten-TGs anzeigen und auf
        Wunsch hinspringen (im TG-Monitor schon angelegt).
14. [ ] **Themes „im Stil von“ Icom/Yaesu** (N) – mittel / mittel: Farben/Anordnung, keine Logos oder Markennamen.
15. [ ] **Menü: Nummernliste (Yaesu-Art)** (N) – gering–mittel / klein: zweite Ansicht neben den Kacheln,
        passt zu Ansagen.
16. [ ] **DMR-SMS** senden/empfangen, für Caren vorgelesen (C) – mittel / hoch, Machbarkeit wahrscheinlich.
        Analyse 06.12.: Das Homebrew-Format kennt Datenrahmen, MMDVMHost reicht sie durch; BM stellt SMS an
        den zuletzt genutzten Hotspot zu (mit „TextCapture“ bis 7 Tage, dann Quittung nötig). CarenDMR kennt
        bisher nur Sprach-Kopf/-Ende (`brandmeister/dmrd.py`). Welches Textformat BM nutzt (Motorola TMS,
        ETSI/UDT, Hytera), ist nicht belegt. Bibliothek ok-dmrlib (AGPL-3.0, Lizenzfolgen prüfen) kann
        Datenkopf, Rate 1/2, BPTC, CRC, TMS. Erster Schritt: nur empfangen und Rohdaten mitschreiben.
        Pi-Test: SMS vom Handfunkgerät an die eigene ID senden, DMRD-Rohdaten aufzeichnen.
17. [ ] **Verwaltung über Web-App** (N) – mittel / hoch: eigenes Teilprojekt (Server, Kennwort, nur Heimnetz,
        keine Zugangsdaten im Browser); passt zu E11.
18. [ ] **Bluetooth-Headset mit PTT-Taste** (C) – mittel / hoch: Bluetooth am Pi, Tonqualität im
        Headset-Betrieb und PTT-Taste unklar.
19. [ ] **Position/APRS** (C) – gering / klein (Standort) bzw. mittel (eigene Bake).
        Analyse 06.12.: Die Anmeldung (RPTC) überträgt Breite/Länge schon (`brandmeister/protocol.py`),
        Vorgabe 0,0; BM speichert die Geräteposition. Ob BM daraus selbst eine APRS-Bake macht, ist nicht
        belegt (BM-Wiki sperrt automatische Abrufe). Belegt nur der Weg vom Funkgerät (LRRP an nnn999 →
        APRS-IS). Alternative: eigene Bake an APRS-IS (Passcode nötig).
        Pi-Test: echten Standort in der Station eintragen und auf aprs.fi nachsehen.
20. [ ] **Weitere Betriebsarten** (C) – mittel / sehr hoch: zuerst **M17** (freier Codec2, keine
        Firmware-Emulation); FM/SvxReflector teils vorhanden (`carendmr/svxreflector`); YSF/D-STAR viel
        Aufwand (D-STAR: Codec-Frage wie DMR).

Ohne Nummer (Aufgabe Nutzer): eigene, schönere Kachel-Symbole – `carendmr/digifunk/icons/<name>.png`
legen, ersetzt das SVG.

Leitlinie: Barrierefreiheit (Ansagen, Sprachsteuerung), Update aus dem Menü und Bedienung ohne
Codeplug sind der Vorsprung gegenüber anderen Geräten – bei jeder neuen Funktion mitdenken.
