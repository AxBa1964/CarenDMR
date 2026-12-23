# DigiFunkPortable – Entwurf 3: Klötzchenmodell (0.2.1.405, ergänzt 0.2.1.406/0.2.1.407)

Nur zum Anschauen, **keine Druckdateien**. Alle Teile als Quader in Originalgröße, damit jeder Abstand
sichtbar ist, bevor gedruckt wird. Gehäuse mit Haltern und Passproben kommen erst nach Axels Freigabe.

Vorgabe Axel 23.12.2026 (Skizze): portable Box quer, Front so eng wie möglich, nach hinten großzügig.
Display quer links (Zero bleibt aufgesteckt), daneben 3 × 3 Gateron, rechts Lautsprecher über der
RJ45-Buchse für das Yaesu-Handmikro. Kein Relais, keine eingebaute Kapsel, keine PTT-Taste vorn.

**Außenmaß 192 × 72 × 87 mm** (Breite × Höhe × Tiefe). Seit 0.2.1.407 15 mm tiefer (Axel 23.12.: „lieber nach
hinten 1–2 cm länger und mehr Platz zum Montieren“): Trennwand bei 42 mm (6 mm Luft hinter den Zero-Drähten),
Technikschicht 41,5 mm tief, keine Engstelle unter 2 mm mehr.

| Ansicht | Bild |
|---|---|
| Front mit Beschriftung | ![Front](kloetzchen_front.png) |
| von oben (alle Höhen) | ![oben](kloetzchen_oben.png) |
| von rechts (alle Breiten) | ![Seite](kloetzchen_seite.png) |
| von hinten, Rückwand weg | ![hinten](kloetzchen_hinten.png) |
| Explosion von vorn | ![Explosion](kloetzchen_explosion.png) |

Bilder neu erzeugen und Prüfung ausgeben (nur Pillow nötig):

```powershell
cd C:\ABDevelop\CarenDMR
.venv\Scripts\python.exe hardware\portable\cad\entwurf3\kloetzchen.py
```

## Aufbau

- **Front (Blende 3 mm wie DigiFunk):** Display 85,5 × 56; Tastenfeld 3 × 3, Raster 19,5, Öffnung 15,2,
  bündige Kappen 14,4 mit weißem Zeichen (Maße aus `hardware/digifunk/cad/frontblende_pruefschablone.py`);
  Lautsprecher 31 × 28 × 15, Laschen oben/unten (Mitte 37,0), Dome Ø 5 **außerhalb** des Körpers;
  RJ45-Platine 34,2 × 27 unten, Ausschnitt 16,6 × 13,6.
- **Frontschicht innen:** Zero mit Kühlkörper bis 29 mm hinter dem Glas, darunter 4 mm Drähte; Tastenträger
  3 mm bei 15,3 mm (wie DigiFunk), an Leisten von Decke und Boden geschraubt (zwischen 9 Kappen ist kein Platz für Dome);
  hinter dem Lautsprecher die beiden Verteiler übereinander.
- **Trennwand** bei 42 mm mit Kabeldurchbrüchen – sie ist die Vorderseite der Rückschale (Trennebene der Schalen).
- **Technikschicht:** links IP5328P (Ladebuchse links außen) und dahinter der Akku in eigenem Fach;
  unten Sabrent quer mit geraden Klinken nach rechts, OTG links (Kabel 11,5 cm reicht zum Zero);
  rechts oben die LTE-Platine an 4 Domen der Rückwand (Raster 58 × 23), Leiste zeigt nach vorn zur Trennwand,
  nicht zum Akku; Dupont-Seite links mit 15 mm Platz; Klebeantenne innen an der Rückwand unter dem LTE;
  Ein/Aus KCD11 in der Decke.

## Stecker, Kabelwege, Zugänge (0.2.1.406)

- **Zero:** zwei **gerade** Micro-USB-Stecker (USB = OTG, PWR = Strom) nach unten in den freien Raum unter dem
  Zero, je 8 × 6 × 20 mm plus 10 mm Knick (der 90°-Stecker knickte nach innen). Lage nach der
  Raspberry-Pi-Maßzeichnung: USB 41,4 mm, PWR 54,0 mm ab der SD-Seite.
