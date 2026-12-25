# DigiFunkPortable – Zusammenbau Prototyp (Gehäuse Entwurf 3, Pi Zero 2 W)

Stand 0.2.1.412 (24.12.2026). Gilt für die gedruckten Teile aus 0.2.1.410 (`hardware/portable/cad/entwurf3/`).
Axel 24.12.: Prototyp so bauen; später neue Aufteilung (Unterschale mit Hinterwand, Frontplatte und Deckel
einzeln). Die Elektrik der Stufen 1–4 (Verteiler, PAM8302, LTE, Akku) steht in `VERDRAHTUNG_PORTABLE.md` –
hier steht, **was wohin kommt** und was für Gehäuse, Tasten und Mikrofonbuchse **neu** gelötet wird.

| Ansicht | Bild |
|---|---|
| Front | ![Front](../../../hardware/portable/cad/entwurf3/gehaeuse_front.png) |
| Explosion | ![Explosion](../../../hardware/portable/cad/entwurf3/gehaeuse_explosion.png) |
| Vorderschale von innen | ![vorne innen](../../../hardware/portable/cad/entwurf3/gehaeuse_vorne_innen.png) |
| Rückschale von innen | ![hinten innen](../../../hardware/portable/cad/entwurf3/gehaeuse_hinten_innen.png) |
| Lage aller Teile (Klötzchen) | ![hinten](../../../hardware/portable/cad/entwurf3/kloetzchen_hinten.png) |

## Teile und Schrauben

Gedruckt: Vorderschale, Rückschale, Trennwand, IP-Träger, Tastenträger, 2 Niederhalter, 9 Kappen.
Schrauben (direkt ins Plastik, Löcher Ø 2,0): **14 × M2,5 × 8** (Display 2, Tastenträger 2, RJ45 2, LTE 4,
Schalen 4) und **2 × M2** (Lautsprecher). Die vorderen 2 RJ45-Schrauben sind freiwillig (siehe Schritt 4).
Dazu: 9 Gateron, 1 µF Kondensator, Silikonlitze 28 AWG, Heißkleber.

## Schritt 0 – Probe vor dem Löten (wichtig)

Display mit aufgestecktem Zero, Glas nach unten, in die Vorderschale legen (oben unter die Keile, unten absenken).
**Der Überstand des Zero über die Displaykante ist nie gemessen worden.** Prüfen:

1. Liegt das Display flach zwischen den Rippen, ohne dass der Zero an Seitenwand, Decke oder Tastenfeld stößt?
2. Liegt der Zero **oben** (so ist das Gehäuse gerechnet)? Wenn er unten liegt, das Display drehen –
   die Software dreht das Bild passend (siehe „Software“).
3. Kommen die beiden Micro-USB-Stecker (PWR und OTG) gerade hinein, ohne an der Schale anzustoßen?

4. **Linke Tastenspalte gegen den Zero (Foto Axel 24.12.):** Der Zero steht auf der Tastenseite ≈ 3 mm über
   das Display (aus dem Foto geschätzt). An diesem Ende sitzt die SD-Karte, und sie steht noch etwas über
   die Platine hinaus. Nach dem Modell bleiben dann zwischen dem Zero-Ende und dem Rand des Tastenträgers
   nur **≈ 0–2 mm**, zu den Gateron-Körpern der linken Spalte ≈ 1,5–3 mm. Prüfen: Tastenträger mit den 3 Gateron der
   linken Spalte (F1, F4, ◀) einsetzen, während Display und Zero liegen, und von der Seite schauen.
   **Stößt der Träger an:** Seine linke Kante steht 1 mm über die Taster hinaus (oben) bzw. 3 mm (unter dem
   Träger). Diese Kante darf bis auf 0,5 mm an die Taster-Öffnungen abgefeilt werden, die Taster halten trotzdem.
   Die Drähte der linken Spalte nach hinten bzw. rechts führen, nicht zum Zero hin.

Stößt etwas an: Maß melden (wie viele mm, welche Seite), dann wird nachgebessert. Erst danach löten.

Die Stifte 29–40 liegen am **anderen** Ende der Leiste (Pin 1 und die SD-Karte sind auf der Tastenseite).
Die Tastendrähte laufen also am Zero entlang zum Tastenfeld, 12 cm reichen.

