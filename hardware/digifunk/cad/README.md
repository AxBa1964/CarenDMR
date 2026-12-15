# DigiFunk-Frontblende – Prüfschablonen

> Geprüfte Bauteil-Maße mit Fotos und CAD-Ausschnitten: privates Repo `AxBa1964/bauteile`.

Bevor die große Frontblende (ca. 30 cm) gedruckt wird, prüfen zwei dünne
Schablonen alle Sitze. Grundlage sind die am 07.12.2026 gemessenen Maße
(`docs/digifunk/DIGIFUNK_KONZEPT.md`, Abschnitt „Gehäuse-Entwurf 2“, Fotos und Skizzen in
`hardware/digifunk/`).

![Schablonen](vorschau.png)

## Ansichtsmodell (kein Druckmodell)

`gehaeuse_vorschau.py` zeigt, wie Blende und Gehäuse aussehen würden, wenn die
Schablonen passen (braucht zusätzlich `pyvista`). Breite 318 × Höhe 140 Blende,
Tiefe 120 angenommen, Füße und Bügel wie am Mobilfunkgerät, rechts 6 Tastenreihen.
Lautsprecher (der kleine) hinter dem Display, Gitter im Deckel; Drehknopf außerhalb der
Display-Stecker (HDMI 25, USB 30 mm zur Seite). Tastensymbole sind Platzhalter.

![vorn](vorschau_gehaeuse_vorn.png)
![schräg](vorschau_gehaeuse_schraeg.png)
![oben](vorschau_gehaeuse_oben.png)

Variante mit 3 Spalten (3 × 6 Tasten):

![vorn, 3 Spalten](vorschau_gehaeuse_vorn_3spalten.png)

Variante L um den Drehknopf (rechts 2 × 6, darunter 3 × 3):

![vorn, L](vorschau_gehaeuse_vorn_L.png)

## Aufbau-Vorschlag (08.12.2026, Ansichtsmodell)

`gehaeuse_aufbau_vorschau.py`: Standgerät ohne Bügel. Chassis (Boden + Rückwand; Pi 5 ohne Gehäuse (Platine mit Active Cooler) mittig,
USB nach links zu Touch und Soundkarte, HDMI/USB-C nach hinten, Platzbedarf 135 × 120 gelb; Soundkarte als
Platzhalter; Netzkabel durch die Rückwand mit Zugentlastung), Frontblende als Montageplatte (L, Display,
Tasten, 2 × MCP23017 27 × 22, Drehgeber, RJ45, Lautsprecher-Halter), Haube (Deckel + Seiten, nur Gitter).
Tiefe 200.

![vorn](vorschau_aufbau_vorn.png)
![Grundriss](vorschau_aufbau_grundriss.png)
![Explosion](vorschau_aufbau_explosion.png)
![offen](vorschau_aufbau_offen.png)
![zu](vorschau_aufbau_zu.png)
![Rückseite](vorschau_aufbau_rueckseite.png)
![Blende hinten](vorschau_aufbau_blende_hinten.png)

## Gehäuse-Alternativen (Vorschlag 09.12.2026, Ansichtsmodell)

`gehaeuse_alternativen_vorschau.py`: Frontblende mit allen Tastenfeld-Schablonen unverändert (Dreierblock links,
Neunerblock und Zweierreihe rechts, Drehknopf, Display), nur die Hülle neu. Maße hinter der Blende sind
**geschätzt**, nicht geprüft. Entscheidung offen (`docs/offene-punkte-digifunk.md`).

| | Form | ca. B × T × H | Neigung |
|---|---|---|---|
| jetzt | Kasten | 318 × 200 × 140 | 0° |
| A | Pult (Keil), Pi flach unter der Schräge, Lautsprechergitter oben hinten | 326 × 115 × 129 | 35° |
| B | Stele: Platte 48 tief im Standfuß, ohne Tasche (Stand 09.12.) | 324 × 118 × 151 | 15° |
| C | Kompakt: Kasten 120 tief, Pi hochkant hinter dem Display, Klappbügel vorn | 326 × 137 × 160 (gekippt) | 10° |

![A](vorschlag_gehaeuse_A.png)
![B](vorschlag_gehaeuse_B.png)
![C](vorschlag_gehaeuse_C.png)
![Seitenansichten](vorschlag_gehaeuse_vergleich.png)

Innenleben B (`stele_innen_vorschau.py`): passt bei Platte 48 tief ohne Tasche, Maße teils geschätzt.

![B innen](vorschlag_B_innen.png)

Vorschlag B zum Drehen: `vorschlag_B_3d/index.html` (three.js, braucht Internet für die Bibliothek; Modell in `model.js`, neu erzeugen mit `vorschlag_B_3d/export_model.py`).

## Druckmodelle (0.2.1.305)

