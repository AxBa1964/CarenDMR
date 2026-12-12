# DigiFunk – Verdrahtungsplan Gehäuse (Vorschlag 09.12.2026)

Gilt für das Gehäuse mit L-Tastenfeld (`hardware/digifunk/cad/gehaeuse.py`): 23 Tasten
(links 2, rechts 2 × 6, F-Block 3 × 3), Ein/Aus, Drehgeber, 2 LEDs, 2 Portexpander MCP23017.
Grundlage: Entscheidungen vom 08.12. im Konzept (Abschnitt „Portexpander vorhanden“),
GPIO-Tabelle F2 und Pin-Bild `hardware/digifunk/pinleiste_pi5.png`.

**Abkürzungen:** **E1** = Expander 1, **E2** = Expander 2 (die beiden MCP23017-Platinen).
E1 ist die Platine **von vorn gesehen links** (X 261,5, näher am Display), E2 die **rechte** (X 295,5, am Rand).
Von hinten beim Verdrahten ist es umgekehrt: E1 rechts, E2 links. Unterschieden werden sie nur durch A0
(E1: A0 an GND → Adresse 0x20, E2: A0 an 3V3 → 0x21) – am besten mit Edding „E1“/„E2“ beschriften.
**GPA0 … GPB6** = die Eingänge auf der Expander-Platine (so aufgedruckt). **3V3** = 3,3 V, **GND** = Masse.
In Tabelle 2 steht in jeder Zeile: Pin-Nummer am Pi | was der Pin ist | wohin der Draht geht.

**Stand:** Am Gerät aufgebaut und geprüft (11.12.2026, gesteckt mit Clips). Seit 0.2.1.312 liest DigiFunk
die 22 Expander-Tasten (`carendmr/digifunk/expander.py`, Abfrage alle 10 ms; INTA an GPIO17/27 ist verdrahtet,
wird aber nicht gebraucht).

## 1. Lage im Gehäuse (von vorn gesehen)

- Pi 5: X 141,5 … 226,5, SD-Karte rechts, USB-C hinten (Kabel nach hinten) → die **Stiftleiste liegt
  an der Vorderkante**, **Pin 1 am rechten Ende** (SD-Seite). Pin 1 erkennt man am **eckigen Lötauge**;
  innere Reihe = ungerade Pins (1, 3, 5 …), äußere Reihe (Platinenrand) = gerade (2, 4, 6 …).
  Vor dem Anlöten mit dem Pin-Bild abgleichen.
- Expander E1 bei X 261,5, Expander E2 bei X 295,5 (je hinter dem rechten Tastenfeld).
- Alles, was zu den Expandern geht (3V3, GND, SDA, SCL, INT), liegt am **rechten Ende** der
  Stiftleiste (Pins 1–13) → kurze Wege.

## 2. Raspberry Pi 5 – Stiftleiste

| Pin | GPIO | Geht an | Bemerkung |
|---|---|---|---|
| 1 | 3V3 | E1 VCC, E1 RESET, E2 VCC, E2 RESET, E2 A0 | Expander nur an **3,3 V** |
| 3 | GPIO2 (SDA) | E1 SDA, E2 SDA | I2C, beide parallel |
| 5 | GPIO3 (SCL) | E1 SCL, E2 SCL | I2C, beide parallel |
| 6 | GND | E1 GND, E2 GND | von dort weiter an A0–A2 / Tasten-Masse |
| 7 | GPIO4 | Taste **PTT** (rechts unten) | direkt am Pi, Software kennt ihn schon („PTT_TOP“) |
| 9 | GND | PTT, zweiter Kontakt | |
| 11 | GPIO17 | E1 INTA | Interrupt Expander 1 |
| 13 | GPIO27 | E2 INTA | Interrupt Expander 2 |
| 17 | 3V3 | Drehgeber „+“ | **nie 5 V** |
| 29 / 31 / 33 | GPIO5 / 6 / 13 | Drehgeber CLK / DT / SW | wie Tischaufbau |
| 30 | GND | Drehgeber GND | |
| 32 | GPIO12 | LED grün (RX), Anode über 330 Ω | wie Tischaufbau |
| 36 | GPIO16 | LED rot (TX), Anode über 330 Ω | wie Tischaufbau |
| 34 | GND | beide LED-Kathoden (kurzes Bein) | |
| 22 | GPIO25 | RJ45-Mikrofon **Pin 6 (PTT)**, dazu 10 kΩ nach 3V3 (Pin 17) | Software: „PTT_MIC“, schaltet das Relais (Abschnitt 6) |
| 37 | GPIO26 | Relais HW-482 **S**, dazu 10 kΩ nach GND (Pin 39) | aktiv high; beim Booten aus (Abschnitt 6) |
| 39 | GND | Relais **−**, RJ45-Mikrofon **Pin 7 (GND)** | |
| 4 | 5V | Relais **+**, RJ45-Mikrofon **Pin 3 (+5V)** | Relais ca. 71 mA, M-70 15 mA |
| 2 | 5V | PAM8302 VIN | nur falls der Verstärker am Pi hängt |
| 14 | GND | PAM8302 GND | |

