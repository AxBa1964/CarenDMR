# DigiFunkPortable – Gehäuse Entwurf 4 (0.2.1.427)

Vorgaben Axel 25.12.2026: Die gedruckte **Vorderschale aus Entwurf 3 bleibt** (Display, Tasten,
Lautsprecher, RJ45). Dahinter neu: **Unterteil** (Boden, Seitenwände, Rückwand aus einem Stück) und
**Deckel** von oben. **Raspberry Pi 4** statt Zero, per Flachband ans Display, alles steckbar.
Ein/Aus in der Rückwand oben links, USB-C zum Laden links, keine durchgehende Trennwand.

Außen **192 × 122 × 72 mm** (Entwurf 3: 192 × 87 × 72). Erzeugen: `python gehaeuse4.py`
(braucht die Skripte aus `../entwurf3`).

## Vorderschale weiterverwenden

Die vorhandene Vorderschale passt ohne Änderung: Das Unterteil hat dieselben Nuten für die unteren
Clips und dieselben 4 seitlichen Schraublöcher wie die alte Rückschale. Die oberen Clips greifen in
Taschen im Deckel. Nicht mehr gebraucht: alte Rückschale, Trennwand, IP-Träger. Weiter verwendet:
Kappen, Tastenträger, Niederhalter.

## Teile und Halter

| Teil | Halter | Schrauben |
|---|---|---|
| Display (ohne Zero) | wie Entwurf 3 in der Vorderschale | 2 × M2,5 × 8 (Niederhalter) |
| Gateron, Tastenträger, RJ45-Platine, Lautsprecher | wie Entwurf 3 | wie Entwurf 3 |
| Raspberry Pi 4 | Pi-Träger (eigenes Teil) mit 4 Abstandshaltern 3 mm | 4 × M2,5 × 6 |
| Pi-Träger | liegt links auf einer Wandleiste, 4 Säulen am Boden | 4 × M2,5 × 8 |
| Sabrent | steckt direkt im Pi (mittlere USB-Buchse oben), Sattel am Boden | – |
| IP5328P | 4 Sockel 5 mm am Boden, USB-C vor der Öffnung links | 4 × M2,5 × 6 |
| Akku | Rahmen am Boden (0,5 Luft) | – |
| LTE A7670X mit 40-pol. Leiste | 4 Dome 7 mm (Raster 58 × 23) | 4 × M2,5 × 6 |
| Verteiler +5 V / GND, PAM8302 | Taschen am Boden | – |
| KCD11 Ein/Aus | Ausschnitt 14,8 × 10,3 in der Rückwand oben links | – |
| LTE-Klebeantenne | rechte Seitenwand innen | – |
| Unterteil an Vorderschale | Zentrierrand, 2 Clips unten, 4 Schrauben seitlich | 4 × M2,5 × 8 |
| Deckel | 2 Clips oben (Taschen), 4 Dome an den Seitenwänden | 4 × M2,5 × 8 |

Öffnungen: USB-C 13 × 8 links (Höhe aus den Sockeln, nicht mehr aus der Klemmung), SD-Schlitz links
(Karte mit Pinzette), Lüftungsschlitze in der Rückwand oben und im Deckel über dem Pi.

Neu zu besorgen: 40-pol. Flachband 10–15 cm, Verteiler „GPIO 1 auf 2“, Kühlkörper für den Pi 4,
USB-C-Kabel nur Plus/Minus vom Verteiler zum Pi.

**Geschätzt** (im Plan gestrichelt): Bauteilhöhen am Pi 4 (USB 16 mm), Steckerbögen, Sabrent-Steckertiefe,
LTE-Domhöhe 7 mm. Pi-4-Umriss und Lochbild aus der Herstellerzeichnung.

## Einbaureihenfolge

1. Vorderschale wie bisher bestücken (Display ohne Zero, Tasten, RJ45, Lautsprecher).
2. Unterteil: IP5328P auf die Sockel, Akku in den Rahmen, LTE auf die Dome, Verteiler und PAM in die
   Taschen, Ein/Aus einclipsen, Antenne an die rechte Wand. Stromkabel löten bzw. stecken.
3. Unterteil an die Vorderschale schieben (Clips unten rasten), 4 Schrauben seitlich.
4. Pi-Träger auf die Säulen schrauben, dann den Pi auf den Träger, Sabrent einstecken.
5. Von oben stecken: Flachband zum Display, Tastendrähte und PTT, LTE, USB-C-Strom zum Pi.
6. Deckel auflegen (Clips vorn), 4 Schrauben.

## Druck

- `unterteil.3mf`: Boden aufs Bett, einzige Brücke ist die Oberkante des Ein/Aus-Ausschnitts.
- `deckel.3mf`: Außenseite aufs Bett. `pi_traeger.3mf`: flach.
- `passprobe_usbc.3mf`: linkes Bodenstück mit USB-C-Öffnung und den 4 Sockeln (72 × 35 × 24),
  prüft vor dem großen Druck, ob die Buchse mittig in der Öffnung sitzt.

Bilder: `e4_plan.png` (beschriftet), `e4_explosion.png`, `e4_innen_schraeg.png`, `e4_draufsicht.png`,
`e4_hinten_links.png`.
