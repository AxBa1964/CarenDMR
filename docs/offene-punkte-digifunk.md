# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 07.12.2026,
Version 0.2.1.304. Box für Caren, Desktop und FM: `docs/offene-punkte.md`.

Nur Offenes (höchstens 250 Zeilen): je Punkt kurz und mit Verweis. Erledigtes steht im
`CHANGELOG.md`, Anforderungen in `docs/DIGIFUNK_KONZEPT.md`, Einrichtung in
`docs/DIGIFUNK_PI_EINRICHTUNG.md`, Entscheidungen in `docs/DECISIONS.md` (ADR-0021).

## Stand in Kürze

- Pi 5 (8 GB) mit Pi OS 64 Bit und Desktop, Ton über USB (Unitek), Codec läuft, Papagei ok.
- Code nur in `carendmr/digifunk/`; `carendmr/box/` wird nur benutzt, nicht geändert.
- Vorgehen: Software → Tischaufbau (Labor-Tastenplatte, läuft) → Gehäuse.

## 1. Pi-Tests (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …". Vorher `git pull`, Start `.venv/bin/python main.py --digifunk`.

- [ ] **0.2.1.303 YSF wie am Funkgerät (statt 0.2.1.302):** im YSF-Netz Menü → Meine Gruppen: kein Zeitschlitz,
      keine Gruppe/Privat, Knopf „Raum …“, kein Ankreuzen von Mithör-Räumen mehr. „Neu …“ → „In der Weltliste
      suchen …“ → „GB“: Liste mit GB-Reflektoren? 26200 neu anlegen: Raum 63 Deutschland vorausgewählt? Einen
      anderen Reflektor anlegen: „Ohne Raum“ vorausgewählt? Kopfzeile „YSF 26200 · Raum 63 Deutschland“?
      **Raumwechsel:** Im Wasserfall hat dein Raum einen blauen Rahmen. Anderen Raum antippen → „In Raum 76 …
      wechseln?“ → Ja: Kopfzeile Raum 76, du hörst Raum 76? Im Dashboard ysf-deutschland.de: erscheint beim Wechsel
      eine kurze Aussendung von DK7EE (sollte nicht – nur Umschalten)? Danach PTT: geht das **erste** Drücken gleich
      in Raum 76 durch? „zurück“ führt in Raum 63? Spricht jemand, ohne dass der Raum bekannt ist: „Raum ?“.
      Nach Neustart derselbe Raum wieder aktiv?
- [ ] **0.2.1.301 Tastatur (statt 0.2.1.297):** Menü → Funkfreunde → „Hinzufügen“ und „Ändern“ (auch Kennwort-/
      Logbuch-Eingaben): nur noch die dunkle DigiFunk-Tastatur, die weiße Desktop-Tastatur bleibt weg? USB-Tastatur
      tippt trotzdem?
- [ ] **0.2.1.300 Raum beim Sprecher:** im YSF-Netz an 26200: Spricht jemand, steht „▶ DC6PZ  Raum 76 Hessen/RLP …“
      oben (Name erst, wenn das Spektrum einmal geladen hat)? „Zuletzt gehört“ mit „(Raum 76)“? Im Spektrum wird
      der Raum sofort grün (nicht erst nach bis zu 30 s)?
- [ ] **0.2.1.299 Automatik und Netz:** Hauskanal wieder einschalten (Spektrum-TGs), ins YSF-Netz wechseln. Spricht
      jemand auf dem Hauskanal: Meldung „… du bist im Netz YSF. Hinwechseln?“, DigiFunk bleibt im YSF-Netz?
      „Hinwechseln“ führt ins DMR-Netz, „zurück“ wieder zu YSF? Im DMR-Netz springt der Hauskanal wie bisher?
