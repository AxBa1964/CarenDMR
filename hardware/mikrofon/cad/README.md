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

## Neu: Mikrofonhalter mit Knickarm (ersetzt den Schwanenhals)

Am ca. 50-cm-Kabelbündel des Schwanenhalses stört das INMP441 den I2S-Bit-Takt
(Befund 02.12.2026, `hardware/box/VERDRAHTUNG_PI4B.md` Abschnitt 4). Neuer Entwurf
nach Skizze: Deckelplatte mit festem unterem Arm (ca. 5 cm), Reibgelenk, oberer
Arm (ca. 6 cm) zur Vorderseite, Kopf am Ende. Der Kopf nimmt das Modul **mit
aufgesteckten Einzel-Dupont-Steckern** auf – kein Löten.

Modell: `mikrofonhalter.py`. **Schritt 1 (0.2.1.181): Prüfschablone für den Kopf**

| Teil | Druck |
|---|---|
| `mic_kopf_pruefschablone` | aufrecht, Platinensitz oben, ohne Stützen (Ø18,4 × 21,5) |

- Platinensitz Ø14,4 (Platine Ø14, 0,2 Spiel je Seite), darunter Steckerschacht
  11,34 × 8,42 × 19 tief (Reihen 8 mm Mitte–Mitte, 3 Stecker je Reihe, 0,4 Spiel),
  unten offen für die Kabel. Kerbe außen oben = Richtung quer zu den Stiftreihen.
- **Prüfen:** Modul mit Steckern von oben einsetzen. Gleiten die Stecker ohne
  Klemmen hinein? Liegt die Platine plan auf der Auflage (Platinenrand bündig
  unter der Oberkante, ca. 1,5 mm)? Ragen die Stiftspitzen über die Oberkante?
  Rückmeldung mit Maß, falls etwas klemmt oder wackelt.
- Ergebnis Nutzer (02.12.2026): **Schablone passt.**

**Schritt 2 (0.2.1.182): Kopf, Arme, Kappe**

![Mikrofonhalter](vorschau_halter.png)

| Teil | Anzahl | Druck |
|---|---|---|
| `mic_arm_unten_links` / `_rechts` | je 1 | Außenseite aufs Bett (STL liegt so) |
| `mic_arm_oben_links` / `_rechts` | je 1 | Trennfläche aufs Bett; Kanal/Schacht als Brücke (max. ca. 8,5 mm) |
| `mic_kopf_kappe` | 1 | Lochgitter aufs Bett |

Ohne Stützen, PETG, 0,16–0,2 mm. Baugruppe: `out/step/mic_halter_baugruppe.step`
(Kopf 10° nach oben).

- **Maße:** Gelenkachse 43 mm über dem Deckel, 25 mm hinter der Fußmitte (unterer
  Arm 50 mm, 30° nach hinten geneigt). Oberer Arm 30 mm + Kopf; Kappen-Front ca.
  58 mm vor der Achse. Neigung frei von **−15° bis +60°** (geprüft).
- **Kabelweg:** durch den Fuß, im unteren Arm hoch, vorne unter dem Gelenk heraus,
  kurze Schlaufe, unten in den oberen Arm, Kanal 6 × 6 bis in den Steckerschacht.
  Kabel einlegen, nicht fädeln; Stecker bleiben dran.
- **Kopf:** Steckerschacht und Platinensitz wie die Prüfschablone (Reihen quer,
  eine Reihe je Halbschale). Kappe: Schaumstoffscheibe Ø20 × 3 einlegen, Kappe
  aufschieben (0,15 Spiel); sie hält Platine und Halbschalen vorne zusammen.
  Raum vor der Platine 2,5 mm für die Stiftspitzen + 2 mm Schaumstoff.
- **Gelenk (Reibung):** Schraube **M4 × 30** (Zylinder- oder Sechskantkopf, versenkt
  auf der linken Wange), auf der rechten Seite **Rändelmutter M4**; zwischen
  Gelenkscheibe und jeder Wange eine **Gummischeibe Ø12 × 1 (Loch 4,3)**. Mit der
  Rändelmutter die Reibung einstellen. Lockert sie sich, eine dünne Kontermutter
  dahinter (bei einer dickeren Rändelmutter M4 × 35).
- **Halbschalen:** je Arm 2 × M3 mit Einschmelzmuttern M3 (Loch Ø4,0 × 6, wie in
  der Box) in der rechten Hälfte; links Durchgang mit Senkung. Oberer Arm
  **M3 × 10**, unterer Arm **M3 × 12**.
- **Fuß:** 2 × **M3 × 10** senkrecht in Einschmelzmuttern im neuen Deckel
  `hardware/box/cad/out/stl/box2_deckel_mikrofonhalter.stl` (0.2.1.183).
- Ungeprüft am Druck: Reibung des Gelenks, Brücken im oberen Arm, Halt der Kappe.
