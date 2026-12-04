# Labor-Tastenplatte – CAD-Modell

Versuchsaufbau für das Steckbrett (GPIO-Extension-Board): 12 Gateron-Schalter
(4 × 3), ein Drehgeber-Modul und 4 LEDs. Litzen werden temporär an die
Schalterbeine gelötet. Die Platte steht frei auf vier Füßen.

![Draufsicht](vorschau.png)

## Maße

| Was | Maß |
|---|---|
| Außen | 154 × 110, Höhe 23 (Füße 20, Platte 3) |
| Schalter | Ausschnitt 14,0 (wie Tastenfeld), Raster 24, Nummern 1–12 vorne links beginnend |
| Sitz der Schalter | Platte 3, unter jedem Ausschnitt Tasche 15,5 → 1,5 stark, dort rasten die Klipse |
| Kabelschlitze | 3,5 × 12 rechts neben jedem Schalter |
| LEDs L1–L4 | Loch Ø5,2 hinter den Schaltern, für **5-mm-LEDs** von unten gesteckt (Bund Ø5,8 liegt an) |
| Drehgeber D | Loch Ø7,5 für den Gewindehals M7 (übliche EC11-Drehgeber, Modul mit GND, +, SW, DT, CLK), unten Tasche 20 × 20 → 1,5 stark; Mutter von oben |

Unter der Platte ist es offen: 20 mm Platz für Lötkolben, Schalterbeine,
LED-Beine und die Platine des Drehgeber-Moduls.

## Dateien

| Datei | Wofür |
|---|---|
| `out/stl/laborplatte_pruefschablone.stl` | **zuerst** drucken (ca. 10 min): 1 Schalter, Drehgeber, LED Ø5,2 und Ø3,2 |
| `out/stl/laborplatte.stl` | die Platte |
| `out/step/*.step` | CAD-Programm, Einbaulage |

Die STL-Dateien liegen schon in **Drucklage**: Oberseite auf dem Druckbett,
Füße und Taschen zeigen nach oben. PETG oder PLA, **keine Stützen**.
Die Nummern sind 0,6 tief eingeprägt und stehen nach dem Umdrehen richtig herum.

## Prüfen vor dem großen Druck

1. Gateron Brown in die Schablone klipsen: rastet er hörbar ein und wackelt nicht?
2. Drehgeber durchstecken, Mutter aufschrauben: passt der Hals durch Ø7,5, reicht das Gewinde?
3. LED von unten stecken: hält Ø5,2? (Ø3,2 ist für 3-mm-LEDs.)

Passt etwas nicht, die Werte oben in `laborplatte.py` in `Params` ändern
(`cut`, `pocket`, `enc_hole`, `led_hole`) und neu erzeugen.

## Neu erzeugen

```powershell
cd C:\ABDevelop\CarenDMR\hardware\labor\cad
..\..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
cd C:\ABDevelop\CarenDMR\hardware\labor\cad
..\..\..\.venv\Scripts\python.exe laborplatte.py
```
