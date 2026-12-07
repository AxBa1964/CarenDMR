# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 06.12.2026,
Version 0.2.1.296. Box für Caren, Desktop und FM: `docs/offene-punkte.md`.

Nur Offenes (höchstens 250 Zeilen): je Punkt kurz und mit Verweis. Erledigtes steht im
`CHANGELOG.md`, Anforderungen in `docs/DIGIFUNK_KONZEPT.md`, Einrichtung in
`docs/DIGIFUNK_PI_EINRICHTUNG.md`, Entscheidungen in `docs/DECISIONS.md` (ADR-0021).

## Stand in Kürze

- Pi 5 (8 GB) mit Pi OS 64 Bit und Desktop, Ton über USB (Unitek), Codec läuft, Papagei ok.
- Code nur in `carendmr/digifunk/`; `carendmr/box/` wird nur benutzt, nicht geändert.
- Vorgehen: Software → Tischaufbau (Labor-Tastenplatte, läuft) → Gehäuse.

## 1. Pi-Tests (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …". Vorher `git pull`, Start `.venv/bin/python main.py --digifunk`.

- [ ] **0.2.1.294 YSF-Spektrum:** im YSF-Netz mit 26200 verbunden, Reiter 2 (Spektrum): Balken je Raum – deine
      Räume aus `options` (63, 76, 79) und alle Räume mit Betrieb in den letzten 15 Minuten, Nummer hochkant.
      Grün = spricht gerade, gelb = kürzlich (klingt in 15 Min. ab), grau = ruhig. Stimmt das mit ysf-deutschland.de
      überein (bis zu 30 s Verzug)? Balken antippen → Meldung „Raum 79 DL-Nordwest: zuletzt DC6LP vor 3 Min.“?
      Hörst du selbst jemanden, wird sein Raum sofort grün? Bei Verbindung mit 26201: ein Balken „YSF 26201“.
- [ ] **0.2.1.291 YSF senden:** im YSF-Netz an 26200 (DG-ID 63) kurz sprechen, z. B. „Test DK7EE“. Im Dashboard
      ysf-deutschland.de erscheint DK7EE mit Raum 63? Ton sauber (mit dem FT-991A oder einem Hörer prüfen)? Echo:
      DG-ID 99 (`options` "99") – kommt die eigene Stimme zurück?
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

**Reihenfolge (Axel 07.12.):** DigiFunk-Punkte erledigt (0.2.1.279–284); als Nächstes YSF
(Konsolen-Ton, dann Konzept „Mehrere Netze“, Schritte a–d).

YSF-Ton (0.2.1.289), YSF-Netz (0.2.1.290) und Senden (0.2.1.291) gebaut – Pi-Tests oben. Offen: YSF Direct zu
BrandMeister prüfen, YSF für Logbuch/Aufnahme/Mitschnitte, VW-Empfang.

- [ ] **Desktop-Tastatur erscheint zusätzlich (07.12.):** Bei Eingabefeldern (z. B. Funkfreunde → Rufzeichen
      oder DMR-ID) blendet der Pi-Desktop seine helle Bildschirmtastatur über die dunkle DigiFunk-Tastatur ein.
      Ursache: Das Eingabefeld meldet dem Desktop Texteingabe. Lösung: in `digifunk/keyboard.py` und
      `digifunk/dialogs.py` am Feld `Qt.WA_InputMethodEnabled` aus – nur noch die DigiFunk-Tastatur, USB-Tastatur
      geht weiter, Desktop-Tastatur bleibt außerhalb von DigiFunk (WLAN) erhalten.
- [ ] **YSF-Favoriten zeigen DMR-Felder (07.12.):** Menü → Favoriten im YSF-Netz bietet Zeitschlitz und
      Gruppe/Privat an, „Neu +“ fragt nach einer Talkgruppe – der DMR-Editor wird mitbenutzt (0.2.1.290). Im
      YSF-Netz: keine Zeitschlitz-/Rufart-Felder, Beschriftung „Reflektor“ statt „Talkgruppe“. Zusammen mit dem
      Wunsch „Räume je Favorit“ lösen.

## 3. Wünsche (nach „jetzt umsetzen")

- [ ] **Automatik wechselt nie selbst das Netz (07.12.):** Pi 07.12.: Im YSF-Netz sprang der TG-Wächter (Hauskanal
      Nordharz) bei Betrieb dort ins DMR-Netz, obwohl Axel gerade YSF hörte (Hauskanal vorerst ausgeschaltet).
      Regel: Hauskanal, Funkrunde, Scanner und andere Automatik wechseln das Netz nie selbst. Ist man in einem
      anderen Netz, kommt stattdessen eine Meldung mit Angebot („Hauskanal TG 26538 Nordharz aktiv: DL1ABC –
      ins DMR-Netz wechseln?“), auch gesprochen, wenn die Ansage eingeschaltet ist. Im selben Netz bleibt alles
      wie bisher.