`gehaeuse.py` erzeugt alle Teile in `out_gehaeuse/` (`step/`, `stl/`, `3mf/`) und die Bilder
`vorschau_druckmodell_*.png`. Alles liegt in **Drucklage** (nur gedreht, nie gespiegelt) und passt auf das Bett
der Bambu Lab H2S (340 × 320 × 340). PETG, Schichthöhe 0,2. Zweifarbige Teile als 3MF: „koerper“ Schwarz,
„schrift“ Weiß zuweisen.

![vorn](vorschau_druckmodell_vorn.png)
![Explosion](vorschau_druckmodell_explosion.png)
![innen](vorschau_druckmodell_innen.png)

### Reihenfolge

1. **Prüfteile:** `3mf/kappe_*.3mf` (24 Kappen, Kopf 2 mm vorstehend, Oberkante gerundet), `stl/pruef_knopf.stl`
   (3 D-Bohrungen, Nummern 1–3: welche sitzt stramm, aber abziehbar?), `stl/pruef_pi_sockel.stl` (nur Sockel auf Stegen; Pi aufschrauben),
   `stl/pruef_kabel.stl` (Öffnung 14 × 8 der Rückwand: passt der USB-C-Stecker?). Pi-Lochbild 57,9 × 49,1
   (geprüft 08.12., 0.2.1.306).
2. **Drehknopf:** `3mf/drehknopf.3mf` (Oberseite aufs Bett). Bohrung Ø 6,3 / Fläche 4,8 nach der Passungsprobe
   vom 08.12. (Nr. 3 sehr stramm, je 0,1 mehr Luft; 0.2.1.307).
3. **Frontblende:** `3mf/frontblende.3mf` (Sichtseite aufs Bett, Schrift weiß 0,6 tief), dazu
   `stl/traeger_rechts.stl`, `traeger_f.stl`, `traeger_links.stl`.
4. **Chassis, Haube, Füße, Klemme:** `stl/chassis.stl` (Boden aufs Bett), `haube.stl` (Deckel aufs Bett),
   4 × `fuss.stl`, `zugentlastung.stl`.

### Schrauben und Kleinteile

| Was | Anzahl | Wofür |
|---|---|---|
| M3-Einschmelzmutter (Loch Ø 4,0, 6 tief) | 17 | Blendenleiste 3, Seitenleisten Blende 4 + Rückwand 4, Füße 4, Zugentlastung 2 |
| M3 × 8 | 11 | Boden → Blende (3), Haube seitlich (8) |
| M3 × 12 | 4 | Füße |
| M3 × 10 | 2 | Klemme der Zugentlastung |
| M3 × 6 | 4 | Lautsprecher (in Ø 2,6, selbstschneidend) |
| M2,5 × 8 selbstschneidend (Ø 2,2) | 10 + 4 + 2 | Tastenträger, Display, RJ45 |
| M2,5 × 6 selbstschneidend | 4 | Pi-Sockel |
| Kabelbinder schmal (≤ 3 mm) | ca. 6 | Soundkarte, Expander in den Mulden |
| Schaumstoffring | 1 | Mikrofonkapsel Ø 6 in der Tasche Ø 11 |

### Noch unsicher

- Kabel-Ø für die Klemme: Rinne für 3,6–4,4.
- Lage der Pi-Stecker und Höhe des Active Coolers sind angenähert (Datenblatt), nicht gemessen.
- Verstärker PAM8302: Maß fehlt, kein Halter – vorerst Klebepad.
- Zweimal „MIC“: links am RJ45 (Handmikrofon) und rechts unten (eingebautes Mikrofon).

Schrift „DigiFunk“: Pacifico (© 2018 The Pacifico Project Authors, SIL Open Font License 1.1, `fonts/OFL.txt`).

```powershell
cd C:\ABDevelop\CarenDMR\hardware\digifunk\cad
..\..\..\.venv\Scripts\python.exe gehaeuse.py
```

## Aufstell-Rampe (0.2.1.333)

`rampe.py` – zwei gleiche Keile unter die Füße (je einer links und rechts), damit das Gehäuse auf dem Tisch nach
hinten kippt und das Display besser lesbar ist (Wunsch Axel 12.12.). Vorn 65 hoch, hinten 4,4; Neigung **22,4°**,
Länge 147, Breite 23. Jeder Fuß (Ø 16) steht in einer Tasche 17 × 17 × 4. Seitenwand als Fachwerk.

- Druck: `out_gehaeuse/stl/rampe.stl` **2 ×**, liegt schon auf der Seite (ohne Stützmaterial).
- Steiler/flacher: `FRONT_H` in `rampe.py` ändern und neu erzeugen.

![Rampe](vorschau_rampe.png)

```powershell
cd C:\ABDevelop\CarenDMR\hardware\digifunk\cad
..\..\..\.venv\Scripts\python.exe rampe.py
```

## Teile