- **OTG-Kabel (11,5 cm):** vom Zero nach unten, durch **D1** (32 × 16 mm, die USB-A-Buchse des Kabels passt mit
  Sabrent-Stecker hindurch) zur Sabrent – Weg ≈ 7 cm, der Rest wird gelegt.
- **Strom zum Zero:** Micro-USB-Kabel vom Verteiler (hinter dem Lautsprecher) im 8-mm-Kanal hinter den Tastendrähten
  zum PWR-Stecker, ≈ 12 cm – das Kabel wird auf Länge gebaut, kein Stecker muss durch die Trennwand.
- **D2** (12 × 16 mm, rechts oben): LTE-UART und 5 V, Klinken-Leitungen zu PAM8302 und RJ45. **D3** (12 × 10 mm):
  Akku/IP5328P → Ein/Aus → Verteiler. Durch D2/D3 gehen nur Litzen, die Stecker bleiben auf ihrer Seite.
- **IP5328P (0.2.1.407, Fotos 19./23.12.):** steht **hochkant**, die Buchsenkante (USB-A, USB-C, USB-A) zur linken Wand.
  Geladen wird über **USB-C mittig in der linken Wand** (Axel); Öffnung für den Steckergriff ≈ 13 × 8 mm, die Buchse
  sitzt ≈ 4 mm hinter der Außenseite (USB-A stehen 3 mm über). Kein USB-A-Stecker: Plus/Minus sind an die Lötfahnen
  der USB-A-Buchse auf der LED-Seite (oben) gelötet, Litzen hinter der Platine vor dem Akkufach.
  Micro-USB und Taster an der unteren kurzen Kante (Taster mit Stift durch den Boden erreichbar),
  Lade-LEDs an der oberen kurzen Kante – sie leuchten zur Trennwand und sind **von außen nicht sichtbar**.
- **SD-Karte:** steht 2,5 mm über den Zero, 12 mm von der linken Wand. Von außen ist sie nicht erreichbar,
  Wechsel nur bei geöffnetem Gehäuse (Updates laufen per `git pull`).
- **Schriftzug (0.2.1.407):** weiß unter dem Display wie beim DigiFunk: „DigiFunk Portable“ in Pacifico
  (7 mm, DigiFunk 11 mm) und „by DK7EE“ in fetter Blockschrift 4,2 mm – Pacifico hat eine kleine Ziffer 7
  (Mediävalziffer), die Blockschrift hat die 7 in Versalhöhe. Display und Tasten dafür 5 mm nach oben.
- **PAM8302** steht jetzt hochkant neben den Verteilern hinter dem Lautsprecher (kurze Wege).

## Prüfung (`check()`)

Alle Teile liegen im Gehäuse, keine Überschneidung, die Durchbrüche D1–D3 und der USB-C-Ladezugang sind frei,
die OTG-Buchse passt durch D1. Keine Engstelle unter 2 mm zwischen Baugruppen. Abstände (0.2.1.407):
Zero-Drähte → Trennwand 6 mm, Trennwand → IP5328P 4 mm, LTE-Leiste → Trennwand 11,5 mm, LTE → Akku > 10 mm.

## Einbaureihenfolge (ohne etwas wieder auszubauen)

Zwei Module, jedes für sich prüfbar; die Schalen trennen sich an der Trennwand.

1. **Frontschale** (Sichtseite nach unten): Kappen in die Blende, Gateron in den Träger, Träger an die Leisten schrauben,
   9 Tastendrähte + Masse-Ring löten.
2. Lautsprecher in die Tasche, 2 Schrauben M2; RJ45-Platine auf die Auflagen, 2 × M2,5 × 8.
3. Verteiler und PAM8302 hinter den Lautsprecher, Lautsprecher- und Mikrofondrähte anlöten.
4. Display mit aufgestecktem Zero (Drähte unten schon gelötet) einlegen, Niederhalter schrauben, beide Micro-USB-Stecker stecken.
5. **Rückschale** (Rückwand nach unten): Klebeantenne, LTE an die 4 Dome, Dupont stecken.
6. Sabrent mit OTG-Buchse in die Rinne, Ein/Aus in die Decke, IP5328P hochkant in die Schienen (USB-C an der Wandöffnung),
   zuletzt Akku ins eigene Fach.
