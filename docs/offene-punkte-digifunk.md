# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 19.12.2026,
Version 0.2.1.442. Box für Caren, Desktop, FM und DigiFunkPortable: `docs/offene-punkte.md`.
Nur Offenes (höchstens 250 Zeilen): je Punkt kurz und mit Verweis. Erledigtes steht im
`CHANGELOG.md`, Anforderungen in `docs/digifunk/DIGIFUNK_KONZEPT.md`, Einrichtung in
`docs/digifunk/software/DIGIFUNK_PI_EINRICHTUNG.md`, Entscheidungen in `docs/kern/DECISIONS.md` (ADR-0021).

## Stand in Kürze

- Pi 5 (8 GB) mit Pi OS 64 Bit und Desktop, Ton über USB (Unitek), Codec läuft, Papagei ok.
- Code nur in `carendmr/digifunk/`; `carendmr/box/` wird nur benutzt, nicht geändert.
- Vorgehen: Software → Tischaufbau (Labor-Tastenplatte, läuft) → Gehäuse.

## 1. Pi-Tests (Nutzer)

- [ ] **0.2.1.442 Ruf-Hinweis:** auf einer TG hören, eine zweite Station ruft deine DMR-ID privat → Frage „… ruft dich privat. Antworten?“ mit Ja/Nein (gesprochen, wenn die Quittung Sprache nutzt); Ja = Privatruf zurück, „zurück“ führt zur TG; nach 30 s verschwindet die Frage (Konzept A7).
- [ ] **0.2.1.382 Live-Daten nach Ausfall:** Pi mit gezogenem Netzkabel/WLAN aus starten, nach dem Start Netz wieder an → Spektrum, Funkfreunde und Ausguck laufen nach spätestens einigen Minuten von selbst wieder (Log: „Last Heard: wieder verbunden“)?
- [ ] **0.2.1.381 Statusleiste:** oben links „● DMR · verbunden“ ohne „<span …“, auch wenn gekürzt?
- [ ] **0.2.1.377–381 Rundenprotokoll und Rundenansicht:** „Runde beenden“ beendet auch die Rundenaufnahme? In der Runde keine Funkfreunde-/Beobachten-Hinweise,
      nach Verlassen der TG „N Meldungen zurückgehalten“, Liste unter Runden → Rundenprotokoll? Knopfreihe unten bleibt sichtbar, Name · Ort in Kopf
      und Zeilen, Spalten verspringen nicht, Liste scrollt zu Sprecher/Nächstem? Runde Niedersachsen beginnt → auf der TG erscheint die
      Rundenansicht statt der Betriebsmaske? Erster Sprecher = Rundenleiter ★, Neue kommen ans Ende, Leiste
      „Nach …“ reiht mittendrin ein? Sprecher grün, Nächster gelb, Sprechzeiten plausibel, eigener Durchgang mit
      eigenem Rufzeichen? PTT, Leiser/Lauter/Stumm und Gerätetasten gehen? „Normale Ansicht“ → Knopf „Runde“ holt
      sie zurück; andere TG → Betriebsmaske, zurück → Ansicht? „Runde beenden“ → Dateien in `Runden/` (CSV in Excel)?
      Grenzwerte 2 s / 1,5 s / 20 min passend?
- [ ] **0.2.1.344 Meldung auf eigener TG:** auf TG 26538 stehen, ein Funkfreund (🔔) spricht dort → keine Ansage,
      kein Text, QSO bleibt laut? Auf einer anderen TG → Meldung wie bisher? Gleiches mit „Rufzeichen beobachten“?
- [ ] **0.2.1.343 Nur noch Studio:** `http://digifunk.local:8090` (ohne `/studio`) öffnet direkt das Studio? Alte
      Lesezeichen (z. B. `/favoriten`) landen auch dort? Unten links kein „Klassisch“ mehr?
