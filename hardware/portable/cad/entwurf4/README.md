# DigiFunkPortable – Gehäuse Entwurf 4 (0.2.1.435)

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
  nach oben erreichbar; PAM8302 vorn rechts. Darüber im Deckel der runde Lautsprecher (0.2.1.435).
- **Antenne:** LTE-Klebeantenne innen auf der hinteren 45°-Fase (links, X 30–102): 19 mm auf der Fase,
  der Rest knickt auf die Rückwand; gut 20 mm vom Lautsprechermagneten.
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
| LTE-Klebeantenne | innen auf der Fase, links | – |
| Lautsprecher rund Ø 56,7 × 14 (alter Funkgeräte-Lautsprecher, 0.2.1.430) | Deckel innen rechts: 4 Auflagen 1 mm (Membran frei), 4 Zentrierbögen Ø 57,9 (0,6 Luft je Seite), 4 Klemmen auf Domen | 4 × M2,5 × 5 (Klemme dünn) bzw. × 6 (Klemme dick) |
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

## Lautsprecher im Deckel (0.2.1.435)

Axel 26.12.: Der alte Funkgeräte-Lautsprecher klingt am besten, rund **Ø 56,7**, **14 mm** tief, ohne
Schraublaschen. Er sitzt rechts im Deckel über der LTE-Platine (Mitte X 150, Y 76,3), die Membran zeigt
nach oben. Unter ihm bleiben über 10 mm bis zu den Dupont-Steckern der LTE-Leiste.

- **Schall:** Löcher Ø 3 im Sechseckraster innerhalb r 22 – die Sicke am Rand bleibt frei.
- **Auflagen:** 4 kurze Stücke 1 mm hoch unter dem Rand, damit die Membran nie am Deckel anschlägt.
- **Zentrierung:** 4 Bögen auf den Diagonalen, innen Ø 57,9 (0,6 Luft je Seite, der Rand ist am Umfang
  teils beschädigt). Für einen geschlossenen Ring ist der Deckel innen (65 mm) zu schmal.
- **Klemmen** (`klemmen_lautsprecher.3mf`, 8 Stück): Leiste 13,5 × 7 × 2 mit Langloch, greift 2,5 mm über
  den Rand (mit dem Langloch 1–4 mm) und nur außen am Rand. **Dünn** für Ränder bis 1,5 mm, **dick** mit
  1,5-mm-Fuß unter dem Schraubende für Ränder 1,5–3,5 mm. Die passende Sorte nehmen, 4 Stück.
- **Schrauben:** 4 × M2,5 × 5 (dünn) bzw. M2,5 × 6 (dick) selbstschneidend in die Dome (Loch Ø 2,2,
  außen bleiben 0,6 mm Haut – nicht länger nehmen).

## Einbaureihenfolge

1. Vorderschale wie bisher bestücken (Display ohne Zero, Tasten, RJ45, Lautsprecher).
2. Unterteil hinten: Einschmelzmuttern M5 von innen in die Bügelaufnahmen, Akku in den Schacht,
   IP5328P an die Halteplatte (Micro-USB zum Fenster), Ein/Aus in die Rückwand, Stromkabel löten.
3. Unterteil vorn: LTE auf die Dome, Verteiler und PAM in die Taschen,
   Pi 4 auf die Abstandshalter, Sabrent einstecken.
4. Unterteil an die Vorderschale schieben (Clips unten rasten), 4 Schrauben seitlich.
5. Von oben stecken: Flachband zum Display, Tastendrähte und PTT, LTE, USB-C-Strom zum Pi.
6. Antenne innen auf die Fase kleben. Lautsprecher in den Deckel legen, 4 Klemmen festschrauben, Litzen an
   den PAM8302. Deckel auflegen (Clips vorn), 4 Schrauben.

## Montagebügel (0.2.1.437)

Axel 26.12.: Bügel an den beiden M5-Einschmelzmuttern, stehend auf dem Tisch bis 45° neigbar oder
umgedreht hängend anschraubbar, mit abnehmbaren Füßen gegen Kippen. Druck in **PETG**. Skript `buegel4.py`.

