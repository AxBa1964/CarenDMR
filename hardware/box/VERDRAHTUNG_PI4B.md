# CarenDMR-Box – Verdrahtung und Anschlüsse (Raspberry Pi 4B)

Alles, was in der Box an den Raspberry Pi 4B angeschlossen wird: Strom, Lüfter,
I2S-Verstärker MAX98357A, Lautsprecher, Mikrofon, Vibrationsmodul und die
12 Tasten. Stand 0.2.1.172 (01.12.2026).

**Neu in 0.2.1.172 – Wiedergabe und Aufnahme über I2S laufen (01.12.2026):**
Overlay **`dtoverlay=googlevoicehat-soundcard`** (eine Karte für Verstärker und
Mikrofon). Dieses Overlay belegt **GPIO16** für den SD-Anschluss des Verstärkers,
deshalb ist das Vibrationsmodul von Pin 36 auf **Pin 26 (GPIO7)** umgezogen
(`"vibration_gpio": 7` in `keypad.local.json`). Mikrofon: ein INMP441-Modul mit
**kurzen** Leitungen; Papagei-Test sauber, Pegel mit „Mikrofon-Lautstärke (dB)“
in der Web-Verwaltung angehoben. Das Modul am 40-cm-Schwanenhals stört den
Bit-Takt (Abschnitt 4) und wartet auf einen Puffer. Abhakliste: Abschnitt 5.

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

Quellen dieser Zusammenfassung: `docs/box/CARENDMR_BOX_KONZEPT.md` (Belegung,
Verstärker, Mikrofon), `hardware/box/cad/README.md` (Einbau im Gehäuse),
`docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md` (Software). Bei Widerspruch gilt diese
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
- Treiber (Pi, einmalig): in `/boot/firmware/config.txt` die Zeile
  **`dtoverlay=googlevoicehat-soundcard`** eintragen (Wiedergabe **und** Aufnahme)
  und neu starten. `aplay -l` und `arecord -l` zeigen danach die Karte
  `sndrpigooglevoi`. In der Web-Verwaltung (Audio) diese Karte als **Lautsprecher**
  und **Mikrofon** wählen.
  - Das Overlay hat keine Parameter und belegt **GPIO16** (SD_MODE des
    Verstärkers, geprüft mit `dtc`: `sdmode-gpios = <… 0x10 …>`). Pin 36 daher
    frei lassen – oder später den SD-Anschluss des Verstärkers dorthin legen.
  - Nur Wiedergabe ginge mit `dtoverlay=max98357a,no-sdmode`. **Ohne
    `no-sdmode`** belegt dieses Overlay GPIO4 (= PTT, Pin 7), die Box meldet dann
    „Taste ptt (GPIO4) … GPIO busy“.
- **5-V-Verteiler:** ein Stück Stiftleiste (4 Pins), unten miteinander verbunden.
  Ein Kabel von Pin 2 darauf, davon abgezogen Verstärker **Vin** und
  Vibrationsmodul **VCC** (ein Pin Reserve). Feste Dupont-Kontakte statt Klemmen.
- **Keine Wago-Klemmen für die I2S-Leitungen** – damit lief am 01.12.2026 kein Ton.

## 4. Mikrofon

### Rückfall: Elektret-Kapsel an der USB-Soundkarte (bis 01.12.2026 Stufe 1)

Die USB-Soundkarte (UGREEN, C-Media HS-100B) bleibt **nur für das Mikrofon**: USB
an eine **schwarze** USB-A-Buchse des Pi (die blauen USB-3.0-Buchsen können das
WLAN stören), Kapsel-Stecker (3,5 mm, 3-polig TRS) in die **rote** Buchse. Die
**grüne** Buchse bleibt leer. In der Web-Verwaltung (Audio) die Soundkarte als
**Mikrofon** wählen.

| Kapsel | Stecker |
|---|---|
| Minus (Anschluss, der mit dem Kapselgehäuse verbunden ist) | Schaft (Masse) |
| Plus / Signal | Spitze |

### Stufe 2: I2S-Mikrofon INMP441 (läuft mit kurzem Modul)

Seit 01.12.2026 nimmt die Box über I2S auf: kurzes INMP441-Modul, Anschluss wie
in der Tabelle unten, Overlay `googlevoicehat-soundcard`. Test ohne CarenDMR:
`arecord -D plughw:CARD=sndrpigooglevoi,DEV=0 -c 2 -r 48000 -f S32_LE -d 5 -V stereo /tmp/mic.wav`
(Stimme nur links, weil L/R auf Masse; Rohpegel beim Sprechen aus der Nähe nur
ca. 6 % – die Software hebt ihn mit „Mikrofon-Lautstärke (dB)“ an, bis +24 dB).