Zu hell? Ab 0.2.1.316 unter **Einstellungen → Anzeige → „LED-Helligkeit“** dimmen (PWM, 100/60/30/15/5 %).
Zusätzlich geht ein größerer Vorwiderstand (z. B. 1 kΩ statt 330 Ω) – vorher mit Dupont in Reihe ausprobieren.

Nicht an die Stiftleiste:
- **Ein/Aus-Taste** (links oben, Gateron) → Anschluss **J2** des Pi 5 (2 Kontakte, Polung egal, kein GPIO).
  J2 = zwei Lötaugen **ohne Stifte** zwischen HDMI0/BAT und USB-C (Foto `hardware/digifunk/pi5_j2_ein_aus_2026-12-11.png`).
  Zum Stecken eine 2-polige Stiftleiste 2,54 mm einlöten, sonst Drähte direkt anlöten. Kurz drücken = herunterfahren
  bzw. einschalten, lange halten = hart aus.
- Display: HDMI (Micro-HDMI am Pi) + **ein** USB (Touch); Soundkarte: USB.

Frei bleiben: GPIO7–11 (SPI aus lassen; GPIO8/7 = Mikrofon UP/DOWN, später), 14/15 (UART), 18–21 (I2S), 22–24.

## 3. Expander (CJMCU-Platine MCP23017)

| Anschluss | E1 (Adresse 0x20) | E2 (Adresse 0x21) |
|---|---|---|
| VCC | 3V3 (Pin 1) | 3V3 |
| GND | GND (Pin 6) | GND |
| SDA / SCL | Pin 3 / Pin 5 | Pin 3 / Pin 5 |
| RESET | **3V3** (nicht offen lassen!) | **3V3** |
| A0 | GND | **3V3** |
| A1 / A2 | GND | GND |
| INTA | GPIO17 (Pin 11) | GPIO27 (Pin 13) |
| INTB | offen (Software spiegelt INTA/INTB) | offen |
| GPA7 / GPB7 | **offen, nicht benutzen** | **offen, nicht benutzen** |
| NC/SO, NC/CS | offen | offen |

**Widerstände „103“ (10 kΩ) auf der Platine – messen nicht nötig, die Tabelle gilt so.**
Die Platine hat eigene 10-kΩ-Widerstände, die einige Anschlüsse leicht nach 3V3 oder GND ziehen. Nach dem
Foto (`hardware/digifunk/mcp23017_vorderseite_2026-12-08.jpg`, nicht gemessen) hängt das 8-beinige Netz „103“
an A2, A1, A0 und RESET, die zwei einzelnen „103“ unten vermutlich an SDA/SCL.
- Es ändert nichts an der Verdrahtung: A0–A2 und RESET werden **fest per Draht** gesetzt wie oben. Ein Draht
  setzt sich gegen 10 kΩ immer durch; es geht nichts kaputt (z. B. A0 an 3V3 gegen 10 kΩ nach GND: ca. 0,3 mA).