- [ ] **0.2.1.341 Studio Runden, Aktivität, QSO:** Navigation heißt wie die Kacheln am Gerät? Runden: neue Runde
      anlegen, ändern, aus/ein, löschen → am Gerät gleich, Verlauf „Rückgängig“? Aktivität: TGs mit Funkverkehr
      erscheinen live (grün = spricht gerade), „Hinhören“ wählt die TG am Gerät, Scanner ein/aus? Spektrum: TG
      hinzufügen, sortieren, Alarm/Heimat setzen → am Gerät unter Aktivität gleich? Cockpit am PC: Knopf „QSO“ →
      Foto, Name, Ort, Entfernung, Windrose plausibel? „Ins Logbuch“ → QSO im Logbuch? Am Handy kein QSO-Knopf?
- [ ] **0.2.1.340 Rest:** WLAN-Seite, Symbole, Gruppen, `digifunk.local` nach WLAN-Wechsel ok (Axel 13.12.). Offen
      nur: nächstes Update über Menü → System meldet ggf. „DigiFunk-Pakete nachinstalliert“ (segno usw.)?
- [ ] **0.2.1.339 Studio Stufe 3:** Logbuch → Tabelle: QSOs da (DMR und YSF), Suche/Sortieren, ein QSO löschen
      (QRZ-Häkchen nur, wenn bei QRZ.com)? Statistik plausibel? Karte: Kacheln erscheinen, Stationen nach und nach
      (QRZ.com), Haus = eigener Standort? Aufnahmen: abspielen und spulen, Textmarken laden? PC-Abgleich: am Desktop
      Favoriten → „Exportieren“ (JSON), Datei aufs Studio ziehen → Vergleich stimmt, „Alle fehlenden übernehmen“ →
      am Gerät da, „Rückgängig“? „Gruppen für den PC herunterladen“ → am Desktop „Importieren“. Strg+K → „TG 262“.
      Tasten: Bild wie die Front, F1 anklicken → kurz/lang ändern → am Gerät gleich? LEDs RX/TX leuchten live?
- [ ] **0.2.1.338 Studio Stufe 2:** Leute: Freund eintragen (Name kommt vorgeschlagen?), „Melden“ aus → am Gerät
      gleich? Tasten: FN kurz = FAV 1 → F1 wird frei, Taste wirkt sofort? Einrichtung: WLAN „Netze suchen“,
      Rangfolge ▲▼ → `nmcli -f NAME,AUTOCONNECT-PRIORITY connection` gleich? (ohne sudo?). Sicherung: „Gerät jetzt
      sichern“ → Herunterladen (Kennwort nicht drin?), Paket hochladen → Vorschau stimmt? → Laden → „Rückgängig“.
      Verlauf: am Gerät einen Favoriten löschen → steht als „Am Gerät“ drin, Rückgängig holt ihn zurück?
      Nächster Morgen: `Pakete/Automatisch/` hat eine Sicherung von heute?
- [ ] **0.2.1.337 DigiFunk Studio:** zuerst `.venv/bin/python -m pip install segno` (QR-Code). Web-Verwaltung ein
      → Einrichtung → „Handy oder PC koppeln (QR-Code) …“ → mit dem Handy scannen: Cockpit erscheint, angemeldet?
      Am PC `http://digifunk.local:8090/studio` → Code eintippen. Cockpit: spricht jemand → Rufzeichen groß, grün?
      TG wählen, Gruppen-Knopf, DMR/YSF, Lautstärke wirken am Gerät? Gruppen: ziehen → Reihenfolge am Gerät gleich?
      FAV 1–4, Name ändern, Suche „Hessen“. Einstellungen: z. B. Nachtbetrieb ein → am Gerät sichtbar, „Rückgängig“?
      Am Gerät etwas ändern → Browser zieht nach? Ruckelt der Funk, solange das Studio offen ist?
- [ ] **0.2.1.336 WLAN-Profile:** Einstellungen → Einrichtung → „WLAN: … …“: Liste zeigt das Heimnetz „✓ verbunden“?
      Erst prüfen, ob es ohne sudo geht (Meldung „Insufficient privileges“?) – Umbenennen in „Zuhause“.
      „Neues Netz …“ → Handy-Hotspot (iPhone: Seite „Persönlicher Hotspot“ offen) → Art „Handy-Hotspot“ → Kennwort
      → verbunden, BM meldet sich neu an? „Jetzt verbinden“ auf „Zuhause“ → Rückfrage, Wechsel, BM wieder da?
      Falsches Kennwort → Meldung, kein Eintrag. Statuszeile: Balken vor der Uhr, antippen öffnet die Seite?
      Heimnetz aus (oder außer Reichweite) und Neustart → nach 45 s „Kein bekanntes WLAN – Netz wählen?“