## Schritt 1 – Drähte am Zero (einmal löten, 12 cm)

Schon da (19./20.12.): Pin 7 lila, Pin 9 gelb (bisher Mikroschalter-PTT), Pin 8 grün und Pin 10 blau (LTE).
**Neu für die 9 Tasten** – **vorn an die Stifte** (Axel 24.12.: nicht wieder hinten am Zero löten), alle in
einer Sitzung, je 12 cm:

| Taste (Front) | Zero-Pin | GPIO |
|---|---|---|
| F1 | 29 | 5 |
| F2 | 31 | 6 |
| F3 | 32 | 12 |
| F4 | 33 | 13 |
| + | 35 | 19 |
| − | 36 | 16 |
| ◀ | 37 | 26 |
| OK | 38 | 20 |
| ▶ | 40 | 21 |
| Masse-Ring | 30 | GND |

Damit sind es 10 neue Drähte. Pull-up kommt intern aus dem Zero, Widerstände braucht es nicht (gedrückt =
gegen GND, wie bei der PTT).

Bild der Pinleiste von der Stiftseite: `hardware/portable/verdrahtung_pinleiste_vorn.png` (Pin 29 ist in der
**inneren** Reihe, 6. Stift vom Ende ohne SD-Karte; die äußere Reihe an der Kante hat die geraden Nummern).

**Vorn an den Stiften löten:** Die Display-Buchse steckt nur auf Pin 1–26, die Stifte 27–40 stehen frei im Spalt
zwischen Zero und Display.

1. Vorher mit aufgestecktem Zero schauen: Ist neben den Stiften 29–40 Platz bis zur Displayrückseite und zum
   Kühlkörper? Für Lötstelle und flach umgelegten Draht reichen ≈ 3 mm.
2. Zero abziehen. Jeden Draht am **Fuß** des Stifts löten, direkt über dem schwarzen Kunststoff, nicht an der
   Spitze. Den Draht flach zur Außenkante des Zero umlegen und mit Schrumpfschlauch 1,5 mm isolieren.
3. Die Stifte 27, 28, 34 und 39 bleiben frei. Nachbarstifte ohne Strom auf Brücken prüfen.
4. Zero wieder aufstecken. Die Drähte laufen über die lange Außenkante des Zero heraus und dann zum Tastenfeld.

Dupont-Buchsen passen nicht in den Spalt, sie sind ≈ 14 mm hoch. Gehört der Kühlkörper bis über die Stifte,
die Drähte doch hinten an die Lötpunkte 29–40 löten (wie Pin 7–10).

## Schritt 2 – Tastenfeld (auf dem Tisch)

1. 9 Gateron in den Tastenträger drücken (rasten ein).
2. Masse-Ring: ein Draht von Taste zu Taste über **je einen** Pin jeder Taste, Ende an den Draht von Pin 30.
3. An den **anderen** Pin jeder Taste ihren Draht aus Schritt 1 (Tabelle). Gateron haben keine Polung.

**Achtung, von hinten gesehen ist links und rechts vertauscht:** Von hinten liegt F1 **oben rechts**
(neben dem Display), ▶ unten links (neben der RJ45-Spalte).

## Schritt 3 – Vorderschale bestücken (Sichtseite nach unten)

1. Die 9 Kappen **von hinten** in die Öffnungen legen (der breite Fuß hält sie), Zeichen nach unten.
   Von hinten gesehen gespiegelt: obere Reihe von rechts nach links F1, F2, F3.
2. Tastenträger mit den Tasten auf die Kappen setzen: oben in die Nut an der Decke schieben, unten absenken,
   **2 × M2,5 × 8** in den Block am Boden. Kappen von vorn drücken – müssen frei laufen.

## Schritt 4 – RJ45 vor dem Lautsprecher

Die RJ45-Schrauben gehen senkrecht von oben. Solange der Lautsprecher fehlt, sind darüber ≈ 60 mm frei.

1. Drähte an die RJ45-Platine löten (Tabelle unten), **bevor** sie eingebaut wird.
2. Platine auf die beiden Auflagen, Buchse in den Frontausschnitt.
3. Die **hinteren 2 Schrauben** mit kurzem Bit-Halter oder Stubby-Schraubendreher (von hinten schräg
   hineinführen). Die vorderen 2 liegen später unter dem Lautsprecher: einschrauben, wenn es geht,
   sonst ein Tropfen Heißkleber zwischen Platine und Auflage.

