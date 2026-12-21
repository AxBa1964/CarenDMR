# DigiFunkPortable – Gehäuseentwurf 2 (0.2.1.401, stützfrei 0.2.1.402, druckfertig gedreht 0.2.1.403)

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
  OTG-Buchse, dunkelgrau). Sie liegt auf der Rückwand in einer **Rinne** (Klemmsitz, 0,1 mm Luft je Seite);
  zwei **45°-Keile** an der linken Wand der Vorderschale drücken sie beim Zuschrauben nach hinten.
- die beiden **geraden Klinkenstecker** (grün Kopfhörer, pink Mikrofon) zeigen nach unten.
- **links** die PTT (orange) mit Mikroschalter dahinter, wie Entwurf 1.
- **unten vorn** Lautsprecher (schwarz) mit **2 Schraubdomen** für die Laschen (Lochmitten 37,1 mm auseinander,
  Dom 6,4 mm hoch = Oberkante Lasche, Loch Ø 1,7 für M2 selbstschneidend), darüber die beiden **Verteiler**
  (rot 5 V, dunkel GND) in Rahmen an der Front, Mikrofon unten links.
- **unten hinten** LTE-Platine (dunkelblau) auf **4 Stützen** an der Rückwand, Akku (gelb) liegt auf den
  LTE-Bauteilen, links ein Anschlag. Dupont-Stecker (gelb, klein) am oberen Ende der LTE-Platine.
- **unten links** PAM8302 (lila) in **zwei Nutschienen** an der linken Wand (von hinten einschieben),
  daneben durchsichtig grün der **Platz für GPS** (später, etwa 15 × 22 × 32 mm).
- **LTE-Klebeantenne** (ocker) innen an der **linken Seitenwand oben** (hinter der PTT bis unter Ein/Aus) – weg von
  Display und Akku. Die Rückwand oben links braucht seit 0.2.1.402 die Soundkarten-Rinne. Kabel 60 mm reicht zur LTE-Platine.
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

## Drucken (Bambu Lab H2S) – ohne Stützen

Seit 0.2.1.402 ohne Stützen druckbar (Axel 20.12.: Bambu Studio meldete an der Rückschale 6 Überhänge –
das waren die 4 flachen Decken der Schraubensenkungen und die 2 frei schwebenden Soundkarten-Ringe):

- Außenkanten an Front und Rückwand **gefast** (45°) statt gerundet – liegt sauber auf der Platte.
- Schraubensenkungen mit **45°-Kegel** als Decke.
- Schraubdome unten bis zur Front, oben (über dem Display) mit **45°-Kegel** darunter.
- Soundkarte: Rinne auf der Rückwand statt Ringe, vorn 45°-Keile.
- Übrig bleiben nur kurze **Brücken** (Ladebuchse 9,5 mm, Ein/Aus 14,8 mm, PTT-Schlitz) – die druckt der H2S ohne Stützen.
- In Bambu Studio „Stützen aktivieren“ **aus** lassen. Kommt trotzdem eine Meldung: Bild schicken.


Seit 0.2.1.403 liegen STL und 3MF **schon richtig auf der Platte** (vorher standen sie hochkant, Bambu Studio
meldete „schwebende Regionen“). Nicht drehen, kein „Auf Fläche legen“ nötig. Die STEP-Dateien bleiben in
Gerätelage (für CAD).

- `schale_vorne.3mf` in Bambu Studio öffnen, bei „Als ein Objekt mit mehreren Teilen laden?“ **Ja**,
  Teil „schrift“ das zweite Filament zuweisen. Liegt mit der Front (Schrift) auf der Platte.
- `schale_hinten.3mf` liegt mit der Rückwand auf der Platte.
- `ptt_taste.3mf` liegt mit dem Kragen auf der Platte, Noppen oben.
- Schraubdome oben: 45°-Schräge zur Seitenwand statt Kegel (die Kegelspitze schwebte).
- Seit 0.2.1.404 sind alle Netze geschlossen (vorher meldete Bambu Studio offene und nicht-mannigfaltige Kanten).
