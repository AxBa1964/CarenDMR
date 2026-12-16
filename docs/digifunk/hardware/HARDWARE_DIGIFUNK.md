# DigiFunk – Hardware-Blatt und Stückliste (Prototyp)

Stand 15.12.2026 (0.2.1.375). DigiFunk ist das Funkgerät für Sehende auf dem Raspberry Pi 5.
**Andere Hardware als die CarenDMR-Box** – nichts von hier auf die Box übertragen und umgekehrt.

Zusammengefasst aus `docs/digifunk/DIGIFUNK_KONZEPT.md` (Abschnitte „Hardware“ und
„Gehäuse-Entwurf 2“), `docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md` (gilt bei Widerspruch für
die Verdrahtung), `docs/digifunk/software/DIGIFUNK_PI_EINRICHTUNG.md` und `hardware/digifunk/`.
Geprüfte Bauteil-Maße stehen im privaten Repo `AxBa1964/bauteile`. Was im Repo nicht belegt ist,
ist als **offen** markiert.

## Überblick

| Bereich | Stand (Tischaufbau / Gehäuse-Entwurf) | Quelle |
|---|---|---|
| Rechner | Raspberry Pi 5, 8 GB, mit Aktivkühler | Konzept „Hardware“ |
| Betriebssystem | Raspberry Pi OS 64 Bit mit Desktop, Gerätename `digifunk` | Konzept „Abgrenzung“ |
| Anzeige | Elecrow 7" Display-C, 1024 × 600, HDMI + Touch über USB | Konzept „Hardware“ |
| Ton | USB-Soundkarte (meldet sich in PipeWire als „Unitek Y-247A“; Foto `hardware/digifunk/soundkarte_ugreen_platine_2026-12-08.jpg`) → PAM8302 → Lautsprecher; Mikrofon-Kapsel an der Soundkarte | Einrichtung, Konzept |
| Lautsprecher | 69,5 × 31 × 17,8 mm, 4 Löcher Ø 3,8 mm, eingebaut hinter dem Display, Ausgabe nach oben | Konzept „Gehäuse-Entwurf 2“ |
| Mikrofon extern | RJ45-Buchse (Yaesu-Belegung) für M-70 / SSM-75E, Umschaltung per Relais HW-482 | Verdrahtung Abschnitt 6 |
| Bedienung | 23 Gateron-Tasten (links 2, rechts 2 × 6, F-Block 3 × 3), Drehgeber EC11 mit Taster, PTT, Ein/Aus an J2 | Verdrahtung |
| Tasten-Anbindung | 2 × Portexpander MCP23017 (CJMCU-Platine) an I2C, Adressen 0x20 und 0x21 | Verdrahtung Abschnitt 3 |
| Anzeige-LEDs | 2 × LED 5 mm (grün RX, rot TX), je 330 Ω | Verdrahtung Abschnitt 2 |
| Strom | Netzteil 5 V / 5 A USB-C (offizielles 27-W-Netzteil des Pi 5); mit schwächerem flackerte das Display | Konzept, Einrichtung |

**Verbindliche Bildschirmgröße (Festlegung Axel 16.12.2026, 0.2.1.379):** Jede DigiFunk-Maske passt in
**1024 × 600 Pixel** (Konstanten `SCREEN_WIDTH`/`SCREEN_HEIGHT` in `carendmr/digifunk/style.py`). Listen
scrollen, Knopfreihen bleiben fest sichtbar; nichts darf nach unten aus dem Bild rutschen. Geprüft für alle
Menüseiten, Einstellungen, QSO-Modus und Rundenansicht in `tests/test_digifunk_bildschirmgroesse_021379.py`
(neue Seiten dort ergänzen).
| Gehäuse | 3D-Druck, L-Tastenfeld (`hardware/digifunk/cad/gehaeuse.py`), Prüfschablonen und Druckmodelle; Größe noch offen | `hardware/digifunk/cad/README.md` |

**Offen beim Ton:** Ob die gezeigte UGREEN-Platine und die als „Unitek Y-247A“ gemeldete Karte
dieselbe sind, ist im Repo nicht festgehalten.

## Pinbelegung (Kurzfassung)

Vollständig: `docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md`, Abschnitte 2–6; Bild
`hardware/digifunk/pinleiste_pi5.png`.

| Funktion | Pin | GPIO |
|---|---|---|
| Expander E1/E2: 3V3, SDA, SCL, GND | 1, 3, 5, 6 | 2 (SDA), 3 (SCL) |
| Interrupt E1 / E2 | 11 / 13 | 17 / 27 |
| PTT oben | 7 | 4 |
| Drehgeber CLK / DT / SW, + an 3V3 (Pin 17) | 29 / 31 / 33 | 5 / 6 / 13 |
| LED grün RX / rot TX | 32 / 36 | 12 / 16 |
| PTT am RJ45-Mikrofon (10 kΩ nach 3V3) | 22 | 25 |
| Mikrofon-Relais S (10 kΩ nach GND) | 37 | 26 |
| Relais + und RJ45 +5 V | 4 | – |
| Ein/Aus | J2 des Pi 5 | kein GPIO |

