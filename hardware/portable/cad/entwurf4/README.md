# DigiFunkPortable – Gehäuse Entwurf 4 (0.2.1.428)

Vorgaben Axel 25.12.2026 (Skizze 17:55): Die gedruckte **Vorderschale aus Entwurf 3 bleibt** (Display,
Tasten, Lautsprecher, RJ45, alles verlötet). Dahinter **nichts übereinander**: Raspberry Pi 4 liegt flach,
per Kabel zum Display; dahinter **hochkant** Ladeplatine IP5328P und Akku 4000 mAh; LTE liegend, USB-Buchse
erreichbar. Netzwerkbuchse wird nicht gebraucht. Klebeantenne ans Gehäuse, an den Seiten 2 Verstärkungen
mit Aufnahme für einen Gerätebügel. Oben **leicht schräg** nach hinten. Drei Teile: Vorderschale,
Unterteil mit den Aufnahmen, schräger Deckel.

Außen **192 × 122 mm**, vorn 72 hoch, hinten **48 hoch** (Schräge ab 6 mm hinter der Vorderschale,
ca. 17°). Erzeugen: `python gehaeuse4.py` (braucht die Skripte aus `../entwurf3`).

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
  nach oben erreichbar; PAM8302 vorn rechts; Klebeantenne an der rechten Seitenwand innen.
- **Hinten:** Akku hochkant links, IP5328P hochkant in der Mitte, Ein/Aus und USB-C-Ladebuchse
  rechts in der Rückwand.

## Teile und Halter

| Teil | Halter | Schrauben |
|---|---|---|
| Display (ohne Zero) | wie Entwurf 3 in der Vorderschale | 2 × M2,5 × 8 (Niederhalter) |
| Gateron, Tastenträger, RJ45-Platine, Lautsprecher | wie Entwurf 3 | wie Entwurf 3 |
| Raspberry Pi 4 | 4 Abstandshalter 5 mm am Boden (Lochbild 58 × 49) | 4 × M2,5 × 6 |
| Sabrent | steckt im Pi, Sattel am Boden | – |
| IP5328P hochkant | Halteplatte mit 4 waagerechten Domen (Lochbild aus Passprobe 5: 58,5 lang) | 4 × M2,5 × 6 |
| Akku hochkant | Schacht 18 mm hoch, 0,5 Luft | – |
| LTE A7670X mit 40-pol. Leiste | 4 Dome 7 mm (Raster 58 × 23) | 4 × M2,5 × 6 |
| Verteiler +5 V / GND, PAM8302 | Taschen am Boden | – |
| KCD11 Ein/Aus | Ausschnitt 14,8 × 10,3 in der Rückwand rechts | – |
| USB-C-Ladebuchse (neu) | Ausschnitt 10 × 4,5 in der Rückwand rechts außen | 2 × M2 oder Kleber (je nach Buchse) |
| LTE-Klebeantenne | rechte Seitenwand innen | – |
| Gerätebügel | je Seite Verstärkung 24 × 24 × 4, Loch 5,5, innen Mutterfalle M5 | 2 × M5 + Mutter |
| Unterteil an Vorderschale | Zentrierrand, 2 Clips unten, 4 Schrauben seitlich | 4 × M2,5 × 8 |
| Deckel | 2 Clips oben (Taschen), 4 Dome an den Seitenwänden | 4 × M2,5 × 8 |

**Laden:** Die IP5328P steht hochkant, ihre USB-C-Buchse zeigt dann nach oben. Darum kommt eine
**USB-C-Einbaubuchse** mit kurzem Kabel in die Rückwand; das Kabel geht auf die USB-C-Buchse der
IP5328P (oder wird an deren Eingang gelötet). Neu zu besorgen.

Neu zu besorgen: USB-C-Einbaubuchse mit Kabel (ca. 10 cm), 40-pol. Flachband 10–15 cm, Verteiler
„GPIO 1 auf 2“, Kühlkörper für den Pi 4, USB-C-Kabel nur Plus/Minus vom Verteiler zum Pi,
2 Schrauben M5 mit Muttern für den Bügel.

**Geschätzt** (im Plan gestrichelt): Bauteilhöhen am Pi 4 (USB 16 mm), Steckerbögen, Sabrent-Steckertiefe,
LTE-Domhöhe 7 mm, Maße der USB-C-Einbaubuchse. Pi-4-Umriss und Lochbild aus der Herstellerzeichnung.
SD-Karte des Pi: nur bei offenem Deckel erreichbar (Schlitz an der linken Kante des Pi).

## Einbaureihenfolge

1. Vorderschale wie bisher bestücken (Display ohne Zero, Tasten, RJ45, Lautsprecher).
2. Unterteil hinten: Akku in den Schacht, IP5328P an die Halteplatte, Ein/Aus und USB-C-Buchse in die
   Rückwand, Stromkabel löten.
3. Unterteil vorn: LTE auf die Dome, Verteiler und PAM in die Taschen, Antenne an die rechte Wand,
   Pi 4 auf die Abstandshalter, Sabrent einstecken.
4. Unterteil an die Vorderschale schieben (Clips unten rasten), 4 Schrauben seitlich.
5. Von oben stecken: Flachband zum Display, Tastendrähte und PTT, LTE, USB-C-Strom zum Pi.
6. Deckel auflegen (Clips vorn), 4 Schrauben.

## Druck

- `unterteil.3mf`: Boden aufs Bett. Brücken: Oberkante Ein/Aus-Ausschnitt und die beiden Mutterfallen.
- `deckel.3mf`: wegen des Knicks **hochkant auf der Vorderkante** gedruckt (192 × 26 Grundfläche);
  Rand (Brim) einschalten.
- `passprobe_rueckwand.3mf`: rechtes Rückwandstück mit IP-Halteplatte, Ein/Aus- und USB-C-Ausschnitt,
  prüft vor dem großen Druck Lochbild der IP5328P und die beiden Ausschnitte.

Bilder: `e4_plan.png` (beschriftet), `e4_explosion.png`, `e4_innen_schraeg.png`, `e4_draufsicht.png`,
`e4_hinten_links.png`.