- SDA/SCL-Widerstände parallel zu denen des Pi sind unkritisch.
- Wer es wissen will (Pi aus, Multimeter auf Ohm): A0 bzw. RESET gegen GND und gegen VCC messen –
  ca. 10 kΩ heißt, dort hängt ein Widerstand.

**Stecken statt löten:** Mit Clips/Steckkabeln geht es auch und bleibt änderbar. Fehlen Expander bei
`i2cdetect` oder kommen und gehen sie, zuerst die Clips an SDA/SCL, VCC und GND prüfen.

**INTA finden:** Doppelleiste, 2. Zeile, Aufdruck „ITB/ITA“ (= INTB/INTA). Vermutlich äußere Spalte (Platinenrand)
= A, innere = B. Prüfen mit Durchgangsprüfer: INTA = Chip-Beinchen 20 (Chip lesbar, Punkt links unten → obere
Reihe, 6. von rechts). Dieselbe Spalte ist dann auch GPA0 … GPA7.

## 4. Tasten an den Expandern

Jede Taste: **ein Kontakt an den Expander-Eingang, der andere an GND.** Keine Widerstände –
der Chip hat eigene Pull-ups (schaltet die Software ein). Tipp: pro Tastenträger einen
**Masse-Draht von Taste zu Taste** durchschleifen und einmal an GND des zugehörigen Expanders.

### E1 (0x20) – F-Block und linke Tasten

| Eingang | Taste | Lage |
|---|---|---|
| GPA0 | F1 | F-Block oben links |
| GPA1 | F2 | F-Block oben Mitte |
| GPA2 | F3 | F-Block oben rechts |
| GPA3 | F4 | F-Block Mitte links |
| GPA4 | F5 | F-Block Mitte |
| GPA5 | F6 | F-Block Mitte rechts |
| GPA6 | F7 | F-Block unten links |
| GPB0 | F8 | F-Block unten Mitte |
| GPB1 | F9 | F-Block unten rechts |
| GPB2 | Stumm (mute) | links, 2. von oben |
| GPB3 | REC | links, 3. von oben |
| GPB4–GPB6 | frei (Reserve) | |

Die zwei linken Tasten haben den weitesten Weg (ca. 25–30 cm) – unkritisch, Leitung
an der Gehäusewand entlang, nicht direkt am HDMI-Kabel.

### E2 (0x21) – rechtes Tastenfeld 2 × 6 (eine Spalte je Port)

| Eingang | Taste | | Eingang | Taste |
|---|---|---|---|---|
| GPA0 | TG zurück ◀ | | GPB0 | TG vor ▶ |
| GPA1 | leiser − | | GPB1 | lauter + |
| GPA2 | speichern (Diskette) | | GPB2 | Buddy (Herz) |
| GPA3 | DMR | | GPB3 | YSF |
| GPA4 | FN | | GPB4 | AGC |
| GPA5 | FUNC | | GPB5 | frei (PTT liegt direkt am Pi) |
| GPA6 | frei | | GPB6 | frei |

GPA0–GPA5 = linke Spalte (X 280) von oben nach unten, GPB0–GPB5 = rechte Spalte (X 299,5).

Bilanz: 22 Tasten an den Expandern (E1 11, E2 11), 6 Eingänge Reserve; PTT, Ein/Aus,
Drehgeber und LEDs direkt am Pi. GPIO am Pi: I2C 2 + INT 2 + PTT 1 + Drehgeber 3 + LEDs 2 = 10.

## 5. Prüfen am Pi

I2C einschalten (einmalig) und Expander suchen – erwartet werden **20** und **21**:

```bash
sudo raspi-config nonint do_i2c 0
sudo apt install -y i2c-tools
i2cdetect -y 1
```

Fehlt eine Adresse: VCC/GND, RESET an 3V3 und A0–A2 prüfen. Zeigt sich nur 20 doppelt bzw. gar
nichts: SDA/SCL vertauscht. Danach Drehgeber, LEDs und PTT wie gewohnt mit
`python main.py --digifunk-gpio-test`. Der Test meldet „Expander gefunden: E1 (0x20), E2 (0x21) – 22 Tasten“
und zeigt jede Expander-Taste an, z. B. „gedrückt     Stumm · E1 GPB2“.

