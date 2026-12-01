# CarenDMR-Box – Mikrofongehäuse INMP441 am Schwanenhals

Parametrisches Modell in Python mit CadQuery: `mikrofon_gehaeuse.py`.
Das Gehäuse sitzt auf dem Ende des Schwanenhalses (40 cm, M10×1) und nimmt das
I2S-MEMS-Mikrofon INMP441 auf. Außen **Ø23,1 × 17,3 mm**, Sprechseite oben.

![Schnitt](vorschau_schnitt.png)

Ansichten: `vorschau_sockel.svg`, `vorschau_kappe.svg`, `vorschau_halbschnitt.svg`.

## Zugrunde gelegte Maße (gemessen 01.12.2026)

- INMP441-Platine rund Ø14, 1,0 dick, mit Mikrofon 2,0 hoch. Vorderseite:
  Beschriftung und Schallloch mittig. Rückseite: INMP441 (U1), R und C, zwei
  Dreierreihen Lötaugen am Rand.
- Schwanenhals: Gewinde M10×1, 8 lang; Mutter SW14, 5 dick; Kabelbohrung Ø6,5.

## Fertige Dateien (`out/stl`, `out/step`)

| Teil | Anzahl | Material | Druck |
|---|---|---|---|
| `mic_pruef_mutter` | 1 | PLA/PETG | **zuerst**: Boden + Muttertasche, oben offen (7,3 hoch) |
| `mic_pruef_platine` | 1 | PLA/PETG | **zuerst**: Platinensitz (3 hoch) |
| `mic_sockel` | 1 | PETG | Boden auf dem Druckbett, keine Stützen. Über dem Mutter-Einschub liegt eine Brücke (14,3 mm, beidseitig aufgelegt); meldet der Slicer dort einen Überhang, kann man das ignorieren |
| `mic_kappe` | 1 | PETG | **Lochgitter auf dem Druckbett** (STL liegt schon so), keine Stützen |

Feine Auflösung (0,12–0,16 mm Schichthöhe), Düse 0,4. `out/step/mic_baugruppe.step`
zeigt alles in Einbaulage mit Platzhaltern (Platine, INMP441, Mutter,
Schwanenhals; nicht drucken).

## Aufbau

- **Sockel** (Ø20, 14 hoch): unten ein 2 mm Boden mit Loch Ø10,5 für das Gewinde.
  Darüber die **Muttertasche** (SW14,3 × 5,3), in die die Mutter **seitlich**
  eingeschoben wird. Beim Festdrehen klemmt der Boden zwischen Mutter und
  Endhülse des Schwanenhalses, so ist nichts geklebt und nichts kann sich lösen.
  5 mm Gewinde tragen in der Mutter, 3 mm ragen in den Kabelraum (Ø13).
  Oben der **Platinensitz** Ø14,4 (rund, etwas Luft). Die Platine liegt auf
  einem 0,7 mm breiten Rand, die Lötaugen (bis ca. 6 mm ab Mitte) bleiben frei,
  egal wie die Platine gedreht ist.
- **Kappe** (Ø23,1): Hülse über den ganzen Sockel, deckt den Mutter-Einschub ab.
  Vorne 19 Löcher Ø1,5. Innen 2 mm Platz für eine **Schaumstoffscheibe**
  (ca. Ø20 × 3, offenporig): Windschutz und drückt die Platine auf den Rand.
  Eine Rippe innen greift in die Nut am Sockel (gegen Verdrehen), ein
  Rastwulst hält die Kappe. Eine **Tastrille** rundum, 2,5 mm unter der
  Vorderseite, zeigt die Sprechseite.

## Montage

1. Prüfschablonen drucken: Mutter einschieben und auf das Gewinde drehen;
   Platine in den Sitz legen (darf nicht klemmen, Lötaugen frei).
2. Mutter seitlich in den Sockel schieben.
3. Fünf dünne Litzen (z. B. 0,14 mm²) durch den Schwanenhals ziehen, oben durch
   Mutter und Sockel. **Erst den Sockel auf den Hals schrauben und festziehen**,
   dann löten – sonst verdrillen sich die Drähte beim Drehen.
4. Drähte von der **Rückseite** an die Lötaugen löten: SCK, WS, SD, VDD, GND.
   L/R am Modul mit GND verbinden (linker Kanal). Neben SCK eine GND-Ader führen.
5. Platine mit der Beschriftung nach oben in den Sitz legen, Drähte in den
   Kabelraum schieben, Schaumstoff darauf, Kappe aufschieben, bis sie einrastet.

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