- [ ] **Netz am Bildschirm wechseln (07.12.):** Bisher nur Taste N (Tastatur) oder eine selbst belegte Taste
      (Einstellungen → Tasten). Vorschlag: Statuszeile „DMR · verbunden“ antippen = Netz wechseln, dazu
      Werksbelegung „Mikrofon UP lang“ = Netz. Wenn kein YSF eingerichtet ist: Hinweis, wo das Rufzeichen fehlt.
- [ ] **YSF-Favorit: Suche in der Weltliste (07.12.):** Beim Hinzufügen eines YSF-Favoriten in der
      Reflektorliste (`config/ysf_hosts.local.txt`, ca. 1750 Einträge, Land vorn im Namen wie „GB-“, „US-“,
      „XX-“) nach Land, Name oder Beschreibung suchen und übernehmen, statt die Nummer kennen zu müssen.
      Die Liste enthält keine Aktivität (Teilnehmerzahl überall 0); Auslandsreflektor noch ungetestet.
- [ ] **YSF – Raum beim Sprecher anzeigen (07.12.):** 26200 schickt den Raum in den Funkdaten („76/DC6PZ“,
      Pi-Test Prüfschritt 2: 9 von 9). DigiFunk zeigt ihn beim Sprecher an („DC6PZ spricht – Raum 76“, auch in
      „Zuletzt gehört“ und für den Screenreader); im Spektrum wird der Balken des Raums sofort grün, ohne auf
      den nächsten Dashboard-Abruf zu warten (`YsfReceiver.radio_room`).
- [ ] **YSF – Räume je Favorit und Raum wählen (07.12.):** Ein YSF-Favorit = Reflektor + **Senderaum** (DG-ID,
      dorthin geht PTT) + optionale **Mithör-Räume** (ersetzen `options` in `ysf.local.json`, das nur für einen
      Reflektor gilt). Listenzeile: „26200 DE-Deutschland – Raum 76 Hessen/RLP (hört auch 63, 79)“.
      - Derselbe Reflektor darf mehrmals vorkommen, mit anderem Senderaum: FAV 1 = 26200 Raum 63, FAV 2 = 26200
        Raum 76, FAV 3 = 26200 Raum 79, FAV 4 = 26201 Raum 13 WW englisch → Raumwechsel per Taste wie TG-Wechsel.
      - Favoritenseite im YSF-Netz: hoch/runter, „Räume …“, Löschen. „Neu +“: (1) Reflektor eingeben oder in der
        Weltliste suchen, (2) Senderaum wählen – 26200: Raumliste mit Namen einmalig aus dem Dashboard
        (`reflector.pdgid_list`, `rooms`), YCS262: Seite `roomlist.html` (mit Sprache), sonst Nummer eintippen
        oder ohne Raum, (3) Mithör-Räume anhaken.
      - Kopfzeile: „YSF 26200 · Raum 76 Hessen/RLP“.
      - Raumwechsel: Senden mit neuer DG-ID schaltet den Raum um, das erste Drücken geht laut pYSFReflector3 nicht
        ins Netz (beobachtet bei DL8BAG, 0,4 s in Raum 63) → einmal ansagen „Erstes Drücken schaltet nur den Raum
        um.“; Verhalten von 26200 im Test prüfen.
      - Später: Senderaum per Spektrum-Balken wählen.
- [ ] **Nutzer: Info-Mail an sysop@ysf-deutschland.de** (Text im Chat 07.12.): DigiFunk fragt `api/data.php` nur bei
      sichtbarem Spektrum und Verbindung mit 26200 ab, alle 30 s, Kennung „CarenDMR/<Version>“.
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
        `carendmr/ysf` (Konsole, `docs/YSF.md`), in DigiFunk als Netz seit 0.2.1.290, Senden seit 0.2.1.291; danach **M17** (Codec 2);
        FM teils vorhanden (`carendmr/svxreflector`); D-STAR nur mit DVSI-Stick (Entscheidung 06.12.2026).

Ohne Nummer (Aufgabe Nutzer): eigene Kachel-Symbole als `carendmr/digifunk/icons/<name>.png` (ersetzt SVG).

Leitlinie: Barrierefreiheit, Update aus dem Menü und Bedienung ohne Codeplug sind der Vorsprung – immer mitdenken.

## Zurückgestellt (nur auf ausdrückliche Nachfrage)

Vom Nutzer auf später verschoben – bei „offene Punkte“ nicht aufzählen, nur die Anzahl nennen (CLAUDE.md).

- [ ] **Desktop-Symbol fragt nach** (06.12., 0.2.1.254): „Execute / Execute in Terminal / Open / Cancel“;
      „Execute“ startet. Kommt von `pcmanfm-pi`, auch ohne Ausführbar-Recht. Weg vielleicht `quick_exec`
      (libfm) – gilt aber für alle Dateien; am Pi erst prüfen, ob es die Einstellung gibt.
