# DigiFunk – Funkgerät für Sehende auf dem Raspberry Pi 5 (Grundkonzept, Stand 04.12.2026)

Grundlage ist die CarenDMR-Box (`docs/box/CARENDMR_BOX_KONZEPT.md`). DigiFunk nutzt
denselben Funk-Kern, ist aber für **sehende** Nutzer gebaut: Bildschirm mit Touch,
Tastatur und ein kleines Bedienfeld mit Tasten und Drück-Drehregler.

Umsetzung erst nach „jetzt umsetzen“. Bis dahin werden hier Wünsche und
Entscheidungen gesammelt.

## Abgrenzung zur CarenDMR-Box

| | CarenDMR-Box | DigiFunk |
|---|---|---|
| Zielgruppe | Caren (blind) | Sehende |
| Rechner | Pi 4B, 1 GB | **Pi 5, 8 GB** |
| Betriebssystem | Pi OS Lite 64 Bit, ohne Desktop | **Pi OS 64 Bit mit Desktop** |
| Bedienung | 12 Tasten + Ansagen | **Touch + Tastatur + Bedienfeld** |
| Anzeige | keine (Monitor nur Betreuer-Hilfe) | **Bildschirm ist Hauptbedienung** |
| Ansagen | Pflicht | optional (abschaltbar) |
| Gerätename | `carendmr-box` | `digifunk` |

Die Box bleibt unverändert und geschlossen (Entscheidung 03./04.12.2026).

## Entschieden (bisher)

- Name **DigiFunk**, Gerätename im Netz `digifunk` (04.12.2026).
- **Raspberry Pi 5 mit 8 GB RAM** (vorhanden). Ältere Empfehlung „4 GB reichen“
  (`docs/kern/NOTIZEN.md`) ist damit erledigt – 8 GB geben Luft für Oberfläche,
  Aufnahmen und mehrere Netze gleichzeitig.
- **Raspberry Pi OS 64 Bit mit Desktop.**
- Anmeldename im FM-Funknetz: **CarenFM** wie alle eigenen Varianten.
- Funk-Kern wird **gemeinsam genutzt (Abhängigkeit statt Kopie)**.
- **Monitor: Elecrow 7" Display-C** (bestätigt 04.12.2026).
- **Repo: vorerst im CarenDMR-Repo** (04.12.2026), Paket `carendmr/digifunk/`,
  Start `python main.py --digifunk`. Kern erst später als Paket herauslösen.

## Nichts kaputt machen – Trennung Box / DigiFunk (verbindlich)

- **Ein Repo, ein Zweig `main`.** Kein eigenes DigiFunk-Repo, keine Sonderzweige
  außer dem kurzen Arbeitszweig der Sitzung (Regeln in `CLAUDE.md`, „Git“).
- **Carens Box ist geschützt:** Sie holt Updates nur von `box-stabil`; dorthin
  kommt ein Stand erst nach Pi-Test und `tools/box_freigeben.py`. DigiFunk-Arbeit
  in `main` erreicht Carens Box also nie von allein.
- **Eigener Code-Bereich:** DigiFunk-Code nur in `carendmr/digifunk/`,
  Tests `tests/test_digifunk_*.py`. Box-Dateien (`carendmr/box/`) werden für
  DigiFunk **nicht geändert**; braucht DigiFunk etwas daraus, wird es nur benutzt
  (importiert). Muss doch etwas Gemeinsames angepasst werden: eigener Schritt,
  alle Tests (auch Box) grün, im CHANGELOG ausdrücklich „betrifft auch die Box“.
- **Gemeinsame Versionsnummern** 0.2.1.x wie bisher, CHANGELOG-Einträge mit
  „DigiFunk –“ am Anfang.
- **Der Pi 5 holt nur** (`git pull`), schreibt nie nach GitHub. Keine Box-Dienste,
  kein Box-Update, kein Box-Hotspot auf dem Pi 5.
- **Eine DMR-ID nie auf zwei Geräten gleichzeitig verbinden**, bis eine eigene
  Hotspot-Kennung (Suffix) gebaut ist (siehe Einrichtungsanleitung).

## Hardware

| Teil | Stand | Hinweis |
|---|---|---|
| Raspberry Pi 5, 8 GB | vorhanden, Desktop läuft, Updates installiert (04.12.) | Aktivkühler nötig; Einrichtung `docs/digifunk/software/DIGIFUNK_PI_EINRICHTUNG.md` |
| Netzteil 5 V / 5 A USB-C | nötig (04.12.: mit schwächerem Netzteil flackerte das Display) | mit 3-A-Netzteil liefert der Pi 5 nur wenig Strom an USB – Display und Soundkarte hängen dort |
| Monitor | vorhanden, läuft am Pi 5 (04.12.) | **Elecrow 7" Display-C** (1024×600, HDMI + Touch über USB) |
| Micro-HDMI-Kabel/-Adapter | prüfen | Pi 5 hat zwei Micro-HDMI-Buchsen |
| Ton | Vorschlag 04.12.: UGREEN-USB-Soundkarte, Kapsel an Rot, PAM8302 + Lautsprecher an Grün | Der Pi 5 hat **keine 3,5-mm-Klinke**. Wege: USB-Soundkarte/USB-Headset (einfachster Start) oder I2S wie in der Box (MAX98357A + INMP441) |
| Tastatur | USB oder Funk-Tastatur | jede Standard-Tastatur |
| Bedienfeld | aus Box/Mosebox-Teilen | wenige Tasten + Drück-Drehregler, siehe unten |
| Ein/Aus | Pi 5 hat eigenen Taster + Anschluss J2 | externer Ein/Aus-Taster ohne GPIO möglich |
| Gehäuse | zuletzt (Entscheidung 04.12.) | senkrechte Front wie ein Funkgerät (siehe Gehäuse-Entwurf); Maße erst am fertigen Tischaufbau messen |

Strom des Displays am Gerät messen, nicht schätzen.

## Bedienkonzept

### Grundsatz: drei Eingabewege, eine Bedienlogik

Touch, Tastatur und Bedienfeld lösen **dieselben Aktionen** aus. Keine Funktion
gibt es nur auf einem Weg (Ausnahme: Texteingabe, z. B. WLAN-Kennwort, geht per
Tastatur oder Bildschirmtastatur).

```text
Touch (Qt)          ─┐
Tastatur (Qt)        ├─► Aktionen (z. B. „TG wählen“, „lauter“, „PTT“) ─► OperatingController
Bedienfeld (GPIO)   ─┘
```

Technisch: Das Bedienfeld wird im Programm in **Tastatur-Ereignisse** übersetzt
(Drehen = nächstes/vorheriges Element, Drücken = Enter, lang Drücken = zurück).
Damit funktioniert alles, was per Tastatur geht, automatisch auch mit dem
Drehregler – nur ein Bedienmodell zu pflegen und zu testen.

### Bedienfeld (Vorschlag – „nur ein paar Tasten und der Drück-Drehregler“)

| Element | kurz | lang | Drehen |
|---|---|---|---|
| **Drück-Drehregler** | Auswahl bestätigen | zurück / Hauptansicht | in Listen blättern bzw. markierten Wert ändern (Lautstärke, TG) |

Gebaut 0.2.1.226: Hauptansicht – Drehen markiert Favorit, kurz verbindet (ohne Markierung: Menü),
lang = Menü; im Menü kurz = auswählen, **Doppelklick = eine Ebene zurück, lang = ganz zurück in die Hauptansicht** (Nutzer 06.12.2026).
| **PTT** | senden, solange gedrückt | – | – |
| **Taste 1 – Lautstärke** | Drehregler stellt Lautstärke (bis Loslassen/Zeitablauf) | stumm | – |
| **Taste 2 – Talkgroup** | Drehregler blättert Favoriten | Nummer eingeben (Bildschirm-Ziffernfeld) | – |
| **Taste 3 – Netz** | DMR / FM / später YSF wechseln | – | – |
| **Taste 4 – Menü** | Menü (Einstellungen, Kontakte, Aufnahmen) | Herunterfahren mit Rückfrage | – |

Zusammen: 1 Drehregler + PTT + 4 Tasten = 4 + 1 + 3 (Encoder: Takt, Richtung,
Taster) = **8 GPIO**. Reicht ohne Portexpander, auch mit I2S-Ton.

Den gleichen Drück-Drehregler wie bei der Mosebox verwenden: **bestätigt 04.12.2026** –
Drehgeber-Modul mit den Anschlüssen GND, +, SW, DT, CLK (+ an **3,3 V**, nicht 5 V).
Belegt 3 GPIO (CLK = Takt, DT = Richtung, SW = Taster gegen GND). Welche GPIO und
welche Bibliothek bei der Mosebox benutzt wurden, ist noch nicht bekannt – die
Pin-Zuordnung für DigiFunk wird beim Schritt „Bedienfeld“ festgelegt.

### Gehäuse-Entwurf „wie ein echtes Funkgerät“ (Wunsch 04.12.2026, erster Wurf)

Skizze des Nutzers (Vorbild: Bedienfront eines Kurzwellen-Stationsgeräts),
Frontplatte im Querformat:

```text
┌───────────────────────────────────────────────────────────────┐
│ [ ]  ┌──────────────────────┐  [ ]   o  o    [ ]                │
│ [ ]  │                      │  [ ]  ╭─────╮  [ ]                │
│ [ ]  │  Display (Touch)     │  [ ]  │  ◯  │  [ ]                │
│ (Mic)└──────────────────────┘       ╰─────╯                     │
└───────────────────────────────────────────────────────────────┘
 links: Tastenreihe +       rechts: 6 Schalter (3 links, 3 rechts
 Mikrofonanschluss          vom Regler), 2 kleine runde Elemente oben,
 (nicht gezeichnet)         1 großer Drück-Drehregler in der Mitte
```

- Display: Elecrow 7" (1024×600, Touch), links davon eine weitere Tastenreihe
  und der Mikrofonanschluss.