- [ ] **0.2.1.332 Meldungen weg:** Logbuch → QSO löschen (auch QRZ.com) bzw. QSO-Modus → loggen: Meldung erscheint,
      im QSO-Modus danach „bei QRZ.com gespeichert“, nach einigen Sekunden leer?
- [ ] **0.2.1.331 YSF wie DMR:** im YSF-Netz an 26200: Station hören → Diskette „QSO loggen“ → Rückfrage
      „YSF 26200 · …“, Name/Ort? Bei QRZ.com angekommen, Betriebsart C4FM, Kommentar mit Raum, RST 59? Reiter
      „Logbuch“ zeigt DMR- und YSF-QSOs; Löschen geht. Roter Knopf: Aufnahme mit YSF-Stationen und eigener Stimme?
      Mitschnitte/„Nochmal hören“ mit Rufzeichen im Namen? Station sperren → stumm, nicht in „Zuletzt gehört“?
- [ ] **0.2.1.330 RST bei QRZ.com:** QSO loggen → bei QRZ.com „RST Sent“ und „RST Rcvd“ = 59?
- [ ] **0.2.1.329 Mehrere Stationen:** Einstellungen → Einrichtung → „Station: DK7EE …“ → „Neu …“: DK7EE mit
      DMR-ID + Zusatz 02 und Hotspot-Kennwort; „Diese Station nehmen“ → Rückfrage, Neustart, Anmeldung bei BM ok
      (Dashboard …02)? Meine Gruppen/Funkfreunde leer, eigene anlegen; zurückwechseln → alte Gruppen, Funkfreunde,
      Logbuch wieder da? Taste mit „Station wechseln“ belegen → Seite öffnet.
- [ ] **0.2.1.303 YSF wie am Funkgerät:** Meine Gruppen im YSF-Netz ohne Zeitschlitz/Gruppe/Privat, Knopf „Raum …“?
      „Neu …“ → Weltliste „GB“; 26200 neu → Raum 63 vorausgewählt, anderer Reflektor → „Ohne Raum“? **Raumwechsel**
      im Wasserfall (blauer Rahmen) → Raum 76 hören, keine Aussendung im Dashboard, erstes PTT in Raum 76, „zurück“ →
      Raum 63, unbekannt „Raum ?“, nach Neustart derselbe Raum?
- [ ] **0.2.1.300 Raum beim Sprecher:** an 26200: „▶ DC6PZ  Raum 76 …“ oben, „Zuletzt gehört“ mit „(Raum 76)“,
      Raum im Spektrum sofort grün?
- [ ] **0.2.1.299 Automatik und Netz:** im YSF-Netz spricht jemand auf dem Hauskanal → Meldung „… Hinwechseln?“,
      DigiFunk bleibt in YSF; „Hinwechseln“ → DMR, „zurück“ → YSF?
- [ ] **0.2.1.298 Netz am Bildschirm:** Statuszeile „● DMR · verbunden“ antippen → „Ins Netz YSF wechseln?“ →
      Ja wechselt, Nein bleibt?
- [ ] **0.2.1.294 YSF-Spektrum:** im YSF-Netz an 26200, Reiter 2: Balken je Raum (deine Räume + Betrieb der letzten
      15 Min.), grün/gelb/grau wie ysf-deutschland.de (bis 30 s Verzug)? Antippen → „Raum 79 …: zuletzt … vor 3 Min.“?
- [ ] **0.2.1.291 YSF senden:** Pi 07.12. (0.2.1.302): Echo ok – Dashboard „TC/99 DK7EE … Raum ECHO“, eigene
      Stimme kommt sauber zurück, Modulation sehr gut. Offen nur: in Raum 63 sprechen, erscheint DK7EE dort?