- [ ] **0.2.1.298 Netz am Bildschirm:** Statuszeile „● DMR · verbunden“ oben links antippen → Frage „Ins Netz YSF
      wechseln?“ → Ja wechselt, Nein bleibt. Mikrofon UP lang: Werksbelegung „Netz“ – bei dir gilt deine gespeicherte
      Belegung; ggf. unter Menü → Einstellungen → Tasten „Mikrofon UP lang“ = „Netz wechseln“ zuweisen.
- [ ] **0.2.1.294 YSF-Spektrum:** im YSF-Netz mit 26200 verbunden, Reiter 2 (Spektrum): Balken je Raum – deine
      Räume aus `options` (63, 76, 79) und alle Räume mit Betrieb in den letzten 15 Minuten, Nummer hochkant.
      Grün = spricht gerade, gelb = kürzlich (klingt in 15 Min. ab), grau = ruhig. Stimmt das mit ysf-deutschland.de
      überein (bis zu 30 s Verzug)? Balken antippen → Meldung „Raum 79 DL-Nordwest: zuletzt DC6LP vor 3 Min.“?
      Hörst du selbst jemanden, wird sein Raum sofort grün? Bei Verbindung mit 26201: ein Balken „YSF 26201“.
- [ ] **0.2.1.291 YSF senden:** Pi 07.12. (0.2.1.302): Echo ok – Dashboard „TC/99 DK7EE … Raum ECHO“, eigene
      Stimme kommt sauber zurück, Modulation sehr gut. Offen nur: in Raum 63 sprechen, erscheint DK7EE dort?
- [ ] **0.2.1.290 YSF in DigiFunk:** Taste „Netz“ → „Netz: YSF“, FAV 1 = 26200 DE-Deutschland, oben „YSF · verbunden“?
      Ton auf der Unitek, „spricht“/„zuletzt gehört“ mit Rufzeichen? Zurück mit „Netz“ → DMR geht wieder (Ton frei)?
- [ ] **0.2.1.288 Hauskanal-Kennzeichen:** Spektrum-TGs: Hauskanal mit Haus vorn und grünem Rand, „melden“ mit Glocke – beim Blättern gut zu sehen?
- [ ] **0.2.1.287 Wechsel/Stumm:** Spektrum-TGs: „Wechsel: sofort“ → Balken antippen wechselt ohne Frage?
      Stumm, dann FAV oder Spektrum → Ton wieder da? Stumm + Hauskanal-Sprung → bleibt stumm, kurzer Piep?
- [ ] **0.2.1.286 TG-Wächter:** Spektrum-TGs: Nordharz „melden“, eine TG „Hauskanal“. Spricht dort jemand > 3 s:
      Meldung (und Sprache)? Hauskanal: wechselt hin, wenn eigener Kanal ruhig, und bleibt? „zurück“ geht zurück?
- [ ] **0.2.1.285 Neustart nach Update:** beim nächsten Update: Rückfrage „jetzt neu starten?“ kommt; Ja startet neu?
      (Bei Nein: Knopf „DigiFunk neu starten“ unten auf der Seite Updates.)
- [ ] **0.2.1.284 Spektrum-Knopf:** Menü → Aktivität: „Spektrum-TGs …“ mit Balken-Symbol, fällt auf?
- [ ] **0.2.1.283 Textmarken:** Aufnahme mit mehreren Stationen; `Mitschnitte/Aufnahme_….txt` mit der WAV auf den PC,
      in Audacity Datei → Importieren → Textmarken: je Durchgang eine Marke mit Uhrzeit, Rufzeichen, TG an der richtigen Stelle?
- [ ] **0.2.1.282 Lämpchen:** „● 18 ms“ steht direkt hinter „DMR · verbunden“? Bei Verbindungsfehler bleibt die Ansicht ganz?
- [ ] **0.2.1.281 Aktivität-Zeilen:** Menü → Aktivität: Zeilen zweizeilig, gelber Rahmen ganz sichtbar, nichts unter den Knöpfen?
- [ ] **0.2.1.280 Aufnahme ohne Hakeln:** roter Knopf, ein QSO mitschneiden, anhören: läuft die Sprache jetzt flüssig?
      Pausen zwischen den Durchgängen kurz (höchstens 1 s)?