- Rechts: 6 Schalter, dazwischen der große Drück-Drehregler (Modul GND, +, SW, DT, CLK
  mit großem Knopf als „Frequenzknopf“).
- GPIO-Bilanz grob: 6 Schalter + linke Reihe (Anzahl offen) + Drehregler 3 + PTT 1
  → bei 3 Tasten links 13 GPIO; Pi 5 hat 26 nutzbare, auch mit I2S-Ton (4) ohne
  Portexpander machbar.
- Ersetzt den Vorschlag „4 Tasten + PTT“ oben, sobald entschieden.

Antworten des Nutzers (04.12.2026):

1. Die zwei runden Elemente oben rechts sind **LEDs: Senden und Empfang**.
2. Links: **2 Schalter, Kopfhörerbuchse, Mikrofonbuchse** (Wortlaut „Mikrofonschalter“ –
   als Buchse verstanden, noch bestätigen).
3. Mikrofon: **altes Handmikrofon mit PTT-Taste von einem Retevis RT95**. Laut
   Digirig-Forum RJ45-Stecker; Belegung **vor dem Verdrahten im RT95-Handbuch
   prüfen** (Abschnitt „MIC Connector Diagram“), nicht raten. Ton → Mikrofoneingang
   der USB-Soundkarte, PTT-Leitung → GPIO. Ob das Mikrofon weitere Tasten (z. B.
   hoch/runter) und eine Versorgungsspannung braucht: im Handbuch prüfen.
4. Aufstellung: **senkrechte Front** wie ein Funkgerät (Klappbügel/Füße vorsehen).
5. Drucker: **Bambu Lab H2S**, Bauraum 340 × 320 × 340 mm → Front (~30 cm) passt
   in einem Stück. Vorher Prüfschablone (Lochbild, Display-Ausschnitt) drucken.

GPIO-Bilanz damit: 6 + 2 Schalter + Drehregler 3 + PTT 1 + 2 LEDs = **14 GPIO**
(Pi 5: 26 nutzbar) – ohne Portexpander, auch mit I2S. Kopfhörer und Mikrofon über
die USB-Soundkarte.

Noch offen: Maße der Teile am Gerät messen.

### Gehäuse-Entwurf 2 – Frontblende (Skizze 06.12.2026, ersetzt Entwurf 1 bei der Front)

```text
┌────────────────────────────────────────────────────────────────────┐
│ [S]  ┌────────────────────────┐  ·   ╭───────╮    [ ][ ]            │
│ [S]  │                        │      │   ◯   │    [ ][ ]            │
│ (K)  │   Display 7" (Touch)   │  =   ╰───────╯    [ ][ ]            │
│      │                        │     ║║║║║║║║║     [ ][ ]            │
│ [RJ] └────────────────────────┘     Lautspr.                       │
└────────────────────────────────────────────────────────────────────┘
 links: 2 Schalter, Kopfhörer      rechts: großer Drück-Drehregler mit
 3,5 mm (K), RJ45 Mikrofon         eigenem gedruckten Knopf, darunter
                                   Lautsprechergitter, daneben 2 × 4 = 8 Tasten
```

- Links von oben: 2 Schalter (Bauart wie bisher), Klinkenbuchse 3,5 mm für Kopfhörer,
  unten RJ45 für das Handmikrofon (RT95, bleibt Ziel).
- Rechts: Drück-Drehregler oben mit **selbst gedrucktem, größerem Knopf** (Original zu klein);
  darunter Lautsprechergitter; rechts daneben **8 Tasten in 2 Spalten zu je 4** (statt 6).
- Tastenbeschriftung mit Symbolen (z. B. ◀ ▶ Blättern, + − Lautstärke, ● Aufnahme) –
  Belegung wird separat beschlossen; sie muss zur Vorgabe in `digifunk/bindings.py` passen.
- Links zusätzlich (fehlt in der Skizze): **Ein/Aus-Taster vorne**, über Pi-5-Anschluss J2 (kein GPIO).
- Die zwei kleinen Zeichen in der Skizze sind nichts: dort stecken hinter der Blende rechts am
  Display oben HDMI, darunter USB (Touch, zurück zum Pi) – **Platz hinter der Blende**. Deshalb sitzt
  der Drehregler höhenmäßig zwischen beiden Steckern und etwas weiter rechts.
- **Alle Bedienelemente nur in der Front**, oben auf dem Gehäuse nichts. PTT oben entfällt.
  PTT: Bildschirm, eine Fronttaste (belegt), später RJ45-Mikrofon oder eine **Klinkenbuchse hinten**
  für einen externen Taster (Art noch offen) – GPIO4 (bisher PTT oben) dafür frei.
- **Tasten bündig, nicht aufgesetzt:** Kappe schließt in Ruhe bündig mit der Front ab und taucht beim
  Drücken ca. 3,5 mm ins Gehäuse (Gateron-Schalter, Hub am Teil messen). Tasten eng beieinander.
- **Ton wie im Tischaufbau:** USB-Soundkarte → PAM8302 → kleiner Lautsprecher (nicht I2S wie die Box);
  Treiberabhängigkeit bewusst in Kauf genommen. Mikrofon ebenfalls an der Soundkarte.
- **Kopfhörer schaltet Lautsprecher ab:** Einbau-Klinkenbuchse mit Schaltkontakt zwischen Soundkarte
  und PAM8302-Eingang (rein in Hardware, keine Software).
- **LEDs bleiben** (06.12.): grün = RX, rot = TX (GPIO12/16), in der Front **oberhalb des Drehreglers**;
  Platz hinter der Blende neben HDMI/USB-Stecker prüfen.
- **Beschriftung weiß, bündig eingedruckt** (Mehrfarbdruck wie die Plättchen 1–12, aber ohne
  aufgesetzte Plättchen, ohne Blindenschrift):
  - Tasten: Symbole bündig in der eigenen Kappe (Symbole noch festlegen).
  - Front neben fremden Teilen: z. B. MIC (RJ45), PHONES (Klinke), ON/OFF, RX/TX an den LEDs.
  - Unter dem Display ein Schriftzug, z. B. „DigiFunk“ oder „DigiFunk · DK7EE“ – Wortlaut noch
    festlegen. Soll insgesamt hübsch aussehen.
  - **Entschieden 06.12.:** Schrift schlicht und technisch; Beschriftungen **englisch** (MIC, PHONES,
    ON/OFF, RX, TX). Symbole der 10 Tasten (8 rechts, 2 links) noch festlegen – sie stehen auf den Kappen.
  - Offen (06.12.): Braucht es FAV-Tasten an der Front? Die FAV-Knöpfe stehen in der Hauptansicht schon
    auf dem Touchscreen. Belegung der 10 Tasten erst nach der Besprechung der Gesamtdarstellung.
  - Druck mit der Sichtseite nach unten auf der Platte (glatte Front, Schrift in den ersten Lagen);
    Mindestgröße der Schrift mit der Prüfschablone testen.
- GPIO: 10 Tasten (bisher 8) → 2 mehr, freie GPIO z. B. 26, 19/20 (Pin-Bild prüfen); PTT hinten = GPIO4.
- Maße: alle Teile am Tischaufbau messen (Display-Rahmen und Sichtfeld, Schalter, Buchsen,
  Drehgeber-Achse, Lautsprecher); vorher Prüfschablone drucken.
- **Bilder ablegen:** Skizzen und Fotos des Nutzers zum Gehäuse kommen als Datei nach
  `hardware/digifunk/` (Name mit Datum). Abgelegt: `frontblende_skizze_2026-12-06.jpg`,
  `display_masse_skizze_2026-12-07.jpg`, `display_anschluesse_2026-12-07.jpg`,
  `lautsprecher_*_2026-12-07.jpg`, `rj45_*_2026-12-07.jpg`
  (Handskizze zu Entwurf 2, am 07.12. erneut geschickt) und
  `display_elecrow_rueckseite_2026-12-07.jpg` (Rückseite Rev3.3, Anschlüsse).
  Foto der fertigen Front mit Tastenfeld: `frontblende_foto_tasten_2026-12-12.jpg` (Vorlage für das
  Tastenbild im DigiFunk Studio).
- **Display-Maße, gemessen vom Nutzer 07.12.** (Skizze `display_masse_skizze_2026-12-07.jpg`;
  Elecrow hat keine Maßzeichnung, Handbuch nennt nur 165 × 133 mm):
  - Glas 165 × 100 mm; Platine 117 mm hoch, 2,8 mm dick; Glas + Platine 9 mm dick.
  - 4 Laschen (oben 2, unten 2), Laschenende bis Laschenende 124 mm, Loch Ø 2,8 mm.
  - Lochabstand waagrecht: Innenkante–Innenkante 153,8 mm → **Mitte–Mitte 156,6 mm** (gerechnet).
  - Lochabstand senkrecht: Außenkante–Außenkante 117,8 mm → **Mitte–Mitte 115,0 mm** (gerechnet,
    passt zur Notiz „115“ auf der Skizze).
  - Schwarzer Rand auf dem Glas (von vorn, Gebrauchslage): links 4, rechts 7, oben 4, unten 9 mm →
    **Sichtbereich 154 × 87 mm** (gerechnet; passt zu üblichen 7"-Panels mit ca. 154,2 × 85,9 mm
    aktiver Fläche). Ausschnitt in der Blende nicht mittig zum Glas.
  - **Anschlüsse** (Foto `display_anschluesse_2026-12-07.jpg`): auf der Platinen-Rückseite an der
    rechten Schmalseite (von vorn gesehen), Stecker zeigen **seitlich nach rechts** ins Gehäuse.
    Von der oberen Ecke (Laschenloch) abwärts: HDMI (normale Größe, Pi 5 braucht Micro-HDMI→HDMI),
    Micro-USB „Touch“, Micro-USB „Touch“ (Strom), Schiebeschalter „Backlight“ (einmal auf ON).
    Lage aus dem Foto geschätzt (±2 mm, vor dem Gehäuse mit dem Messschieber prüfen), Mitte ab
    Mitte oberes Laschenloch: HDMI ca. 16, USB ca. 34 und 48, Schalter ca. 58 mm.
  - Folge für die Front: rechts neben dem Display Platz für HDMI-Stecker + Kabelbogen (ca. 40–50 mm)
    und Micro-USB lassen; Drehgeber/LEDs/Tasten dürfen dort hinten nicht im Weg sein. Winkel-
    stecker oder flaches HDMI-Kabel (FPC) prüfen.
  - **Glas sitzt mittig zu den 4 Löchern** (Nutzer 07.12.). Noch offen: Länge HDMI-Stecker.