- [ ] **0.2.1.290 YSF in DigiFunk:** Taste „Netz“ → „Netz: YSF“, FAV 1 = 26200 DE-Deutschland, oben „YSF · verbunden“?
      Ton auf der Unitek, „spricht“/„zuletzt gehört“ mit Rufzeichen? Zurück mit „Netz“ → DMR geht wieder (Ton frei)?

Rückmeldung je Punkt: „ok" oder „Problem: …". Vorher `git pull`, Start `.venv/bin/python main.py --digifunk`.

## 2. Fehler (nach „jetzt umsetzen")

(zurzeit keine)

## 3. Wünsche (nach „jetzt umsetzen")

- [ ] **DigiFunk Studio, Rest** (Konzept `docs/digifunk/software/DIGIFUNK_WEBAPP_KONZEPT.md`, Stufen 1–3 in 0.2.1.337–339, Runden/Aktivität/QSO in 0.2.1.341):
      **Codeplug-Import** (Axel hat ein **Anytone AT-D878UV**, 12.12. – **offen: Beispiel-Export aus der CPS (lädt
      Axel hoch)**, z. B. Talkgroups- und Kanalliste als CSV, ohne persönliche Daten); Stufe 4: Mithören im Browser,
      System-Seite. Ideen: QSO im Logbuch bearbeiten, ADIF-Import (Grenze 64 KB je Aufruf beachten).
      Hinweis: Als App installieren (PWA) geht nur über HTTPS – im Heimnetz mit HTTP nicht; Lesezeichen auf dem
      Startbildschirm geht (Manifest seit 0.2.1.339).
- [ ] **Recherche DE-Reflektoren mit Räumen (07.12.):** nur 26200 hat eine Raum-Schnittstelle (54 Räume); viele
      DE-Reflektoren sind dort Räume. Ungeprüft: 26201 YCS262, 26203 DL-Test; PEGASUS 74154 nicht abfragen („gehackt“).
- [ ] **YSF-Räume, Rest (nach 0.2.1.302):** Raumliste für YCS262 (`roomlist.html`, Format ungeprüft).
- [ ] **Nutzer: Info-Mail an sysop@ysf-deutschland.de** (Text im Chat 07.12.): `api/data.php` nur bei sichtbarem
      Spektrum mit 26200, alle 30 s, Kennung „CarenDMR/<Version>“; Raumliste beim Anlegen (höchstens alle 30 Tage).
- [ ] **Sprachassistent, später (06.12.):** Befehle nach dem Pi-Test erweitern; openWakeWord nur bei vielen Fehlauslösungen.

## 4. Tischaufbau und Hardware

- [ ] **Eigene Platine statt Kabel (Wunsch Axel 12.12., KiCad, fertigen lassen):** Expander, Verstärker, Mikrofon-
      eingang auf eine Platine; Tasten über Flachbandstecker. Vorschlag Claude 12.12.: Audio-Codec **WM8960** per I2S
      statt USB-Soundkarte + PAM8302 + Relais (Treiber `dtoverlay=wm8960-soundcard` in Pi OS, im Overlay-README
      geprüft): 2 Mikrofoneingänge (Kapsel/RJ45 per Software umschalten → Relais entfällt), Lautsprecher-Endstufe,
      Kopfhörer mit Buchsenerkennung. Dazu 2 × MCP23017 als Chip, Wannenstecker für Tasten, Stecker für Drehgeber,
      LEDs, PTT, RJ45, J2. **Offen (Axel):** Platine auf den Pi (über dem Kühler, 24 hoch) oder daneben mit
      40-pol. Flachkabel? Lautsprecher-Impedanz (Ohm)? SMD-Bestückung durch den Hersteller ok? Dann „jetzt umsetzen“.