**Modul am 40-cm-Schwanenhals (noch offen):**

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

Bis dahin bleibt das kurze Modul in Betrieb; das lange nur ohne Grau (SCK)
anstecken – oder gar nicht.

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

## 5. Steckplan zum Abhaken (Stand 01.12.2026, läuft)

Lüfter (Pin 4, 6) und Tastatur (Abschnitt 7, Masse auf Pin 9) bleiben, wie sie
stecken. Jeder Pi-Pin hat genau ein Kabel; wo zwei Teile dasselbe Signal brauchen,
sitzt ein **Verteiler** (Stück Stiftleiste, Pins unten gebrückt) auf dem Pin.

**Am Pi**

| ✓ | Pin | Kabel |
|---|---|---|
| ☐ | 1 | Mikrofon **VDD** (Plus, 3,3 V) |
| ☐ | 2 | **5-V-Verteiler** |
| ☐ | 12 | **Takt-Verteiler BCLK** |
| ☐ | 14 | Mikrofon **GND** (Minus) |
| ☐ | 20 | **Masse-Verteiler** |
| ☐ | 26 | Vibrationsmodul **IN** (umgezogen von Pin 36) |
| ☐ | 30 | Vibrationsmodul **GND** |
| ☐ | 32 | Taste **− leiser** (umgesteckt von Pin 35) |
| ☐ | 34 | Leitung vom **Masse-Verteiler** (zweite Masse) |
| ☐ | 35 | **Takt-Verteiler LRC** |
| ☐ | 38 | Mikrofon **SD** |
| ☐ | 39 | Mikrofon **L/R** |
| ☐ | 40 | Verstärker **DIN** |

Pin 36 bleibt **frei** (GPIO16 gehört dem Overlay).

**Auf den Verteilern**

| ✓ | Verteiler | Kabel |
|---|---|---|
| ☐ | 5 V (Pin 2) | Verstärker **Vin**, Vibrationsmodul **VCC** |
| ☐ | BCLK (Pin 12) | Verstärker **BCLK**, Mikrofon **SCK** |
| ☐ | LRC (Pin 35) | Verstärker **LRC**, Mikrofon **WS** |
| ☐ | Masse (Pin 20) | Verstärker **GND**, Leitung zu Pin 34 |

Am Verstärker **SD** und **GAIN** frei; Lautsprecher an die Schraubklemme.
Jedes Kabel vor dem Stecken mit der Pin-Nummer beschriften.

## 6. Vibrationsmodul (DAOKAI 5 V)

| Modul | Anschluss |
|---|---|
| **IN** (Signal) | **Pin 26** (GPIO7) – vorher Pin 36 (GPIO16), dort jetzt Overlay |

Vibriert nur bei **PTT** (Drücken und Loslassen, je 0,15 s), nicht bei anderen
Tasten. Test ohne Box-Software (Dienst gestoppt): `pinctrl set 7 op dh` / `op dl`.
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

Bedeutung der Tasten (kurz / lang / doppelt): `docs/box/CARENDMR_BOX_KONZEPT.md`,
Abschnitt „12-Tasten-Belegung“.

## 8. Gesamte GPIO-Leiste