**Tastengriff „zum Desktop“ am Gehäuse:** F1 + F9 zusammen 5 s halten (Tischaufbau: R1 + R6).

**Vorbelegung (frei änderbar unter Menü → Tasten belegen):** F1–F4 FAV 1–4, F5 Info, F6 Wer war das?,
F7 Talkgroup eingeben, F8 QSO loggen, F9 Nochmal hören; Stumm, REC, TG zurück/vor, leiser/lauter wie
aufgedruckt; seit 0.2.1.314 Speichern = QSO loggen, Buddy (Herz) = Station zu Funkfreunden, DMR/YSF = direkt
ins Netz, AGC = ein/aus. FN, FUNC: noch ohne Funktion.

## 6. Mikrofon an RJ45 (Yaesu) mit Relais – ab 0.2.1.334

Für **Yaesu M-70** (Tischmikrofon) und **SSM-75E** (Handmikrofon des FTDX10). Belegung und Messungen:
Konzept, Abschnitt „Mikrofon an RJ45 mit Yaesu-Belegung“. Die Stiftleiste der RJ45-Platine zählt
gleich wie Yaesu (Stift 1 = Pin 1, gemessen 12.12.).

**Umschaltung:** In Ruhe hört die Soundkarte die **eingebaute Kapsel**. Drückst du PTT am RJ45-Mikrofon,
zieht das Relais an (Mikrofon an der RJ45-Buchse), DigiFunk sendet; nach dem Loslassen fällt es zurück,
sobald das Senden beendet ist. PTT oben, Bildschirm und Leertaste senden immer über die eingebaute Kapsel.
Ohne Strom und beim Booten ist immer die eingebaute Kapsel dran.

### Drahtliste – ein Draht pro Zeile (Wunsch Axel 12.12.)

R1 = 10-kΩ-Widerstand an der PTT, R2 = 10-kΩ-Widerstand am Relais, C = Kondensator 1 µF,
Klinke = Stecker für die rote Buchse der Soundkarte. Zum Abhaken:

| Nr. | Von | Nach |
|---|---|---|
| 1 | Pi Pin 4 (5 V) | RJ45 Stift 3 |
| 2 | Pi Pin 4 (5 V) | Relais + |
| 3 | Pi Pin 39 (GND) | RJ45 Stift 7 |
| 4 | Pi Pin 39 (GND) | Relais − |
| 5 | Pi Pin 39 (GND) | R2, Bein 1 |
| 6 | Relais S | R2, Bein 2 |
| 7 | Relais S | Pi Pin 37 (GPIO26) |
| 8 | RJ45 Stift 6 | Pi Pin 22 (GPIO25) |
| 9 | Pi Pin 22 (GPIO25) | R1, Bein 1 |
| 10 | Pi Pin 17 (3,3 V) | R1, Bein 2 |
| 11 | RJ45 Stift 5 | C, Bein 1 |
| 12 | C, Bein 2 | Relais Schraube links (NO) |
| 13 | Relais Schraube Mitte (COM) | Klinke Spitze |
| 14 | Relais Schraube rechts (NC) | Kapsel Plus |
| 15 | Klinke Hülse | RJ45 Stift 4 |
| 16 | Klinke Hülse | Kapsel Minus |

An der RJ45-Platine sind es damit **5 Drähte** (Stift 3, 4, 5, 6, 7), je einer.
Nicht anschließen: RJ45 Stift 1, 2, 8 und der Ring der Klinke. Pin 17 trägt schon den Drehgeber +.
Elko statt Folie: Polung siehe „Achtung“ unten.

### RJ45-Platine (Stift = Yaesu-Pin)

| Stift | Signal | Geht an |
|---|---|---|
| 1 | DOWN | frei (später GPIO7, Pin 26 – vorher Pegel messen) |
| 2 | UP | frei (später GPIO8, Pin 24 – vorher Pegel messen) |
| 3 | +5V | Pi **Pin 4** (5 V) |
| 4 | MIC GND | Masse der Mikrofonleitung zur Soundkarte (Schirm/Hülse des Klinkensteckers) |
| 5 | MIC | Kondensator **1–10 µF** (Axel: 1 µF; Elko-Polung siehe unten) → Relais **NO** |
| 6 | PTT | Pi **Pin 22** (GPIO25) + 10 kΩ nach 3V3 (Pin 17) |
| 7 | GND | Pi **Pin 39** (GND) |
| 8 | FAST | frei |

