# CarenDMR-Box – Verdrahtung und Anschlüsse (Raspberry Pi 4B)

Alles, was in der Box an den Raspberry Pi 4B angeschlossen wird: Strom, Lüfter,
I2S-Verstärker MAX98357A, Lautsprecher, Mikrofon, Vibrationsmodul und die
12 Tasten. Stand 0.2.1.171 (01.12.2026).

**Neu in 0.2.1.169 – Ton über I2S läuft (01.12.2026):** Verstärker direkt an Pin 2,
12, 20, 35, 40; Empfang und Ansagen kommen aus dem Lautsprecher. 5 V für Verstärker
und Vibrationsmodul über einen **5-V-Verteiler** an Pin 2 (Stiftleiste, Pins
unten gebrückt). Das **Mikrofon ist vorerst wieder abgeklemmt**: Mit Mikrofon-Abzweig
über Wago-Klemmen an BCLK/LRC kam nur ein „Pip“, ohne Mikrofon läuft der Ton.
Ursache offen (Klemmenkontakt oder Mikrofon-Anschluss). Masse der Tasten auf
**Pin 9**, Vibration GND auf **Pin 30**. Abhakliste: Abschnitt 5.

**Neu in 0.2.1.164 – Ton über I2S statt USB-Soundkarte** (Entscheidung 30.11.2026,
im Gehäuse ist kein Platz für Soundkarte, Klinkenstecker und PAM8302):

- Ausgabe: **I2S-Verstärker MAX98357A** an der GPIO-Leiste (ersetzt PAM8302 und
  den Soundkarten-Ausgang).
- Taste **„− leiser" zieht von Pin 35 auf Pin 32** um (Pin 35 ist jetzt der I2S-Wort-Takt).
- Mikrofon in zwei Stufen: **Stufe 1** (jetzt) Elektret-Kapsel weiter an der
  USB-Soundkarte (nur noch rote Buchse); **Stufe 2** I2S-Mikrofon **INMP441** am
  Schwanenhals, dann entfällt die Soundkarte ganz.

