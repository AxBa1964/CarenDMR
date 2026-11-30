"""CarenDMR-Box – Gehäuse für den Raspberry Pi 4B (CadQuery).

Vorderer Teil wie das Tastenfeld-Gehäuse (``hardware/keypad/cad/tastenfeld.py``):
gleiche Breite, gleiche Schräge, gleiche Tastenplatte und Blende. Das Podest
hinten ist tiefer und nimmt den Pi 4B, die USB-Soundkarte, den PAM8302 und den
Lautsprecher auf. Nach außen geht nur das USB-C-Stromkabel.

    python box_gehaeuse.py            → Dateien in ./out
    python box_gehaeuse.py --out DIR

Koordinaten wie im Tastenfeld-Modell: X = Breite, Y = Tiefe (vorne Y = 0),
Z = Höhe, Maße in mm.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import cadquery as cq

KEYPAD_CAD = Path(__file__).resolve().parents[2] / "keypad" / "cad"
sys.path.insert(0, str(KEYPAD_CAD))
import tastenfeld as tf  # noqa: E402  (gleiche Tastenplatte, Blende, Kappen)

_box = tf._box
_profile_solid = tf._profile_solid
_plate_to_world = tf._plate_to_world


@dataclass(frozen=True)
class BoxParams:
    # Raspberry Pi 4B – offizielle Maßzeichnung (datasheets.raspberrypi.com)
    pi_w: float = 85.0
    pi_d: float = 56.0
    pi_holes: tuple = ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5))
    pi_usbc_x: float = 11.2          # Mitte USB-C ab linker Kante (3,5 + 7,7)
    pi_board_t: float = 1.4
    pi_height: float = 23.0          # gemessen: Unterseite Platine bis Oberkante Lüfter
    standoff_h: float = 6.0          # Abstand Boden ↔ Platinenunterseite
    standoff_d: float = 7.0
    m25_insert_d: float = 3.6        # Einschmelzmutter M2,5
    m25_insert_depth: float = 5.0
    # Lage des Pi im Podest
    gap_sd: float = 12.0             # links: Platz zum Ziehen der SD-Karte
    gap_gpio: float = 18.0           # vorne: Platz für die Leitungen an der GPIO-Leiste
    gap_usbc: float = 28.5           # hinten: gerader USB-C-Stecker
    # USB-C-Durchführung (gemessen: Steckerhülle 12 × 6, Kabel Ø4)
    plug_w: float = 12.0
    plug_t: float = 6.0
    plug_clear: float = 0.6          # Spiel je Seite
    cable_d: float = 4.0
    clamp_hole: float = 3.8          # etwas kleiner als das Kabel → klemmt
    clamp_slit: float = 3.2          # Kabel wird von unten eingeschoben
    clamp_w: float = 40.0
    clamp_h: float = 18.0
    clamp_t: float = 3.0
    clamp_screw_dx: float = 13.0
    # Soundkarte (gemessen mit Klinkensteckern 80 × 26,6 × 12,5), geklemmt
    card_l: float = 80.0
    card_w: float = 26.6
    card_h: float = 12.5
    card_y: float = 90.0             # Mitte, unter dem hinteren Teil der Tastenplatte
    card_clear: float = 0.3          # Spiel je Seite in der Halterung
    cradle_len: float = 50.0
    cradle_wall: float = 1.8
    cradle_lip: float = 0.9          # Rastnase über der Oberkante der Karte
    # Lüftung
    fan_hole: float = 3.0
    fan_pitch: float = 5.0
    fan_nx: int = 9
    fan_ny: int = 7
    vent_w: float = 2.5
    vent_h: float = 14.0
    vent_n: int = 6
    # Schwanenhals 40 cm, M10×1, Muttern dabei
    goose_hole: float = 10.5
    goose_boss_d: float = 30.0
    goose_boss_h: float = 6.0        # unter dem Deckel, zusätzlich zur Deckelstärke
    goose_y: float = 20.0            # Abstand Mitte ↔ Podest-Innenraum (pod_inner y0); die
                                     # Auflagekante steht 3 mm vor, die Verstärkung (R 15) muss
                                     # dahinter bleiben (0.2.1.107, vorher 16 → Deckel ging nicht zu)
    # Lautsprecher (geklebt): Lochgitter wie beim Tastenfeld, um 90° gedreht
    speaker_x: float = 123.0
    speaker_y_from_back: float = 50.0

    def keypad(self) -> tf.Params:
        return replace(tf.Params(), pod_depth=self.pod_depth())

    def pod_depth(self) -> float:
        """Podest außen (ohne Rückwand), abgeleitet aus dem Pi und den Abständen."""
        return tf.Params().wall + self.gap_gpio + self.pi_d + self.gap_usbc

    # ---- Lage im Gehäuse (Weltkoordinaten)
    def pi_origin(self, p: tf.Params) -> tuple[float, float, float]:
        """Linke hintere Ecke der Platine (Kante mit USB-C) und Unterseite."""
        x0 = p.wall + self.gap_sd
        y_back = p.plate_y1 + p.wall + self.gap_gpio + self.pi_d
        return x0, y_back, p.base + self.standoff_h

    def pi_to_world(self, p: tf.Params, lx: float, ly: float) -> tuple[float, float]:
        """Pi-Koordinaten (Maßzeichnung: y = 0 an der USB-C-Kante) → Welt.

        Die USB-C-Kante zeigt nach hinten, die GPIO-Leiste nach vorne.
        """
        x0, y_back, _ = self.pi_origin(p)
        return x0 + lx, y_back - ly

    def usbc_center(self, p: tf.Params) -> tuple[float, float]:
        x, _ = self.pi_to_world(p, self.pi_usbc_x, 0)
        _, _, z = self.pi_origin(p)
        return x, z + self.pi_board_t + 1.6

    def clamp_screws(self, p: tf.Params) -> list[tuple[float, float]]:
        x, z = self.usbc_center(p)
        return [(x - self.clamp_screw_dx, z), (x + self.clamp_screw_dx, z)]

    def lid_screws(self, p: tf.Params) -> list[tuple[float, float]]:
        x0, x1, y0, _ = p.pod_inner()
        mid = (x0 + x1) / 2
        return p.lid_screws() + [(mid - 24, y0 + 6), (mid + 24, y0 + 6)]

    def goose_xy(self, p: tf.Params) -> tuple[float, float]:
        x0, x1, y0, _ = p.pod_inner()
        return (x0 + x1) / 2, y0 + self.goose_y

    def fan_xy(self, p: tf.Params) -> tuple[float, float]:
        return self.pi_to_world(p, self.pi_w / 2, self.pi_d / 2)

    def speaker_xy(self, p: tf.Params) -> tuple[float, float]:
        _, _, _, y1 = p.pod_inner()
        return self.speaker_x, y1 - self.speaker_y_from_back


# ---------------------------------------------------------------- Unterteil

def housing(b: BoxParams) -> cq.Workplane:
    p = b.keypad()
    w, d = p.width, p.depth
    y1 = p.plate_y1
    outer = _profile_solid(p, [(0, 0), (0, p.h_front), (y1, p.h_back), (y1, p.h_pod),
                               (d, p.h_pod), (d, 0)], 0, w)
    body = outer.cut(_box(p.wall + p.rim, w - p.wall - p.rim,
                          p.wall + p.rim, d - p.wall - p.rim, p.base, 200))
    # Podest-Vorderwand mit Auflage für den Deckel (unten offen für die Leitungen)
    z_low = p.h_back - p.plate_t - 6
    body = body.union(_box(p.wall, w - p.wall, y1 - p.rim, y1 + p.wall + p.rim, z_low, p.h_pod))
    # Dome für Einschmelzmuttern M3 (Tastenplatte, Deckel)
    for u, v in p.plate_screws():
        x, y = _plate_to_world(p, u, v)
        body = body.union(cq.Workplane("XY").circle(p.dome_d / 2).extrude(80).translate((x, y, p.base)))
    for x, y in b.lid_screws(p):
        body = body.union(cq.Workplane("XY").circle(p.dome_d / 2)
                          .extrude(p.h_pod - p.lid_t - p.base).translate((x, y, p.base)))
    # Sitz der schrägen Tastenplatte, darüber nichts stehen lassen
    seat_drop = p.plate_t / p.cos
    body = body.cut(_profile_solid(p, [(p.wall, p.top_z(p.wall) - seat_drop), (y1, p.h_back - seat_drop),
                                       (y1, 200), (p.wall, 200)], p.wall, w - p.wall))
    body = body.cut(_profile_solid(p, [(-1, p.top_z(-1)), (y1, p.h_back), (y1, 200), (-1, 200)], -1, w + 1))
    # Sitz des Podestdeckels
    x0, x1, py0, py1 = p.pod_inner()
    body = body.cut(_box(x0, x1, py0, py1, p.h_pod - p.lid_t, 200))
    for u, v in p.plate_screws():
        x, y = _plate_to_world(p, u, v)
        z = p.top_z(y) - seat_drop
        body = body.cut(cq.Workplane("XY").circle(p.insert_d / 2).extrude(p.insert_depth + 1)
                        .translate((x, y, z - p.insert_depth)))
    for x, y in b.lid_screws(p):
        z = p.h_pod - p.lid_t
        body = body.cut(cq.Workplane("XY").circle(p.insert_d / 2).extrude(p.insert_depth + 1)
                        .translate((x, y, z - p.insert_depth)))
    body = _pi_standoffs(b, p, body)
    body = _usbc_passage(b, p, body)
    body = _card_cradle(b, p, body)
    body = _vents(b, p, body)
    # Vertiefungen für TPU-Füße
    for x, y in ((12, 12), (w - 12, 12), (12, d - 12), (w - 12, d - 12)):
        body = body.cut(cq.Workplane("XY").circle(p.foot_d / 2 + 0.3).extrude(p.foot_recess)
                        .translate((x, y, 0)))
    return body


def _pi_standoffs(b: BoxParams, p: tf.Params, body: cq.Workplane) -> cq.Workplane:
    for lx, ly in b.pi_holes:
        x, y = b.pi_to_world(p, lx, ly)
        body = body.union(cq.Workplane("XY").circle(b.standoff_d / 2).extrude(b.standoff_h)
                          .translate((x, y, p.base)))
        body = body.cut(cq.Workplane("XY").circle(b.m25_insert_d / 2).extrude(b.m25_insert_depth + 1)
                        .translate((x, y, p.base + b.standoff_h - b.m25_insert_depth)))
    return body


def _usbc_passage(b: BoxParams, p: tf.Params, body: cq.Workplane) -> cq.Workplane:
    """Rechteckige Öffnung für den USB-C-Stecker, Klemmplatte außen mit 2 × M3."""
    d = p.depth
    x, z = b.usbc_center(p)
    ow, oh = b.plug_w + 2 * b.plug_clear, b.plug_t + 2 * b.plug_clear
    # Verstärkung innen für die Einschmelzmuttern
    for sx, sz in b.clamp_screws(p):
        body = body.union(_box(sx - 4.5, sx + 4.5, d - p.wall - 8, d - p.wall + 0.01, p.base, sz + 6))
        body = body.cut(cq.Workplane("XZ", origin=(sx, d + 0.01, sz)).circle(p.insert_d / 2)
                        .extrude(p.insert_depth + 0.01))
    body = body.cut(_box(x - ow / 2, x + ow / 2, d - p.wall - 9, d + 1, z - oh / 2, z + oh / 2))
    return body


def clamp_plate(b: BoxParams) -> cq.Workplane:
    """Klemmplatte für das USB-C-Kabel, flach liegend (Außenseite unten).

    Der Schlitz zeigt in Einbaulage nach unten: Kabel von unten in die
    Bohrung schieben, Platte mit 2 × M3 an die Rückwand schrauben.
    """
    p = b.keypad()
    plate = (cq.Workplane("XY").rect(b.clamp_w, b.clamp_h).extrude(b.clamp_t)
             .edges("|Z").fillet(2.0))
    plate = plate.cut(cq.Workplane("XY").circle(b.clamp_hole / 2).extrude(b.clamp_t + 2).translate((0, 0, -1)))
    plate = plate.cut(_box(-b.clamp_slit / 2, b.clamp_slit / 2, 0, b.clamp_h, -1, b.clamp_t + 1))
    for dx in (-b.clamp_screw_dx, b.clamp_screw_dx):
        plate = plate.cut(cq.Workplane("XY").circle(p.screw_clear / 2).extrude(b.clamp_t + 2)
                          .translate((dx, 0, -1)))
    return plate


def _card_cradle(b: BoxParams, p: tf.Params, body: cq.Workplane) -> cq.Workplane:
    """Zwei Seitenwände mit Rastnasen: Soundkarte von oben einklipsen."""
    cx = p.width / 2
    half = b.card_w / 2 + b.card_clear
    z_top = p.base + b.card_h
    x0, x1 = cx - b.cradle_len / 2, cx + b.cradle_len / 2
    for side in (-1, 1):
        yi = b.card_y + side * half                       # Innenfläche
        yo = yi + side * b.cradle_wall
        wall = _box(x0, x1, min(yi, yo), max(yi, yo), p.base - 0.01, z_top + 1.6)
        # Rastnase: Dreieck im Querschnitt, unten waagerecht (hält), oben schräg (führt)
        lip = (cq.Workplane("YZ", origin=(x0, 0, 0))
               .polyline([(yi, z_top + 0.1), (yi - side * b.cradle_lip, z_top + 0.1), (yi, z_top + 1.6)])
               .close().extrude(b.cradle_len))
        body = body.union(wall).union(lip)
    return body


def _vents(b: BoxParams, p: tf.Params, body: cq.Workplane) -> cq.Workplane:
    """Lüftungsschlitze in der linken Seitenwand und der Rückwand (Abluft).

    Die Wände sind unten wall + rim = 5,5 dick (Auflagekante); die Schlitze
    müssen durch die ganze Stärke gehen (bis 0.2.1.105 nur 3,5 → nicht offen).
    """
    _, _, py0, py1 = p.pod_inner()
    z0 = p.base + 8
    ys = [py0 + 30 + i * 8 for i in range(b.vent_n)]
    for y in ys:
        body = body.cut(_box(-1, p.wall + p.rim + 1, y - b.vent_w / 2, y + b.vent_w / 2, z0, z0 + b.vent_h))
    xs = [60 + i * 8 for i in range(b.vent_n)]
    for x in xs:
        body = body.cut(_box(x - b.vent_w / 2, x + b.vent_w / 2, p.depth - p.wall - p.rim - 1, p.depth + 1,
                             z0, z0 + b.vent_h))
    return body


# ---------------------------------------------------------------- Deckel

def lid(b: BoxParams) -> cq.Workplane:
    """Podestdeckel, Oberseite z = lid_t; Druck mit der Oberseite auf dem Druckbett."""
    p = b.keypad()
    x0, x1, y0, y1 = p.pod_inner()
    w, l = x1 - x0 - 2 * p.fit, y1 - y0 - 2 * p.fit
    part = cq.Workplane("XY").box(w, l, p.lid_t, centered=False).translate((x0 + p.fit, y0 + p.fit, 0))
    # Lochgitter Lautsprecher: Lochmaß wie beim Tastenfeld, um 90° gedreht
    sx, sy = b.speaker_xy(p)
    pts = [(sx + (j - (p.grille_ny - 1) / 2) * p.grille_pitch, sy + (i - (p.grille_nx - 1) / 2) * p.grille_pitch)
           for i in range(p.grille_nx) for j in range(p.grille_ny)]
    part = part.cut(cq.Workplane("XY").pushPoints(pts).circle(p.grille_hole / 2).extrude(p.lid_t + 2)
                    .translate((0, 0, -1)))
    # Lochgitter über dem Lüfter
    fx, fy = b.fan_xy(p)
    pts = [(fx + (i - (b.fan_nx - 1) / 2) * b.fan_pitch, fy + (j - (b.fan_ny - 1) / 2) * b.fan_pitch)
           for i in range(b.fan_nx) for j in range(b.fan_ny)]
    part = part.cut(cq.Workplane("XY").pushPoints(pts).circle(b.fan_hole / 2).extrude(p.lid_t + 2)
                    .translate((0, 0, -1)))
    # Schwanenhals: verstärkte Platte unter dem Deckel mit Rippen
    gx, gy = b.goose_xy(p)
    boss = cq.Workplane("XY").circle(b.goose_boss_d / 2).extrude(b.goose_boss_h).translate((gx, gy, -b.goose_boss_h))
    ribs = (_box(x0 + p.fit + 10, x1 - p.fit - 10, gy - 1.5, gy + 1.5, -4, 0)
            .union(_box(gx - 1.5, gx + 1.5, y0 + p.fit + 5, y1 - p.fit - 5, -4, 0)))
    # Rippen nicht durch Lochgitter und Lüftergitter führen
    ribs = ribs.cut(_box(fx - b.fan_nx * b.fan_pitch / 2, fx + b.fan_nx * b.fan_pitch / 2,
                         fy - b.fan_ny * b.fan_pitch / 2, fy + b.fan_ny * b.fan_pitch / 2, -10, 1))
    ribs = ribs.cut(_box(sx - 14, sx + 14, sy - 30, sy + 30, -10, 1))
    for x, y in b.lid_screws(p):
        ribs = ribs.cut(cq.Workplane("XY").circle(p.dome_d / 2 + 0.5).extrude(10).translate((x, y, -8)))
    part = part.union(boss).union(ribs)
    part = part.cut(cq.Workplane("XY").circle(b.goose_hole / 2).extrude(30).translate((gx, gy, -15)))
    for x, y in b.lid_screws(p):
        part = part.cut(cq.Workplane("XY").circle(p.screw_clear / 2).extrude(30).translate((x, y, -15)))
    # Oberseite auf z = 0 … lid_t lassen, damit der Deckel im Podest bündig sitzt
    return part


# ---------------------------------------------------------------- Export

def parts(b: BoxParams) -> dict[str, cq.Workplane]:
    """Neu zu druckende Teile. Tastenplatte und Blende werden vom Tastenfeld
    übernommen (gleiche Maße, Schalter bleiben eingebaut) und nur in der
    Baugruppe gezeigt."""
    return {
        "box_unterteil": housing(b),
        "box_deckel": lid(b),
        "box_kabelklemme": clamp_plate(b),
    }


def assembly(b: BoxParams, built: dict[str, cq.Workplane]) -> cq.Assembly:
    p = b.keypad()
    built = {**built, "tastenplatte": tf.key_plate(p), "blende": tf.bezel(p)}
    asm = cq.Assembly(name="carendmr_box")
    asm.add(built["box_unterteil"], name="unterteil", color=cq.Color(0.85, 0.88, 0.92))
    seat_drop = p.plate_t / p.cos
    slope = cq.Location((p.wall, p.wall, p.top_z(p.wall) - seat_drop), (1, 0, 0), p.angle)
    asm.add(built["tastenplatte"], name="tastenplatte", loc=slope, color=cq.Color(0.55, 0.65, 0.78))
    asm.add(built["blende"], name="blende", loc=slope * cq.Location((0, 0, p.plate_t)),
            color=cq.Color(0.15, 0.15, 0.15))
    asm.add(built["box_deckel"], name="deckel", loc=cq.Location((0, 0, p.h_pod - p.lid_t)),
            color=cq.Color(0.6, 0.7, 0.8))
    x, z = b.usbc_center(p)
    clamp = cq.Location((x, p.depth, z), (1, 0, 0), -90)
    asm.add(built["box_kabelklemme"], name="kabelklemme", loc=clamp, color=cq.Color(0.3, 0.3, 0.3))
    # Platzhalter (nicht drucken): Pi mit Lüfter, Soundkarte
    x0, y_back, z0 = b.pi_origin(p)
    asm.add(_box(x0, x0 + b.pi_w, y_back - b.pi_d, y_back, z0, z0 + b.pi_height),
            name="platzhalter_pi", color=cq.Color(0.2, 0.6, 0.2, 0.5))
    asm.add(_box(p.width / 2 - b.card_l / 2, p.width / 2 + b.card_l / 2, b.card_y - b.card_w / 2,
                 b.card_y + b.card_w / 2, p.base, p.base + b.card_h),
            name="platzhalter_soundkarte", color=cq.Color(0.3, 0.5, 0.9, 0.5))
    return asm


def export_all(out: Path, b: BoxParams | None = None) -> list[Path]:
    b = b or BoxParams()
    out = Path(out)
    for folder in (out / "step", out / "stl"):
        folder.mkdir(parents=True, exist_ok=True)
        for old in list(folder.glob("*.step")) + list(folder.glob("*.stl")):
            old.unlink()
    built = parts(b)
    written: list[Path] = []
    for name, part in built.items():
        written += tf._export(part, out / "step" / f"{name}.step", out / "stl" / f"{name}.stl")
    asm_path = out / "step" / "box_baugruppe.step"
    assembly(b, built).export(str(asm_path))
    written.append(asm_path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    for path in export_all(Path(args.out)):
        print(path)


if __name__ == "__main__":
    main()