- [ ] **Labor-Tastenplatte** (0.2.1.219): Prüfschablone drucken, melden, dann Platte (`hardware/labor/cad/README.md`).
- [ ] **Yaesu-Mikrofon an RJ45 (0.2.1.334/335)**, Verdrahtung `docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md`, Abschnitt 6.
      Später: UP/DOWN (Pin 2/1) erst messen, dann an GPIO8/7. RT95-Ziffernfeld entfällt.
      **Test 12.12. (Axel):** verdrahtet, PTT und Relais gehen, M-70 und SSM-75E senden. Seit 0.2.1.335 zwei
      Regler unter Menü → Klang („Mikrofon eingebaut“, „Mikrofon RJ45“, bis +30 dB) → **Axel: am Pi prüfen**,
      Kapsel wieder auf ihren alten Wert stellen (steht noch auf +24).
      Relais-Klicken nur im Raum hörbar, nicht in der Aufnahme – für den Prototyp in Ordnung; später evtl.
      elektronischer Schalter (Analogschalter) statt Relais.
- [ ] **Gehäuse mit Display**: **Druckmodelle drucken und melden** (0.2.1.305, `hardware/digifunk/cad/README.md`,
      Abschnitt „Druckmodelle“; Maße und Entscheidungen vom 07./08.12. stehen in `gehaeuse.py` und im CHANGELOG).
      Reihenfolge: Prüfteile (Kappen, `pruef_knopf`, `pruef_pi_sockel`) → Drehknopf →
      Frontblende → Chassis, Haube, Füße, Klemme. Offen: Kabel-Ø für die Klemme (3,6–4,4), Halter Verstärker
      PAM8302 (Maß fehlt, vorerst Klebepad).
      Pi-Sockel geprüft, Lochbild quer 49,1 und Kabelöffnung 14 × 8 in 0.2.1.306 korrigiert (Chassis neu).
      Passungsprobe Knopf geprüft, Bohrung Ø 6,3 / 4,8 in 0.2.1.307 → **Drehknopf drucken und melden**.
      Frontblende gedruckt 08.12.: kleine weiße Schrift (RX/TX 3,4, PHONES/MIC 3,2/3,0) verrutscht, unleserlich;
      RX/TX zu weit oben. Vorschlag: Schrift mind. 5 hoch, fett, Strich ≥ 0,8; RX/TX unter die LEDs.
      „DigiFunk“ (11) und „by DK7EE“ (4,2, fett) gut lesbar → bleiben; Untergrenze also etwa 4,2.
      Entschieden 08.12.: RX, TX, PHONES, MIC **gleich groß wie „by DK7EE“ (4,2, fett)**.
      **Einschmelzmuttern:** weggeschmolzenes Material setzt das Gewinde zu, sehr eng; Zapfen/Leisten breiter,
      Bohrung anpassen. Mutter gemessen 08.12.: **4 lang, Ø 5** → Loch Ø 4,0 verdrängt 0,5 je Seite; Loch 6 tief,
      aber Schraube (M3 × 8 durch 3 Boden) ragt 1 mm über die Mutter in Vollmaterial. Seitenleiste 7 breit (1 mm
      Restwand). Vorschlag: hinter der Mutter Ø 3,4 durchgehend, Wand ≥ 2,5; Loch-Ø mit kleinem Prüfstreifen
      (4,0 / 4,2 / 4,4 / 4,6) bestimmen.
      RJ45-Leisten (für M2,5 selbstschneidend, keine Mutter) zu schmal: innen 0,9 Wand, nur 4,1 hoch (3,5 Gewinde) →
      breiter, Loch mittig, Wand ≥ 2; README nennt M2,5 × 8 – zu lang (Platine 1,5 + Loch 3,5) → höher bauen oder × 5.
      Nutzer 08.12.: Muttern dort, wo nötig. RX/TX: Varianten A (unter LEDs) / B (neben) in
      `hardware/digifunk/cad/vorschlag_rxtx_2026-12-08.png` – Entscheidung offen.
      **Rückmeldung Aufbau 09.12. (Axel, nur gemerkt – Details folgen):**
      - Kabeldurchführung hinten: Öffnung selbst groß genug, aber der Sockel der Kabelklemme (Zugentlastung) ist
        zu hoch gedruckt und steht im Weg; musste ausgebrochen werden, um den Stecker nach oben herauszuschieben.
        → Sockel niedriger bzw. aus dem Weg. Foto `hardware/digifunk/kabeldurchfuehrung_klemme_2026-12-09.jpg`.
      - RJ45-Aufnahme „ganz schlimm“: schlecht erreichbar; Loch für normale Schraube und für Einschmelzmutter zu
        klein. Foto `hardware/digifunk/rj45_leisten_2026-12-09.jpg`. → Aufnahme neu konstruieren.
      - **M2 selbstschneidend (vermutlich M2 × 4, Länge nachsehen)** hält gut in den Pi-Sockeln (Loch Ø 2,2);
        Axel nimmt sie jetzt auch für die Tastenträger – Ergebnis abwarten.
      - Frontblende wird neu überarbeitet: Druckbild nicht schön; weiße Schrift außer „DigiFunk“ und „by DK7EE“
        schlecht erkennbar.
      - Kappen passen gut auf die Tastenträger. **F7 (unten links im F-Block) klemmt** an der Mikrofon-Aufnahme
        (Schräge der Kappe trifft die Tasche); Axel hat die Halterung zur Tastenseite abgekniffen. Im Modell: Tasche
        Ø 11 um MIC (206,5 / 24) reicht bis X 212,0, Kappenunterteil F7 (221,5 / 21,25, 18 breit) ab X 212,5 → nur
        0,5 Luft. Bei der neuen Frontblende **Mikrofon versetzen**.
      - **Schrauben-Regel (Axel 09.12.):** große Gehäuseverbindungen mit Einschmelzmutter; kleine Teile
        (Tastenträger, Pi-Sockel, Platinen) mit **M2 selbstschneidend** (× 4 / × 6 / × 8 je nach Tiefe) – geht
        besser. Löcher dort bisher Ø 2,2 (für M2,5 gedacht), mit M2 bewährt.
