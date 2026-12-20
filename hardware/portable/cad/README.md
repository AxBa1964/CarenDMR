# DigiFunkPortable – Gehäuseentwurf 1 (0.2.1.393, PTT und Schrift 0.2.1.394)

**Nachfolger:** Entwurf 2 mit allen gemessenen Maßen und Haltern in [`entwurf2/`](entwurf2/README.md) (0.2.1.401).

Erster Entwurf vom 19.12.2026 zum Anschauen und für einen ersten Probedruck. Maße aus
`docs/portable/hardware/HARDWARE_PORTABLE.md`. Bauteile sind als farbige Quader dargestellt.

**Außenmaß 64 × 158 × 36 mm** (Breite × Länge × Dicke). Zum Vergleich: AnyTone AT-D878UV
61 × 129 × 39 mm. Die Dicke ergibt sich aus Display mit aufgestecktem Zero (25,5 mm) plus
IP5328P (5,7 mm) plus Wände. Mit flacher Verbindung Display–Zero und flachem Kühlkörper
ließe sie sich auf etwa 28 mm senken.

| Ansicht | Bild |
|---|---|
| vorn | ![vorn](vorschau_vorn.png) |
| schräg | ![schräg](vorschau_schraeg.png) |
| hinten | ![hinten](vorschau_hinten.png) |
| innen (Rückschale weg) | ![innen](vorschau_innen.png) |
| Explosion | ![Explosion](vorschau_explosion.png) |

Anordnung (Farben in den Bildern):

- vorne oben Display (blau), sichtbare Fläche ≈ 51 × 75 mm
- dahinter rechts der Zero 2 W (grün), dahinter die IP5328P (rot), USB-C rechts an der Seite,
  4 Löcher für die Lade-LEDs hinten
- hinter dem Display links Soundkarte und PAM8302 (grau, Maß geschätzt)
- unten hinten der Akku (gelb), davor links die LTE-Platine (dunkelblau, ohne Steckleiste,
  Höhe 8 mm geschätzt), rechts vorne der Lautsprecher (schwarz) hinter dem Lochgitter
- Mikrofon-Loch unten links vorn
- links die PTT als einzige Seitentaste: groß (36 × 9 mm, runde Enden, 5 Noppen), eigenes Teil in eigener
  Farbe, innen ein Kragen, der sie hält; dahinter der Mikroschalter (Wunsch Axel 19.12.)
- vorn zwischen Display und Lautsprecher „DK7EE“ in der Schreibschrift des DigiFunk (Pacifico), 0,6 mm
  eingelassen, zweite Farbe: `out/3mf/schale_vorne.3mf` (Schale + Schrift) oder `schale_vorne_schrift.stl`
- oben links Ein/Aus (KCD11), oben rechts Loch für eine SMA-Antennenbuchse (Option)
- zwei Schalen, Trennfuge 20 mm hinter der Front, 4 Schrauben M2,5 × 30 von hinten

Annahmen, die am Gerät zu prüfen sind:

- Geprüft: Die Steckleiste des Displays liegt hochkant rechts, Pin 1/2 oben (Axel 19.12.).
- Halter für Display, Platinen und Akku fehlen noch; erst Probedruck der Schalen, dann Halter.
- Lautsprecher wird eingeklebt, bis der Lochabstand der Laschen gemessen ist.

Erzeugen (braucht `cadquery`, für die Bilder zusätzlich `pyvista`):

```bash
cd hardware/portable/cad
python portable_gehaeuse.py --bilder
```

Ausgabe: `out/stl/` und `out/step/` mit `schale_vorne`, `schale_vorne_schrift`, `schale_hinten`, `ptt_taste`;
`out/3mf/schale_vorne.3mf` zweifarbig.