7. Litzen durch D1–D3 zur Frontschale, OTG-Buchse mit Sabrent-Stecker durch D1, verbinden, Schalen über
   Zentrierrand und Clips zusammenstecken, verschrauben.

## Schätzwerte (im Bild schraffiert bzw. mit Strich, in der Legende „≈“)

- Gateron unter dem Träger: MX-Norm (5 mm Gehäuse + 3,3 mm Beinchen), im Repo nicht gemessen.
- Drahtraum hinter Zero, Tasten, RJ45; Dupont-Knick an der LTE-Platine; u.FL-Kabelraum.
- Lautsprecher-Laschen (Breite 8, Gesamthöhe ≈ 46 vom Foto 19.12.).
- Stecker: Micro-USB, OTG-Buchse, Griff des USB-C-Ladesteckers (Maße nicht gemessen); Lage der Lötlitzen an der IP5328P.
- Höhe der Zero-Platine hinter dem Display (≈ 10 mm) und die SD-Seite.
- Lage des Zero oben hinter dem Display (hängt von der Drehrichtung der Anzeige ab).
- Länge der RJ45-Buchse auf der Platine.

## Passproben (0.2.1.408)

Fünf kleine Teile vor den Schalen. Maße kommen aus `kloetzchen.py` (bzw. DigiFunk), also genau die des
späteren Gehäuses. Erzeugt mit `passproben.py` (manifold3d + trimesh), Dateien in `out/3mf` und `out/stl`,
Vorschau `passproben_vorschau.png`. Alle Teile liegen druckfertig flach auf der Platte, sind geschlossene
Netze aus einem Stück und drucken ohne Stützen (Bambu Lab H2S, PETG, 0,2 mm). Druckzeit zeigt Bambu Studio;
Material laut Volumen (100 % gerechnet) je Probe ≈ 10–22 g.

| Datei | Einlegen | Muss passen | Zurückmelden |
|---|---|---|---|
| `passprobe_1_display` (Rahmen + 2 Niederhalter) | Display mit aufgestecktem Zero, Glas nach unten | Display liegt ohne Klemmen zwischen den Rippen (0,3 Spiel), Bildfläche ganz im Fenster, Niederhalter mit M2,5 × 8 auf den Domen drücken die Platine fest | Spiel zu groß/zu klein? Fenster verdeckt etwas? Wackelt das Display? |
| `passprobe_2_tasten_mic` (Front + Träger) | 2 Gateron in den Träger, Träger mit 2 × M2,5 × 8 auf die Pfosten, 2 DigiFunk-Kappen; RJ45-Platine auf die Auflagen | Kappen bündig, laufen frei, Taster rasten im Träger; RJ45-Buchse sitzt im Ausschnitt, Platine liegt auf, 4 Löcher treffen | Kappen klemmen oder stehen vor? Buchse zu hoch/tief? Wie viel? |
| `passprobe_3_lautsprecher` | Lautsprecher, Laschen oben/unten, 2 × M2 | Körper in der Tasche (0,5 Luft), Laschen liegen auf den Domen (Mitte 37,0), Schrauben fassen | Passt er ohne Druck? Löcher treffen? |
| `passprobe_4_schalenecke` (vorne + hinten) | Rückecke auf die Vorderecke stecken, M2,5 × 8 von hinten | Zentrierrand führt, Clip rastet hörbar, Schraube zieht zusammen, kein Spalt | Rastet der Clip? Zu stramm/locker? Spalt an der Trennebene? |
| `passprobe_5_akku_lade` | Akku ins Fach, IP5328P auf die 4 Stifte | Akku sitzt mit 0,5 Luft, Griffmulden reichen; Stifte treffen die Löcher der Ladeplatine | **Lochbild ist geschätzt (Mitte 2,6 mm vom Rand).** Treffen die Stifte? Sonst Lochabstand messen und nennen |

Abweichung zum späteren Gehäuse: In Probe 2 sitzt der Tastenträger auf zwei Pfosten neben den Tasten; im
Gehäuse hängt er an Leisten an Decke und Boden (zwischen 9 Kappen ist kein Platz für Dome). Höhe 12,3 hinter
der Blende ist gleich.