- **Lautsprecher, gemessen vom Nutzer 07.12.** (Fotos `lautsprecher_*_2026-12-07.jpg`):
  - 69,5 × 31 mm, 17,8 mm tief; Membran oval, sitzt vorn auf einer flachen Platte (Flansch).
  - 4 Löcher Ø 3,8 mm. Außenkante–Außenkante: Längsseite 62,3 mm, Schmalseite 27,8 mm (bestätigt).
    → **Mitte–Mitte 58,5 × 24,0 mm** (gerechnet; „Innenkante“ ist ausgeschlossen, das ergäbe mehr
    als die Breite von 31 mm).
  - Hinten ist das Gehäuse an den 4 Löchern ausgespart („Nase“): Schrauben gehen von hinten durch
    den Flansch in Dome an der Frontblende, Membran zeigt aufs Lochgitter. Kabel unten hinten.
  - Membran-Oval 39 × 27 mm, mittig zum Lautsprecher; vordere Platte (Flansch) 2,5 mm dick.
    → Lochgitter in der Front auf das Oval 39 × 27 mm legen.
- **RJ45-Buchse Mikrofon, gemessen vom Nutzer 07.12.** (Fotos `rj45_*_2026-12-07.jpg`): fertige
  Platine mit Stiftleiste 1–8 + SH (Schirm).
  - Platine 34,2 breit × 27 tief × 1,5 mm; 4 Löcher Ø 3 mm.
  - Lochabstand Breite Außenkante–Außenkante 31 → **Mitte–Mitte 28 mm** (Innenkante unmöglich: 34 > 34,2).
  - Lochabstand Tiefe „Rand zu Rand“ 14; vordere Platinenkante bis Lochrand 3,5 → erstes Loch Mitte
    5,0 mm hinter der Vorderkante. Außenkante bestätigt (07.12.) → **Mitte–Mitte 11 mm**, zweites
    Loch Mitte 16,0 mm hinter der Vorderkante.
  - Buchsengehäuse 16 breit × 13 hoch, steht oben auf der Platine; Tiefe inkl. Dupont-Stecker 40 mm ab
    Vorderkante. Rastnase unten (zur Platine hin).
  - Einbau: Platine **waagrecht** hinter der Front (Buchse zeigt nach vorn) → Konsole/Steg an der
    Frontblende mit 4 Domen, Schrauben senkrecht; Ausschnitt in der Front 16 × 13 mm + Spiel.
- **Tasten, LEDs, Drehgeber:** dieselben Teile wie die Labor-Tastenplatte (bestätigt 07.12.), Maße aus
  `hardware/labor/cad/README.md`: Gateron-Ausschnitt 14,0, Tasche 15,5 → 1,5 stark (Klipse);
  LED 5 mm in Ø 5,2 (Bund Ø 5,8); Drehgeber EC11, Hals M7 in Ø 7,5, Tasche 20 × 20 → 1,5 stark.
- **Weitere Teile (Nutzer 07.12.):**
  - Kopfhörer-Klinkenbuchse (mit Schaltkontakt): Loch **Ø 7 mm**.
  - Ein/Aus (an Pi-5-J2): **ein Gateron wie die anderen Tasten** (Taster, Nutzer 07.12. nach 0.2.1.304;
    der Gedanke an einen Kippschalter ist verworfen) → **11 Gateron**, das Loch Ø 12 entfällt.
  - Die 2 Schalter links sind **Gateron wie rechts**, versenkt und bündig mit der Blende → 10 Gateron.
  - Drehgeber rechts mit **selbst gedrucktem Knopf Ø 35 mm**.
  - Alle Gateron-Kappen mit Symbol **weiß, bündig eingedruckt**.
  - Noch offen: Gewindelänge von Klinke und Taster (bestimmt die Wandstärke an diesen Stellen).
- **Prüfschablonen (0.2.1.304):** `hardware/digifunk/cad/` – Display-Rahmen, Teile-Platte, Tastenträger, 2 Kappen.
  Die Teile-Platte ist nur eine Sammlung der Sitze zum Prüfen (kompakt angeordnet), nicht die Anordnung der
  Front. Die Löcher Ø 12 darauf sind seit der Entscheidung Ein/Aus = Gateron überflüssig.
- **Ansichtsmodell (07.12.):** `hardware/digifunk/cad/gehaeuse_vorschau.py` → `vorschau_gehaeuse_*.png`.
  Blende 318 × 140 (passt quer auf die H2S, 340), Tiefe 120 angenommen; links Ein/Aus, 2 Tasten, PHONES, MIC;
  Display; rechts RX/TX, Drehknopf Ø 35, Lautsprechergitter, 2 × 4 Tasten; Schriftzug „DigiFunk · DK7EE“.
  **Wünsche 08.12.:** Füße **und** Bügel; Tiefe misst der Nutzer am Tischaufbau; rechte Tasten bis unten
  auffüllen (6 Reihen, Raster 19,5), ggf. 3. Spalte. Vorschau beider Varianten: 2 × 6 = 12 Tasten
  (`vorschau_gehaeuse_*.png`) und 3 × 6 = 18 Tasten (`*_3spalten.png`, Drehknopf/Lautsprecher 10 mm nach links).
  GPIO-Bilanz (Ein/Aus an J2 ohne GPIO): 2 Spalten = 2 + 12 Tasten + Drehgeber 3 + LEDs 2 + PTT hinten 1 = **20**
  von 26; 3 Spalten = **26 von 26** (auch I2C/UART-Pins belegt) → dann Portexpander MCP23017 einplanen.
  Offen: Spaltenzahl, Tastensymbole, Wortlaut, Gehäusetiefe.
  **Überlegung 08.12.:** größerer Lautsprecher, evtl. direkt an der Soundkarte. Einschätzung: Der Kopfhörerausgang
  einer USB-Soundkarte ist für Kopfhörer gedacht (wenig Leistung, Wert für die UGREEN nicht geprüft) → direkt am
  Lautsprecher leise; Empfehlung: PAM8302 behalten, nur den Lautsprecher größer. Platz unter dem Drehknopf bei
  2 Spalten ca. 65 × 55 mm (z. B. rund Ø 50), bei 3 Spalten nur ca. 45 breit. Modell noch offen.
  **Idee 08.12.:** großer Lautsprecher **im Gehäuse hinter dem Display, links**, strahlt **nach unten** ab
  (Gitter im Boden). Folgen: Lautsprechergitter vorn entfällt → Platz für 3. Tastenspalte ohne Verschieben;
  Füße (14 mm) lassen Abstand zum Tisch; der Bügel darf dort nicht unter dem Gitter liegen (zwei
  Seitenwinkel statt durchgehender Bodenplatte oder Ausschnitt); eigene geschlossene Kammer für den
  Lautsprecher; Pi 5 mit Lüfter nicht in dieselbe Kammer. PAM8302 bleibt. Modell und Gehäusetiefe offen.
  Hinweis Nutzer 08.12.: FT-991A und FTDX10 strahlen nach **oben** ab, Lautsprecher ohne eigene Kammer direkt
  unter den Deckel geschraubt → eigene Kammer ist kein Muss (Gehäuse wirkt als Kammer). Offen: oben oder unten
  (oben: Gitter im Deckel, Regal über dem Gerät dämpft; unten: Füße als Abstand, Bügel nicht unter dem Gitter).
  **Entschieden 08.12.:** vorerst der **kleine Lautsprecher**, eingebaut **hinter dem Display, Ausgabe nach oben**
  (Gitter im Deckel). Vorn kein Lautsprechergitter mehr → Tasten neu verteilt (Vorschau 08.12.).
- **Platz für die Display-Stecker (Nutzer 08.12.):** HDMI ragt 25 mm, USB 30 mm zur Seite; HDMI 23 mm, USB 11 mm
  breit; Oberseite beider Stecker 6 mm hinter der Glasplatte. Glas und Platine sind dort bündig (Nutzer 08.12.) → hinter der
  Blende rechts neben dem Display bis ca. 30 mm (X ≈ 229 bei Glas ab X 34) in Höhe der Stecker nichts Tiefes.
  Vorschau: 2 Spalten – Drehknopf rechts neben den Steckern (245/80); 3 Spalten – Drehknopf unter den Steckern
  (228/58), LEDs oben über HDMI. **Nur Touch-USB** (Nutzer 08.12.), die zweite Micro-USB bleibt frei.
- **Viele Tasten (Wunsch 08.12.):** 3 Spalten oder **L um den Drehknopf** (`vorschau_gehaeuse_*_L.png`): rechts 2 × 6,
  unter dem Knopf 3 × 3 → 21 Tasten rechts + 2 links = 23 Tasten. Drehknopf 245/98 außerhalb der Stecker.
  GPIO reichen dann nicht → **Portexpander MCP23017** (16 Eingänge je Baustein, I2C, Interrupt-Pin) für die Tasten,
  Drehgeber/LEDs/PTT direkt am Pi. Grund: Tasten sollen später Funktionen **und ganze Abläufe** auslösen
  (Beispiel Nutzer: „aktuelles Rufzeichen in die Freundesliste, beobachten, melden wenn online“), siehe
  „Frei belegbare Tasten“ und `docs/offene-punkte-digifunk.md` Idee 21. **Entschieden 08.12.: L** (3 Spalten verworfen).