- **Bügel** (`buegel.3mf`): U 218 breit, innen 207 (Verstärkungen 204 + 2 × 1 mm Reibscheibe), Arme 20 × 6,
  Drehpunkt 62 mm über der Grundplatte. Grundplatte 218 × 20 × 9 mit 4 Löchern Ø 4,5 (90° gesenkt) bei
  X 20 / 62 / 130 / 172 zum Festschrauben; Eckversteifungen 12 mm innen am Arm.
- **Verstärkt (0.2.1.438, Axel):** Platte 9 statt 6 mm, Nuten 3 mm nach außen unter die Arme. Über der Nut
  6 mm statt 3, an der Rastmulde 5 statt 2; innere Nutecke liegt unter der Eckversteifung, außen 6 mm.
  Schnitt vorher/nachher: Projektdateien `buegel_nut_schnitt.png`. Füße passen unverändert.
- **Schwenkbereich** (im Skript gegen das ganze Gerät geprüft, Schritt 5°): stehend −30° bis +45°
  (+ = Display schaut nach oben), hängend −45° bis +30°.
- **Füße** (`buegel_fuesse.3mf`, 2 Stück): 140 × 16 × 8, Schwalbenschwanz (8 → 11 breit, 3 tief, 0,2 Luft je
  Flanke) unter den Armen, von vorn oder hinten aufschieben, Rastnase rastet in die Mulde in der Nutmitte.
  Fuß steht 95 vor und 45 hinter dem Drehpunkt (Gerät ist vorn schwerer); das Schwerpunktlot bleibt
  bei 0° und 45° mindestens 54 mm innerhalb der Füße. Zum Verstauen abziehen.
- **Kleinteile** (`buegel_kleinteile.3mf`): 2 Knöpfe Ø 22 mit Sechskanttasche SW 8, 2 Reibscheiben 14 × 1.
- **Schrauben:** 2 × M5 × 20 Sechskant (DIN 933) in die Knöpfe drücken. Greifen 6 mm in die
  Einschmelzmutter, 3,4 mm Rest bis zum Innenende. Für einen fertigen Rändelknopf M5 × 16 nehmen.
- Der Winkel hält per Reibung (Knopf festdrehen). Feste Raststufen bräuchten ein neues Unterteil.
- Druck: Bügel liegt auf der Seite (Armfläche aufs Bett, 20 hoch), Löcher als Tropfen, Kopf mit 45°-Fasen;
  Füße flach, Zunge oben; Knöpfe Tasche oben. Alle ohne Stützen, keine schwebenden Regionen.

## Druck

Alle Teile liegen in der Datei schon richtig: flach auf der größten Fläche, ohne Stützen.

- `unterteil.3mf`: Boden aufs Bett. Einzige Brücke: Oberkante des Ein/Aus-Ausschnitts (14,8 mm); Fase innen 45°.
- `deckel.3mf`: flach, Außenseite aufs Bett (Auflagen, Bögen und Dome zeigen nach oben).
- `klemmen_lautsprecher.3mf`: 4 dünne + 4 dicke Klemmen, flach.
- Keine Passprobe mehr: Lochbild IP5328P (Passprobe 5 und Messung 23.12.), KCD11-Ausschnitt (Entwurf 3,
  gedruckt und benutzt) und Ladefenster (großzügig) sind belegt.
- Prüfung im Skript: geschlossene Netze, ein Stück je Teil, Unterseite auf dem Bett, Überhänge, und
  **schwebende Regionen** wie im Slicer (Schicht für Schicht muss jede Insel auf einer getragenen Insel
  stehen). Ursache der Meldung bei der alten Rückwand-Passprobe: der Ausschnitt schnitt die rechte
  Seitenwand ab, der Deckel-Schraubdom daneben hing ab 31 mm frei in der Luft.

Bilder: `e4_plan.png` (beschriftet), `e4_explosion.png`, `e4_innen_schraeg.png`, `e4_draufsicht.png`,
`e4_hinten_links.png`, `e4_hinten_rechts.png`, `e4_deckel_lautsprecher.png`, `e4_buegel_gerade.png`,
`e4_buegel_45grad.png`, `e4_buegel_haengend.png`.
