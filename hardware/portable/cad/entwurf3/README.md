# DigiFunkPortable – Entwurf 3: Klötzchenmodell (0.2.1.405, ergänzt 0.2.1.406)

Nur zum Anschauen, **keine Druckdateien**. Alle Teile als Quader in Originalgröße, damit jeder Abstand
sichtbar ist, bevor gedruckt wird. Gehäuse mit Haltern und Passproben kommen erst nach Axels Freigabe.

Vorgabe Axel 23.12.2026 (Skizze): portable Box quer, Front so eng wie möglich, nach hinten großzügig.
Display quer links (Zero bleibt aufgesteckt), daneben 3 × 3 Gateron, rechts Lautsprecher über der
RJ45-Buchse für das Yaesu-Handmikro. Kein Relais, keine eingebaute Kapsel, keine PTT-Taste vorn.

**Außenmaß 192 × 72 × 72 mm** (Breite × Höhe × Tiefe). Axel hatte ≈ 70 mm Tiefe freigegeben; gerechnet
sind 72 mm, damit die LTE-Leiste 1,5 mm Luft zur Trennwand hat.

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
- **Trennwand** bei 37 mm mit Kabeldurchbrüchen.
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
- **IP5328P:** gerader USB-A-Stecker (nur Plus/Minus) statt Winkelstecker, mit Knick 45 mm lang. Ladebuchse in der
  **linken Seitenwand**, Platine 1 mm hinter der Wand (Lage der Buchse an der Platine noch offen).
- **SD-Karte:** steht 2,5 mm über den Zero, 12 mm von der linken Wand. Von außen ist sie nicht erreichbar,
  Wechsel nur bei geöffnetem Gehäuse (Updates laufen per `git pull`).
- **PAM8302** steht jetzt hochkant neben den Verteilern hinter dem Lautsprecher (kurze Wege).

## Prüfung (`check()`)

Alle Teile liegen im Gehäuse, keine Überschneidung, die Durchbrüche D1–D3 sind frei, die OTG-Buchse passt durch D1.
Engstellen unter 2 mm zwischen Baugruppen: nur die Trennwand (1,0 mm zu Zero-Drähten, IP5328P, USB-A-Stecker;
1,5 mm zur LTE-Leiste).

## Schätzwerte (im Bild schraffiert bzw. mit Strich, in der Legende „≈“)

- Gateron unter dem Träger: MX-Norm (5 mm Gehäuse + 3,3 mm Beinchen), im Repo nicht gemessen.
- Drahtraum hinter Zero, Tasten, RJ45; Dupont-Knick an der LTE-Platine; u.FL-Kabelraum.
- Lautsprecher-Laschen (Breite 8, Gesamthöhe ≈ 46 vom Foto 19.12.).
- Stecker: Micro-USB, gerader USB-A, OTG-Buchse (Maße nicht gemessen); Seite der USB-A-Buchse und der Ladebuchse an der IP5328P.
- Höhe der Zero-Platine hinter dem Display (≈ 10 mm) und die SD-Seite.
- Lage des Zero oben hinter dem Display (hängt von der Drehrichtung der Anzeige ab).
- Länge der RJ45-Buchse auf der Platine.