- **Portexpander vorhanden (Nutzer 08.12.):** ca. 6 × Platine „MCP23017“ (CJMCU-Bauart, Chip MCP23017 E/SS = I2C;
  Beschriftung auch für MCP23S17/SPI: NC/SO, NC/CS). Fotos `mcp23017_*_2026-12-08.jpg`. Regeln wie `docs/kern/NOTIZEN.md`:
  VCC 3,3 V, RESET an 3,3 V, GPA7/GPB7 nicht als Eingang → **14 Tasten je Baustein**. Bei 23 Tasten → **2 Bausteine**
  (28 Eingänge, 5 Reserve), Adressen 0x20 (A0–A2 an GND) und 0x21 (A0 an 3,3 V), gemeinsam an SDA/SCL
  (GPIO2/3, Pin 3/5). Tasten gegen GND, interne Pull-ups des Chips. INTA/INTB gespiegelt (MIRROR) → 1 Interrupt-GPIO
  je Baustein. GPIO gesamt: I2C 2 + INT 2 + Drehgeber 3 + LEDs 2 + PTT 1 = 10. Widerstandsnetz „103“ auf der Platine:
  ändert nichts, A0–A2/RESET werden fest verdrahtet (Verdrahtungsplan Abschnitt 3).
  - **Verdrahtungsplan (09.12.):** `docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md` – Pi-Stiftleiste, E1/E2, Taste für Taste.
  - Von vorn gesehen sitzen HDMI und die zwei Micro-USB (Touch, Power) oben rechts.
- Stil-Vorbild (07.12.): Mobilfunkgerät mit Display links, Tasten/Regler/Lautsprecher rechts,
  Klappbügel – nur die Form, keine fremden Logos oder Namen.

### Frei belegbare Tasten (Wunsch 04.12.2026, **entschieden 04.12.**)

Statt fester Belegung: ein **Katalog von Funktionen**, die man frei auf die Tasten
legt. Änderbar **im Menü am Gerät** und über eine **Web-Verwaltung**; beide
schreiben dieselbe Datei.

- **Funktionskatalog** (Beispiele): Lautstärke, lauter, leiser, stumm,
  Talkgroup blättern, Favorit 1–n wählen, TG-Nummer eingeben, Netz wechseln,
  Wer war das?, Info, Menü, Zurück, Aufnahme, keine Funktion.
- **Kurz und lang** je Taste getrennt belegbar → 8 Tasten = 16 Plätze.
- **Abläufe (Wunsch 08.12.2026):** eine Taste löst eine Folge von Funktionen aus, z. B. „aktuelles Rufzeichen →
  Funkfreunde → Ausguck/Beobachten → Meldung, wenn online“. Noch zu bauen (Idee 21).
- **Fest, nicht belegbar** (gegen Aussperren): PTT am Mikrofon, Drehregler
  (Drehen = blättern, Drücken = bestätigen, lang = Menü/zurück). So bleibt das Menü
  immer erreichbar, auch bei verstellter Belegung.
- **Einstellen am Gerät:** Menü „Tasten belegen“ → gewünschte Taste drücken
  (Lernmodus) → Funktion mit dem Drehregler wählen. „Werkseinstellung“ setzt zurück.
- **Speicherort:** eine Datei im Datenordner (z. B. `digifunk_tasten.json`), mit
  Vorgabebelegung; unbekannte Einträge beim Laden ignorieren, nicht abstürzen.
- **Web-Verwaltung:** Muster der Box übernehmen (`carendmr/box/web/`: Anmeldung,
  CSRF, nur Heimnetz), aber eigener Code in `carendmr/digifunk/` – Box-Code nicht
  ändern. **Entscheidung 04.12.:** Alles am Gerät (Menü) ist Stufe 1 und Pflicht;
  Web-Verwaltung erst Stufe 2 oder später – beim Bau aber schon vorsehen
  (Belegung in eigener Datei mit Lade-/Speicher-Funktionen ohne Qt).
- Gleicher Mechanismus später auch für Tastatur-Kürzel möglich.


### Tastatur

| Taste | Aktion |
|---|---|
| Leertaste (halten) | PTT |
| Pfeil hoch/runter | Favoriten blättern |
| Enter | Auswahl bestätigen / verbinden |
| Esc | zurück |
| F1–F4 | FAV 1–4 |
| + / − | lauter / leiser |
| Ziffern + Enter | Talkgroup direkt eingeben |
| N | Netz wechseln |
| M | Menü |
| Tab | nächstes Bedienelement |

PTT auf der Leertaste nur, solange kein Textfeld den Fokus hat. Belegung in einer
Konfigurationsdatei änderbar.

### Touch

