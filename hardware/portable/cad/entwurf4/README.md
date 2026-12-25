# DigiFunkPortable – Gehäuse Entwurf 4 (0.2.1.429)

Vorgaben Axel 25.12.2026 (Skizze 17:55): Die gedruckte **Vorderschale aus Entwurf 3 bleibt** (Display,
Tasten, Lautsprecher, RJ45, alles verlötet). Dahinter **nichts übereinander**: Raspberry Pi 4 liegt flach,
per Kabel zum Display; dahinter **hochkant** Ladeplatine IP5328P und Akku 4000 mAh; LTE liegend, USB-Buchse
erreichbar. Netzwerkbuchse wird nicht gebraucht. Klebeantenne ans Gehäuse, an den Seiten 2 Verstärkungen
mit Aufnahme für einen Gerätebügel. Drei Teile: Vorderschale, Unterteil mit den Aufnahmen, Deckel.

Axel 25.12. 17:15: **ohne Zukauf** (keine USB-C-Einbaubuchse) und **alle Druckteile flach auf der größten
Fläche**, nichts hochkant. Darum ist der Deckel jetzt eine **ebene Platte**; statt der Schräge hat das
Unterteil hinten oben eine **45°-Fase** (15 mm), die ohne Stützen druckt. Eine durchgehende Schräge ginge
nur mit Knick im Deckel (nicht flach druckbar) oder mit einer 188 mm langen Brücke im Unterteil.

Außen **192 × 122 × 72 mm**, Rückwand 57 hoch. Erzeugen: `python gehaeuse4.py`
(braucht die Skripte aus `../entwurf3`).

## Vorderschale weiterverwenden

Die vorhandene Vorderschale passt ohne Änderung: Das Unterteil hat dieselben Nuten für die unteren
Clips und dieselben 4 seitlichen Schraublöcher wie die alte Rückschale. Die oberen Clips greifen in
Taschen im Deckel (vorn waagerechtes Stück, dann die Schräge). Nicht mehr gebraucht: alte Rückschale,
Trennwand, IP-Träger. Weiter verwendet: Kappen, Tastenträger, Niederhalter.

## Anordnung (von oben, vorn = Display)

- **Links vorn:** Pi 4 liegend auf 4 Abstandshaltern 5 mm. USB-C-Strom vorn (Stecker ragt in den
  freien Raum hinter dem Display), GPIO hinten (Flachband), USB-Buchsen rechts.
- **Mitte:** Sabrent steckt gerade in der vorderen USB-Buchse, gerade Klinken nach rechts;
  dahinter die Verteiler +5 V und GND.
- **Rechts:** LTE A7670X liegend mit 40-pol. Leiste auf 4 Domen 7 mm, USB-C der LTE-Platine frei
  nach oben erreichbar; PAM8302 vorn rechts; Klebeantenne innen am Deckel über LTE und Sabrent.
- **Hinten:** Akku hochkant links, Ein/Aus in der Rückwand dazwischen, IP5328P hochkant rechts mit der
  kurzen Kante (Micro-USB + Taster) an der rechten Wand.

## Teile und Halter

| Teil | Halter | Schrauben |
|---|---|---|
| Display (ohne Zero) | wie Entwurf 3 in der Vorderschale | 2 × M2,5 × 8 (Niederhalter) |
| Gateron, Tastenträger, RJ45-Platine, Lautsprecher | wie Entwurf 3 | wie Entwurf 3 |
| Raspberry Pi 4 | 4 Abstandshalter 5 mm am Boden (Lochbild 58 × 49) | 4 × M2,5 × 6 |
| Sabrent | steckt im Pi, Sattel am Boden | – |
| IP5328P hochkant | Halteplatte mit 4 waagerechten Domen (Lochbild aus Passprobe 5: 58,5 lang), Lochbild symmetrisch: USB-Kante oben oder unten | 4 × M2,5 × 6 |
| Akku hochkant | Schacht 18 mm hoch, 0,5 Luft | – |
| LTE A7670X mit 40-pol. Leiste | 4 Dome 7 mm (Raster 58 × 23) | 4 × M2,5 × 6 |
| Verteiler +5 V / GND, PAM8302 | Taschen am Boden | – |
| KCD11 Ein/Aus | Ausschnitt 14,8 × 10,3 in der Rückwand zwischen Akku und IP5328P | – |
| Ladefenster | rechte Wand, 9,5 × 33,5 mit Spitze, vor der kurzen Kante der IP5328P | – |
| LTE-Klebeantenne | Deckel innen, rechte Hälfte | – |
| Gerätebügel | je Seite Verstärkung 24 × 24 × 6 und Innendom Ø 13 × 4, **Bohrung Ø 6,5 durchgehend** (12 mm) | 2 Einschmelzmuttern M5 × 9,5, 2 × M5 |
| Unterteil an Vorderschale | Zentrierrand, 2 Clips unten, 4 Schrauben seitlich | 4 × M2,5 × 8 |
| Deckel | 2 Clips oben (Taschen), 4 Dome an den Seitenwänden | 4 × M2,5 × 8 |