- [ ] **0.2.1.279 TG-Namen:** TG eintippen (z. B. 2358) → „TG 2358 London“? Spektrum-Balken antippen → Name da?
      Einstellungen → Einrichtung: „TG-Liste aktualisieren (… · Datum)“ zeigt Anzahl und heutiges Datum?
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
- [ ] **0.2.1.267 Rauschfilter:** Audio → Sende-Rauschfilter ein; mit Lüfter/Radio im Raum auf TG 9990 sprechen, ein/aus vergleichen: Rauschen weg, Stimme natürlich, Anfang nicht abgeschnitten?
- [ ] **0.2.1.268 Bluetooth:** Einstellungen → Bluetooth-Headset: Suchen, Verbinden klappt? Headset unter Audio wählbar, Ton (Papagei 9990)? Taste ein → sendet, nochmal → aus?
- [ ] **0.2.1.278 Spektrum:** Reiter 2 links unten → Balken je Meine-Gruppen-TG; spricht jemand > 3 s, wird der Balken
      grün und klingt danach ab? Stimmt das mit dem BM-Dashboard? Antippen → „Auf TG … wechseln?“ → wechselt?
      Menü → Aktivität → „Spektrum-TGs …“: TG hinzufügen/entfernen; Zahlen hochkant lesbar? Pi-Last bei offenem Reiter?
- [ ] **0.2.1.277 Menü in zwei Ebenen:** alle 8 Kacheln und 8 Einstellungs-Kacheln öffnen; Zurück führt eine Ebene hoch?
      Drehregler wandert, lang → Hauptansicht? Aufnahmen abspielbar? Ältere Pi-Tests unten nennen noch die alten Wege
      (z. B. „System → Einstellungen“ = jetzt Einstellungen → Sprachhilfe/Anzeige/Einrichtung/Funkbetrieb).
- [ ] **0.2.1.276 Funkfreunde:** Menü → Funkfreunde → Hinzufügen (z. B. eigenes Zweitgerät): Name vorgeschlagen?
      Freund spricht → Meldung „ist online“ mit „Hinwechseln“? 🔕 → keine Meldung? System → Kontakte aktualisieren geht?
- [ ] **0.2.1.275 Aufnahme-Knopf:** roter Punkt → Stopp blinkt → Stopp: „gespeichert“? Datei in `Mitschnitte/` anhören:
      Gegenstation und eigene Durchgänge drin, kein Raumgeräusch zwischen den Durchgängen?
- [ ] **0.2.1.274 TG-Ansage:** Einstellungen → Quittung „Sprache“; TG wechseln (FAV, Ziffernfeld, Hinwechseln) → hörst du
      „TG … Name“? Bei „Anzeige“ still? Stört die Ansage beim Empfang?
- [ ] **0.2.1.273 Beobachten:** Meldung zeigt „Hinwechseln: TG …“ → wechselt, „zurück“ führt zurück?
      Seite: „Ändern …“ korrigiert den Eintrag; Hinweis links ganz lesbar?
- [ ] **0.2.1.272 Hauptansicht:** bleibt sie nach Beobachten-Meldungen und Menü → zurück ganz sichtbar?
      FAV ohne Nummer; Knopf „TG …“ → Ziffernfeld → wechselt?
- [ ] **0.2.1.271 Eingaben:** Beobachten/Sperren/Rückruf: tippt „do4adk“ als „DO4ADK“? Funkrunde/Nachtbetrieb:
      Uhrzeit „__:__“, nur Ziffern, „1900“ → 19:00? Web: Rufzeichen groß, TG-Feld am Handy mit Ziffernfeld?
- [ ] **0.2.1.269 Web-Verwaltung:** Pi 07.12.: Verbindung und Kennwort ok. Offen: TG wählen, Favorit anlegen – kommt am Gerät an? `.local`-Name geht?