### Mikrofonbuchse RJ45 (Yaesu-Belegung, wie DigiFunk, aber ohne Relais und Kapsel)

| RJ45-Stift | Signal | geht an |
|---|---|---|
| 6 | PTT | **lila** von Zero Pin 7 (GPIO4) – der bisherige Mikroschalter entfällt |
| 7 | GND | **gelb** von Zero Pin 9 (GND) |
| 3 | +5 V | Verteiler +, Punkt 5 (Reserve) |
| 5 | MIC | Kondensator 1 µF → Spitze des Klinkensteckers in die **rosa** Buchse der Sabrent |
| 4 | MIC GND | Hülse desselben Klinkensteckers |
| 1, 2, 8 | DOWN, UP, FAST | frei |

Elko statt Folienkondensator: Plus zur RJ45 (Stift 5), Minus zur Klinke – wie im DigiFunk.
Zählweise der Stifte wie DigiFunk (`docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md`, Abschnitt 6).
Löst die PTT im Betrieb ohne Drücken aus: zusätzlich 10 kΩ von Stift 6 nach 3,3 V (wie DigiFunk).

## Schritt 5 – Lautsprecher und Display

1. Lautsprecher in die Tasche, Laschen oben und unten, Kabel durch die Kabelöffnung, **2 × M2**.
2. Display mit Zero: oben unter die beiden Keile, unten absenken, die 2 Niederhalter mit **2 × M2,5 × 8**
   auf die Dome. Micro-USB-Stecker **PWR** (Strom vom Verteiler) und **OTG** (zur Sabrent) stecken.

## Schritt 6 – Trennwand

1. 5-V-Verteiler und PAM8302 in die Taschen an der Vorderseite der Trennwand (ggf. Heißkleber).
2. Verdrahten nach `VERDRAHTUNG_PORTABLE.md` (Stufe 2 und 4): Zero-PWR-Kabel, PAM8302, Lautsprecher, RJ45 +5 V.
3. Litzen durch die Durchbrüche führen: **D1** (unten links, groß) OTG-Kabel; **D2** (rechts oben) LTE-Drähte,
   Ton, Strom; **D3** (Mitte oben) Akku/Schalter zum Verteiler.
4. Trennwand auf die Auflage im Rand der Vorderschale drücken, die 4 Rastnasen rasten ein.

## Schritt 7 – Rückschale (Rückwand nach unten)

1. Klebeantenne innen an die Rückwand, LTE-Platine auf die 4 Dome (**4 × M2,5 × 8**), u.FL stecken,
   Dupont-Stecker auf die 6-polige Leiste (5V, GND, RX, TX).
2. Sabrent mit OTG-Buchse unter die Nase am Sockel schieben, Klinken (grün → PAM8302, rosa → Mikrofon) stecken.
3. Ein/Aus KCD11 von außen in den Ausschnitt in der Decke drücken (rastet).
4. Akku ins Fach, IP5328P auf die 4 Stifte des IP-Trägers, Träger vor die Rippen stellen; USB-C zeigt zur
   Öffnung in der linken Wand.

## Schritt 8 – Schließen und prüfen

1. Litzen zwischen vorne und hinten verbinden (Schalter → Verteiler, LTE, Ton).
2. Vor dem Einschalten: 5 V gegen GND am Verteiler auf Kurzschluss messen.
3. Rückschale über den Zentrierrand schieben, bis die 4 Clips rasten (**ungeprüft** – meldet, ob sie rasten),
   dann **4 × M2,5 × 8** seitlich.
4. Prüfen wie Stufe 4 in `VERDRAHTUNG_PORTABLE.md` (Schalter, Laden im Betrieb, `vcgencmd get_throttled`),
   dann Mikrofon-PTT und Papagei TG 9990.

## Software – Stand 0.2.1.413

- **PTT über die Mikrofonbuchse:** GPIO4 wie der bisherige Mikroschalter.
- **Querformat und 9 Tasten:** seit 0.2.1.413, Einrichtung, Drehen, Tasten-Test und Belegung in
  `docs/portable/software/PORTABLE_EINRICHTUNG.md`, Abschnitt 7.
