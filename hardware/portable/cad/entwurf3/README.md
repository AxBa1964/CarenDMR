# DigiFunkPortable – Entwurf 3: Klötzchenmodell (0.2.1.405)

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

## Prüfung (`check()`)

Alle Teile liegen im Gehäuse, keine Überschneidung. Engstellen unter 2 mm zwischen Baugruppen: nur die
Trennwand (1,0 mm zu Zero-Drähten, IP5328P, USB-A-Stecker, PAM8302; 1,5 mm zur LTE-Leiste).

## Schätzwerte (im Bild schraffiert bzw. mit Strich, in der Legende „≈“)

- Gateron unter dem Träger: MX-Norm (5 mm Gehäuse + 3,3 mm Beinchen), im Repo nicht gemessen.
- Drahtraum hinter Zero, Tasten, RJ45; Dupont-Knick an der LTE-Platine; u.FL-Kabelraum.
- Lautsprecher-Laschen (Breite 8, Gesamthöhe ≈ 46 vom Foto 19.12.).
- USB-A-Winkelstecker der IP5328P – auch die Seite der Buchse ist eine Annahme.
- Lage des Zero oben hinter dem Display (hängt von der Drehrichtung der Anzeige ab).
- Länge der RJ45-Buchse auf der Platine.