## 2. Fehler (nach „jetzt umsetzen")

**Reihenfolge (Axel 07.12.):** DigiFunk-Punkte erledigt (0.2.1.279–284); YSF nach Konzept „Mehrere Netze“
(a–d) gebaut, YSF-Favoriten mit einem Raum und Raumwechsel im Wasserfall 0.2.1.302–303.

YSF-Ton (0.2.1.289), YSF-Netz (0.2.1.290) und Senden (0.2.1.291) gebaut – Pi-Tests oben. Offen: YSF Direct zu
BrandMeister prüfen, YSF für Logbuch/Aufnahme/Mitschnitte, VW-Empfang.

## 3. Wünsche (nach „jetzt umsetzen")

- [ ] **Recherche DE-Reflektoren mit Räumen (07.12.):** Von ~95 DE-Einträgen der Weltliste haben nur 26200
      (pYSFReflector3, 54 erlaubte Räume, 26 mit Namen) eine Raum-Schnittstelle. Viele DE-Reflektoren sind dort Räume
      (37 Nordsee, 41 Köln-Aachen, 42 Chaoswelle, 57 Siegerland, 66 HessenFM, 67 N-Schwarzwald, 78 Ramses …; 26268
      „Static DGID 63“). Ungeprüft: 26201 YCS262 (Xreflector.net, keine Raumliste gefunden), 26203 DL-Test (keine
      Antwort), PEGASUS 74154 (Startseite des Servers meldet „gehackt“ – nicht abfragen).
- [ ] **YSF-Räume, Rest (nach 0.2.1.302):** Raumliste für YCS262 (Seite `roomlist.html`, Format noch nicht
      geprüft – bisher Nummer eintippen).
- [ ] **Nutzer: Info-Mail an sysop@ysf-deutschland.de** (Text im Chat 07.12.): DigiFunk fragt `api/data.php` nur bei
      sichtbarem Spektrum und Verbindung mit 26200 ab, alle 30 s, Kennung „CarenDMR/<Version>“; dazu seit 0.2.1.302
      einmal für die Raumliste beim Anlegen eines Favoriten (gespeichert, danach höchstens alle 30 Tage).
- [ ] **Sprachassistent, später (06.12.):** Befehle nach dem Pi-Test erweitern; openWakeWord nur bei vielen Fehlauslösungen.
- [ ] Mehrere Stationen am Gerät umschaltbar (Konzept E7).

## 4. Tischaufbau und Hardware

- [ ] **Labor-Tastenplatte** (0.2.1.219, `hardware/labor/cad/README.md`): erst Prüfschablone
      drucken (Schalter, Drehgeber Ø7,5, LED Ø5,2), melden, dann Platte; Plättchen 1–12 (0.2.1.222).
- [ ] **Handmikrofon QHM-05 zurückgestellt** (06.12., zu fummelig): PTT über Taste 9/10. Nächster
      Schritt (Pull-up 4,7–10 kΩ nach 3V3): Konzept, „Handmikrofon RT95“. RT95-Ziffernfeld zum Schluss.
