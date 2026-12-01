# CarenDMR-Box – Mikrofongehäuse INMP441 am Schwanenhals

Parametrisches Modell in Python mit CadQuery: `mikrofon_gehaeuse.py`.
Das Gehäuse sitzt auf dem Ende des Schwanenhalses (40 cm, M10×1) und nimmt das
I2S-MEMS-Mikrofon INMP441 auf. Außen **Ø24,7 × 17,3 mm**, Sprechseite oben.

![Schnitt](vorschau_schnitt.png)

Ansichten: `vorschau_sockel.svg`, `vorschau_kappe.svg`, `vorschau_halbschnitt.svg`.

## Zugrunde gelegte Maße (gemessen 01.12.2026)

- INMP441-Platine rund Ø14, 1,0 dick, mit Mikrofon 2,0 hoch. Vorderseite:
  Beschriftung und Schallloch mittig. Rückseite: INMP441 (U1), R und C, zwei
  Dreierreihen Lötaugen am Rand.
- Schwanenhals: Gewinde M10×1, 8 lang; Mutter SW14, 5 dick; Kabelbohrung Ø6,5.

## Fertige Dateien (`out/stl`, `out/step`)

Alle Teile drucken **ohne Stützen** (keine Fläche steiler als 45°, keine Brücke).

| Teil | Anzahl | Material | Druck |
|---|---|---|---|
| `mic_pruef_mutter` | 1 | PLA/PETG | zuerst: Boden + Muttertasche, oben offen (7,3 hoch) |
| `mic_ring` | 1 | PETG | flach, Sitz oben (2 hoch) – zugleich Prüfschablone für die Platine |
| `mic_sockel` | 1 | PETG | Boden auf dem Druckbett |
| `mic_kappe` | 1 | PETG | **Lochgitter auf dem Druckbett** (STL liegt schon so) |

Feine Auflösung (0,12–0,16 mm Schichthöhe), Düse 0,4. `out/step/mic_baugruppe.step`
zeigt alles in Einbaulage mit Platzhaltern (Platine, INMP441, Mutter,
Schwanenhals; nicht drucken).

## Aufbau

- **Sockel** (Ø21,6 × 14): unten ein 2 mm Boden mit Loch Ø10,5 für das Gewinde.
  Darüber die **Muttertasche** (SW14,3 × 5,3); die Mutter wird **von oben**
  eingelegt. Beim Festdrehen klemmt der Boden zwischen Mutter und Endhülse des
  Schwanenhalses – nichts geklebt. 5 mm Gewinde tragen in der Mutter, 3 mm
  ragen in den Kabelraum (Ø16,9). Oben eine Stufe, auf der der Ring liegt.
- **Ring** (Ø18 × 2): Platinensitz Ø14,4 (rund, etwas Luft). Die Platine liegt
  auf einem 0,7 mm breiten Rand, die Lötaugen (bis ca. 6 mm ab Mitte) bleiben
  frei, egal wie die Platine gedreht ist. Oberkante bündig mit dem Sockel.
- **Kappe** (Ø24,7): Hülse über den ganzen Sockel. Vorne 19 Löcher Ø1,5. Innen
  2 mm Platz für eine **Schaumstoffscheibe** (ca. Ø21 × 3, offenporig):
  Windschutz und drückt Platine und Ring auf die Stufe. Eine Rippe innen greift
  in die Nut am Sockel (gegen Verdrehen), ein Rastwulst hält die Kappe. Eine
  **Tastrille** rundum, 2,5 mm unter der Vorderseite, zeigt die Sprechseite.

## Montage

1. Prüfschablone drucken: Mutter einlegen und auf das Gewinde drehen.
   Ring drucken: Platine hineinlegen (darf nicht klemmen, Lötaugen frei).
2. Mutter von oben in den Sockel legen.
3. Fünf dünne Litzen (z. B. 0,14 mm²) durch den Schwanenhals ziehen, oben durch
   Mutter und Sockel, ca. 5 cm überstehen lassen. **Erst den Sockel auf den Hals
   schrauben und festziehen**, dann löten – sonst verdrillen sich die Drähte.
4. Litzen durch den Ring fädeln, von der **Rückseite** durch die Lötaugen
   stecken, verlöten, vorne bündig abschneiden: SCK, WS, SD, VDD, GND.
   L/R am Modul mit GND verbinden (linker Kanal). Neben SCK eine GND-Ader führen.
   Module mit eingelöteter Stiftleiste passen nicht (Lötkegel vorne 2 mm).
5. Platine mit der Beschriftung nach oben in den Ring legen, Ring mit Platine in
   den Sockel setzen, Litzen in den Kabelraum schieben, Schaumstoff darauf,
   Kappe aufschieben, bis sie einrastet.

Anschluss am Pi (I2S, entschieden 01.12.2026) und die nötige Umbelegung der
Tasten stehen in `docs/offene-punkte.md` (Abschnitt Hardware).

## Neu erzeugen

```powershell
cd C:\ABDevelop\CarenDMR\hardware\mikrofon\cad
..\..\..\.venv\Scripts\python.exe -m pip install -r ..\..\keypad\cad\requirements.txt
```

```powershell
cd C:\ABDevelop\CarenDMR\hardware\mikrofon\cad
..\..\..\.venv\Scripts\python.exe mikrofon_gehaeuse.py
..\..\..\.venv\Scripts\python.exe vorschau.py
```

Alle Maße stehen oben in `mikrofon_gehaeuse.py` in `MicParams`.

## Vor dem Druck prüfen

- Ist die Endhülse des Schwanenhalses breiter als Ø10,5? Nur dann klemmt der
  Boden darauf (sonst `thread_hole`/`floor_t` anpassen).
- Passt die Mutter mit 0,3 mm Spiel? Bei anderem Drucker `nut_clear` ändern.