- [ ] **Aufstell-Rampe drucken und melden** (0.2.1.333): `out_gehaeuse/stl/rampe.stl` 2 ×, vorn 65 → 22,4° Neigung.
      Passt der Winkel zum Ablesen, sitzen die Füße fest in den Taschen?
- [ ] **Gehäuse kleiner – Alternative wählen** (Vorschlag 09.12.): Blende/Tastenfeld-Schablonen bleiben, Hülle neu.
      A Pult 35° (115 tief), B Stele 15° im Standfuß, C Kompakt 120 tief mit Klappbügel. Bilder und Maße:
      `hardware/digifunk/cad/README.md`, Abschnitt „Gehäuse-Alternativen“. Empfehlung A. Entscheidung offen.
      Axel 09.12.: **B gefällt richtig gut.** Innenleben (`cad/vorschlag_B_innen.png`): passt bei Platte **48 statt 40**
      tief, ohne Tasche hinten (Pi hinter dem Display, Lautsprecher oben mit Gitter nach oben). Pi 5 mit Kühler **24 hoch** (gemessen
      09.12.) → passt, Kühler zur Rückwand (5,5 Luft bis zu den Schlitzen). Zu messen: Höhe Soundkarte, Expander mit
      Stiftleisten, PAM8302. Offen: Kippsicherheit, Lüftung.
- [ ] **Display-Helligkeit:** am Pi 11.12. geprüft – kein `/sys/class/backlight`, `ddcutil` „DDC communication failed“
      (MPI7002), nur Schalter Backlight → per Software nicht regelbar; dunkler nur als Bild-Abdunkeln (Nachtbetrieb).
- Bauteil-Maße (geprüft, mit Fotos und CAD-Ausschnitten): privates Repo **`AxBa1964/bauteile`** (seit 09.12.).
      Neue oder geänderte Maße dort nachziehen. Offen dort u. a.: Loch-Ø Einschmelzmutter, Regel Bambu-Spülturm.

## Ideen / später

- Alle Digitalmodi (Konzept), FM über CarenFM (siehe `docs/offene-punkte.md`, Abschnitt 3).

### Ideensammlung 06.12.2026 – Gesamtliste nach Nutzen und Aufwand