- [ ] **Gehäuse mit Display** (nach Tischaufbau): Frontblende Skizze 06.12. – Konzept „Gehäuse-Entwurf 2“.
      Maße gemessen 07.12.; **Prüfschablonen drucken und melden** (0.2.1.304, `hardware/digifunk/cad/README.md`).
      Ein/Aus = Gateron wie die anderen (07.12.), Loch Ø 12 entfällt. Offen: Wandstärke Klinke (3 oder 2 mm).
      Entschieden 08.12.: Lautsprecher (klein) hinter dem Display nach oben, Tasten als **L** um den Drehknopf
      (21 rechts + 2 links), 2 × MCP23017. Offen: Gehäusetiefe (Nutzer misst), Widerstandsnetz „103“ auf dem
      Expander prüfen, Tastensymbole.
      Prüfergebnis 08.12.: Display-Fenster passt rundum, Säulen auf der HDMI-Seite passen; die zwei Säulen
      gegenüber sitzen 1–2 mm zu weit innen (Glas nicht mittig zu den Löchern) – nur diese Seite verschieben,
      Maß „gleiche Kante zu gleicher Kante“ folgt. LED Ø 5,2 passt. Drehgeber Ø 7,5 passt, hinten **keine**
      Tasche nötig (Gewinde lang genug). Klinke ist **3,5 mm**, Loch **Ø 8** (7 war zu klein). RJ45 passt,
      Lautsprecher passt. Tastenträger + Kappen („+“, „M“) passen, Kappen bündig (Träger noch ohne
      Schrauben geprüft). Klinke Ø 8 in **3 mm** Wand passt (keine Senkung). Display: die zwei Säulen
      gegenüber HDMI (von vorn links) **1,5 mm weiter nach außen** (Raster quer 158,1, HDMI-Seite bleibt).
      Damit alle Baugruppen geprüft.
      Entschieden 08.12.: Gehäusetiefe **200 mm**, **Standgerät ohne Bügel**, Strom über offizielles
      USB-C-Netzteil: Kabel durch die Rückwand mit Zugentlastung direkt an den Pi. Pi 5 **ohne Gehäuse** (Platine
      85 × 56 mit Active Cooler, Löcher 58 × 49, M2,5) **mittig** auf dem Boden (von allen Seiten erreichbar), USB nach links (Touch, Soundkarte UGREEN),
      HDMI/USB-C nach hinten; Platzbedarf mit Steckern 135 (quer) × 120. Expander je 27 × 22 × 3 + Stecker.
      Vorschlag Aufbau: Chassis (Boden + Rückwand, Pi/Soundkarte darauf), Frontblende
      als Montageplatte (unten verschraubt, Lautsprecher-Halter hinten), Haube (Deckel + Seiten, nur Gitter, kein
      Kabel), M3-Einschmelzmuttern, alles steckbar, 15 cm Kabelreserve. Maße vollständig.
      Wunsch Beschriftung 08.12.: + / − (laut/leise), Pfeil links/rechts (TG zurück/vor), Diskette (Speichern),
      REC, AGC, DMR, YSF, FunkNetz, Ein/Aus-Symbol, Stumm-Symbol, Buddyliste (Symbol), F1–F9, FUNC (Menü) = 23.
      Entschieden 08.12.: 24. Taste = **PTT ganz unten rechts**, FunkNetz = **FN**, Buddyliste = **Herz**.
      Anordnung: links Ein/Aus, Stumm, REC; rechts Zeilen ◀ ▶ / − + / Diskette Herz / DMR YSF / FN AGC /
      FUNC PTT; 3 × 3 unter dem Knopf F1–F9 (frei belegbar, Idee 21). Drehknopf mit weißem Strich.
      Eingebautes Mikrofon (Kapsel Ø 6 × 4,5, direkt an die Soundkarte): Vorschlag unten rechts neben dem
      Display (weit weg vom Lautsprecher), vorn 7 Löcher Ø 1,5, hinten Tasche mit Schaumstoffring.
      Vorschau `hardware/digifunk/cad/vorschau_aufbau_vorn.png`.
      Pi 5 gemessen 08.12. (Foto `hardware/digifunk/pi5_unterseite_masse_2026-12-08.jpg`): Platine 85 × 56, Löcher
      Ø 2,6; SD-Seite: Rand bis Lochkante 2,3 (Mitte 3,6), bis Kante des anderen Lochs 60,2 (Mitte 61,5) → 57,9 längs
      (Datenblatt 58). Quer: gleiche Kante zu gleicher Kante **48,0** (zweimal gemessen; Datenblatt 49) →
      Messwert gilt. Vor dem Chassis kleine Prüfplatte mit 4 Sockeln drucken (Lochbild 57,9 × 48,0).
      Soundkarte UGREEN gemessen 08.12. (Foto `hardware/digifunk/soundkarte_ugreen_platine_2026-12-08.jpg`):
      nackte Platine 22 × 39,6, Klinkenstecker stehen 36 vor (gesamt ca. 76 + USB-Kabel mit Knickschutz),
      2 Langlöcher am Kabelende, Bauhöhe 12. Halterung als Mulde mit Klemme auf dem Boden links vom Pi.
      Wunsch 08.12. Tastenkappen: bündig fühlt sich beim Drücken kantig an („Höhle“) → Kopf **2 mm höher**
      (5,3 statt 3,3), Kappe steht in Ruhe 2 mm vor der Blende; Vorschlag: Oberkante der Kappe gerundet,
      Öffnungen in der Blende vorn leicht angefast. Zeichen bleiben bündig in der Kappenoberfläche.
      Drucker Bambu Lab H2S, Bauraum 340 × 320 × 340 → Blende (318 × 140), Unterschale und Deckel am Stück.
      Wunsch 08.12.: Bauteil-Bibliothek `hardware/bauteile/` (Datenblatt + geprüfte Maße + CAD-Ausschnitte je
      Bauteil, für spätere Projekte), erst mit geprüften Werten.
      Wunsch 08.12.: eigener Drehknopf Ø 35 (Original Ø 15 × 12,6 zu klein), passend zur Blende. Achse
      gemessen: Ø 6, D-Form (Fläche bis gegenüber 4,5), Fläche 10 lang, darunter rund; Hub 0,5; Original
      sitzt leicht stramm, abziehbar. Weißer Strich vorn, mittig auf der runden Seite (gegenüber der
      Fläche). Gemessen an der Schablone (Wand dort 1,5 wegen Tasche): Achsspitze 18,5 vor der Blende, 16 vor
      Mutter+Scheibe (also 2,5 hoch). Ohne Tasche (3 mm Wand) → 17,0 bzw. 14,5. Original-Loch 10,7 tief.
      Plan: Knopf ca. 17,5 hoch, Loch 15,5 (oben 9,5 D-Form), Anschlag Achsspitze. Unterlegscheibe Ø 11,5 → Aussparung Ø 13;
      vorher kleine Passungsprobe drucken.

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
        `carendmr/ysf` (Konsole, `docs/YSF.md`), in DigiFunk als Netz seit 0.2.1.290, Senden seit 0.2.1.291; danach **M17** (Codec 2);
        FM teils vorhanden (`carendmr/svxreflector`); D-STAR nur mit DVSI-Stick (Entscheidung 06.12.2026).

