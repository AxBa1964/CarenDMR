# DigiFunkPortable – Gehäuseentwurf 2 (0.2.1.401)

Entwurf vom 20.12.2026 mit allen gemessenen Maßen (`docs/portable/hardware/HARDWARE_PORTABLE.md`).
Entwurf 1 bleibt unverändert in `../` zum Vergleich. Bauteile als farbige Quader. Druck: Bambu Lab H2S.

**Außenmaß 64 × 165 × 42 mm** (Breite × Länge × Dicke). Entwurf 1 war 64 × 158 × 36 mm, hatte aber
die LTE-Platine mit 8 mm und die Soundkarte geschätzt. Mit den echten Maßen bestimmen zwei Stapel die Dicke:

- oben: Display + Zero bis zu den Lötkontakten 29 mm, dahinter 2 mm Luft für die Drähte, dann die IP5328P (5,7 mm)
- unten: Lautsprecher 15 mm vorn, dahinter Akku 12 mm auf den LTE-Bauteilen; LTE mit Dupont 22 mm ab Platinenunterseite

| Ansicht | Bild |
|---|---|
| vorn | ![vorn](vorschau_vorn.png) |
| schräg | ![schräg](vorschau_schraeg.png) |
| hinten | ![hinten](vorschau_hinten.png) |
| innen schräg (Rückschale weg) | ![innen](vorschau_innen.png) |
| innen von hinten (Rückschale weg) | ![innen gerade](vorschau_innen_gerade.png) |
| Explosion | ![Explosion](vorschau_explosion.png) |

## Anordnung (Farben in den Bildern)

- **oben vorn** Display (blau), dahinter rechts der Zero (grün), dahinter die IP5328P (rot).
  Ladebuchse rechts außen in Höhe der IP5328P-Mitte, 4 Löcher für die Lade-LEDs hinten.
  USB-A-Ausgang oben: 3 mm Überstand + Platz für einen **gewinkelten** USB-A-Stecker (11 mm bis zur Decke).
- **oben links** Ein/Aus (KCD11, schwarz), darunter die Soundkarte hochkant (grau, Stecker nach oben in die
  OTG-Buchse, dunkelgrau), gehalten von **zwei Ringen** an der linken Wand – die Trennfuge teilt jeden Ring
  in zwei Klammern, beim Zuschrauben wird die Karte eingeklemmt.
- die beiden **geraden Klinkenstecker** (grün Kopfhörer, pink Mikrofon) zeigen nach unten.
- **links** die PTT (orange) mit Mikroschalter dahinter, wie Entwurf 1.
- **unten vorn** Lautsprecher (schwarz) mit **2 Schraubdomen** für die Laschen (Lochmitten 37,1 mm auseinander,
  Dom 6,4 mm hoch = Oberkante Lasche, Loch Ø 1,7 für M2 selbstschneidend), darüber die beiden **Verteiler**
  (rot 5 V, dunkel GND) in Rahmen an der Front, Mikrofon unten links.
- **unten hinten** LTE-Platine (dunkelblau) auf **4 Stützen** an der Rückwand, Akku (gelb) liegt auf den
  LTE-Bauteilen, links ein Anschlag. Dupont-Stecker (gelb, klein) am oberen Ende der LTE-Platine.
- **unten links** PAM8302 (lila) in **zwei Nutschienen** an der linken Wand (von hinten einschieben),
  daneben durchsichtig grün der **Platz für GPS** (später, etwa 15 × 22 × 32 mm).
- **LTE-Klebeantenne** (ocker) innen an der Rückwand oben links, hinter der Soundkarte – weg von Display und Akku.
  Kabel 60 mm reicht bis zur LTE-Platine.
- vorn „DK7EE“ in Schreibschrift (zweite Farbe), zwei Schalen, 4 Schrauben M2,5 × 30 von hinten.

## Annahmen – bitte am Gerät prüfen

1. **Bauteilhöhe der LTE-Platine** (ohne Dupont): angenommen 7 mm. Ist sie höher, wird das Gerät dicker.
2. **Lage der 6-poligen Stiftleiste** an der LTE-Platine: angenommen an einer kurzen Seite, die nach oben zeigt
   (der Akku liegt 10 mm versetzt, damit die Dupont-Stecker frei sind).
3. **Befestigungslöcher der LTE-Platine** im Raster 58 × 23 mm (übliches Pi-HAT-Raster).
4. **USB-A-Buchse der IP5328P** an einer kurzen Seite (oben), Ladebuchse an der langen Seite rechts.
5. Der Zero sitzt 10 mm unter der Displayoberkante (wie Entwurf 1); Micro-USB-Buchsen zeigen nach links.

## Kleiner machen (Option, nicht umgesetzt)

- **Gewinkelte Klinkenstecker** (statt 35 mm etwa 15 mm) – dann passt die Soundkarte samt Steckern hinter das
  Display, der Platz unten links wird frei.
- LTE-Drähte an die Stiftleiste **löten statt Dupont** (Axel 20.12.: Dupont bleibt) – Stapel unten etwa 8 mm flacher.

## Erzeugen

```bash
cd hardware/portable/cad/entwurf2
python portable_gehaeuse2.py --bilder
```

Ausgabe: `out/stl/` und `out/step/` mit `schale_vorne`, `schale_vorne_schrift`, `schale_hinten`, `ptt_taste`;
`out/3mf/schale_vorne.3mf` zweifarbig (Schale + Schrift), `schale_hinten.3mf`, `ptt_taste.3mf`.
Ohne Bildschirm (Linux) die Bilder mit `xvfb-run -a python portable_gehaeuse2.py --bilder`.

## Drucken (Bambu Lab H2S)

- `schale_vorne.3mf` in Bambu Studio öffnen, bei „Als ein Objekt mit mehreren Teilen laden?“ **Ja**,
  Teil „schrift“ das zweite Filament zuweisen. Mit der Front nach unten drucken; Stützen nur im Displayfenster-Rand nötig, sonst keine.
- `schale_hinten.3mf` mit der Rückwand nach unten, ohne Stützen.
- `ptt_taste.3mf` flach, Noppen nach oben.