Die Tasten-, Lüfter- und Vibrations-Belegung ist wie gebaut und per
`--box-selftest` am 29.11.2026 aufgenommen (bis auf den Umzug von „leiser").

Quellen dieser Zusammenfassung: `docs/CARENDMR_BOX_KONZEPT.md` (Belegung,
Verstärker, Mikrofon), `hardware/box/cad/README.md` (Einbau im Gehäuse),
`docs/CARENDMR_BOX_PI_EINRICHTUNG.md` (Software). Bei Widerspruch gilt diese
Datei für die **gebaute** Box mit 12 Tasten; die 13-Tasten-Variante im Konzept
ist nur ein Entwurf.

> Das Tastenfeld mit **Pico H** (`hardware/keypad/README.md`, `steckbrett.svg`)
> ist ein eigenes Gerät für den PC und hat eine andere Belegung. Nicht verwechseln.

## Bilder

**Übersicht – was wohin gesteckt wird:**

![Anschlussübersicht](verdrahtung_uebersicht.png)

**GPIO-Leiste – welcher Pin wofür:**

![GPIO-Leiste](verdrahtung_pinleiste.png)

Die Farben in den Bildern zeigen die **Art** des Anschlusses (Taste, Masse, 5 V …),
**nicht die Kabelfarbe**. Die Kabelfarben stehen in der Tabelle unten (Spalte
zum Ausfüllen). Bilder neu erzeugen: `python verdrahtung_zeichnen.py` in diesem
Ordner (Belegung oben im Skript in `PINS`).

## Lage des Pi in der Box

- **GPIO-Leiste vorne**, zu den Tasten (ca. 20 mm hinter der Podest-Vorderwand).
- **USB-C-Strombuchse hinten**, zur Rückwand.
- Daraus folgt beim echten Pi 4B (von oben gesehen, Tasten vorne):
  **USB-A-Buchsen und LAN links**, **microSD-Karte rechts**,
  **Pin 1 der GPIO-Leiste rechts**, Pin 39/40 links.
  (Pi-Maßzeichnung: GPIO und USB-C liegen an gegenüberliegenden Längskanten,
  USB-A/LAN und microSD an gegenüberliegenden Schmalseiten.)
- Pin 1 erkennt man am **eckigen Lötauge** auf der Platinenunterseite.
  Ungerade Pins (1, 3, … 39) liegen in der **inneren** Reihe (zur Platinenmitte),
  gerade Pins (2, 4, … 40) an der **Platinenkante**.

## Wichtig: physischer Pin ≠ GPIO-Nummer

**Gelötet und gesteckt wird nach dem physischen Pin** (1–40, Zählung auf der
Leiste). Die GPIO-Nummer (BCM) braucht nur die Software (`config/keypad.local.json`).
Beispiel: GPIO24 liegt auf **Pin 18**, nicht auf Pin 24.

## 1. Stromversorgung

| Was | Wohin | Hinweis |
|---|---|---|
| Netzteil 5,1 V / 3 A (USB-C, offizielles empfohlen) | **USB-C-Buchse des Pi** (hinten) | einziges Kabel nach außen |

- Neues Gehäuse `box2`: Die USB-C-Buchse des Pi liegt direkt in der Rückwand,
  das Netzteil wird von außen eingesteckt (keine Kabelklemme mehr).
- Altes Gehäuse `box_gehaeuse.py`: Stecker durch die Öffnung in der Rückwand
  (13,2 × 7,2 mm), außen Kabelklemme mit 2 × M3 × 8.
- Einschalten: Strom stecken (der große Kreis kann die Box derzeit nicht
  einschalten, siehe „Offen“). Ausschalten: großer Kreis 3 s halten, nach dem
  Abschalt-Ton den Stecker ziehen.

## 2. Lüfter

| Lüfter-Kabel | Pin | Bedeutung |
|---|---|---|
| Plus (meist rot) | **Pin 4** | 5 V |
| Minus (meist schwarz) | **Pin 6** | GND |

Der Lüfter hängt nur an 5 V und GND, belegt also keinen GPIO. Pin 4 und 6 sind
damit belegt – dort nichts anderes anschließen.

## 3. Verstärker MAX98357A und Lautsprecher

Modul HW-792 mit Stiftleiste (Vin, GND, SD, GAIN, DIN, BCLK, LRC) und
Schraubklemme für den Lautsprecher. Laut Aufdruck ohne Beschaltung: **9 dB
Verstärkung, Ausgabe (L+R)/2** (Mono-Mischung). **SD und GAIN bleiben frei.**
Anschluss am besten mit Dupont-Kabeln Buchse–Buchse (steckbar, ohne Löten).

| MAX98357A | Pi-Pin | GPIO | Hinweis |
|---|---|---|---|
| **Vin** | **Pin 2** (5 V) | – | Pin 4 ist durch den Lüfter belegt |
| **GND** | **Pin 20** (GND) | – | |
| **LRC** | **Pin 35** | GPIO19 | I2S-Wort-Takt – erst nach dem Umzug der Taste „leiser" |
| **BCLK** | **Pin 12** | GPIO18 | I2S-Bit-Takt |
| **DIN** | **Pin 40** | GPIO21 | Tondaten zum Verstärker |
| **SD**, **GAIN** | frei lassen | – | |
| Schraubklemme **+ / −** | Lautsprecher | – | **nie an Masse** (Brückenausgang) |

- Lautsprecher Zuahaly **3 W / 8 Ω** (Modul: 4–8 Ω, 3 W).
- Lautstärke nur in der Software (Web-Verwaltung bzw. Tasten + / −); der
  MAX98357A hat kein Poti.
- Treiber (Pi, einmalig): prüfen, ob das Overlay vorhanden ist –
  `ls /boot/firmware/overlays | grep -i -e max98357 -e hifiberry-dac` –, dann in
  `/boot/firmware/config.txt` die Zeile `dtoverlay=max98357a,no-sdmode` ergänzen und neu
  starten. `aplay -l` zeigt danach eine zusätzliche Karte. In der Web-Verwaltung
  (Audio) diese Karte als **Lautsprecher** wählen.
- **5-V-Verteiler:** ein Stück Stiftleiste (4 Pins), unten miteinander verbunden.
  Ein Kabel von Pin 2 darauf, davon abgezogen Verstärker **Vin** und
  Vibrationsmodul **VCC** (ein Pin Reserve). Feste Dupont-Kontakte statt Klemmen.
- **Keine Wago-Klemmen für die I2S-Leitungen** – damit lief am 01.12.2026 kein Ton.
- Wenn in Stufe 2 das INMP441 in Betrieb geht, braucht es ein Overlay für Wiedergabe
  **und** Aufnahme (Kandidat `googlevoicehat-soundcard`, am Pi prüfen).

## 4. Mikrofon

### Stufe 1 (jetzt): Elektret-Kapsel an der USB-Soundkarte

Die USB-Soundkarte (UGREEN, C-Media HS-100B) bleibt **nur für das Mikrofon**: USB
an eine **schwarze** USB-A-Buchse des Pi (die blauen USB-3.0-Buchsen können das
WLAN stören), Kapsel-Stecker (3,5 mm, 3-polig TRS) in die **rote** Buchse. Die
**grüne** Buchse bleibt leer. In der Web-Verwaltung (Audio) die Soundkarte als
**Mikrofon** wählen.

| Kapsel | Stecker |
|---|---|
| Minus (Anschluss, der mit dem Kapselgehäuse verbunden ist) | Schaft (Masse) |
| Plus / Signal | Spitze |

### Stufe 2: I2S-Mikrofon INMP441 am Schwanenhals (SCK abgezogen)

Befund 01.12.2026 (mit Stiftleisten-Verteilern, ohne Wago-Klemmen):

- Litzenfarben am Modul: Rot VDD, Schwarz GND, Grün SD, Braun L/R, Blau WS,
  Grau SCK – am Modul nachgeprüft.
- **Sobald Grau (SCK) am Bit-Takt (Pin 12) hängt, ist der Verstärker stumm**,
  sofort und reproduzierbar, auch beim Ein-/Ausstecken unter Strom. Blau (WS)
  an Pin 35 stört nicht.
- Kein Schluss: Pin 12 zeigt mit und ohne Grau 1,655 V (Gleichspannung beim
  Abspielen). Schon die **Messspitze** an Pin 12 macht den Verstärker stumm.
- **Kein Erfolg** mit 47 Ω in Grau und mit zweiter Masse Verstärker → Pi
  (Verteiler an Pin 20, zusätzlich Pin 34).
- Folgerung: Der Bit-Takt verträgt keine zusätzliche Leitung. Vorschlag (nicht
  geprüft): **Puffer** für den Mikrofon-Takt, z. B. **74HC125 oder 74LVC125 an
  3,3 V** (nicht 74AHCT125: braucht 5 V, Ausgang 5 V zerstört das INMP441).
  Erst auf dem Steckbrett testen.

Gegenprobe: Ein zweites INMP441-Modul mit **kurzen** Leitungen am selben Verteiler
(SCK an Pin 12) stört den Verstärker **nicht** – Ursache ist also die 40-cm-Leitung
oder das erste Modul.

Bis dahin bleibt beim langen Mikrofon **Grau abgezogen**.

Das Mikrofon funktioniert erst mit dem Overlay für Wiedergabe **und** Aufnahme
und der Software von Stufe 2; bis dahin bleibt die Elektret-Kapsel an der
USB-Soundkarte der Weg zum Senden.

| INMP441 | Anschluss | GPIO | Hinweis |
|---|---|---|---|
| **VDD** | **Pin 1** (3,3 V) | – | nicht an 5 V |
| **GND** | **Pin 14** (GND) | – | Pin 9 ist die Masse der Tasten |
| **SCK** | Takt-Verteiler an **Pin 12** | GPIO18 | gemeinsam mit Verstärker BCLK |
| **WS** | Takt-Verteiler an **Pin 35** | GPIO19 | gemeinsam mit Verstärker LRC |
| **SD** | **Pin 38** | GPIO20 | Daten vom Mikrofon |
| **L/R** | **Pin 39** (GND) | – | linker Kanal |

- Die Taktleitungen (Pin 12, Pin 35) brauchen Verstärker **und** Mikrofon –
  über Stiftleisten-Verteiler, nicht über Wago-Klemmen.
- 40 cm I2S durch den Schwanenhals ist ungeprüft: erst auf dem Steckbrett mit
  40 cm Kabel testen (Masse-Ader neben SCK, Adern verdrillt).
- Mikrofongehäuse am Schwanenhals: Konzept in `docs/offene-punkte.md`.
- Danach entfallen USB-Soundkarte und Elektret-Kapsel.

## 5. Steckplan zum Abhaken (Stand 01.12.2026)

Lüfter (Pin 4, 6) und Tastatur (Abschnitt 7, Masse auf Pin 9) bleiben, wie sie
stecken.

**Am Pi (jetzt, Ton läuft)**

| ✓ | Pin | Kabel |
|---|---|---|
| ☐ | 2 | **5-V-Verteiler** |
| ☐ | 12 | Verstärker **BCLK** |
| ☐ | 20 | Masse-Verteiler: Verstärker **GND** + Leitung zu Pin 34 |
| ☐ | 30 | Vibrationsmodul **GND** |
| ☐ | 32 | Taste **− leiser** (umgesteckt von Pin 35, erledigt 01.12.2026) |
| ☐ | 35 | Verstärker **LRC** |
| ☐ | 36 | Vibrationsmodul **IN** |
| ☐ | 40 | Verstärker **DIN** |

**Am 5-V-Verteiler**

| ✓ | Kabel |
|---|---|
| ☐ | Verstärker **Vin** |
| ☐ | Vibrationsmodul **VCC** |

Am Verstärker **SD** und **GAIN** frei; Lautsprecher an die Schraubklemme.

**Stufe 2 – Mikrofon** (erst nach dem Steckbrett-Test, Abschnitt 4)

| ✓ | Pin | Kabel |
|---|---|---|
| ☐ | 1 | Mikrofon **VDD** (Plus) |
| ☐ | 12 | Takt-Verteiler: Verstärker **BCLK** + Mikrofon **SCK** |
| ☐ | 14 | Mikrofon **GND** (Minus) |
| ☐ | 35 | Takt-Verteiler: Verstärker **LRC** + Mikrofon **WS** |
| ☐ | 38 | Mikrofon **SD** |
| ☐ | 39 | Mikrofon **L/R** |
Jedes Kabel vor dem Stecken mit der Pin-Nummer beschriften.

## 6. Vibrationsmodul (DAOKAI 5 V)

| Modul | Anschluss |
|---|---|
| **IN** (Signal) | **Pin 36** (GPIO16) |
| **GND** | **Pin 30** |
| **VCC** (5 V laut Aufdruck) | **5-V-Verteiler** an Pin 2 (Abschnitt 3) |

Beide 5-V-Pins (2, 4) sind durch Verstärker und Lüfter belegt, daher der Verteiler.

## 7. Tasten (12 Stück)

Jede Taste hat zwei Kontakte:
1. **ein Draht an ihren Pin** (Tabelle),
2. **der andere Kontakt an die gemeinsame Masse** – alle Tasten an einer
   GND-Sammelleitung, diese an einen freien GND-Pin (9, 14, 25, 30, 34 oder 39).

Kein Widerstand nötig: Der Pi schaltet interne Pull-ups ein, eine Taste ist
„gedrückt“, wenn sie den Pin auf Masse zieht. Die PTT-Leiste hat **zwei Taster
parallel** – beide an Pin 7 und an Masse.

| Taste | Physischer Pin | GPIO (BCM, Software) | Name in `keypad.local.json` | Kabelfarbe |
|---|---|---|---|---|
| PTT (beide Taster parallel) | **7** | 4 | `ptt` | |
| Taste 1 | **11** | 17 | `fav1` | |
| Taste 2 | **13** | 27 | `fav2` | |
| Taste 3 | **15** | 22 | `fav3` | |
| Taste 4 | **29** | 5 | `fav4` | |
| ◀ links (zurück) | **31** | 6 | `prev` | |
| ▶ rechts (vor) | **33** | 13 | `next` | |
| − leiser (umgezogen, vorher Pin 35) | **32** | 12 | `quieter` | |
| + lauter | **37** | 26 | `louder` | |
| • Info | **16** | 23 | `info` | |
| X | **22** | 25 | `x` | |
| ◯ großer Kreis | **18** | 24 | `power` | |
| Masse aller Tasten | 9, 14, 25, 30, 34 oder 39 | – | – | |

Bedeutung der Tasten (kurz / lang / doppelt): `docs/CARENDMR_BOX_KONZEPT.md`,
Abschnitt „12-Tasten-Belegung“.

## 8. Gesamte GPIO-Leiste

| Pin | Art | Belegt mit | | Pin | Art | Belegt mit |
|---|---|---|---|---|---|---|
| 1 | 3,3 V | Stufe 2: **Mikrofon VDD** | | 2 | 5 V | **5-V-Verteiler** (Verstärker Vin, Vibration VCC) |
| 3 | GPIO2 | frei | | 4 | 5 V | **Lüfter +** |
| 5 | GPIO3 | frei (Ein/Aus vorgesehen) | | 6 | GND | **Lüfter −** |
| 7 | GPIO4 | **PTT** | | 8 | GPIO14 | frei |
| 9 | GND | **Masse aller Tasten** | | 10 | GPIO15 | frei |
| 11 | GPIO17 | **Taste 1** | | 12 | GPIO18 | **I2S BCLK** → Verstärker (Stufe 2 auch Mikrofon SCK) |
| 13 | GPIO27 | **Taste 2** | | 14 | GND | Stufe 2: **Mikrofon GND** |
| 15 | GPIO22 | **Taste 3** | | 16 | GPIO23 | **Info** |
| 17 | 3,3 V | frei | | 18 | GPIO24 | **großer Kreis** |
| 19 | GPIO10 | frei | | 20 | GND | **Verstärker GND** |
| 21 | GPIO9 | frei | | 22 | GPIO25 | **X** |
| 23 | GPIO11 | frei | | 24 | GPIO8 | frei |
| 25 | GND | Masse, frei | | 26 | GPIO7 | frei |
| 27 | ID_SD | nicht benutzen | | 28 | ID_SC | nicht benutzen |
| 29 | GPIO5 | **Taste 4** | | 30 | GND | **Vibration GND** |
| 31 | GPIO6 | **◀ links** | | 32 | GPIO12 | **− leiser** (neu) |
| 33 | GPIO13 | **▶ rechts** | | 34 | GND | Masse, frei |
| 35 | GPIO19 | **I2S LRC** → Verstärker (Stufe 2 auch Mikrofon WS) | | 36 | GPIO16 | **Vibration IN** |
| 37 | GPIO26 | **+ lauter** | | 38 | GPIO20 | Stufe 2: **Mikrofon SD** |
| 39 | GND | Stufe 2: **Mikrofon L/R** | | 40 | GPIO21 | **I2S DIN** (Verstärker) |

Freie GND-Pins für später: 25 und 34.

## 9. Konfiguration (Software)

- Tastenbelegung: `config/keypad.local.json` auf dem Pi (Vorlage
  `config/keypad.example.json`). Die GPIO-Nummern dort sind **BCM-Nummern**
  (dritte Spalte der Tastentabelle), nicht die physischen Pins.
  Vibration: `"vibration_gpio": 16`.
- Prüfen ohne Funk: `.venv/bin/python main.py --box-selftest` – Menü
  1 Lautsprecher, 2 Mikrofon, 3 Tasten (jede Taste wird einzeln mit GPIO gemeldet),
  4 Vibration. Vorher den Dienst stoppen: `sudo systemctl stop carendmr-box`.
- GPIO-Pakete: `swig`, `liblgpio-dev` (System), `gpiozero`, `lgpio` (Python).
- `"quieter": 12` (seit 0.2.1.164 auch die Vorgabe im Programm). Wer eine eigene
  `keypad.local.json` mit `"quieter": 19` hat, muss sie auf 12 ändern.
- Audio: Empfang und Ansagen laufen seit 0.2.1.143 über einen gemeinsamen Strom
  (kein dmix mehr nötig). In der Web-Verwaltung (Audio) Lautsprecher = I2S-Karte,
  Mikrofon = USB-Soundkarte (Stufe 1).

## 10. Reihenfolge beim Umbau auf I2S (Stufe 1)

1. Dienst stoppen: `sudo systemctl stop carendmr-box`.
2. Taste „− leiser" von **Pin 35 auf Pin 32** umstecken bzw. umlöten;
   `config/keypad.local.json`: `"quieter": 12`.
3. PAM8302 und das Kabel aus der grünen Buchse entfernen.
4. Verstärker und Vibrationsmodul nach der Abhakliste (Abschnitt 5)
   anschließen (Mikrofon erst in Stufe 2), Lautsprecher an die Schraubklemme.
5. Overlay `dtoverlay=max98357a,no-sdmode` eintragen, neu starten, `aplay -l` prüfen.
   **Wichtig `no-sdmode`:** Ohne den Zusatz belegt der Treiber GPIO4 (= PTT, Pin 7)
   für den SD-Anschluss; die Box meldet dann „Taste ptt (GPIO4) … GPIO busy“
   (Befund 01.12.2026, laut `/boot/firmware/overlays/README`: `sdmode-pin`
   Vorgabe GPIO4).
6. **`--box-selftest` vorerst nicht benutzen:** Er kennt noch die alte
   Tastenbelegung (würde GPIO19 = I2S-Wort-Takt als Taste belegen) und spielt
   den Lautsprecher-Test über die USB-Soundkarte. Reparatur steht in
   `docs/offene-punkte.md`.
7. Web-Verwaltung Audio: Geräte wählen, Probeton, „Betrieb neu starten",
   Papagei-Test.

Einbau ins neue Gehäuse `box2`: `hardware/box/cad/README.md` (Kabel zuerst an den
Pi stecken, dann den Pi von vorne einschieben).

## Offen

- **Einschalten per Taste:** Der große Kreis liegt auf Pin 18 (GPIO24). Nur
  **Pin 5 (GPIO3)** kann den Pi aus dem heruntergefahrenen Zustand wecken.
  Entweder den großen Kreis auf Pin 5 umlöten (dann in `keypad.local.json`
  `"power": 3`), oder weiter per Stromstecker einschalten.
- **Verstärker stumm zwischen Tönen:** Pin 38 (GPIO20) ist jetzt fürs Mikrofon
  reserviert. Falls der MAX98357A in Pausen rauscht, SD an einen anderen freien
  GPIO (z. B. Pin 26, GPIO7) legen; braucht dann Software.
- **Kabelfarben**: in der Tastentabelle nachtragen.