21. [ ] **Tasten-Abläufe (Makros)** (N, 08.12.) – hoch / mittel: eine Taste startet mehrere Funktionen nacheinander,
        z. B. „aktuelles Rufzeichen in die Freundesliste, beobachten, melden wenn online“. Baut auf dem
        Funktionskatalog („Frei belegbare Tasten“, Konzept) auf; braucht viele Tasten → Portexpander.

Ohne Nummer (Aufgabe Nutzer): eigene Kachel-Symbole als `carendmr/digifunk/icons/<name>.png` (ersetzt SVG).

Leitlinie: Barrierefreiheit, Update aus dem Menü und Bedienung ohne Codeplug sind der Vorsprung – immer mitdenken.

## Zurückgestellt (nur auf ausdrückliche Nachfrage)

Vom Nutzer auf später verschoben – bei „offene Punkte“ nicht aufzählen, nur die Anzahl nennen (CLAUDE.md).

- [ ] **Desktop-Symbol fragt nach** (06.12., 0.2.1.254): „Execute / Execute in Terminal / Open / Cancel“;
      „Execute“ startet. Kommt von `pcmanfm-pi`, auch ohne Ausführbar-Recht. Weg vielleicht `quick_exec`
      (libfm) – gilt aber für alle Dateien; am Pi erst prüfen, ob es die Einstellung gibt.
