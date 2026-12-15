# CarenDMR-Box – Hardware-Blatt

Stand 15.12.2026 (0.2.1.375). Gilt für die an Caren ausgelieferte Box (Prototyp der Pilotphase).
**Die Box ist eigene Hardware und nicht DigiFunk.** Ton über I2S an der Steckleiste,
**keine USB-Soundkarte**.

Zusammengefasst aus `hardware/box/VERDRAHTUNG_PI4B.md` (gilt bei Widerspruch),
`docs/box/hardware/CARENDMR_BOX_STUECKLISTE.md`, `hardware/box/cad/README.md` und
`docs/box/CARENDMR_BOX_KONZEPT.md`. Hier steht nur, was dort belegt ist; Lücken sind als
**offen** markiert.

## Überblick

| Bereich | Gebaut (Prototyp) | Quelle |
|---|---|---|
| Rechner | Raspberry Pi 4 Model B, 1 GB, mit Lüfter | Stückliste, Konzept |
| Betriebssystem | Raspberry Pi OS Lite 64 Bit, ohne Desktop, Hostname `carendmr-box` | DigiFunk-Konzept (Abgrenzung), Einrichtung |
| Ton aus | I2S-Verstärker MAX98357A (Modul HW-792) → Lautsprecher Zuahaly 3 W / 8 Ω | Verdrahtung Abschnitt 3 |
| Ton ein | I2S-Mikrofon INMP441 (kurzes Modul), im Mikrofonhalter auf dem Deckel | Verdrahtung Abschnitt 4, `hardware/mikrofon/cad/` |
| Treiber | `dtoverlay=googlevoicehat-soundcard`, Karte `sndrpigooglevoi` (eine Karte für beides) | Verdrahtung Abschnitt 3 |
| Bedienung | 12 Gateron-Brown-Taster: 11 Tasten + PTT-Leiste (2 Taster parallel) | Verdrahtung Abschnitt 7 |
| Rückmeldung | Sprachansagen, Vibrationsmodul DAOKAI 5 V (nur bei PTT) | Verdrahtung Abschnitt 6 |
| Strom | Standard-USB-C-Netzteil 5 V / 5 A (mindestens 5,1 V / 3 A), einziges Kabel nach außen | Stückliste |
| Speicher | microSD 32 GB | Stückliste |
| Gehäuse | 3D-Druck PETG, Bambu Lab H2S, Variante `box2` (Unterteil + Deckel mit Mikrofonhalter) | `hardware/box/cad/README.md` |
| Verbindung | WLAN/LAN des Pi, BrandMeister über das Netz | Einrichtung |

## Pinbelegung (Kurzfassung)

Physischer Pin (1–40) / GPIO (BCM). Vollständige Tabelle und Steckplan:
`hardware/box/VERDRAHTUNG_PI4B.md`, Abschnitte 5 und 8; Zeichnungen
`hardware/box/verdrahtung_pinleiste.png` und `verdrahtung_uebersicht.png`.

| Funktion | Pin | GPIO |
|---|---|---|
| PTT (2 Taster parallel) | 7 | 4 |
| Taste 1 / 2 / 3 / 4 | 11 / 13 / 15 / 29 | 17 / 27 / 22 / 5 |
| ◀ / ▶ | 31 / 33 | 6 / 13 |
| − leiser / + lauter | 32 / 37 | 12 / 26 |
| • Info / X / ◯ großer Kreis | 16 / 22 / 18 | 23 / 25 / 24 |
| Masse aller Tasten | 9 | – |
| I2S BCLK (Verstärker + Mikrofon SCK) | 12 | 18 |
| I2S LRC (Verstärker + Mikrofon WS) | 35 | 19 |
| I2S DIN zum Verstärker | 40 | 21 |
| I2S SD vom Mikrofon | 38 | 20 |
| Vibration IN | 26 | 7 |
| Verstärker Vin, Vibration VCC (5-V-Verteiler) | 2 | – |
| Lüfter + / − | 4 / 6 | – |
| Mikrofon VDD 3,3 V / GND / L/R | 1 / 14 / 39 | – |
| frei lassen (Overlay belegt SD_MODE) | 36 | 16 |

Software-Seite: `config/keypad.local.json` (BCM-Nummern), Vorlage `config/keypad.example.json`.

## Stückliste

Eigenes Blatt: `docs/box/hardware/CARENDMR_BOX_STUECKLISTE.md` (Elektronik, Druckteile,
Schrauben, alles bei Amazon bestellt).

## Weg zur Platine (nach der Pilotphase)

Ziel (Axel, 14./15.12.2026): Nach bestandener Pilotphase ein Platinen-Layout in **KiCad**, das
die freie Verdrahtung ersetzt, damit eine kleine Serie gebaut werden kann. Grundlage ist die
Belegung oben; Kabelfarben und Innenfotos des Prototyps werden bewusst nicht erfasst.

**Im Prototyp provisorisch:**

- Freie Verdrahtung mit Dupont-Kabeln und Stiftleisten-Stücken als Verteiler (5 V, BCLK, LRC, Masse).
- Fertige Module statt Bauteilen: MAX98357A-Modul HW-792, INMP441-Modul, DAOKAI-Vibrationsmodul.
- Taster einzeln mit Litze an den Pi gelötet bzw. gesteckt, gemeinsame Masse-Leitung.
- Zweite Masse des Verstärkers über Pin 34.

**Für das KiCad-Layout festzulegen (offen):**

- Form: Aufsteckplatine (HAT) auf der Steckleiste oder Platine daneben mit Flachkabel – offen.
- I2S-Takt: Das Mikrofon am 40-cm-Schwanenhals störte den Bit-Takt; vorgeschlagen, aber **nicht
  geprüft**, ist ein Puffer 74HC125/74LVC125 an 3,3 V (Verdrahtung Abschnitt 4). Leitungslängen
  und Masseführung der Taktleitungen auf der Platine kurz halten.
- Verstärker SD-Anschluss: liegt per Overlay auf GPIO16 (Pin 36), wird im Prototyp nicht genutzt;
  ob er auf der Platine verbunden wird (Stummschalten zwischen Tönen), offen.
- Einschalten per Taste: geht nur über GPIO3 (Pin 5); der große Kreis liegt heute auf Pin 18.
  Auf der Platine entscheiden, ob der Kreis auf Pin 5 kommt (Software: `"power": 3`).
- Bauteile auf der Platine (Chips direkt, z. B. MAX98357A) oder weiter Module – offen.
- Steckverbinder für Taster, Lautsprecher, Mikrofon und Vibration – offen.
- Gehäuse `box2` muss zur Platine passen (Maße der Platine in `hardware/box/cad/` nachtragen).
- Bestückung durch den Hersteller (SMD) ja/nein – offen.

## Was die Box nicht hat

USB-Soundkarte (UGREEN), PAM8302, Elektret-Kapsel, Display, Drehgeber, Portexpander. Das sind
Teile früherer Entwicklungsstände bzw. von DigiFunk und werden hier nicht übernommen.
