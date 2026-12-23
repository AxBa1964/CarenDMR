# DigiFunkPortable – Hardware-Blatt

Stand 20.12.2026 (0.2.1.401). Eigenes Gerät, getrennt von Box und DigiFunk. Maße und Gehäuse gelten nur für
dieses Gerät (Axel 19.12.: kein allgemeines Gehäuse, Maße daher hier und nicht im Repo `bauteile`).

| Baustein | Teil | Stand |
|---|---|---|
| Rechner | Raspberry Pi Zero 2 W (WH) | geprüft, reicht (Codec-Messung, Papagei) |
| Display | APKLVSR 3,5" SPI-Touch 480 × 320, ILI9486 + XPT2046, Steck-HAT | läuft mit `dtoverlay=piscreen,speed=16000000,rotate=0` (hochkant) |
| Ton | USB-Soundkarte Sabrent AU-MMSA an der inneren Micro-USB-Buchse (OTG) | geprüft; 90°-Stecker knickt zur Platine, anderer Winkel nötig |
| Lautsprecher | PAM8302 + Mini-Lautsprecher in eigener Kammer (argtnayk, 8 Ω, 3 W) am Kopfhörerausgang | vorhanden |
| Mikrofon | Elektret-Kapsel am Mikrofoneingang | geprüft (Pegel per `alsamixer`) |
| PTT | Hebel-Mikroschalter 12,8 × 5,8 mm (C+NO) unter gedruckter Seitentaste, GPIO4/Pin 7 gegen GND | offen |
| Akku | LiPo 3,7 V 4000 mAh 124065 (40 × 65 × 12 mm) mit Schutzplatine | offen |
| Laden/5 V | IP5328P-Powerbank-Platine 65 × 32,5 mm; 5 V nur am USB-A-Ausgang (Kabel nur Plus/Minus) → Ein/Aus → Verteiler | offen: startet der Zero neu, wenn das Ladekabel eingesteckt wird? |
| Ein/Aus | KCD11-Mini-Wippe (Ausschnitt 14,8 × 10,3 mm) im 5-V-Ausgang der IP5328P; Akku bleibt fest an der IP5328P | entschieden 16.12. |
| LTE | Waveshare A7670X Cat-1/GNSS HAT (Aufdruck auf der Platine), nicht aufgesteckt, sondern mit 4 Drähten an 5 V, GND, UART (GPIO14/15, Pin 8/10) | offen; Pegelwandler TXB0104 laut Waveshare-Schaltplan vorhanden (UART 3,3 V passt); Taste PWRKEY auf der Platine – ob das Modul ohne Tastendruck startet, am Gerät prüfen; 1000-µF-Elko an 5 V |

## Gemessene Maße (Axel)