Große Schaltflächen (mind. ca. 10 mm, auf 7" also ca. 60 px), keine Wischgesten
als einziger Weg. PTT auf dem Bildschirm als große Fläche (halten), zusätzlich
„PTT einrasten“ abschaltbar.

## Bildschirm (Hauptansicht, 1024×600)

**Verbindliche Bildschirmgröße (Festlegung Axel 16.12.2026, 0.2.1.379):** Jede DigiFunk-Maske passt in
**1024 × 600 Pixel** (Konstanten `SCREEN_WIDTH`/`SCREEN_HEIGHT` in `carendmr/digifunk/style.py`). Listen
scrollen, Knopfreihen bleiben fest sichtbar; nichts darf nach unten aus dem Bild rutschen. Geprüft für alle
Menüseiten, Einstellungen, QSO-Modus und Rundenansicht in `tests/test_digifunk_bildschirmgroesse_021379.py`
(neue Seiten dort ergänzen).

Baut auf der Box-Statusanzeige (0.2.1.204/205) auf, nur interaktiv:

```text
┌──────────────────────────────────────────────────────────────┐
│ DMR ● verbunden  master2      WLAN ▂▄▆  10:42   [Menü]         │
├──────────────────────────────────────────────────────────────┤
│  TG 262  Deutschland            TS2 · Gruppe                    │
│  [1: 91 World] [2: 9990 Papagei] [3: 262 DL] [4: 2623 NI/HB]    │
├──────────────────────────────────────────────────────────────┤
│  ▶ DL1ABC  Hans · Augsburg · Germany          0:37              │  grünes Band
├──────────────────────────────────────────────────────────────┤
│  Zuletzt gehört: DK7EE Axel (vor 3 Min.) · DO1XYZ …             │
│  Lautstärke ▮▮▮▮▮▯▯▯  AGC   STUMM                     [  PTT  ] │
└──────────────────────────────────────────────────────────────┘
```

Weitere Seiten über Menü: Favoriten, Kontakte, Netz-Einstellungen, Audio,
Aufnahmen, System (Update, Sicherung, Herunterfahren).

## Software

### Oberfläche

Empfehlung: **Qt (PySide6) im Vollbild**, gestartet automatisch nach der Anmeldung
am Desktop (Kiosk-artig, Desktop bleibt für Wartung erreichbar). Gründe:

- PySide6 ist im Projekt schon vorhanden (Hauptfenster, Easy) – Fokus-,
  Tastatur- und Touch-Handling von Qt nutzen, statt es im Framebuffer selbst zu bauen.
- 8 GB RAM und Desktop-OS → der Speicherengpass der Box (1 GB) gibt es hier nicht.
- Framebuffer-Anzeige der Box (`carendmr/box/display/`) bleibt der Box vorbehalten.

Alternative (nicht empfohlen): Web-Oberfläche im Chromium-Kiosk – Drehregler und
PTT wären dann umständlicher anzubinden.

### Oberfläche aus einem Guss (Wunsch 06.12.2026)

Übersicht aller Seiten (Bildschirmfotos, 0.2.1.254): nur das Kachelmenü hat Symbole und Farben,
Hauptansicht, Unterseiten und Dialoge sind graue Knopfraster.

- **Entschieden 06.12.:** Jede Unterseite übernimmt **Farbe und Symbol ihrer Kachel** (Kopfzeile),
  das Menü ist die Vorlage; der goldene Fokusrahmen bleibt überall.
- **Entschieden 06.12. (freie Hand für Claude), umgesetzt 0.2.1.255:** alle Seiten moderner und farbiger, mit kleinen
  Symbolen im Stil der Kachel-Symbole; eigene Warnfarbe für Herunterfahren/Neustart/Löschen;
  Ein/Aus als Schalter statt blauem Knopf (Blau hieß bisher „markiert“ und „ein“); Hinweistexte
  größer; Hauptansicht, Unterseiten und Dialoge im selben Stil. Farbniveau wie das Menü – später
  ggf. nachjustieren. Prüfen mit der Übersicht aller Seiten (Bildschirmfotos vorher/nachher).
- **Rückmeldung 06.12. zum ersten Entwurf** („schon gut geworden“), Wünsche (umgesetzt 0.2.1.256):
  - Einstellungen (Listenseiten): Text **linksbündig**, vor jedem Eintrag ein Symbol seiner Funktion –
    auch bei Ein/Aus (bisher nur der Schalter, nur „Sprache“ hatte ein Symbol). Vorschlag: Symbol
    links, Schalter rechts am Knopf.
  - System: Knöpfe **nach Gruppen ordnen** statt durcheinander; die roten (Programm beenden,
    Neustart, Herunterfahren) zusammen unten. Vorschlag: oben Info/Einstellungen/Ersteinrichtung,
    dann Updates, dann Autostart/Gerätebetrieb (scrollbar); fest unten eine Reihe „Beenden“ mit
    DigiFunk neu starten, Programm beenden, Neustart, Herunterfahren – immer sichtbar, ohne Scrollen.
  - Hauptansicht: „Zuletzt gehört“ als **eigener, farblich abgesetzter Block** (erkennbar als
    Verlauf), nur noch **3 Stationen**. Vorschlag: Karte mit Kopf „Zuletzt gehört“ (Uhr-Symbol),
    je Station eine Zeile: Rufzeichen, Name links, „vor 2 Min.“ rechts; Test: Hauptansicht passt
    immer in 600 px Höhe.
  - **Linksbündig nur in Knopf-Blöcken (06.12., präzisiert):** Knöpfe, die als Liste/Block im
    Seiteninhalt stehen (z. B. System, Logbuch, Einstellungen), linksbündig – kleiner Abstand zum
    Rand, Symbol, dann Text, Symbole untereinander. **Mittig bleiben** einzelne Knöpfe und
    Leisten: Fußzeile (Zurück, OK/Abbrechen, Ja/Nein), Menü unten (Programm beenden, Schließen),
    Hauptansicht (STUMM, PTT, −/+, FAV 1–4), Ziffernfeld, Tastatur. Erst so beginnen, einzelne
    Knöpfe danach nach Ansicht am Pi anpassen.

### Menü in zwei Ebenen wie beim Handy (Wunsch 07.12.2026, entschieden 07.12., umgesetzt 0.2.1.277)

Ebene 1 Hauptmenü, Ebene 2 Kachelseite „Einstellungen“, ab Ebene 3 Listen nach Themen gruppiert wie
heute. Kein „Programm beenden“ im Menü (bleibt unter System bzw. R1+R6 lang), „Schließen“ → „Zurück“.
Namen = Vorschläge Claude, vom Nutzer bestätigt (07.12.).

**Ebene 1 – Hauptmenü (8 Kacheln, 4×2):** Meine Gruppen (bisher Favoriten) · Logbuch · Runden (bisher
Funkrunden) · Funkfreunde (neu, bisher Kachel „Kontakte“) · Ausguck (Rufzeichen beobachten) · Aufnahmen
(Mitschnitte + Aufnahme-Knopf, bisher unter Audio) · Aktivität (Aktivität/Scanner, bisher unter Favoriten) ·
Einstellungen.

**Ebene 2 – Einstellungen (8 Kacheln, 4×2):**

| Kachel | Inhalt (heute wo) |
|---|---|
| Klang | Lautstärke, Bass/Höhen, AGC, Mikrofon-Verstärkung und -Test, Rauschunterdrückung, Geräte (Audio); Bluetooth-Headset (Einstellungen) |
| Sprachhilfe | Sprachassistent, Weckwort, Echo, Quittung (Einstellungen) |
| Anzeige | Sprache der Oberfläche, Nachtbetrieb/Helligkeit (Einstellungen); später Themes, Menü als Nummernliste |
| Updates | Nach Updates suchen, Installieren, Systeminfo (System) |
| Einrichtung | Ersteinrichtung/Station, Standort, Serverwechsel, Web-Verwaltung + Passwort, Kontaktliste aktualisieren (bisher Kachel „Kontakte“) |
| Funkbetrieb | Sendezeit-Vorwarnung, kurze Durchgänge, Sperrliste (Einstellungen) |
| Tasten | Tasten belegen (eigene Kachel, 07.12.) |
| System | Pakete und Sicherung (bisher unter Favoriten, 07.12.), Autostart, Gerätebetrieb, DigiFunk neu starten, Programm beenden, Neustart, Herunterfahren (System) |

Logbuch-Einstellungen (QRZ) bleiben im Logbuch, Runden-Einstellungen in den Runden.

### Spektrum in der Hauptansicht (Wunsch 07.12.2026, Entwurf Claude, vom Nutzer bestätigt, umgesetzt 0.2.1.278)

DMR hat kein HF-Spektrum; gezeigt wird die Belegung der TGs aus dem BrandMeister-Last-Heard-Feed
(dieselben Daten wie Aktivität/Scanner und Wasserfall seit 0.2.1.265/266).

```text
┌──┬──────────────────────────────────────────────────────────────┐
│1 │ Zuletzt gehört … (wie heute, 3 Zeilen)   ← Reiter 1          │
├──┤                                                              │
│2 │  ▮   ▮▮  ▮       ▮▮▮   ▮      ← Reiter 2: Spektrum            │
└──┴──────────────────────────────────────────────────────────────┘
     9  2  2  2       2     ...   TG-Nummer hochkant (von unten nach oben gelesen)
     1  6  6  6       6
```

- **Reiter** senkrecht am linken Rand des unteren Blocks (1 = Zuletzt gehört, 2 = Spektrum, später mehr);
  oben fehlt der Platz. Umschalten per Tippen, Taste oder Drehregler; die Wahl bleibt gespeichert.
- **Balken** von links nach rechts je TG, Nummer hochkant im Balken (bis 8 Ziffern, DMR-ID 24 Bit),
  bei ca. 40 px Breite passen rund 20 TGs. **Nur Ist-Zustand, keine Vergangenheit (entschieden 07.12.):**
  ruhig = niedriger grauer Balken; läuft gerade ein Durchgang = Balken hoch und grün (pulsierend),
  klingt nach Ende in wenigen Sekunden ab. Verlauf bleibt Sache des Wasserfalls (Kachel „Aktivität“).
- **Nur echte QSOs:** Durchgänge unter 3 s zählen nicht (wie „kurze Durchgänge“ 0.2.1.244).
- **TG-Liste:** eigene Liste, Vorgabe = Gruppen-TGs aus Meine Gruppen; bearbeiten unter Kachel „Aktivität“ →
  „Spektrum-TGs …“ (höchstens 24). Umgesetzt: Feed läuft nur, solange Reiter 2 sichtbar ist.
- **Entschieden 07.12.:** Balken antippen → Rückfrage „Auf TG 262 wechseln?“ (Ja/Nein) → wechselt wie
  „Hinwechseln“ (zurück zum vorigen Kanal möglich). Screenreader-Text je Balken „TG 262: läuft gerade“ / „ruhig“.
- Last: Feed läuft dauernd (wie Beobachten); Pi 07.12. unauffällig, RAM und Karte reichen.

### Mehrere Netze: Kanäle, Namen, Favoriten, Spektrum (Frage 07.12.2026, Entwurf Claude, noch nicht entschieden)

Frage Axel: TG 91 gilt nur für DMR – wie heißen „Räume“ bei YSF/C4FM, woher kommen die Namen, und wie
bleiben Spektrum, Aktivität usw. in jedem Netz nutzbar? Grundlage ist A4 (Netz als austauschbarer
Baustein, `NetworkBackend` in `radio.py`).

**Wie YSF/C4FM adressiert (Recherche 07.12.2026):**

- C4FM ist die Sendeart; im Internet gibt es dafür mehrere getrennte Systeme:
  - **YSF-Reflektor:** klassisch genau ein Raum je Reflektor; man verbindet sich mit einem Reflektor
    (5-stellige Nummer, Name, Adresse, Port). Liste: Pi-Star `YSF_Hosts.txt` (täglich aus dvref.com).
    Neuere YSF-Software kennt DG-ID; wie sie das nutzt, ist nicht beschrieben.
  - **YCS** (OE1KBC): statt Räumen **DG-ID-Gruppen 0–99** je Server, „wie eine statische TG bei DMR“; viele
    Gruppen sind mit BrandMeister-/DMR+-TGs verbunden. Die Zuordnung Gruppe ↔ TG legt jeder Server selbst fest.
  - **FCS:** bis 99 nummerierte Räume je Server (`FCS00nnn`).
  - **WIRES-X:** Yaesus eigenes Netz, nur mit Yaesu-Knoten – für DigiFunk nicht erreichbar.
  - **BrandMeister „YSF Direct“:** YSF-Gerät meldet sich mit Rufzeichen und Selfcare-Kennwort direkt bei
    BrandMeister an (`YSFL`/`YSFK`) und wählt die **TG-Nummer** (`YSFO … group=91`). Dort gelten also
    dieselben TG-Nummern und -Namen wie bei DMR.
- Dieselbe Runde ist oft über mehrere Wege erreichbar (verbrückt, z. B. „YSF262 BM263“, YCS-Gruppe ↔ BM-TG).

**Antworten auf die offenen Fragen:**

1. **DG-ID-Belegung:** Es gibt keine einheitliche Belegung. Bei YCS legt jeder Server fest, welche DG-ID
   zu welcher TG gehört; beim klassischen YSF-Reflektor gibt es nur den einen Raum. Folge für DigiFunk:
   ein YSF-Kanal ist **Reflektor (+ DG-ID, falls benutzt)**; Name aus der Reflektorliste, DG-ID-Namen
   trägt man selbst im Favoriten ein. Eine zentrale DG-ID-Liste wird nicht gesucht.
2. **Netzweiter YSF-Aktivitätsfeed:** Einen Feed wie den Last-Heard von BrandMeister (alle Aussendungen
   weltweit, live) gibt es nach heutiger Recherche **nicht**:
   - Reflektor-Dashboards (meist DG9VH) zeigen nur den eigenen Reflektor, per Websocket, ohne beschriebene
     Schnittstelle.
   - ysflive.com hört selbst als YSF-Client mit, Rufzeichen-Aktivität nur für US-Reflektoren, keine API.
   - FreeSTAR (`api.freestar.network/v2/lastheard?mode=ysf`) liefert JSON, aber nur fürs eigene Netz und
     höchstens 60 Abrufe pro Stunde – nicht live genug fürs Spektrum.
   Folge: **Spektrum/Aktivität für reine YSF-Reflektoren nur für den verbundenen Reflektor** (ein Balken,
   bei YCS je DG-ID, soweit sie im Datenstrom steht – am echten Reflektor prüfen). Kein Scanner über
   fremde Reflektoren.
3. **Verbrückte Räume:** Läuft YSF über BrandMeister (YSF Direct) oder ist der Raum mit einer BM-TG
   verbrückt, zeigt das **DMR-Spektrum** die Aktivität schon an – ohne Zusatzaufwand. Ob Aussendungen,
   die per YSF Direct kommen, im BM-Last-Heard-Feed erscheinen, ist **nicht belegt** (Wiki sagt dazu
   nichts) – am Pi mit eigener Aussendung prüfen, sobald YSF senden kann.

**Entwurf für DigiFunk:**

- **Kanal kennt sein Netz:** `Channel` bekommt `network` („dmr“, „ysf“, „fm“); bei YSF statt TG-Nummer der
  Reflektor (Nummer, Adresse, Port) und optional die DG-ID. „91“ bei DMR und „26201“ bei YSF sind
  verschiedene Kanäle.
- **Namensliste je Netz:** DMR = BrandMeister-TG-Liste (wöchentlich, Ersatz `config/talkgroups.json`);
  YSF = Reflektorliste `YSF_Hosts.txt` (wöchentlich, im Datenordner gespeichert). Der Kanalname kommt
  immer aus der Liste des eigenen Netzes (`channel_name` des Netz-Bausteins).
- **Favoriten je Netz:** Taste 3 (Netz) wechselt auch die Favoritenliste; Spektrum-TGs ebenso je Netz.
- **Netzunabhängig, ohne Umbau:** Aufnahme, Einzeldurchgänge, Logbuch, TG-Ansage („Reflektor …“),
  Lämpchen, Rufzeichen-Anzeige, Funkfreunde/Ausguck (Treffer nur, wo eine Quelle meldet: DMR-Feed bzw.
  verbundener Reflektor).
- **Spektrum:** Die Anzeige bleibt gleich; die Daten kommen über eine Quelle je Netz (DMR: BM-Feed wie
  heute; YSF: verbundener Reflektor). Fehlt eine Quelle, zeigt der Reiter „Für dieses Netz keine
  Aktivitätsdaten“ statt leerer Balken.
- **Stand 07.12.2026:** (a) 0.2.1.289, (b)+(c) 0.2.1.290, (d) Senden 0.2.1.291 (YSF Direct offen; YSF-Favoriten in eigener Datei, weil die
  Box-Favoriten unverändert bleiben). Spektrum bei YSF ab 0.2.1.294: Balken je Raum aus dem Dashboard von 26200
  (der eigene Empfang trägt DG-ID 0 und nur ein Gespräch gleichzeitig – Prüfschritt 07.12.); andere Reflektoren
  ein Balken. Raum aus den Funkdaten 0.2.1.300; Favorit = Reflektor + ein Raum, Suche in der Weltliste
  0.2.1.302; ab 0.2.1.303 ein Raum zum Hören und Senden wie am Yaesu-Gerät (Mithören mehrerer Räume bringt nichts:
  nur ein Sprecher gleichzeitig), Raum im Wasserfall antippen = vorübergehend wechseln, kurzes Umschalten (Kopf +
  Ende ohne Sprache). Offen: Raumliste YCS262.
- **Empfehlung Reihenfolge:** (a) YSF-Ton am Pi reparieren und am echten Reflektor testen,
  (b) `Channel.network` + Namen/Favoriten je Netz, (c) YSF als Netz in DigiFunk (Taste 3),
  (d) Senden; YSF Direct zu BrandMeister prüfen – damit gälten TG-Nummern, Namen und Spektrum wie bei DMR.

Quellen (07.12.2026): BrandMeister-Wiki „YSF Direct“; n6jet.com „YSF, YCS, FCS reflectors“; ysflive.com
(About/Owners); freestar.network/services; Pi-Star `YSF_Hosts.txt`. YCS-Wiki war nicht erreichbar.

### Aufbau

```text
Oberfläche DigiFunk (Qt, Vollbild)
   │  Aktionen
   ├── Eingabe: Touch · Tastatur · Bedienfeld (gpiozero/lgpio → Tastatur-Ereignisse)
   ▼
bootstrap.py → build_radio_core() → OperatingController
   ▼
Domain · BrandMeister · FM-Funknetz · Audio · Vocoder (MD380-Bridge ARM64)
```

- Funk nur über den `OperatingController` (wie alle Oberflächen).
- Wiederverwendbar aus der Box: Favoriten, Talkgroup-Namen, Kontakte-Update,
  Verbindungswächter, Update-/Sicherungslogik, Web-Verwaltung (optional zusätzlich).
- Ansagen (Piper) optional übernehmen, Standard aus.

### Am Pi 5 zu prüfen (nicht geraten)

- Codec-Bridge ARM64 auf dem Pi 5 (Kernel mit 16-KB-Seiten) – `--codec-benchmark`.
- GPIO über `gpiozero` mit `lgpio` am Pi 5 (anderer GPIO-Baustein RP1 als am Pi 4).
- I2S-Overlay `googlevoicehat-soundcard`, falls I2S statt USB-Ton.
- Touch des Displays unter dem Desktop (Wayland) ohne Zusatztreiber.
- PySide6 für ARM64: aus pip oder aus Debian-Paketen.

## Offene Entscheidungen

1. **Hotspot-Kennung mit Suffix** (DMR-ID + 01…99) – **gebaut in 0.2.1.214**, Pi-Test
   ok 04.12. (Pi 263219802 + PC 2632198 gleichzeitig). Damit können DigiFunk, Desktop und Test-Box gleichzeitig laufen. Anlass:
   Am 04.12. blockierte der UDPProvider am PC (gleiche DMR-ID) das Senden des Pi 5.
   Absender-ID bleibt die 7-stellige DMR-ID, nur die Anmeldekennung bekommt das
   Suffix. Ob das Hotspot-Kennwort für alle Suffixe gilt: im BrandMeister-Selfcare prüfen.
7. **Protokolldatei** von Anfang an (`logs/digifunk.log`), damit Fehler ohne
   Konsole nachvollziehbar sind.
2. **Ton:** USB-Soundkarte/-Headset oder I2S wie in der Box.
3. **Bedienfeld:** Anzahl Tasten und Belegung – neuer Entwurf „wie ein Funkgerät“
   (04.12.), siehe Abschnitt Gehäuse-Entwurf.
4. **Netze zum Start:** nur DMR, oder DMR + FM (FM wartet auf Freigabe CarenFM).
5. **Gehäuse:** Wunsch 04.12.: Funkgerät-Optik (Display links, großer Drehregler,
   Schalter rechts), siehe Gehäuse-Entwurf; offene Fragen dort.
6. **Ansagen:** ganz weglassen oder optional übernehmen.

## Einrichtung „out of the box“ (Wunsch 04.12.2026, verbindlich)

Die vielen Einzelschritte der Entwicklung (`docs/digifunk/software/DIGIFUNK_PI_EINRICHTUNG.md`)
sind nur für den ersten Aufbau. Ein anderer Nutzer soll DigiFunk ohne
Kommandozeile einrichten können:

1. **Ein Installationsbefehl** (gebaut 0.2.1.224: `packaging/install_digifunk.sh`): Pakete, Quellcode,
   Python-Umgebung, Codec-Bridge, Autostart der Oberfläche – alles auf einmal.
   Später ggf. fertiges SD-Karten-Abbild.
2. **Ersteinrichtung auf dem Touchscreen** beim ersten Start, nach dem Vorbild
   der Desktop-Ersteinrichtung (`ui_qt/first_run_dialogs.py`): Station mit
   Verbindungstest → Codec herunterladen → Audio → Kontakte.
3. **Audio automatisch wählen:** USB-Soundkarte/-Headset vor HDMI; HDMI nie als
   Vorgabe (kann das Tonformat nicht, Befund 04.12.). Pegel-Test mit Anzeige.
Entscheidung 04.12.2026 zur Ersteinrichtung: **eigene Bildschirmtastatur** in DigiFunk
   (Rufzeichen, Kennwort), **WLAN über den Pi-Desktop** (nicht in DigiFunk), **eine Station**
   (Umschalten nach E7 später), **Installationsskript als eigener Schritt danach**.
   **Geändert 12.12.2026 (0.2.1.336):** WLAN jetzt **in DigiFunk** (Einstellungen → Einrichtung → WLAN, mehrere
   Netze mit Rangfolge Zuhause → OV → Handy, Wechsel am Gerät, Statuszeile antippen), weil der Desktop im
   Gerätebetrieb (E11) nicht zu sehen ist und die Station mitgenommen wird.
   Autostart nach der Desktop-Anmeldung, abschaltbar unter Menü → System; Mechanismus erst
   nach Prüfung der Desktop-Oberfläche am Pi festlegen.
4. Einstellungen direkt am Gerät (Stufe 1). Web-Verwaltung optional als Stufe 2
   oder später (Entscheidung 04.12.).

## Vorgehen (Entscheidung 04.12.2026)

1. **Anforderungen sammeln** (Liste unten) – nichts bauen, bis sie vollständig ist
   und der Nutzer „jetzt umsetzen“ schreibt.
2. **Software zuerst.**
3. **Prototyp verdrahtet auf dem Tisch:** Pi 5, Display, Soundkarte, Mikrofon,
   Taster, Drehregler, LEDs lose auf Steckbrett/Litze – so lange, bis feststeht,
   was wirklich gebraucht wird.
4. **Gehäuse ganz zum Schluss:** erst Frontplatte, dann restliches Gehäuse; vorher
   Prüfschablone drucken. Maße am fertigen Tischaufbau messen.

## Anforderungen (Sammlung, Stand 04.12.2026)

✔ = entschieden, ? = offen. Ergänzungen hier eintragen, Fragen in „Offene Entscheidungen“.

### A. Funk und Netze
- ✔ A1 DMR über BrandMeister mit eigener Hotspot-Kennung (Suffix, 0.2.1.214).
- ✔ A2 Funk nur über den gemeinsamen Kern / `OperatingController`.
- ✔ A3 FM-Funknetz vorsehen wie bei CarenDMR (Anmeldename CarenFM, wartet auf Freigabe).
- ✔ A4 Weitere Netze (YSF/C4FM …): umsetzen, was geht; **Architektur von Anfang an
     für weitere Netze offen** (Netz als austauschbarer Baustein).
- ✔ A5 Zeitschlitz, Gruppe/Privat, Papagei 9990 privat wie am Desktop.
- ✔ A6 Aufnahmen von Empfang und Sendung auf Tastendruck, 7 Tage aufheben,
     herunterladbar (Web, Stufe 2).
- ✔ A7 Ruf-Hinweis (Axel 26.12.2026, 0.2.1.443, auch DigiFunkPortable): Privatruf an die eigene DMR-ID,
     während eine TG läuft → Ansage und Frage „DL1ABC ruft dich privat. Antworten?“, Ja = Privatruf zurück.
     Ein Ruf auf einer Sprechgruppe trägt nicht, wen er meint (Rufzeichen nur gesprochen, Gerät hört nur
     eine TG) – nicht erkennbar; Entscheidung Axel: nur Privatruf. Kein Feed, keine Zusatzdaten.

### B. Bedienung
- ✔ B1 Drei Eingabewege (Touch, Tastatur, Bedienfeld), eine Bedienlogik.
- ✔ B2 Drück-Drehregler fest (blättern/bestätigen/Menü), PTT am Mikrofon fest.
- ✔ B3 Übrige Tasten frei belegbar (kurz/lang), Einstellung im Menü am Gerät.
- ✔ B4 Entwurf 6 Tasten rechts + 2 links; endgültige Zahl ergibt sich aus den
     Anforderungen (deshalb Gehäuse zuletzt).
- ✔ B5 PTT auf allen Wegen: Mikrofon, Bildschirm, Leertaste; ggf. zusätzliche
     PTT-Taste oben am Gehäuse.
- ✔ B6 Ansagen (Piper) übernehmen, abschaltbar.
- ✔ B7 PTT-Taste oben am Gehäuse (eigener GPIO).
- ✔ B8 Lautstärke über Drehregler, Taste und Touch (eigener Lautstärkeknopf
     vorerst nicht).
- ✔ B9 **Sprachassistent** (0.2.1.235): Weckwort „Hey Digi“ (Vosk frei, großzügiger Kandidat,
     bestätigt durch Befehl, 0.2.1.237) und Taste
     „Sprachbefehl“; Befehle mit festem Wortschatz (Box-Auswertung `carendmr/box/voice/` nur
     benutzt); Quittung Anzeige, Sprache (Piper) oder beides; Menü → System → Einstellungen,
     Vorgabe aus. Nie während Empfang/Senden. Einrichtung: `docs/digifunk/software/DIGIFUNK_PI_EINRICHTUNG.md`, Abschnitt 10.

### C. Anzeige
- ✔ C1 Elecrow 7" 1024×600 Touch, Qt (PySide6) im Vollbild.
- ✔ C2 QRZ-Daten und Pegel vorsehen, je nach Platz auf dem Display. Statt Kartenbild
     reichen **Entfernung und Richtung** zur Gegenstation.
- ✔ C3 Helligkeit, Nachtmodus, Bildschirmschoner optional und einstellbar.

### D. Ton, Mikrofon, LEDs
- ✔ D1 USB-Soundkarte (Vorschlag UGREEN), HDMI nie als Tonausgabe.
- ✔ D2 Handmikrofon Retevis RT95 (RJ45), Belegung erst im Handbuch prüfen.
- ✔ D3 Zwei LEDs: grün (Empfang), rot (Senden). Fehler als Blinkcode, passend zum
     Statustext auf dem Display.
- ✔ D4 Eingebauter Lautsprecher (PAM8302) **und** Kopfhörerbuchse; eingesteckter
     Kopfhörer schaltet den Lautsprecher ab.
- ✔ D5 RT95-Mikrofon nutzen mit PTT, P1–P4 und Ziffernfeld (TG-Eingabe, Favoriten).
     Belegung und Übertragung: Abschnitt „Handmikrofon RT95“ unten.

### E. Einrichtung und Betrieb
- ✔ E1 Ein Installationsbefehl, Ersteinrichtung am Touchscreen, Autostart.
- ✔ E2 Protokolldatei `logs/digifunk.log`.
- ✔ E3 Einstellungen am Gerät Stufe 1, Web-Verwaltung Stufe 2.
- ✔ E4 Updates wie bei der Box (prüfen + installieren am Gerät).
- ✔ E5 Ein/Aus-**Taster** mit sauberem Herunterfahren (Anschluss J2 des Pi 5, kein
     GPIO), schon im Prototyp.
- ✔ E6 Nur WLAN (LAN nicht nach außen).
- ✔ E7 Mehrere Stationen/Rufzeichen am Gerät umschaltbar.
- ✔ E8 Sprachen Deutsch und Englisch von Anfang an (Oberfläche und Ansagen).
- ✔ E9 Veröffentlichung auf dk7ee.de am Ende vorgesehen.
- ✔ E10 Box-Funktionen übernehmen: „Wer war das?“, „Zuletzt gehört“, Kontakte-Update,
     Verbindungswächter, Sendezeitbegrenzung 0–300 s. Neue Funktionen kommen dazu.
- ✔ E11 **Gerätebetrieb ohne Pi-Desktop** (Wunsch 06.12.2026): Nach dem Einschalten erscheint
     gleich DigiFunk, der Pi-Desktop ist nie zu sehen. Ein Tastengriff (z. B. vier Tasten lang
     halten) beendet DigiFunk und öffnet den Desktop für Wartung. Weg (Kiosk unter Pi OS) vor dem
     Bau am Pi prüfen; heute startet der Autostart DigiFunk erst nach dem Desktop.
     **Entscheidung 06.12.2026: Weg A** – DigiFunk ersetzt in der normalen Desktop-Sitzung Leiste
     und Desktop (keine eigene Kiosk-Sitzung, kein Start ohne Desktop); Tastengriff **R1 + R6,
     5 s halten**, Rückfrage, dazu Strg+Alt+D. Teil 1 (Tastengriff) gebaut in 0.2.1.252.
     Befund Pi 06.12.: lightdm mit Autologin, Sitzung `rpd-labwc` (labwc); Leiste und Desktop
     startet `/etc/xdg/labwc/autostart` (`lwrespawn wf-panel-pi`, `lwrespawn pcmanfm-pi`, `kanshi`,
     `lxsession-xdg-autostart`). labwc liest ohne `--merge-config` nur die erste gefundene
     Datei (`~/.config/labwc` vor `/etc/xdg/labwc`), mit `-m` alle – welcher Fall am Pi gilt,
     geklärt: `/usr/bin/labwc-pi` endet mit `exec /usr/bin/labwc -m` (labwc 0.20.2) – Dateien in
     `~/.config/labwc` ergänzen nur, Leiste und Desktop starten immer. Weg A nur mit Benutzerdateien
     geht daher nicht; zur Wahl: A1 eigene Sitzung „DigiFunk“ (lightdm `autologin-session`, einmalig
     sudo) oder A2 Pi-Sitzung wie heute (Desktop beim Start kurz sichtbar).
     **Entscheidung 06.12.2026: A1**, gebaut in 0.2.1.254 (Sitzung „DigiFunk“, Schalter unter System,
     Desktop nach jedem Ende von DigiFunk, Desktop-Symbol). Pi-Anleitung Abschnitt 17.
- ✔ E12 **Systeminfo als eigene Seite** (Wunsch 06.12.2026, gebaut 0.2.1.230): Menü → System zeigt oben keine Zahlen
     mehr, stattdessen Knopf „Systeminfo“: Version, Gerätename, IP, WLAN, Protokoll, freier
     Speicher (RAM/Karte), Python-/Qt-/Pi-OS-Version, CPU-Temperatur, Laufzeit u. a.

### F. Prototyp (Tischaufbau)
- ✔ F1 Alle Teile vorhanden; RJ45-Buchse wird aus dem RT95 ausgelötet.
- ✔ F2 GPIO-Zuordnung **bestätigt 04.12.2026**, Bild `hardware/digifunk/pinleiste_pi5.png`:

  | Funktion | GPIO | Pin | Labor-Platte |
  |---|---|---|---|
  | Taste T1–T6 (rechts) | 17, 27, 22, 10, 9, 11 | 11, 13, 15, 19, 21, 23 | 1–6 |
  | Taste T7, T8 (links) | 23, 24 | 16, 18 | 7, 8 |
  | PTT oben | 4 | 7 | 9 |
  | PTT Mikrofon (RT95 Pin 2) | 25 | 22 | 10 |
  | Mikrofon UP / DOWN (RT95 Pin 5/6) | 8 / 7 | 24 / 26 | 11 / 12 |
  | Mikrofon Ziffernfeld (RT95 Pin 8, UART-RX) | 15 | 10 | – |
  | Drehgeber CLK / DT / SW | 5 / 6 / 13 | 29 / 31 / 33 | D |
  | LED grün (Empfang) / rot (Senden) | 12 / 16 | 32 / 36 | L1 / L2 |

  Tasten gegen GND mit internem Pull-up; LEDs über 330 Ω gegen GND (Pin 34);
  Drehgeber + an 3,3 V (Pin 17). Frei gehalten: GPIO2/3 (I2C), 14 (UART-TX),
  18–21 (I2S als Reserve), 26 (Ersatz). RT95-Leitungen erst nach Pegelmessung anschließen.

  Steckbrett-Adapter (rotes „GPIO Extension Board“, Foto 06.12.2026) – Aufdruck je Platz:

  | Platz | Aufdruck | Seite | | Platz | Aufdruck | Seite |
  |---|---|---|---|---|---|---|
  | 1 | GPIO17 | links | | 7 | GPIO23 | rechts |
  | 2 | GPIO27 | links | | 8 | GPIO24 | rechts |
  | 3 | GPIO22 | links | | 9 (PTT oben) | GPIO04 | links |
  | 4 | **SPIMOSI** (= GPIO10) | links | | 10 (Mikrofon-PTT) | GPIO25 | rechts |
  | 5 | **SPIMISO** (= GPIO9) | links | | 11 (UP) | **SPICE0** (= GPIO8) | rechts |
  | 6 | **SPISCLK** (= GPIO11) | links | | 12 (DOWN) | **SPICE1** (= GPIO7) | rechts |
  | D CLK / DT / SW | GPIO05 / GPIO06 / GPIO13 | links | | LED grün / rot | GPIO12 / GPIO16 | rechts |

  Drehgeber „+“ an **3V3**, nie an 5V. Die Plätze 10–12 dürfen als Ersatz für die
  Mikrofontasten jetzt schon angeschlossen werden (nur Schalter gegen GND). SPI muss am
  Pi ausgeschaltet bleiben, sonst sind GPIO7–11 belegt.

### Mikrofon an RJ45 mit Yaesu-Belegung (Recherche 12.12.2026, ersetzt RT95 als Ziel)

Belegung der Mikrofonbuchse laut **FTDX10 Operating Manual, S. 10** „Microphone, Headphone, Key,
Keyer and FH-2 Connections“ (Zeichnung, **Ansicht von vorn auf die Buchse**, Rastnase links,
Pin 1 oben, Pin 8 unten). Das FT-991A-Handbuch („Plug/Connector Pinout Diagrams“) nennt dieselben
Signale in derselben Reihenfolge. Quelle: Handbuch-Kopie rcqsl.com/manuals/19.pdf (nicht ins Repo,
fremdes Werk).

| Pin | Signal | Verwendung am Pi 5 (Vorschlag, nach „jetzt umsetzen“) |
|---|---|---|
| 1 | DOWN | GPIO mit Pull-up nach 3V3 (später, Kanal runter) |
| 2 | UP | GPIO mit Pull-up nach 3V3 (später, Kanal hoch) |
| 3 | +5V | Versorgung Mikrofon vom Pi (M-70: 15 mA) |
| 4 | MIC GND | Masse der Soundkarte (Ton) |
| 5 | MIC | über Relais (NO) und Koppelkondensator an den MIC-Eingang |
| 6 | PTT | GPIO mit Pull-up 4,7–10 kΩ nach **3V3**, gedrückt = nach Masse |
| 7 | GND | Masse (PTT, +5V) |
| 8 | FAST | nicht genutzt |

- PTT gegen Masse: laut FT-991A-Wiki (rfrht/FT-991A) schaltet Pin 6 nach Masse auf Senden.
  **Gemessen 12.12. (Axel): PTT gedrückt → Durchgang Pin 6–7.**
- **M-70** laut eigenem Handbuch (rcqsl.com/manuals/22.pdf): Kondensatormikrofon, 5,0 V ±10 %,
  15 mA typ., 600 Ω, Empfindlichkeit −60 dB (0 dB = 1 V/Pa), Low-Cut-Schalter (340 Hz).
  Hat eine **LOCK-Taste** (PTT rastet ein) → TX-Zeitlimit greift wie gewohnt. Läuft laut Liste
  am FTDX10 und FT-991/A, also gleiche Belegung.
- **SSM-75E** (Handmikrofon FTDX10): eigene Belegung nicht gefunden; gehört zum FTDX10, daher
  dieselbe Buchse. Tasten P1–P4 werden über die Buchse nicht einzeln geführt (nur UP/DOWN/FAST).
- Die RJ45-Buchse in der Front ist eine Platine mit Stiftleiste 1–8 (siehe „RJ45-Buchse Mikrofon“
  oben). **Gemessen 12.12. (Axel):** von vorn in die Buchse geschaut (Rastnase unten) ist der linke
  Kontakt mit Stift 1 verbunden. Das Yaesu-Bild (Rastnase links, Pin 1 oben) um 90° gedreht ergibt
  ebenfalls Pin 1 links → **Stift 1–8 = Yaesu-Pin 1–8**. Die RT95-Belegung weiter unten gilt nicht mehr.
- Relais HW-482 (= KY-019), aktiv high, schaltet mit 3,3 V (Probe Axel 12.12.):
  NC = eingebaute Kapsel, COM = MIC-Eingang Soundkarte, NO = Pin 5. Masse nicht schalten.
  Klemmen gemessen 12.12.: von vorn auf die Schrauben links NO, Mitte COM, rechts NC.

### Handmikrofon RT95 (Recherche 04.12.2026)

**Typ laut Nutzer 06.12.2026: QHM-05**, steckt und arbeitet am RT95 des Nutzers – damit gilt
die Belegung der RT95-Buchse unten auch für diesen Stecker. Pegel (5 V?) trotzdem vorher messen.
Recherche 06.12.: Das Digirig-Kabel für die AT-778UV passt laut Forum am RT95 (Pin 1 GND,
2 PTT, 3 MIC) – bestätigt die Tabelle. Offen bleibt nur, ob ein RJ45-Adapter die Nummern 1–8
gleich herum zählt. Prüfung mit dem Pi statt Multimeter: nur Adapter 1 → GND und 2 → GPIO25,
`--digifunk-gpio-test`, PTT am Mikrofon drücken → „Platz 10“ erscheint = Zählung stimmt.
Adapter 3, 4, 7, 8 dabei nicht anschließen.
Aderfarben im Stecker des QHM-05 (Foto 06.12., Kontakte oben, Rastnase unten, von links = Pin 1):
1 braun, 2 blau, 3 weiß, 4 blank/silbern (vermutlich Schirm = MIC GND), 5 grün, 6 gelb,
7 orange-braun, 8 rot – Farben vom Foto abgelesen, Funktion damit nicht bewiesen.
**Messung 06.12.2026:** Ohne Strom schaltet die PTT nichts (kein Durchgang an keinem Pin). Mit
5 V an Pin 7 (GND an Pin 1): Pin 2 in Ruhe 2,28 V, mit PTT 0,5 V; Pin 5 genauso. Also unter
3,3 V – direkt an den GPIO möglich, ohne Spannungsteiler. 0,5 V als „gedrückt“ liegt unter der
üblichen Schaltschwelle, am Pi bestätigen. Pin 6: Ruhe 0,73 V, gedrückt 1,05 V (welche Taste,
unklar). Am GPIO25 (Pi-Pull-up zu schwach) nur 1,75 V in Ruhe → Pi liest „gedrückt“, nichts
passiert. Nötig vermutlich: Widerstand 4,7–10 kΩ von der Leitung nach **3V3** (nie 5V).
**Entscheidung 06.12.2026: Mikrofon zurückgestellt** (zu fummelig) – PTT über Taste 9/10 der
Platte, Bildschirm und Leertaste; Mikrofon-Ton weiter über die Soundkarte. Später: Widerstand,
dann Tabelle Pin 2/5/6/8 je Ruhe/PTT/UP/DOWN messen.

Stecker: 8-polig modular (RJ45). Belegung laut RT95-Handbuch, Abschnitt „MIC
Connector Diagram (in the front view of connector)“ (Seite 6 der Mehrsprachen-Anleitung):

| Pin | Signal | Verwendung am Pi 5 |
|---|---|---|
| 1 | GND | Masse |
| 2 | PTT | GPIO (gegen Masse, Pull-up) |
| 3 | MIC | Mikrofoneingang USB-Soundkarte |
| 4 | MIC GND | Masse der Soundkarte |
| 5 | UP | GPIO |
| 6 | DOWN | GPIO |
| 7 | +5V | Versorgung des Mikrofons vom Pi (5 V) |
| 8 | Key Pad Serial Data | UART-Empfang des Pi (Ziffernfeld, PA–PD, A/B) |

- Hamlib (Pull Request 2233, Anytone AT-778UV/RT95) bestätigt: Pin 8 serielle
  Eindrahtleitung, **9600 Baud 8N1, halbduplex**, Pin 2 PTT gegen Masse; Tastendruck
  als Rahmen `41 00 01 00 <Taste> 00 00 06`. Für das RT95 dort ungetestet,
  Tastencodes nicht gefunden.
- **Vor dem Anschluss messen (nicht geraten):** Pegel an Pin 8, 5 und 6. Liegen dort
  5 V, braucht der Pi (GPIO nur 3,3 V!) einen Spannungsteiler oder Pegelwandler.
- **Tastencodes ermitteln:** Im Tischaufbau Pin 8 (über Pegelanpassung) an den
  UART-Eingang, jede Taste drücken und die Bytes mitschreiben (kleines Mitschreib-Werkzeug).
- Lautsprecher im Mikrofon wird nicht genutzt (04.12.). Messung mit Multimeter durch den
  Nutzer (vorhanden).
- Mikrofonkapsel: ob sie Vorspannung der Soundkarte braucht oder über +5 V verstärkt
  wird, am Gerät prüfen.
- GPIO-Bilanz neu: 8 Tasten + Drehregler 3 + PTT Mikrofon + PTT oben + UP/DOWN 2 +
  2 LEDs + UART-RX 1 = **18 GPIO** (Pi 5: 26 nutzbar, ohne Portexpander, auch mit I2S).
  Ein/Aus-Taster an J2 braucht keinen GPIO.

### G. Gehäuse (zuletzt)
- ✔ G1 Senkrechte Front, Funkgerät-Optik, Display links, Drehregler rechts.
- ✔ G2 Druck auf Bambu Lab H2S, Front in einem Stück; erst Prüfschablone.
- ✔ G3 Hinten: Strom USB-C, ein USB für die Tastatur, Lüftungsschlitze für den
     Pi-5-Aktivkühler.

## Grober Schrittplan (nach „jetzt umsetzen“)

1. Pi 5 einrichten (Pi OS Desktop, `digifunk`), Codec-Bridge bauen, Benchmark (erledigt 04.12.).
2. DMR-Empfang/Senden mit USB-Ton über die vorhandenen Dienste (ohne neue Oberfläche).
3. Qt-Hauptansicht mit Touch und Tastatur (gebaut 0.2.1.215, `carendmr/digifunk/`).
4. Menüseiten (Favoriten, Audio, System, Tasten belegen – gebaut 0.2.1.221), Ersteinrichtung
   und Autostart (gebaut 0.2.1.223), Installationsskript (gebaut 0.2.1.224).
5. Tischaufbau: Bedienfeld (Drehregler, Tasten, LEDs, Mikrofon-PTT) an GPIO (gebaut 0.2.1.225,
   `carendmr/digifunk/panel.py`, Prüfung `--digifunk-gpio-test`); RT95-Ziffernfeld zum Schluss.
6. Weitere Netze (FM, YSF) je nach Freigabe.
7. Gehäuse: Frontplatte, dann Rest.