| Pin | Art | Belegt mit | | Pin | Art | Belegt mit |
|---|---|---|---|---|---|---|
| 1 | 3,3 V | **Mikrofon VDD** | | 2 | 5 V | **5-V-Verteiler** (Verstärker Vin, Vibration VCC) |
| 3 | GPIO2 | frei | | 4 | 5 V | **Lüfter +** |
| 5 | GPIO3 | frei (Ein/Aus vorgesehen) | | 6 | GND | **Lüfter −** |
| 7 | GPIO4 | **PTT** | | 8 | GPIO14 | frei |
| 9 | GND | **Masse aller Tasten** | | 10 | GPIO15 | frei |
| 11 | GPIO17 | **Taste 1** | | 12 | GPIO18 | **I2S BCLK** → Verstärker + Mikrofon SCK |
| 13 | GPIO27 | **Taste 2** | | 14 | GND | **Mikrofon GND** |
| 15 | GPIO22 | **Taste 3** | | 16 | GPIO23 | **Info** |
| 17 | 3,3 V | frei | | 18 | GPIO24 | **großer Kreis** |
| 19 | GPIO10 | frei | | 20 | GND | **Masse-Verteiler** (Verstärker GND) |
| 21 | GPIO9 | frei | | 22 | GPIO25 | **X** |
| 23 | GPIO11 | frei | | 24 | GPIO8 | frei |
| 25 | GND | Masse, frei | | 26 | GPIO7 | **Vibration IN** |
| 27 | ID_SD | nicht benutzen | | 28 | ID_SC | nicht benutzen |
| 29 | GPIO5 | **Taste 4** | | 30 | GND | **Vibration GND** |
| 31 | GPIO6 | **◀ links** | | 32 | GPIO12 | **− leiser** (neu) |
| 33 | GPIO13 | **▶ rechts** | | 34 | GND | Masse, frei |
| 35 | GPIO19 | **I2S LRC** → Verstärker + Mikrofon WS | | 36 | GPIO16 | frei lassen (Overlay: SD_MODE) |
| 37 | GPIO26 | **+ lauter** | | 38 | GPIO20 | **Mikrofon SD** |
| 39 | GND | **Mikrofon L/R** | | 40 | GPIO21 | **I2S DIN** (Verstärker) |

Pin 34: zweite Masse des Verstärkers. Freier GND-Pin für später: 25.

## 9. Konfiguration (Software)

- Tastenbelegung: `config/keypad.local.json` auf dem Pi (Vorlage
  `config/keypad.example.json`). Die GPIO-Nummern dort sind **BCM-Nummern**
  (dritte Spalte der Tastentabelle), nicht die physischen Pins.
  Vibration: **`"vibration_gpio": 7`** (Pin 26; seit 0.2.1.187 auch die Vorgabe
  im Programm und in der Vorlage – mit `googlevoicehat-soundcard` geht 16 nicht).
- Prüfen ohne Funk: `.venv/bin/python main.py --box-selftest` – Menü
  1 Lautsprecher, 2 Mikrofon, 3 Tasten (jede Taste wird einzeln mit GPIO gemeldet),
  4 Vibration. Vorher den Dienst stoppen: `sudo systemctl stop carendmr-box`.
  Seit 0.2.1.187 nimmt der Test die Belegung aus `keypad.local.json` und die in der
  Web-Verwaltung gewählten Audiogeräte (sonst I2S-Karte, dann USB-Soundkarte).
- GPIO-Pakete: `swig`, `liblgpio-dev` (System), `gpiozero`, `lgpio` (Python).
- `"quieter": 12` (seit 0.2.1.164 auch die Vorgabe im Programm). Wer eine eigene
  `keypad.local.json` mit `"quieter": 19` hat, muss sie auf 12 ändern.
- Audio: Empfang und Ansagen laufen seit 0.2.1.143 über einen gemeinsamen Strom
  (kein dmix mehr nötig). In der Web-Verwaltung (Audio) Lautsprecher **und**
  Mikrofon = voiceHAT-Karte; „Mikrofon-Lautstärke (dB)“ anheben (INMP441 ist leise).

## 10. Reihenfolge beim Umbau auf I2S (Stufe 1)

1. Dienst stoppen: `sudo systemctl stop carendmr-box`.
2. Taste „− leiser" von **Pin 35 auf Pin 32** umstecken bzw. umlöten;
   `config/keypad.local.json`: `"quieter": 12`.
3. PAM8302 und das Kabel aus der grünen Buchse entfernen.
4. Verstärker und Vibrationsmodul nach der Abhakliste (Abschnitt 5)
   anschließen (Mikrofon erst in Stufe 2), Lautsprecher an die Schraubklemme.
5. Overlay `dtoverlay=googlevoicehat-soundcard` eintragen, Vibration auf Pin 26
   und `"vibration_gpio": 7`, neu starten, `aplay -l` und `arecord -l` prüfen
   (Abschnitt 3; nicht `max98357a` ohne `no-sdmode` – das blockiert PTT/GPIO4).
6. `--box-selftest` (ab 0.2.1.187; ältere Fassungen nicht benutzen – sie belegten
   GPIO19 = I2S-Wort-Takt als Taste): 1 Lautsprecher, 2 Mikrofon, 3 Tasten
   („− leiser“ meldet GPIO12), 4 Vibration (GPIO7).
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
- **Kabelfarben:** werden beim Prototyp nicht erfasst (Spalte bleibt leer). Nach der
  Pilotphase ersetzt ein Platinen-Layout (KiCad) die freie Verdrahtung.