Ziel: „richtig guter DMR-Client“. Reihenfolge = Nutzen hoch/Aufwand klein zuerst; Nummern fest, Erledigtes fällt heraus.
Bewertung **Nutzen / Aufwand**; (N) = Nutzer, (C) = Claude. Analysen: `docs/digifunk/DIGIFUNK_IDEEN_ANALYSE.md`.

20. [ ] **Weitere Betriebsarten** (C) – mittel / hoch: **YSF/C4FM** Empfang (DN) seit
        0.2.1.270 in `carendmr/ysf` (Konsole, `docs/kern/YSF.md`), in DigiFunk als Netz seit 0.2.1.290, Senden seit 0.2.1.291;
        danach **M17** (Codec 2); FM teils vorhanden (`carendmr/svxreflector`); D-STAR nur mit DVSI-Stick
        (Entscheidung 06.12.2026).
10. [ ] **Statistik** (C) – mittel / mittel: Länder (Kontakte), Sendezeit, QSO-Zahl, „neues Land!“
        (Diplome gestrichen 12.12.).

21. [ ] **Tasten-Abläufe (Makros)** (N, 08.12.) – hoch / mittel: eine Taste startet mehrere Funktionen nacheinander,
        z. B. „aktuelles Rufzeichen in die Freundesliste, beobachten, melden wenn online“. Baut auf dem
        Funktionskatalog („Frei belegbare Tasten“, Konzept) auf; braucht viele Tasten → Portexpander.

22. [ ] **Echte HF statt nur WLAN (2 m/70 cm, DMR-Relais + FM)** (N, 13.12.) – **ohne Prio** (Nutzer 13.12.: erst
        Funknetz und Carens Box). DigiFunk bleibt einzige Oberfläche, ein kompaktes Funkmodul liefert die HF.
        Favorit: **NiceRF DMR858** (5/1 W, DMR Tier II + FM, AMBE++ im Modul, UART-Steuerung, Ton analog über
        USB-Soundkarte, ein Band je Modul). Verworfen: FM-Gerät + MMDVM (kein DMR-Relais, Zeitschlitz),
        RTL-Stick-Mitlesen (zu fummelig). Ausweg: TYT MD-9600 mit RadioFoundry. Vor Kauf/Bau Tischtest mit einem
        UHF-Modul – **Knackpunkt: meldet das Modul die Sprecher-ID oder nur die Sprechgruppe?**
        Analyse und Testliste: `docs/digifunk/DIGIFUNK_IDEEN_ANALYSE.md`, Abschnitt 22.

Ohne Nummer (Aufgabe Nutzer): eigene Kachel-Symbole als `carendmr/digifunk/icons/<name>.png` (ersetzt SVG).

Leitlinie: Barrierefreiheit, Update aus dem Menü und Bedienung ohne Codeplug sind der Vorsprung – immer mitdenken.

## Zurückgestellt (nur auf ausdrückliche Nachfrage)

Vom Nutzer auf später verschoben – bei „offene Punkte“ nicht aufzählen, nur die Anzahl nennen (CLAUDE.md).

- [ ] **Doppelklick, Tastenkombinationen, Abläufe/Workflows** (12.12.: noch kein Bedarf; Idee 21).
- [ ] **Desktop-Symbol fragt nach** (06.12., 0.2.1.254): „Execute / Execute in Terminal / Open / Cancel“;
      „Execute“ startet. Kommt von `pcmanfm-pi`, auch ohne Ausführbar-Recht. Weg vielleicht `quick_exec`
      (libfm) – gilt aber für alle Dateien; am Pi erst prüfen, ob es die Einstellung gibt.
- [ ] **YSF VW-Empfang (Vollrate, IMBE)** (12.12.): VW-Rahmen werden erkannt und angesagt, aber nicht abgespielt –
      MD380-Codec kann nur AMBE+2 (DN). Bräuchte eigenen IMBE-Decoder (Herkunft/Lizenz prüfen). Aufnehmen, wenn VW
      im Betrieb tatsächlich auftaucht (Ansage beim Empfang). Details `docs/kern/YSF.md`.