| Teil | Maß | Datum |
|---|---|---|
| Display-Modul (3,5", hochkant) | 56 × 85,5 mm (gemessen); Hersteller APKLVSR: 55,60 × 85,45 mm | 19.12.2026 |
| Display: Rand ohne Bild | unten 2,5 mm, links/rechts je 2,5 mm, oben 8 mm → sichtbar ≈ 51 × 75 mm | 19.12.2026 |
| Display-Dicke mit Platine | 6,4 mm | 19.12.2026 |
| Display + aufgesteckter Zero | 25,5 mm von der Glasscheibe bis zu den Schraubenköpfen unter dem Zero (4 Schrauben halten den Kühlkörper mit Rippen) | 19.12.2026 |
| Akku LiPo 124065 | 40 × 65 × 12 mm, 61,9 g (Herstellerangabe Meshnology) | 19.12.2026 |
| IP5328P-Platine | 65 × 32,5 mm, Dicke 5,7 mm (gemessen von Axel, Bestückung wie geliefert) | 19.12.2026 |
| KCD11-Wippe | Ausschnitt 14,8 × 10,3 mm; Rahmen 9,0 mm breit; Gesamthöhe 16,5 mm, davon Wippe 2,5 mm über dem Rahmen; unter dem Rahmen 13,2 × 8,5 mm; 2 Pins im Abstand 5,0 mm (Herstellerangabe HJDJBD) | 19.12.2026 |
| PTT-Mikroschalter | Körper 12,8 × 6,5 × 5,8 mm; Hebel 13,5 mm, Höhe mit Hebel 10,5 ± 0,5 mm (frei) bzw. 8,8 ± 0,5 mm (betätigt); 2 Befestigungslöcher Ø 2,2/2,0 mm im Abstand 6,5 mm; Pins 3,5 mm lang, Raster 5,08 mm, Reihenfolge C – NO (Mitte) – NC; Anschluss C an GND, NO an GPIO4 (Herstellerzeichnung) | 19.12.2026 |
| LTE-Platine A7670X | 65 × 30,5 mm (Waveshare-Angabe); Höhe 28,5 mm mit der 40-poligen Stapel-Steckleiste (gemessen von Axel). Ohne Steckleiste deutlich flacher, Höhe dann neu messen | 19.12.2026 |
| Lautsprecher (Kammer) | 28 × 31 mm (Herstellerangabe argtnayk), Tiefe 15 mm (gemessen von Axel); 2 Schraubenlaschen mittig an den Seiten, Loch Ø 2,3 mm, 6,5 mm von oben (Axel); Breite mit Laschen ≈ 46 mm (vom Foto geschätzt) | 19.12.2026 |
| Lautsprecher-Laschen | Lochabstand 39,4 mm (Außenkante zu Außenkante, Mitten also 37,1 mm), Loch Ø 2,3 mm, Oberkante Lasche 6,4 mm unter der Vorderkante des Lautsprechers; Tiefe 15 mm | 20.12.2026 |
| Display + Zero bis Lötkontakte | 29 mm von der Glasscheibe bis zur Unterseite der Zero-Steckkontakte | 20.12.2026 |
| LTE-Platine ohne Steckleiste | Platine 1,6 mm; mit aufgesteckten Dupont-Steckern 22 mm ab Platinenunterseite (Dupont bleibt). Bauteilhöhe ohne Stecker noch nicht gemessen (Entwurf 2 nimmt 7 mm an) | 20.12.2026 |
| LTE-Klebeantenne | 72 × 21 mm, flache Folie, Kabel 60 mm | 20.12.2026 |
| Sabrent AU-MMSA | mit USB-Stecker 60 mm lang, 24,4 mm breit, 12 mm dick; USB-Stecker 18,5 × 9 mm; hinten 2 gerade Klinkenstecker je 35 mm lang, 9,8 mm dick; OTG-Kabel ca. 11,5 cm | 20.12.2026 |
| Verteiler 5 V und GND (selbst gebaut) | je 22 mm lang, 14 mm breit, 22 mm hoch | 20.12.2026 |
| PAM8302 | 24 × 15 × 2 mm | 20.12.2026 |
| IP5328P USB-A | Buchse steht 3 mm über die Platine über | 20.12.2026 |

Noch offen: Bauteilhöhe der LTE-Platine ohne Stecker, Lage ihrer 6-poligen Stiftleiste und Befestigungslöcher, Seite der USB-A-Buchse an der IP5328P. GPS-Antenne vorerst nicht im Gehäuse (mitgelieferte zu groß), Platz ist vorgesehen.

## Gehäuse-Ziel

Zwischen Galaxy S25 (146,9 × 70,5 × 7,2 mm) und AnyTone AT-D878UV (61 × 129 × 39 mm). Vorschlag
≈ 62 × 145 mm; Dicke mit jetziger Steckverbindung ≈ 40 mm (25,5 + Akku 12 + Wände), mit flacher
Verbindung Display–Zero, flachem Kühlkörper ohne Schrauben und dünnerem Akku ≈ 30 mm. Anordnung nach
AnyTone: PTT links als einzige Seitentaste (Axel 19.12.: keine weiteren Seitentasten), Kopfhörer/Mikrofon rechts, oben Ein/Aus und
Antenne, vorne oben Display, darunter Lautsprecher und Mikrofon, unten USB-C zum Laden, hinten Akku-Schicht.

**Entwurf 1 (0.2.1.393):** `hardware/portable/cad/` – Außenmaß 64 × 158 × 36 mm, zwei Schalen mit
4 Schrauben M2,5, Akku und LTE unten hinter dem Lautsprecher, Zero und IP5328P hinter dem Display,
USB-C rechts an der Seite (Lage der IP5328P-Buchse), Ein/Aus oben links. 0.2.1.394: PTT groß (36 × 9 mm,
eigene Farbe), vorn „DK7EE“ in der DigiFunk-Schreibschrift. Bilder und Annahmen im README dort.

**Entwurf 2 (0.2.1.401):** `hardware/portable/cad/entwurf2/` – mit allen Maßen vom 20.12., Außenmaß
64 × 165 × 42 mm. Oben Display + Zero + IP5328P, links die Soundkarte hochkant in zwei Ringen, unten vorn
Lautsprecher (verschraubt) und die Verteiler in Rahmen, unten hinten LTE auf Stützen mit dem Akku darauf,
PAM8302 in Schienen, Platz für GPS, LTE-Klebeantenne innen an der linken Seitenwand oben (0.2.1.402). 3MF für den H2S,
seit 0.2.1.402 ohne Stützen druckbar.
Annahmen und Druckhinweise im README dort.

**Entwurf 2 verworfen (Axel 21./23.12.).** Ursache Lautsprecher: Domabstand stimmte (37,1 mm), aber die Dome Ø 5
standen neben dem Körper – nur 32,1 mm frei. Neu: Dome nur außerhalb des Körpers.

**Entwurf 3 (0.2.1.405, Klötzchenmodell, nur Bilder):** `hardware/portable/cad/entwurf3/` – portable Box quer
192 × 72 × 87 mm (B × H × T, seit 0.2.1.407 15 mm tiefer für die Montage). Front: Display quer links, 3 × 3 Gateron wie DigiFunk (F1–F4, +, −, ◀, OK, ▶),
rechts Lautsprecher (Laschen oben/unten) über der RJ45-Buchse (Yaesu-Handmikro, PTT über Pin 7/9, kein Relais).
Hinten hinter einer Trennwand: IP5328P, Akku im eigenen Fach, Sabrent quer, LTE an der Rückwand.
Neu gemessen 23.12.: Lautsprecher-Laschen 39,2 mm außen, Loch Ø 2,2 (Mitte 37,0), Laschen an den 31-mm-Seiten;
LTE-Löcher 61,0 × ≈ 26 außen, Ø ≈ 2,8 → Raster 58 × 23; LTE mit Leiste und Buchse 28 mm hoch.
IP5328P (Fotos 19./23.12.): an einer langen Kante USB-A, USB-C (Mitte), USB-A; Micro-USB + Taster an einer kurzen Kante,
4 Lade-LEDs an der anderen. 5 V: Plus/Minus direkt an die Lötfahnen der USB-A-Buchse auf der LED-Seite gelötet (kein
Stecker). Laden über USB-C (Axel 23.12.). Schriftzug vorn: „DigiFunk Portable“ (Pacifico) + „by DK7EE“ (Blockschrift).

## Belegte Pins

Display: SPI0 (GPIO7–11), GPIO17 (Touch-Interrupt), GPIO22, GPIO24 (DC), GPIO25 (Reset).
Frei genutzt: GPIO4 (PTT), GPIO14/15 (LTE-UART). Die Box-Belegung (Tasten, Vibration an GPIO7)
gilt hier **nicht**; das Programm belegt nur die PTT. Weil das Display die ganze Leiste
abdeckt, werden PTT und UART unten am Zero angelötet (Pin 7, 8, 9, 10); Strom kommt per Micro-USB an PWR. Plan mit Zeichnungen:
`VERDRAHTUNG_PORTABLE.md` (0.2.1.395).

## Weg zur Platine

Noch offen: erst Gehäuse-Prototyp (3D-Druck) mit Akku, IP5328P und LTE, dann entscheiden.