### Relais HW-482 (von vorn auf die Schrauben, links → rechts)

| Anschluss | Geht an |
|---|---|
| Schraube links **NO** | Kondensator von RJ45-Stift 5 (MIC) |
| Schraube Mitte **COM** | Mikrofoneingang der Soundkarte (Spitze des Steckers in der roten Buchse) |
| Schraube rechts **NC** | eingebaute Kapsel, Plus-Seite (bisher an der Spitze) |
| Stift **S** | Pi **Pin 37** (GPIO26) + 10 kΩ von S nach GND |
| Stift **+** | Pi **Pin 4** (5 V) |
| Stift **−** | Pi **Pin 39** (GND) |

**Die zwei 10-kΩ-Widerstände liegen nie in der Leitung**, sondern jeweils quer von der Leitung weg
(Frage Axel 12.12.): Die Leitung selbst ist ein normaler Draht.

```text
RJ45-Stift 6 ──── Draht ────┬──── Pi Pin 22 (GPIO25)
                            └─[10 kΩ]── Pi Pin 17 (3,3 V)

Relais S ──────── Draht ────┬──── Pi Pin 37 (GPIO26)
                            └─[10 kΩ]── Pi Pin 39 (GND)
```

Also zwei Widerstände insgesamt: einer an der PTT nach 3,3 V, einer am Relais nach GND.

Masse wird **nicht** geschaltet: Kapsel-Minus, RJ45-Stift 4 und die Hülse des Soundkarten-Steckers
liegen zusammen. Praktisch: ein Stück Klinkenkabel (3,5 mm) für die rote Buchse abschneiden – Spitze → COM,
Hülse → Masse; der Ring bleibt frei.

**Achtung (12.12.):** Ein Keramik-Scheibchen mit Aufdruck „47“ ist **47 pF**, nicht 4,7 µF – rund
100 000-mal zu klein, der Ton käme nicht durch (Foto `hardware/digifunk/kondensator_47pf_2026-12-12.jpg`).
Richtig: Elko oder Folie mit Aufdruck „4,7 µF“ bzw. „4u7“, Vielschicht-Keramik „475“. Mit einem gepolten Elko
(ab 16 V): vorher bei angestecktem M-70 die Gleichspannung messen – RJ45-Stift 5 gegen Stift 4 und an der
Steckerspitze gegen Hülse (Soundkarte gesteckt). **Plus des Elkos zur höheren Spannung.** Ohne Messung: zwei
Elkos 10 µF gegeneinander in Reihe (Minus an Minus) = etwa 5 µF ungepolt.

**Warum der Kondensator:** Die Soundkarte legt Vorspannung für die Kapsel auf die Leitung, das M-70 hat
eigene 5 V. Der Kondensator lässt nur den Ton durch, nicht die Gleichspannung.

### Prüfen

1. `python main.py --digifunk-gpio-test`: Nach den LEDs klickt das Relais 1 s („Mikrofon-Relais (GPIO26) an“).
   PTT am Mikrofon drücken → „gedrückt … PTT Mikrofon · GPIO25“ und das Relais klickt mit.
2. DigiFunk, Papagei (TG 9990): einmal mit PTT oben sprechen (eingebaute Kapsel), einmal mit PTT am M-70.
   Pegel unter Menü → Klang: „Mikrofon eingebaut“ für die Kapsel, „Mikrofon RJ45“ für M-70/SSM-75E
   (ab 0.2.1.335 getrennt, bis +30 dB; RJ45 gilt nur, solange das Relais angezogen ist).
3. Kratzt es beim Umschalten oder im Ton: Das Relais ist für Netzstrom gebaut; dann gegen ein Reedrelais
   tauschen (gleiche Verdrahtung).
