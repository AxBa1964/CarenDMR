# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 06.12.2026,
Version 0.2.1.273. Box für Caren, Desktop und FM: `docs/offene-punkte.md`.

Nur Offenes (höchstens 250 Zeilen): je Punkt kurz und mit Verweis. Erledigtes steht im
`CHANGELOG.md`, Anforderungen in `docs/DIGIFUNK_KONZEPT.md`, Einrichtung in
`docs/DIGIFUNK_PI_EINRICHTUNG.md`, Entscheidungen in `docs/DECISIONS.md` (ADR-0021).

## Stand in Kürze

- Pi 5 (8 GB) mit Pi OS 64 Bit und Desktop, Ton über USB (Unitek), Codec läuft, Papagei ok.
- Code nur in `carendmr/digifunk/`; `carendmr/box/` wird nur benutzt, nicht geändert.
- Vorgehen: Software → Tischaufbau (Labor-Tastenplatte, läuft) → Gehäuse.

## 1. Pi-Tests (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …". Vorher `git pull`, Start `.venv/bin/python main.py --digifunk`.

- [ ] **0.2.1.215–218 Hauptansicht, Rest:** Leertaste als PTT, Ziffernfeld, Sprache umschalten, letzte TG nach Neustart.
- [ ] **0.2.1.221 Menüseiten:** Mikrofon-Test-Spitze, Lautsprecherwahl (Update: Pi 06.12. ok; Neustart → 0.2.1.253).
- [ ] **0.2.1.223 Ersteinrichtung + Autostart:** Menü → System → Ersteinrichtung einmal durchgehen;
      Autostart ein, Pi neu starten – startet DigiFunk? (`~/.config/autostart/digifunk.desktop`)
- [ ] **0.2.1.224 Installationsskript:** am Pi einmal `bash packaging/install_digifunk.sh` – Ausgabe melden.
- [ ] **0.2.1.225 Bedienfeld, Rest:** Lernmodus, Tasten 5–7.
- [ ] **0.2.1.226 Drehregler/Startsperre:** Menü: Drehen wandert, kurz wählt, Doppelklick zurück; zweiter Start → „läuft schon“.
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
- [ ] **0.2.1.252 Tastengriff zum Desktop:** R1 + R6 Pi 06.12. ok; offen nur Strg+Alt+D an der USB-Tastatur.
- [ ] **0.2.1.253 Neustart/Herunterfahren:** geht jetzt, oder Meldung mit Grund? Ggf. Pi-Anleitung Abschnitt 16.
- [ ] **0.2.1.254 Gerätebetrieb:** Pi 06.12.: nur DigiFunk, R1 + R6 → Desktop, Symbol, `status` ok.
      Offen: Schalter unter System aus → nach Neustart Pi-Desktop + Autostart? Wieder ein → nur DigiFunk?
- [ ] **0.2.1.241 Kachel-Menü:** Menü als 4×2 Kacheln mit Symbolen, Kopfzeile mit Status. Drehen wandert
      Kachel für Kachel, Drücken öffnet; Pfeil hoch/runter springt eine Reihe. Lesbar, Farben ok?
- [ ] **0.2.1.240 Logbuch:** „QSO loggen“ → steht in `data/digifunk_qsos.adi`? UDP ans Logbuchprogramm im
      Heimnetz und QRZ.com (Schlüssel unter Logbuch-Einstellungen) angekommen? Pi-Abschnitt 11.
- [ ] **0.2.1.230 Systeminfo:** WLAN/Signal, Speicher, Karte, CPU-Temperatur, Laufzeit, Pi-Modell, Pi OS stimmen?
- [ ] **0.2.1.256 Oberfläche:** Hauptansicht ganz sichtbar? System/Einstellungen/Logbuch linksbündig ok? Einzelne Knöpfe anders?
- [ ] **0.2.1.257 Sperrliste:** Logbuch → „Sperren“: Station stumm, „Gesperrte Station sendet“, nicht in „Zuletzt gehört“?
- [ ] **0.2.1.258 Klangregler:** Audio → Höhen/Tiefen: besser verständlich, kein Knacken, keine Verzerrung?
- [ ] **0.2.1.259 Nachtbetrieb:** Beginn in 2, Ende in 5 Min.: leiser, dunkler, danach wie vorher? Fehlertext „nicht gedimmt“ melden.
- [ ] **0.2.1.260 Ampel:** Statusleiste „● 42 ms“ grün? WLAN kurz trennen → gelb/rot mit Grund, danach wieder grün?
- [ ] **0.2.1.261 Mitschnitte:** Taste mit „Nochmal hören“ belegen: letzter Durchgang sauber? Audio → Mitschnitte → Abspielen/Stopp.
- [ ] **0.2.1.262 Serverwechsel:** Einstellungen → ein; in `brandmeister.local.json` testweise master1 eintragen: Anmeldung ok, TGs kommen? (Analyse A5)
- [ ] **0.2.1.263 Beobachten:** Pi 07.12.: Meldung kommt; Feed läuft dauernd ohne Haken, RAM 6,8 von 8 GB frei, Karte 47 von 58 GB frei.
      Offen nur: CPU-Temperatur nach Stunden (Systeminfo).
