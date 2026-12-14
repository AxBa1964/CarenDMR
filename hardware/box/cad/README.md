# CarenDMR-Box – Gehäuse

> **Gültig ist `box2`** (Abschnitte direkt unten). Ton läuft seit 01.12.2026 über
> I2S (MAX98357A + INMP441 an der GPIO-Leiste), es gibt **keine USB-Soundkarte und
> keinen PAM8302** mehr in der Box. Verstärker und Vibrationsmodul werden geklebt,
> das Mikrofon sitzt im Mikrofonhalter auf dem Deckel (`hardware/mikrofon/cad/`).
> Alles ab „Der Rest dieser Datei …“ beschreibt den alten Entwurf mit Soundkarte.

> **Neuentwurf ab 0.2.1.108 (`box2.py`):** Pi 4B hinten links, alle Anschlüsse
> von außen. Bisher nur die **Prüfschablone** `out/stl/box2_pruefschablone.stl`:
> flach drucken (Boden aufs Druckbett), ohne Stützen, PETG. 4 M2,5-Einschmelzmuttern
> in die Säulen, Pi mit 4 × M2,5 × 6 festschrauben. Dabei prüfen: USB/Ethernet
> schließen bündig mit der linken Außenwand ab, alle Stecker gehen ganz hinein
> (USB, Ethernet, USB-C, beide Micro-HDMI, A/V), der Pi lässt sich schräg
> einsetzen. Die Kerbe vorne rechts markiert „vorne“ (Seite zu den Tasten).
>
> **Unterteil und Deckel (0.2.1.109, `box2_gehaeuse.py`):** `out/stl/box2_unterteil.stl`
> (Boden aufs Druckbett) und `out/stl/box2_deckel.stl` (Oberseite aufs Druckbett,
> Verstärkung oben), beide ohne Stützen, PETG, 4 Wandlinien, 25 % Füllung.
> Schwanenhals: Mutter M10×1 (SW 14) von unten in die Sechskant-Tasche legen,
> Schwanenhals von oben bis zum Anschlag einschrauben.
> Ansichten in `ansichten/`. Einschmelzmuttern: 4 × M2,5 (Pi), 4 × M3
> (Tastenplatte), 6 × M3 (Deckelhalter). Schrauben: Pi 4 × M2,5 × 6, Tastenplatte
> mit Blende 4 × M3 × 10, Deckel 6 × M3 × 6. Montage: Kabel an den Pi stecken,
> Pi von vorne unter der Podest-Vorderwand einschieben, hinten auf die Säulen
> setzen und 3 mm nach links in die Öffnungen schieben, festschrauben.
>
> **Deckel mit Mikrofonhalter (0.2.1.183):** `out/stl/box2_deckel_mikrofonhalter.stl`
> – wie `box2_deckel` (gleiche 6 Schraublöcher, Lautsprecher-Gitter, Lüftung,
> Rippen; per Test geprüft), nur statt Schwanenhals-Ring eine Verstärkung (5 hoch)
> mit **Durchführung 13 × 11** für die Dupont-Stecker und **2 Einschmelzmuttern M3**
> (von unten) für den Fuß des Mikrofonhalters (`hardware/mikrofon/cad/`). Fuß-Mitte
> 3 mm hinter der alten Schwanenhals-Mitte. Druck wie der Deckel: Oberseite aufs
> Bett, ohne Stützen. Ansicht: `ansichten/7_deckel_mikrofonhalter.png`.
>
> Der Rest dieser Datei beschreibt den **alten Entwurf** `box_gehaeuse.py`
> (0.2.1.105–0.2.1.107, Pi gespiegelt – nicht mehr verwenden).


Parametrisches Modell in Python mit CadQuery: `box_gehaeuse.py`.
Der vordere Teil ist das Tastenfeld-Gehäuse (`hardware/keypad/cad/tastenfeld.py`):
gleiche Breite 145, vorne 20 hoch, Schräge 7°, gleiche Tastenplatte und Blende.
Das Podest hinten ist 105 statt 45 tief (gesamt 221 × 145 × 52) und nimmt
Pi 4B, USB-Soundkarte, PAM8302 und Lautsprecher auf. Nach außen geht nur das
USB-C-Stromkabel.

Verdrahtung (Pins, Kabel, Soundkarte, Verstärker): `../VERDRAHTUNG_PI4B.md`.

## Fertige Dateien (`out/stl`, `out/step`)

