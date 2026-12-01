# CarenDMR-Box – Verdrahtung und Anschlüsse (Raspberry Pi 4B)

Alles, was in der Box an den Raspberry Pi 4B angeschlossen wird: Strom, Lüfter,
USB-Soundkarte, Mikrofon, Verstärker, Lautsprecher, Vibrationsmodul und die
12 Tasten. Stand 0.2.1.163 (30.11.2026), Belegung wie gebaut und per
`--box-selftest` am 29.11.2026 aufgenommen.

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

- Gerader USB-C-Stecker durch die Öffnung in der Rückwand (13,2 × 7,2 mm).
- Außen die **Kabelklemme** als Zugentlastung: Kabel von unten durch den Schlitz
  in die Bohrung drücken, Platte mit 2 × M3 × 8 an der Rückwand festschrauben.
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

## 3. USB-Soundkarte (UGREEN, C-Media HS-100B)

| Was | Wohin |
|---|---|
| USB-Stecker der Soundkarte (Kabel 140 mm) | eine **USB-A-Buchse des Pi** (links) |
| **grüne** Buchse (Kopfhörer-Ausgang) | Eingang des Verstärkers PAM8302 (Abschnitt 5) |
| **rote** Buchse (Mikrofon-Eingang) | Mikrofon (Abschnitt 4) |

- Die Karte sitzt quer in der **Rasthalterung** unter dem hinteren Teil der
  Tastenplatte; von oben eindrücken. Das USB-Kabel läuft durch die offene
  Unterkante der Podest-Vorderwand zum Pi.
- Welche USB-A-Buchse: nicht festgelegt, beide Arten funktionieren.
  Empfehlung: eine **schwarze (USB 2.0)** Buchse; die blauen USB-3.0-Buchsen
  können das 2,4-GHz-WLAN stören.
- **Nicht** den eingebauten 3,5-mm-Ausgang des Pi verwenden (rauscht).
- Prüfen nach dem Anstecken: `lsusb`, `arecord -l`, `aplay -l` zeigen die Karte
  (Name `Device`). Danach in der Web-Verwaltung (Audio) Lautsprecher und Mikrofon
  wählen – mit dmix-Einrichtung jeweils „default“
  (`docs/CARENDMR_BOX_PI_EINRICHTUNG.md`, Abschnitt 8.4).

## 4. Mikrofon

**Endausbau:** Elektret-Kapsel 6 mm im **Schwanenhals** (40 cm, M10×1, vorne Mitte
im Deckel, eine Mutter oben, eine unten). Das Kabel läuft durch den Schwanenhals
nach innen und endet in einem **3-poligen 3,5-mm-Stecker (TRS)** in der
**roten Buchse** der Soundkarte. Die Soundkarte liefert die Speisespannung für
die Kapsel.

| Kapsel | Stecker |
|---|---|
| Minus (Anschluss, der mit dem Kapselgehäuse verbunden ist) | Schaft (Masse) |
| Plus / Signal | Spitze |

- Keine Handy-Mikrofone/Headsets mit **4-poligem** Stecker (TRRS) in die rote
  Buchse – die Belegung passt nicht.
- Keine Mikrofon-Verstärkermodule (MAX9814/MAX4466) – die liefern Linepegel.
- Gegen Brummen: Kabel **kurz, verdrillt, geschirmt**, weg von Pi, Netzteil und
  Lüfter; Ferritkern hilft.
- Erste Tests ohne Löten: „USB Mini Mikrofon“ (BerryBase 125147) direkt in eine
  USB-A-Buchse des Pi.

## 5. Verstärker PAM8302 und Lautsprecher

| PAM8302 | Anschluss | Hinweis |
|---|---|---|
| **A+** | Stecker in der **grünen** Buchse: Spitze + Ring (zusammen) | Audio-Signal |
| **A−** | Stecker in der grünen Buchse: Schaft | Audio-Masse |
| **VIN** | **Pin 2** (5 V) | Pin 4 ist durch den Lüfter belegt |
| **GND** | **Pin 20** (GND) | |
| **SD** | an **VIN** (Verstärker immer an) | später an Pin 38 (GPIO20), siehe „Offen“ |
| **OUT+** | Lautsprecher + | |
| **OUT−** | Lautsprecher − | **nie an Masse** (Brückenausgang) |

- Lautsprecher Zuahaly **3 W / 8 Ω**, rechts unter dem Deckel unter dem
  Lochgitter, geklebt. PAM8302 ebenfalls geklebt.
- Lautstärke **grob am Trimmpoti** des PAM8302, fein in der Software
  (Web-Verwaltung bzw. Tasten + / −). Für den ersten Test das Poti weit
  zurückdrehen.

## 6. Vibrationsmodul (DAOKAI 5 V)

| Modul | Anschluss |
|---|---|
| **IN** (Signal) | **Pin 36** (GPIO16) |
| **GND** | freier GND-Pin (9, 14, 25, 30, 34 oder 39) |
| **VCC** | **noch nicht dokumentiert** – bitte nachtragen, wie gebaut |

