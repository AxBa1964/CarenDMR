# CarenDMR-Tastenfeld – CAD-Modell

Parametrisches Modell in Python mit [CadQuery](https://cadquery.readthedocs.io).
Entwurf 2: Keilform (vorne 20 hoch, 7° ansteigend) mit Lautsprecher-Podest.
Maßzeichnung: `../gehaeuse.png`, Konzept: `docs/pc-client/hardware/TASTENFELD_KONZEPT.md`.

![Vorschau](vorschau.png)

## Fertige Dateien

| Ordner | Format | Wofür |
|---|---|---|
| `out/step/` | STEP | CAD-Programm öffnen und weiterbearbeiten |
| `out/stl/` | STL | Slicer (Bambu Studio) und Drucker |
| `out/3mf/` | 3MF | Plättchen: Platte und Zeichen als ein Objekt mit zwei Teilen |

`out/step/baugruppe.step` enthält alle Teile in Einbaulage.

| Teil | Anzahl | Material | Druck |
|---|---|---|---|
| `unterteil` | 1 | PETG | Boden auf dem Druckbett, keine Stützen nötig |
| `tastenplatte` | 1 | PETG | Unterseite auf dem Druckbett (flach, Noppe oben) |
| `blende` | 1 | PETG schwarz | Unterseite auf dem Druckbett (Noppe oben), keine Stützen |
| `podestdeckel` | 1 | PETG | flach |
| `kappe` | **11** | PETG | **auf dem Kopf** (flache Oberseite auf dem Druckbett), keine Stützen |
| `kappe_ptt` | 1 | PETG | auf dem Kopf, keine Stützen |
| Plättchen (siehe unten) | 12 | PLA schwarz + weiß | flach, Zeichen nach oben, keine Stützen |
| `fuss_tpu` | 4 | TPU | flach |
| `probestreifen_ausschnitt` | 1 | PETG | flach |

## Kennzeichnungs-Plättchen (zweifarbig)

![Plättchen](vorschau_plaettchen.png)

Die Kappen sind oben flach und alle gleich. Die Kennzeichnung ist ein
Plättchen 14,3 × 14,3 × 1,2 (Beenden 2,0), das auf die Kappe geklebt wird
(Sekundenkleber oder doppelseitiges Klebeband, Kanten bündig).

Jedes Plättchen besteht aus **zwei Teilen**: der schwarzen **Grundplatte**
(„basis“) und dem weißen, erhabenen **Zeichen** („zeichen“). Die Datei
`…_zeichen.stl` allein enthält **nur** die weißen Zeichen ohne Platte – immer
beide Teile zusammen drucken.

**Einfachster Weg – eine Datei für alle 12 Plättchen:**

1. In Bambu Studio `out/3mf/plaettchen_alle.3mf` öffnen. Platten und Zeichen
   sind darin schon **ein Objekt mit zwei Teilen** („basis“ und „zeichen“).
2. In der Objektliste dem Teil „basis“ Schwarz und dem Teil „zeichen“ Weiß zuweisen.
3. Flach liegen lassen (Zeichen oben), ohne Stützen drucken.

Einzelne Plättchen: `out/3mf/plaettchen_<name>.3mf`.

**Falls die 3MF-Datei nicht als ein Objekt erscheint** (die 3MF-Dateien sind
hier erzeugt und nicht in Bambu Studio getestet): die beiden STL-Dateien
`out/stl/plaettchen_alle_basis.stl` und `out/stl/plaettchen_alle_zeichen.stl`
**gleichzeitig** importieren und die Frage nach „einem Objekt mit mehreren
Teilen“ mit **Ja** beantworten. Einzelne Paare liegen in `out/stl/plaettchen/`.

| Plättchen | Taste | Zeichen |
|---|---|---|
| `favorit_1` … `favorit_4` | Favorit 1–4 | Braille: Zahlzeichen + Ziffer 1–4 (Standardmaß: Punkt Ø1,5, 0,5 hoch, Abstand 2,5, Zelle 6,0) |
| `tg_zurueck` / `tg_vor` | TG zurück / vor | Dreieck ◀ / ▶ (0,8 hoch) |
| `leiser` / `lauter` | Leiser / Lauter | Steg − / Kreuz + |
| `verbinden` | Verbinden | Noppe (Ø4, 1,2 hoch) |
| `trennen` | Trennen | ✕ |
| `beenden` | Beenden | Mulde (1,0 tief, weißer Boden) |
| `ptt` | PTT | langes Plättchen 53,4 × 14,3 mit weißer Längsrippe (40 × 2,4, 0,8 hoch) – zeigt die Mitte der Taste |

## Blende (0.2.1.104)

Die Blende liegt auf der Tastenplatte und verdeckt die Schalter unter den
Kappen. Sie ist so groß wie die Tastenplatte (139,6 × 111,6) und 6 mm dick.

- Öffnungen je Tastengruppe (F1+F2, F3+F4, Beenden, ◀+▶, −+＋, Verbinden,
  Trennen, PTT), je Kappe 18 + 2 × 0,8 Spiel, Ecken R 2, obere Kanten 0,8 angefast.
  Einzelne Rahmen je Taste gehen nicht: Zwischen Nachbarkappen ist nur 1 mm Platz.
- Höhe: gemessen Oberkante Plättchen 14 über der Platte, Kappe 7, Plättchen 2 →
  Kappen-Unterkante 5; Blende 6 hoch. Die Kappen stehen 8 mm über, gedrückt 4 mm.
- Die Orientierungsnoppe sitzt jetzt vorne Mitte auf der Blende; unten hat die
  Blende eine Mulde für die alte Noppe der Tastenplatte.
- Befestigung: die 4 Plattenschrauben durch **4 × M3 × 10 Zylinderkopf
  (ISO 4762 / DIN 912)** ersetzen; die Köpfe liegen versenkt (Ø6,2, 3,2 tief).
- Maße in `tastenfeld.py`: `bezel_h`, `bezel_clear`, `bezel_corner`,
  `bezel_chamfer`, `bezel_head_d`, `bezel_head_depth`.

## Reihenfolge

1. **Probestreifen** drucken. Er hat fünf Ausschnitte 13,8 / 13,9 / 14,0 / 14,1 / 14,2;
   die Zahl der Kerben am Rand (1–5) zeigt, welcher es ist. Einen Gateron Brown
   einsetzen: Der passende Ausschnitt lässt den Schalter hörbar einrasten und
   hält ihn ohne Wackeln.
2. Den Wert in `tastenfeld.py` bei `cut` eintragen (Vorgabe 14,0) und neu erzeugen.
3. Eine Kappe und die PTT-Kappe zur Probe drucken (auf dem Kopf) und auf die
   Schalter stecken. Klemmt die PTT, `ptt_switch_gap` anpassen.
4. Plättchen zweifarbig drucken, eins zur Probe aufkleben und mit Caren fühlen.
5. Tastenplatte, Unterteil, Podestdeckel, restliche Kappen, Füße drucken.

## Montage

- M3-Einschmelzmuttern (Loch Ø4, 6 tief) mit dem Lötkolben in die 8 Dome.
- Schalter von oben in die Tastenplatte klipsen, Litzen anlöten, Kappen aufstecken,
  Plättchen aufkleben (Lage siehe Vorschau).
- Blende auf die Tastenplatte legen, beide zusammen mit 4 × M3 × 10 auf die
  schräge Auflage schrauben; Podestdeckel mit 4 × M3.
- USB-Kabel durch das Loch hinten (Ø6), innen mit Kabelbinder um die zwei Pfosten.
- BOOTSEL erreichen: Podestdeckel abschrauben.

## Neu erzeugen (nach Maßänderung)

```powershell
cd C:\ABDevelop\CarenDMR\hardware\keypad\cad
..\..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
cd C:\ABDevelop\CarenDMR\hardware\keypad\cad
..\..\..\.venv\Scripts\python.exe tastenfeld.py
```

Alle Maße stehen oben in `tastenfeld.py` in `Params` (Winkel, Höhen,
Tastenabstände, Ausschnitt, Spiel, Lochgitter …).

## Noch nicht im Modell

Halterungen für Lautsprecher, Vibrationsmodul, PAM8302 und Pico H fehlen noch,
weil die Maße erst nachgemessen werden müssen (Außenmaß, Lochabstand,
Schraubengröße). Bis dahin mit doppelseitigem Klebeband oder Heißkleber fixieren.