**Laden:** über die **Micro-USB-Buchse** der IP5328P (ebenfalls Ladeeingang) durch das Fenster in der
rechten Wand; der Taster daneben ist durch dasselbe Fenster mit einem Stift erreichbar. Die USB-C-Buchse
der Platine zeigt hochkant nach oben oder unten und bleibt ungenutzt – ein Weg nach außen ginge nur
liegend (Platine 65 × 32,5 flach, wie im ersten Stand von Entwurf 4) oder mit Einbaubuchse.

**Einschmelzmutter M5:** ruthex M5 × 9,5 (außen 7,1, Loch 6,4, Mindestwand 2,6 – 3DJake-Datenblatt);
CNC Kitchen/Prusa M5 Standard ebenfalls 9,5 lang. Loch hier **Ø 6,5**, weil waagerecht gedruckte Löcher
etwa 0,1–0,2 enger werden; oben 45°-Spitze, damit es stützfrei druckt. Die Bohrung geht ganz durch
(Verstärkung 6 + Wand 2 + Innendom 4 = 12 mm), die Mutter wird **von innen** eingesetzt, die Bügelschraube
zieht sie fester. Wand um die Mutter 2,9 mm. Passt auch für die kurze M5 × 5,8.

Neu zu besorgen: 40-pol. Flachband 10–15 cm, Verteiler „GPIO 1 auf 2“, Kühlkörper für den Pi 4,
USB-C-Kabel nur Plus/Minus vom Verteiler zum Pi, 2 Einschmelzmuttern M5 und 2 Schrauben M5 für den Bügel.

**Geschätzt** (im Plan gestrichelt): Bauteilhöhen am Pi 4 (USB 16 mm), Steckerbögen, Sabrent-Steckertiefe,
LTE-Domhöhe 7 mm. Pi-4-Umriss und Lochbild aus der Herstellerzeichnung.
SD-Karte des Pi: nur bei offenem Deckel erreichbar (Schlitz an der linken Kante des Pi).

## Einbaureihenfolge

1. Vorderschale wie bisher bestücken (Display ohne Zero, Tasten, RJ45, Lautsprecher).
2. Unterteil hinten: Einschmelzmuttern M5 von innen in die Bügelaufnahmen, Akku in den Schacht,
   IP5328P an die Halteplatte (Micro-USB zum Fenster), Ein/Aus in die Rückwand, Stromkabel löten.
3. Unterteil vorn: LTE auf die Dome, Verteiler und PAM in die Taschen,
   Pi 4 auf die Abstandshalter, Sabrent einstecken.
4. Unterteil an die Vorderschale schieben (Clips unten rasten), 4 Schrauben seitlich.
5. Von oben stecken: Flachband zum Display, Tastendrähte und PTT, LTE, USB-C-Strom zum Pi.
6. Antenne innen an den Deckel kleben, Deckel auflegen (Clips vorn), 4 Schrauben.

## Druck

Alle Teile liegen in der Datei schon richtig: flach auf der größten Fläche, ohne Stützen.

- `unterteil.3mf`: Boden aufs Bett. Einzige Brücke: Oberkante des Ein/Aus-Ausschnitts (14,8 mm); Fase innen 45°.
- `deckel.3mf`: flach, Außenseite aufs Bett.
- Keine Passprobe mehr: Lochbild IP5328P (Passprobe 5 und Messung 23.12.), KCD11-Ausschnitt (Entwurf 3,
  gedruckt und benutzt) und Ladefenster (großzügig) sind belegt.
- Prüfung im Skript: geschlossene Netze, ein Stück je Teil, Unterseite auf dem Bett, Überhänge, und
  **schwebende Regionen** wie im Slicer (Schicht für Schicht muss jede Insel auf einer getragenen Insel
  stehen). Ursache der Meldung bei der alten Rückwand-Passprobe: der Ausschnitt schnitt die rechte
  Seitenwand ab, der Deckel-Schraubdom daneben hing ab 31 mm frei in der Luft.

Bilder: `e4_plan.png` (beschriftet), `e4_explosion.png`, `e4_innen_schraeg.png`, `e4_draufsicht.png`,
`e4_hinten_links.png`, `e4_hinten_rechts.png`.