Frei gehalten: GPIO7–11 (SPI; GPIO8/7 später Mikrofon UP/DOWN), 14/15 (UART), 18–21 (I2S), 22–24.

## Stückliste (aus dem Repo zusammengetragen)

Prototyp-Stand. Bezugsquellen und Artikelnummern sind im Repo **nicht** erfasst (offen).

### Elektronik

| Anzahl | Teil | Hinweis |
|---|---|---|
| 1 | Raspberry Pi 5, 8 GB | mit Aktivkühler |
| 1 | Netzteil USB-C 5 V / 5 A | offizielles 27-W-Netzteil |
| 1 | microSD-Karte | Größe im Repo nicht festgehalten (offen) |
| 1 | Elecrow 7" Display-C | HDMI (Micro-HDMI am Pi) + 1 × USB für Touch |
| 1 | Micro-HDMI-Kabel/-Adapter | Konzept: „prüfen“ |
| 1 | USB-Soundkarte | siehe „Offen beim Ton“ |
| 1 | Verstärker PAM8302 | an der grünen Buchse, nur linker Kanal |
| 1 | Lautsprecher 69,5 × 31 mm | Modell/Impedanz im Repo nicht festgehalten (offen) |
| 1 | Elektret-Kapsel | eingebautes Mikrofon an der Soundkarte |
| 1 | RJ45-Buchse auf Platine (34,2 × 27 mm, Stiftleiste 1–8) | Yaesu-Mikrofon |
| 1 | Relais-Modul HW-482 (JQC-3F) | Umschaltung Kapsel / RJ45 |
| 1 | Kondensator 1–10 µF (nicht 47 pF) | in der RJ45-MIC-Leitung |
| 2 | Widerstand 10 kΩ | PTT-RJ45 nach 3V3, Relais S nach GND |
| 2 | Portexpander MCP23017 (CJMCU) | 0x20, 0x21 |
| 23 + 1 | Gateron-Taster | 23 Tasten + Ein/Aus |
| 1 | Drehgeber EC11 | Knopf Ø 35 mm selbst gedruckt |
| 2 | LED 5 mm (grün, rot) + 2 × 330 Ω | |
| – | Kabel, Clips | gesteckt (Prototyp) |

### Gedruckte Teile

Prüfschablonen, Frontblende, Tastenträger, Kappen, Gehäuse, Aufstell-Rampe:
`hardware/digifunk/cad/README.md` (Abschnitte „Druckmodelle“, „Gehäuse-Alternativen“). Welche
Gehäuse-Alternative gebaut wird, ist offen (`docs/offene-punkte-digifunk.md`).

## Weg zur Platine (nach der Pilotphase)

Wunsch Axel 12.12.2026 (`docs/offene-punkte-digifunk.md`, Abschnitt 4): eigene Platine in
**KiCad** statt Kabel, fertigen lassen, für eine kleine Serie.

**Im Prototyp provisorisch:**

- Tasten über zwei fertige MCP23017-Platinen mit Clips und Steckkabeln.
- Ton über USB-Soundkarte + PAM8302 + Relais (Treiberabhängigkeit bewusst in Kauf genommen).
- Mikrofon-Umschaltung mit Netzrelais (Klicken im Raum hörbar).
- Kondensator und Widerstände frei verdrahtet.

**Vorschlag (Claude 12.12., noch nicht entschieden):** Audio-Codec **WM8960** per I2S
(`dtoverlay=wm8960-soundcard`) statt Soundkarte + PAM8302 + Relais: zwei Mikrofoneingänge per
Software umschaltbar, Lautsprecher-Endstufe, Kopfhörer mit Buchsenerkennung. Dazu 2 × MCP23017
als Chip, Wannenstecker für Tasten, Stecker für Drehgeber, LEDs, PTT, RJ45, J2.

**Für das KiCad-Layout festzulegen (offen, Axel):**

- Platine auf dem Pi (über dem Kühler, 24 mm hoch) oder daneben mit 40-poligem Flachkabel.
- Lautsprecher-Impedanz.
- SMD-Bestückung durch den Hersteller ja/nein.
- Mikrofon UP/DOWN (RJ45 Stift 1/2) erst messen, dann an GPIO8/7.
- Gehäuse-Variante (Größe) muss feststehen, bevor die Platinenmaße festgelegt werden.