- [ ] **0.2.1.264 Standort:** Einstellungen → Locator eintragen, DigiFunk neu starten; erscheint die Station auf aprs.fi oder im BM-Dashboard mit Standort? (Analyse A19)
- [ ] **0.2.1.265 Scanner:** Favoriten → Aktivität: stimmt die Anzeige mit dem BM-Dashboard? Scanner ein: springt hin, nach Stille zurück, verpasst wie viel vom Anfang? Stört er beim eigenen QSO?
- [ ] **0.2.1.266 Wasserfall:** Favoriten → Aktivität / Scanner → Ansicht Wasserfall, Zeitraum umschalten: lesbar auf 1024×600?
      Last: Feed läuft durch Beobachten schon dauernd, Pi 07.12. unauffällig (siehe 0.2.1.263).
- [ ] **0.2.1.267 Rauschfilter:** Audio → Sende-Rauschfilter ein; mit Lüfter/Radio im Raum auf TG 9990 sprechen, ein/aus vergleichen: Rauschen weg, Stimme natürlich, Anfang nicht abgeschnitten?
- [ ] **0.2.1.268 Bluetooth:** Einstellungen → Bluetooth-Headset: Suchen, Verbinden klappt? Headset unter Audio wählbar, Ton (Papagei 9990)? Taste ein → sendet, nochmal → aus?
- [ ] **0.2.1.273 Beobachten:** Meldung zeigt „Hinwechseln: TG …“ → wechselt, „zurück“ führt zurück?
      Seite: „Ändern …“ korrigiert den Eintrag; Hinweis links ganz lesbar?
- [ ] **0.2.1.272 Hauptansicht:** bleibt sie nach Beobachten-Meldungen und Menü → zurück ganz sichtbar?
      FAV ohne Nummer; Knopf „TG …“ → Ziffernfeld → wechselt?
- [ ] **0.2.1.271 Eingaben:** Beobachten/Sperren/Rückruf: tippt „do4adk“ als „DO4ADK“? Funkrunde/Nachtbetrieb:
      Uhrzeit „__:__“, nur Ziffern, „1900“ → 19:00? Web: Rufzeichen groß, TG-Feld am Handy mit Ziffernfeld?
- [ ] **0.2.1.269 Web-Verwaltung:** Pi 07.12.: Verbindung und Kennwort ok. Offen: TG wählen, Favorit anlegen – kommt am Gerät an? `.local`-Name geht?

## 2. Fehler (nach „jetzt umsetzen")

Zurzeit keine.

## 3. Wünsche (nach „jetzt umsetzen")

- [ ] **Aufnahme-Knopf in der Statusleiste (07.12.):** nur Symbol, zwischen Ampel und Uhr: roter Punkt (ruhig) → Aufnahme
      läuft, Stopp-Symbol blinkt → Stopp speichert (Datum/Uhrzeit, kurz „gespeichert“) → wieder roter Punkt. Gegenstationen + eigene
      Durchgänge (nur TX-Ton, kein Raummikrofon) – dieselbe gekapselte Aufzeichnung wie die Funkrunden, nichts doppelt.
- [ ] **Menü in zwei Ebenen (07.12., entschieden):** Meine Gruppen, Logbuch, Runden, Funkfreunde, Ausguck,
      Aufnahmen, Aktivität, Einstellungen → Klang, Sprachhilfe, Anzeige, Updates, Einrichtung, Funkbetrieb, Tasten,
      System (je 4×2). Zuordnung: Konzept.