| Teil | Anzahl | Material | Druck |
|---|---|---|---|
| `box_unterteil` | 1 | PETG | Boden auf dem Druckbett, keine Stützen |
| `box_deckel` | 1 | PETG | **Oberseite auf dem Druckbett** (Verstärkung und Rippen oben), keine Stützen |
| `box_kabelklemme` | 1 | PETG | flach |

**Tastenplatte und Blende werden nicht neu gedruckt:** Die vorhandenen Teile
vom Tastenfeld (mit eingebauten, gelöteten Schaltern und Kappen) passen
unverändert – gleiche Maße, gleiche Schraubenlöcher, gleiche Auflage. Nur die
Leitungen zu den Tasten müssen bis zur GPIO-Leiste des Pi reichen (Vorderkante
des Pi ca. 20 mm hinter der Podest-Vorderwand). TPU-Füße: aus
`hardware/keypad/cad/out/`.
`out/step/box_baugruppe.step` zeigt alles in Einbaulage, mit Platzhaltern
(grün = Pi mit Lüfter, blau = Soundkarte; nicht drucken).

## Innenaufbau

- **Pi 4B** links im Podest auf 4 Säulen (Lochbild 58 × 49 laut offizieller
  Maßzeichnung), Platine 6 mm über dem Boden. USB-C/HDMI nach hinten, GPIO-Leiste
  nach vorne zu den Tasten, links 12 mm Platz zum Ziehen der SD-Karte (Deckel ab).
  Über dem Lüfter (Pi mit Lüfter 23 hoch) bleiben 18 mm Luft, darüber ein
  Lochgitter im Deckel; Abluft durch Schlitze in der linken Seitenwand und der Rückwand.
- **USB-C-Strom:** gerader Stecker, Öffnung in der Rückwand 13,2 × 7,2 – der
  Stecker (12 × 6) passt mit dem fertigen Kabel durch. Außen die **Kabelklemme**:
  Kabel (Ø4) von unten durch den Schlitz in die Bohrung (Ø3,8, klemmt), Platte
  mit 2 × M3 in Einschmelzmuttern an der Rückwand.
- **Soundkarte** (mit Steckern 80 × 26,6 × 12,5) unter dem hinteren Teil der
  Tastenplatte, quer, in einer **Klemmhalterung**: zwei Seitenwände mit Rastnasen,
  Karte von oben eindrücken. Das 140-mm-USB-Kabel geht durch die offene Unterkante
  der Podest-Vorderwand zum Pi.
- **Lautsprecher** (geklebt) rechts unter dem Deckel, Lochgitter mit demselben
  Lochmaß wie beim Tastenfeld (13 × 5 Löcher Ø2, Abstand 4), längs ausgerichtet;
  darunter ist Platz für den USB-A-Stecker der Soundkarte. PAM8302 und
  Vibrationsmodul werden geklebt.
- **Schwanenhals** (40 cm, M10×1, Muttern dabei): vorne Mitte im Deckel,
  Loch Ø10,5 in einer 30 mm breiten, 8,5 mm dicken Verstärkung mit Kreuzrippen;
  zwei zusätzliche Deckelschrauben direkt daneben (6 statt 4). Eine Mutter oben,
  eine unten. Das Mikrofonkabel läuft durch den Schwanenhals nach innen.

## Schrauben und Einschmelzmuttern

- 4 × M2,5-Einschmelzmutter (Loch Ø3,6, 5 tief) in die Pi-Säulen, 4 × M2,5 × 6.
- M3-Einschmelzmuttern (Loch Ø4, 6 tief): 4 Tastenplatte, 6 Deckel, 2 Kabelklemme.
- Tastenplatte + Blende: 4 × M3 × 10 Zylinderkopf; Deckel: 6 × M3 × 6;
  Kabelklemme: 2 × M3 × 8.

## Neu erzeugen

```powershell
cd C:\ABDevelop\CarenDMR\hardware\box\cad
..\..\..\.venv\Scripts\python.exe -m pip install -r ..\..\keypad\cad\requirements.txt
```

```powershell
cd C:\ABDevelop\CarenDMR\hardware\box\cad
..\..\..\.venv\Scripts\python.exe box_gehaeuse.py
```

Alle Maße stehen oben in `box_gehaeuse.py` in `BoxParams` (Abstände um den Pi,
Steckeröffnung, Klemme, Soundkarten-Halterung, Lüftung, Schwanenhals).

## Vor dem Druck prüfen

- Soundkarte: Ist der Kartenkörper selbst auch 12,5 hoch (nicht nur die
  Klinkenstecker)? Die Rastnasen greifen an der Oberkante. Sonst `card_h` ändern.
- Schraubenlängen sind gerechnet, nicht ausprobiert.