Hinweis zu VCC: Die beiden 5-V-Pins des Pi (2 und 4) sind schon durch Verstärker
und Lüfter belegt. Wo VCC in der gebauten Box angeschlossen ist, steht bisher in
keiner Unterlage.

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
| − leiser | **35** | 19 | `quieter` | |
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
| 1 | 3,3 V | frei | | 2 | 5 V | **Verstärker VIN** |
| 3 | GPIO2 | frei | | 4 | 5 V | **Lüfter +** |
| 5 | GPIO3 | frei (Ein/Aus vorgesehen) | | 6 | GND | **Lüfter −** |
| 7 | GPIO4 | **PTT** | | 8 | GPIO14 | frei |
| 9 | GND | Masse, frei | | 10 | GPIO15 | frei |
| 11 | GPIO17 | **Taste 1** | | 12 | GPIO18 | frei |
| 13 | GPIO27 | **Taste 2** | | 14 | GND | Masse, frei |
| 15 | GPIO22 | **Taste 3** | | 16 | GPIO23 | **Info** |
| 17 | 3,3 V | frei | | 18 | GPIO24 | **großer Kreis** |
| 19 | GPIO10 | frei | | 20 | GND | **Verstärker GND** |
| 21 | GPIO9 | frei | | 22 | GPIO25 | **X** |
| 23 | GPIO11 | frei | | 24 | GPIO8 | frei |
| 25 | GND | Masse, frei | | 26 | GPIO7 | frei |
| 27 | ID_SD | nicht benutzen | | 28 | ID_SC | nicht benutzen |
| 29 | GPIO5 | **Taste 4** | | 30 | GND | Masse, frei |
| 31 | GPIO6 | **◀ links** | | 32 | GPIO12 | frei |
| 33 | GPIO13 | **▶ rechts** | | 34 | GND | Masse, frei |
| 35 | GPIO19 | **− leiser** | | 36 | GPIO16 | **Vibration IN** |
| 37 | GPIO26 | **+ lauter** | | 38 | GPIO20 | frei (später Verstärker SD) |
| 39 | GND | Masse, frei | | 40 | GPIO21 | frei |

Welche der freien GND-Pins für die Tasten-Masse und das Vibrationsmodul
tatsächlich benutzt sind, ist nicht dokumentiert – bei Bedarf in der Tabelle
oben nachtragen.

## 9. Konfiguration (Software)

- Tastenbelegung: `config/keypad.local.json` auf dem Pi (Vorlage
  `config/keypad.example.json`). Die GPIO-Nummern dort sind **BCM-Nummern**
  (dritte Spalte der Tastentabelle), nicht die physischen Pins.
  Vibration: `"vibration_gpio": 16`.
- Prüfen ohne Funk: `.venv/bin/python main.py --box-selftest` – Menü
  1 Lautsprecher, 2 Mikrofon, 3 Tasten (jede Taste wird einzeln mit GPIO gemeldet),
  4 Vibration. Vorher den Dienst stoppen: `sudo systemctl stop carendmr-box`.
- GPIO-Pakete: `swig`, `liblgpio-dev` (System), `gpiozero`, `lgpio` (Python).
- Audio: dmix-Einrichtung in `/etc/asound.conf`, damit Empfang und Ansagen
  gleichzeitig spielen (`docs/CARENDMR_BOX_PI_EINRICHTUNG.md`, 8.4).

## 10. Reihenfolge beim Zusammenbau

1. Pi auf die 4 Säulen (M2,5 × 6 in Einschmelzmuttern), GPIO vorne, USB-C hinten.
2. Lüfter an Pin 4 (+) und Pin 6 (−).
3. Tasten verdrahten: gemeinsame Masse, dann jede Taste an ihren Pin.
4. Vibrationsmodul an Pin 36, GND und VCC.
5. PAM8302: VIN Pin 2, GND Pin 20, SD an VIN, Lautsprecher an OUT+/OUT−.
6. Soundkarte in die Halterung, USB an den Pi, Klinke vom Verstärker in **grün**,
   Mikrofon in **rot**.
7. Netzteil durch die Rückwand an USB-C, Kabelklemme anschrauben.
8. Vor dem Schließen: `--box-selftest` (alle 4 Punkte), dann Deckel mit
   6 × M3 × 6.

## Offen

- **Einschalten per Taste:** Der große Kreis liegt auf Pin 18 (GPIO24). Nur
  **Pin 5 (GPIO3)** kann den Pi aus dem heruntergefahrenen Zustand wecken.
  Entweder den großen Kreis auf Pin 5 umlöten (dann in `keypad.local.json`
  `"power": 3`), oder weiter per Stromstecker einschalten.
- **Verstärker stumm zwischen Tönen:** SD später von VIN auf **Pin 38** (GPIO20)
  umlegen; braucht noch Software.
- **Vibrationsmodul VCC** und die benutzten GND-Pins: wie gebaut nachtragen.
- **Kabelfarben**: in der Tastentabelle nachtragen.