- [ ] **Hauptansicht: Reiter „Zuletzt gehört“ / „Spektrum“ (07.12.):** Reiter 1/2 senkrecht links am unteren Block;
      Spektrum = ein Balken je TG der neuen Liste „Aktivität“ (Vorgabe: Favoriten), Nummer hochkant; hebt nur
      Durchgänge über 3 s hervor; Antippen wechselt hin. Konzept, „Spektrum in der Hauptansicht“. Vorher Pi-Test 0.2.1.266 (CPU).
- [ ] **Kachel „Kontakte“ → „Funkfreunde“ (07.12.):** heute lädt sie nur die Kontaktliste neu (→ künftig unter System).
      Neu: eigene Freundesliste (z. B. DO4ADK = Andreas; Name aus Kontaktliste, QRZ.com prüfen), je Freund „melden,
      wenn online“. Technik wie Beobachten, aber getrennte Liste (Beobachten = Diplome/Sonderstationen).
- [ ] **TG-Wechsel ansagen (07.12.):** jeder Wechsel „TG 26486 …“; nur bei „Quittung: Sprache/beides“, kein neuer Schalter.
- [ ] **Sprachassistent, später (06.12.):** Befehle nach dem Pi-Test erweitern; openWakeWord nur bei vielen Fehlauslösungen.
- [ ] Mehrere Stationen am Gerät umschaltbar (Konzept E7).

## 4. Tischaufbau und Hardware

- [ ] **Labor-Tastenplatte** (0.2.1.219, `hardware/labor/cad/README.md`): erst Prüfschablone
      drucken (Schalter, Drehgeber Ø7,5, LED Ø5,2), melden, dann Platte; Plättchen 1–12 (0.2.1.222).
- [ ] **Handmikrofon QHM-05 zurückgestellt** (06.12., zu fummelig): PTT über Taste 9/10. Nächster
      Schritt (Pull-up 4,7–10 kΩ nach 3V3): Konzept, „Handmikrofon RT95“. RT95-Ziffernfeld zum Schluss.
- [ ] **Gehäuse mit Display** (nach Tischaufbau): Frontblende Skizze 06.12. – Konzept „Gehäuse-Entwurf 2“.

## Ideen / später

- Alle Digitalmodi (Konzept), FM über CarenFM (siehe `docs/offene-punkte.md`, Abschnitt 3).

### Ideensammlung 06.12.2026 – Gesamtliste nach Nutzen und Aufwand

Ziel: „richtig guter DMR-Client“. Reihenfolge = Nutzen hoch/Aufwand klein zuerst; Nummern fest, Erledigtes fällt heraus.
Bewertung **Nutzen / Aufwand**; (N) = Nutzer, (C) = Claude. Analysen: `docs/DIGIFUNK_IDEEN_ANALYSE.md`.

10. [ ] **Statistik und Diplome** (C) – mittel / mittel: Länder (Kontakte), Sendezeit, QSO-Zahl, „neues Land!“.
14. [ ] **Themes „im Stil von“ Icom/Yaesu** (N) – mittel / mittel: Farben/Anordnung, keine Logos oder Markennamen.
15. [ ] **Menü: Nummernliste (Yaesu-Art)** (N) – gering–mittel / klein: zweite Ansicht neben den Kacheln,
        passt zu Ansagen.
20. [ ] **Weitere Betriebsarten** (C) – mittel / hoch: **YSF/C4FM** Empfang (DN) seit 0.2.1.270 in
        `carendmr/ysf` (Konsole, `docs/YSF.md`), Einbau in DigiFunk offen; danach **M17** (Codec 2);
        FM teils vorhanden (`carendmr/svxreflector`); D-STAR nur mit DVSI-Stick (Entscheidung 06.12.2026).

Ohne Nummer (Aufgabe Nutzer): eigene Kachel-Symbole als `carendmr/digifunk/icons/<name>.png` (ersetzt SVG).

Leitlinie: Barrierefreiheit, Update aus dem Menü und Bedienung ohne Codeplug sind der Vorsprung – immer mitdenken.

## Zurückgestellt (nur auf ausdrückliche Nachfrage)

Vom Nutzer auf später verschoben – bei „offene Punkte“ nicht aufzählen, nur die Anzahl nennen (CLAUDE.md).

- [ ] **Desktop-Symbol fragt nach** (06.12., 0.2.1.254): „Execute / Execute in Terminal / Open / Cancel“;
      „Execute“ startet. Kommt von `pcmanfm-pi`, auch ohne Ausführbar-Recht. Weg vielleicht `quick_exec`
      (libfm) – gilt aber für alle Dateien; am Pi erst prüfen, ob es die Einstellung gibt.