| Datei (`out/stl/`) | Was | Druck |
|---|---|---|
| `schablone_display.stl` | Rahmen 178,6 × 137 × 3 für das Elecrow 7": Sichtausschnitt, Glas-Anschläge, 4 Säulen | Sichtseite unten, keine Stützen |
| `schablone_teile.stl` | Platte 270 × 74 × 3: Lautsprecher, RJ45, 2 Gateron, Drehgeber, LED, Klinke, Ein/Aus | Sichtseite unten, keine Stützen |
| `tastentraeger.stl` | Träger für 2 Gateron, wird hinten an die Dome geschraubt | flach, keine Stützen |
| `out/3mf/kappe_plus.3mf`, `kappe_m.3mf` | bündige Kappen, Körper schwarz, Zeichen weiß | auf dem Kopf (Zeichen unten), keine Stützen |

Die STL liegen schon in **Drucklage** (Sichtseite aufs Druckbett, durch Drehung,
nicht Spiegelung). Im Slicer sieht man von oben die Rückseite; dort stehen
„OBEN“, „HDMI“ (rechts von vorn gesehen), „RJ45“, „LED“, „3“ und „2“ lesbar.
PETG, Schichthöhe 0,2. Die Kappen wie die Plättchen der Laborplatte: 3MF öffnen,
„koerper“ Schwarz, „zeichen“ Weiß zuweisen.

## Maße

| Was | Maß |
|---|---|
| Blende | 3 mm |
| Display-Ausschnitt | 156 × 89, **nicht mittig**: Glas-Rand links 4, rechts 7, oben 4, unten 9 → Sichtbereich 154 × 87, je Seite 1 mm mehr |
| Display-Säulen | Ø 6, 6,2 hoch (Glas + LCD vor der Platine: 9 − 2,8), Loch Ø 2,2 für **M2,5**, Raster 156,6 × 115,0 |
| Glas-Anschläge | je Seite 30 mm lang, 4 hoch, Spiel 0,5 um das Glas 165 × 100 |
| Lautsprecher | Polster hinten auf 7,5 gesamt, Tasche 69,9 × 31,4 × 2,5 für die Platte, 4 Löcher Ø 2,6 für **M3 × 6** (Raster 58,5 × 24), Lochgitter Ø 2 im Oval 39 × 27 |
| RJ45 | Ausschnitt 16,6 × 13,6; zwei Auflagen unter der Platine (20 tief), Löcher Ø 2,2 für **M2,5 × 8** bei 5 und 16 hinter der Blende, 28 auseinander |
| Gateron | Öffnung 15,2 (Kappe 14,4 + 2 × 0,4), Raster 19,5; Tastenträger 12,3 hinter der Blende; 4 Dome Ø 6 mit Loch Ø 2,2 für **M2,5 × 8** |
| Kappe | Unterteil wie Tastenfeld (18 → 14,5, 7 hoch), darauf Kopf 14,4 × 14,4 × 3,3; in Ruhe bündig, Schulter 0,3 hinter der Blende; Zeichen 0,8 tief, bündig |
| Drehgeber | Loch Ø 7,5, hinten Tasche 20 × 20 bis 1,5 (wie Laborplatte) |
| LED | Ø 5,2 |
| Klinke | Ø 7 – oben in 3 mm, unten in 2 mm (Senkung Ø 14 hinten) |
| Ein/Aus | Ø 12 – oben in 3 mm, unten in 2 mm (Senkung Ø 20 hinten) |

## Prüfen

1. **Display:** Glas von hinten zwischen die Anschläge legen. Liegen die Laschen
   auf den Säulen auf (kein Spalt, Glas liegt an der Blende)? Passen die Löcher
   über die Säulenlöcher? Bild an: Ist der Rand im Ausschnitt rundum schwarz und
   nichts vom Bild verdeckt? HDMI rechts oben – stimmt die Seite?
2. **Lautsprecher:** in die Tasche legen, mit M3 × 6 von hinten schrauben.
   Sitzt er bündig, reichen die Gewindegänge, kommt vorn nichts durch?
3. **RJ45:** Platine auf die Auflagen, Vorderkante an die Blende. Passt der
   Stecker von vorn, rastet er? Treffen die Löcher (die Buchse könnte etwas über
   die Platinenkante stehen)?
4. **Tasten:** Gateron in den Träger klipsen, Kappen aufstecken, Träger mit
   M2,5 × 8 an die Dome schrauben. Ist die Kappe in Ruhe **bündig**, klemmt sie
   nicht, taucht sie beim Drücken ein? Ist das weiße Zeichen sauber?
5. **Drehgeber, LED, Klinke, Ein/Aus:** einsetzen, Muttern aufschrauben. Welche
   Wand (3 oder 2 mm) brauchen Klinke und Taster?

Passt etwas nicht: Werte oben in `frontblende_pruefschablone.py` in `Params`
ändern und neu erzeugen.

## Neu erzeugen

```powershell
cd C:\ABDevelop\CarenDMR\hardware\digifunk\cad
..\..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
cd C:\ABDevelop\CarenDMR\hardware\digifunk\cad
..\..\..\.venv\Scripts\python.exe frontblende_pruefschablone.py
```
