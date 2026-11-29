"""CarenDMR-Tastenfeld – parametrisches CAD-Modell (CadQuery).

Erzeugt STEP (für CAD-Programme) und STL (für den Drucker) aller Teile:

    python tastenfeld.py            → Dateien in ./out
    python tastenfeld.py --out DIR

Alle Maße in mm. Die Parameter stehen gesammelt in ``Params``; nach dem
Nachmessen von Lautsprecher und Vibrationsmodul hier anpassen.

Koordinaten: X = Breite (links → rechts), Y = Tiefe (vorne → hinten),
Z = Höhe. Caren sitzt vorne (Y = 0).
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq


@dataclass(frozen=True)
class Params:
    # Gehäuse
    wall: float = 2.5
    base: float = 2.5
    rim: float = 3.0                 # Auflagekante für Platte und Deckel
    width: float = 145.0             # außen
    h_front: float = 20.0            # Oberkante Tastenplatte vorne
    angle: float = 7.0               # Neigung der Tastenplatte
    plate_len: float = 112.0         # Tastenplatte entlang der Schräge
    plate_t: float = 1.5             # Plattenstärke (Gateron-Klipse brauchen 1,5)
    pod_depth: float = 45.0          # Podest Tiefe (außen, ohne Rückwand)
    h_pod: float = 52.0              # Podest Höhe
    lid_t: float = 2.5               # Podestdeckel
    fit: float = 0.2                 # Spiel je Seite für Einlegeteile
    # Tasten
    unit: float = 19.05
    cut: float = 14.0                # Ausschnitt; Probestreifen 27.11.2026: 14,0 passt
    cap: float = 18.0
    row_first: float = 17.0          # erste Reihe: Abstand Mitte ↔ Hinterkante Platte
    ptt_width: float = 57.15
    ptt_switch_gap: float = 38.0
    # Schrauben / Einschmelzmuttern M3
    insert_d: float = 4.0
    insert_depth: float = 6.0
    dome_d: float = 7.5
    screw_clear: float = 3.4
    # Kabel
    cable_d: float = 6.0
    # Lautsprecher (vorläufig, laut Händler ca. 70 × 30 × 15)
    grille_hole: float = 2.0
    grille_pitch: float = 4.0
    grille_nx: int = 13
    grille_ny: int = 5
    # Blende über den Tasten (0.2.1.104). Gemessen 29.11.2026: Oberkante
    # Plättchen 14 über der Tastenplatte, Kappe 7, Plättchen 2 → Kappen-
    # Unterkante 5 über der Platte; Blende 1 höher, damit die Schalter verdeckt sind.
    bezel_h: float = 6.0
    bezel_clear: float = 0.8         # Spiel je Seite zwischen Kappe und Öffnung
    bezel_corner: float = 2.0        # Eckradius der Öffnungen (≤ 2,7, sonst streift die Kappenecke)
    bezel_chamfer: float = 0.8       # Fase an den oberen Kanten
    bezel_head_d: float = 6.2        # Senkung für M3-Zylinderkopf (Ø5,5)
    bezel_head_depth: float = 3.2    # Kopfhöhe 3,0 + 0,2
    # Füße
    foot_d: float = 12.0
    foot_h: float = 3.0
    foot_recess: float = 1.0

    # abgeleitete Größen
    @property
    def tan(self) -> float:
        return math.tan(math.radians(self.angle))

    @property
    def cos(self) -> float:
        return math.cos(math.radians(self.angle))

    @property
    def plate_y1(self) -> float:          # Plattenende hinten (Projektion)
        return self.wall + self.plate_len * self.cos

    @property
    def h_back(self) -> float:            # Oberkante Platte hinten
        return self.top_z(self.plate_y1)

    @property
    def depth(self) -> float:             # außen
        return self.plate_y1 + self.pod_depth + self.wall

    @property
    def plate_w(self) -> float:
        return self.width - 2 * self.wall

    def top_z(self, y: float) -> float:
        """Oberkante der Tastenplatte bei Tiefe y."""
        return self.h_front + y * self.tan

    # Tastenpositionen in Plattenkoordinaten (u = quer, v = entlang Schräge ab Vorderkante)
    def key_columns(self) -> list[float]:
        u = self.unit
        cols = [0, u, 2.5 * u, 3.5 * u, 5 * u]
        off = (self.plate_w - (cols[-1] + self.cap)) / 2 + self.cap / 2
        return [off + c for c in cols]

    def key_rows(self) -> list[float]:
        u = self.unit
        back = [self.row_first + i * 1.25 * u for i in range(4)]
        return [self.plate_len - d for d in back]       # v ab Vorderkante

    def keys(self) -> list[tuple[str, float, float, str]]:
        c, r = self.key_columns(), self.key_rows()
        return [
            ("favorit_1", c[0], r[0], "braille1"), ("favorit_2", c[1], r[0], "braille2"),
            ("favorit_3", c[2], r[0], "braille3"), ("favorit_4", c[3], r[0], "braille4"),
            ("beenden", c[4], r[0], "mulde"),
            ("tg_zurueck", c[0], r[1], "links"), ("tg_vor", c[1], r[1], "rechts"),
            ("leiser", c[2], r[1], "minus"), ("lauter", c[3], r[1], "plus"),
            ("verbinden", c[0], r[2], "noppe"), ("trennen", c[3], r[2], "kreuz"),
        ]

    def bezel_openings(self) -> list[tuple[str, float, float, float, float]]:
        """Öffnungen der Blende je Tastengruppe: (Name, u0, u1, v0, v1)."""
        c, r = self.key_columns(), self.key_rows()
        e = self.cap / 2 + self.bezel_clear
        groups = [("favorit_1_2", 0, 1, 0), ("favorit_3_4", 2, 3, 0), ("beenden", 4, 4, 0),
                  ("tg", 0, 1, 1), ("lautstaerke", 2, 3, 1),
                  ("verbinden", 0, 0, 2), ("trennen", 3, 3, 2)]
        result = [(name, c[a] - e, c[b] + e, r[row] - e, r[row] + e) for name, a, b, row in groups]
        mid, half = self.plate_w / 2, self.ptt_width / 2 + self.bezel_clear
        result.append(("ptt", mid - half, mid + half, r[3] - e, r[3] + e))
        return result

    def ptt_switches(self) -> list[tuple[float, float]]:
        v = self.key_rows()[3]
        mid = self.plate_w / 2
        g = self.ptt_switch_gap / 2
        return [(mid - g, v), (mid + g, v)]

    def plate_screws(self) -> list[tuple[float, float]]:
        """Schraubenlöcher in Plattenkoordinaten (u, v)."""
        return [(6.0, 6.0), (self.plate_w - 6.0, 6.0),
                (6.0, self.plate_len - 5.0), (self.plate_w - 6.0, self.plate_len - 5.0)]

    def pod_inner(self) -> tuple[float, float, float, float]:
        """Innenraum des Podests (x0, x1, y0, y1)."""
        return (self.wall, self.width - self.wall,
                self.plate_y1 + self.wall, self.depth - self.wall)

    def lid_screws(self) -> list[tuple[float, float]]:
        x0, x1, y0, y1 = self.pod_inner()
        return [(x0 + 5, y0 + 5), (x1 - 5, y0 + 5), (x0 + 5, y1 - 5), (x1 - 5, y1 - 5)]

    def pico_xy(self) -> tuple[float, float]:
        """Mitte der USB-Kante des Pico (hinten links)."""
        return (self.wall + 14.0 + 10.5, self.depth - self.wall - 1.0)


# ---------------------------------------------------------------- Unterteil

def _profile_solid(p: Params, pts: list[tuple[float, float]], x0: float, x1: float) -> cq.Workplane:
    """Polygon in der YZ-Ebene, von x0 bis x1 extrudiert."""
    return (cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close().extrude(x1 - x0))


def _box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def _plate_to_world(p: Params, u: float, v: float) -> tuple[float, float]:
    return (p.wall + u, p.wall + v * p.cos)


def housing(p: Params) -> cq.Workplane:
    w, d = p.width, p.depth
    y1 = p.plate_y1
    outer = _profile_solid(p, [(0, 0), (0, p.h_front), (y1, p.h_back), (y1, p.h_pod),
                               (d, p.h_pod), (d, 0)], 0, w)
    body = outer.cut(_box(p.wall + p.rim, w - p.wall - p.rim,
                          p.wall + p.rim, d - p.wall - p.rim, p.base, 200))
    # Podest-Vorderwand mit Auflage für den Deckel (unten offen für Kabel)
    z_low = p.h_back - p.plate_t - 6
    body = body.union(_box(p.wall, w - p.wall, y1 - p.rim, y1 + p.wall + p.rim, z_low, p.h_pod))
    # Dome für Einschmelzmuttern
    for u, v in p.plate_screws():
        x, y = _plate_to_world(p, u, v)
        body = body.union(cq.Workplane("XY").circle(p.dome_d / 2).extrude(80).translate((x, y, p.base)))
    for x, y in p.lid_screws():
        body = body.union(cq.Workplane("XY").circle(p.dome_d / 2).extrude(80).translate((x, y, p.base)))
    # Sitz der schrägen Tastenplatte
    seat_drop = p.plate_t / p.cos
    seat = _profile_solid(p, [(p.wall, p.top_z(p.wall) - seat_drop), (y1, p.h_back - seat_drop),
                              (y1, 200), (p.wall, 200)], p.wall, w - p.wall)
    body = body.cut(seat)
    # über der Platte nichts stehen lassen (Dome, Wand)
    body = body.cut(_profile_solid(p, [(-1, p.top_z(-1)), (y1, p.h_back), (y1, 200), (-1, 200)], -1, w + 1))
    # Sitz des Podestdeckels
    x0, x1, py0, py1 = p.pod_inner()
    body = body.cut(_box(x0, x1, py0, py1, p.h_pod - p.lid_t, 200))
    # Löcher für Einschmelzmuttern
    for u, v in p.plate_screws():
        x, y = _plate_to_world(p, u, v)
        z = p.top_z(y) - seat_drop
        body = body.cut(cq.Workplane("XY").circle(p.insert_d / 2).extrude(p.insert_depth + 1)
                        .translate((x, y, z - p.insert_depth)))
    for x, y in p.lid_screws():
        z = p.h_pod - p.lid_t
        body = body.cut(cq.Workplane("XY").circle(p.insert_d / 2).extrude(p.insert_depth + 1)
                        .translate((x, y, z - p.insert_depth)))
    # Kabelausgang hinten
    cx, _ = p.pico_xy()
    body = body.cut(cq.Workplane("XZ", origin=(cx, d + 1, p.base + 8)).circle(p.cable_d / 2).extrude(p.wall + 2))
    # Zugentlastung: zwei Pfosten für einen Kabelbinder
    for dx in (-7, 7):
        body = body.union(_box(cx + dx - 2, cx + dx + 2, d - p.wall - 14, d - p.wall - 10, p.base, p.base + 10))
    # Vertiefungen für TPU-Füße
    for x, y in ((12, 12), (w - 12, 12), (12, d - 12), (w - 12, d - 12)):
        body = body.cut(cq.Workplane("XY").circle(p.foot_d / 2 + 0.3).extrude(p.foot_recess)
                        .translate((x, y, 0)))
    return body


# ---------------------------------------------------------------- Tastenplatte

def key_plate(p: Params, cut: float | None = None) -> cq.Workplane:
    """Flach liegend (Oberseite +Z), u = X, v = Y."""
    cut = p.cut if cut is None else cut
    w = p.plate_w - 2 * p.fit
    l = p.plate_len - 2 * p.fit
    plate = cq.Workplane("XY").box(w, l, p.plate_t, centered=False).translate((p.fit, p.fit, 0))
    holes = [(u, v) for _, u, v, _ in p.keys()] + p.ptt_switches()
    for u, v in holes:
        plate = plate.cut(_box(u - cut / 2, u + cut / 2, v - cut / 2, v + cut / 2, -1, p.plate_t + 1))
    for u, v in p.plate_screws():
        plate = plate.cut(cq.Workplane("XY").circle(p.screw_clear / 2).extrude(p.plate_t + 2)
                          .translate((u, v, -1)))
    # Orientierungsnoppe vorne Mitte
    nub = cq.Workplane("XY").sphere(1.6).translate((p.plate_w / 2, 4.5, p.plate_t))
    plate = plate.union(nub.intersect(_box(-1, 300, -1, 300, p.plate_t, 10)))
    return plate


# ---------------------------------------------------------------- Blende

NUB_R = 1.6                # Orientierungsnoppe (wie bisher auf der Tastenplatte)
NUB_V = 4.5


def bezel(p: Params) -> cq.Workplane:
    """Blende, liegt auf der Tastenplatte und verdeckt die Schalter.

    Flach liegend wie ``key_plate`` (u = X, v = Y, Unterseite z = 0 auf der
    Oberseite der Tastenplatte). Öffnungen je Tastengruppe; die Kappen tauchen
    beim Drücken hinein. Druck mit der flachen Unterseite auf dem Druckbett,
    ohne Stützen.
    """
    w = p.plate_w - 2 * p.fit
    l = p.plate_len - 2 * p.fit
    h = p.bezel_h
    body = (cq.Workplane("XY").box(w, l, h, centered=False).translate((p.fit, p.fit, 0))
            .edges("|Z").fillet(1.0))
    for _, u0, u1, v0, v1 in p.bezel_openings():
        hole = (cq.Workplane("XY").rect(u1 - u0, v1 - v0).extrude(h + 2)
                .edges("|Z").fillet(p.bezel_corner)
                .translate(((u0 + u1) / 2, (v0 + v1) / 2, -1)))
        body = body.cut(hole)
    body = body.faces(">Z").edges().chamfer(p.bezel_chamfer)
    # Schrauben M3 mit Senkung für den Zylinderkopf
    for u, v in p.plate_screws():
        body = body.cut(cq.Workplane("XY").circle(p.screw_clear / 2).extrude(h + 2).translate((u, v, -1)))
        body = body.cut(cq.Workplane("XY").circle(p.bezel_head_d / 2).extrude(p.bezel_head_depth + 1)
                        .translate((u, v, h - p.bezel_head_depth)))
    # Platz für die alte Noppe der Tastenplatte, neue Noppe oben auf der Blende
    body = body.cut(cq.Workplane("XY").sphere(NUB_R + 0.4).translate((p.plate_w / 2, NUB_V, 0)))
    nub = cq.Workplane("XY").sphere(NUB_R).translate((p.plate_w / 2, NUB_V, h))
    body = body.union(nub.intersect(_box(-1, 300, -1, 300, h, h + 5)))
    return body


def bezel_screw_length(p: Params) -> float:
    """Mindest-Gewindelänge bis in die Einschmelzmutter + 4 mm Eingriff."""
    return (p.bezel_h - p.bezel_head_depth) + p.plate_t + 4.0


# ---------------------------------------------------------------- Podestdeckel

def lid(p: Params) -> cq.Workplane:
    x0, x1, y0, y1 = p.pod_inner()
    w, l = x1 - x0 - 2 * p.fit, y1 - y0 - 2 * p.fit
    part = cq.Workplane("XY").box(w, l, p.lid_t, centered=False).translate((x0 + p.fit, y0 + p.fit, 0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    pts = [(cx + (i - (p.grille_nx - 1) / 2) * p.grille_pitch, cy + (j - (p.grille_ny - 1) / 2) * p.grille_pitch)
           for i in range(p.grille_nx) for j in range(p.grille_ny)]
    part = part.cut(cq.Workplane("XY").pushPoints(pts).circle(p.grille_hole / 2).extrude(p.lid_t + 2)
                    .translate((0, 0, -1)))
    for x, y in p.lid_screws():
        part = part.cut(cq.Workplane("XY").circle(p.screw_clear / 2).extrude(p.lid_t + 2).translate((x, y, -1)))
    return part


# ---------------------------------------------------------------- Tastenkappen

CAP_H = 7.0
CAP_TOP = 14.5
STEM_D, STEM_DEPTH = 5.5, 4.0
CROSS_L, CROSS_W = 4.15, 1.35       # MX-Kreuz mit Druckspiel


def _stem(x: float, y: float, z_top: float) -> tuple[cq.Workplane, cq.Workplane]:
    stem = cq.Workplane("XY").circle(STEM_D / 2).extrude(STEM_DEPTH).translate((x, y, z_top - STEM_DEPTH))
    cross = (cq.Workplane("XY").rect(CROSS_L, CROSS_W).extrude(STEM_DEPTH + 1)
             .union(cq.Workplane("XY").rect(CROSS_W, CROSS_L).extrude(STEM_DEPTH + 1))
             .translate((x, y, z_top - STEM_DEPTH - 1)))
    return stem, cross


def _shell(w_bottom: float, d_bottom: float, w_top: float, d_top: float, h: float, wall: float = 1.4) -> cq.Workplane:
    outer = (cq.Workplane("XY").rect(w_bottom, d_bottom).workplane(offset=h).rect(w_top, d_top).loft())
    inner = (cq.Workplane("XY").workplane(offset=-0.01).rect(w_bottom - 2 * wall, d_bottom - 2 * wall)
             .workplane(offset=h - 1.4).rect(w_top - 2 * wall, d_top - 2 * wall).loft())
    return outer.cut(inner)


def _dot(x: float, y: float, z: float, base_d: float = 1.5, h: float = 0.5) -> cq.Workplane:
    r = base_d / 2
    radius = (r * r + h * h) / (2 * h)
    sphere = cq.Workplane("XY").sphere(radius).translate((x, y, z + h - radius))
    return sphere.intersect(_box(x - 2, x + 2, y - 2, y + 2, z, z + 2))


# Braille: Punkte 1–3 links oben→unten, 4–6 rechts
BRAILLE = {"#": (3, 4, 5, 6), "1": (1,), "2": (1, 2), "3": (1, 4), "4": (1, 4, 5)}


def _braille(text: str, z: float, dot: float = 2.5, cell: float = 6.0) -> cq.Workplane:
    total = (len(text) - 1) * cell + dot
    result = None
    for i, ch in enumerate(text):
        x0 = -total / 2 + i * cell
        for n in BRAILLE[ch]:
            col = 0 if n <= 3 else 1
            row = (n - 1) % 3
            d = _dot(x0 + col * dot, dot - row * dot, z)
            result = d if result is None else result.union(d)
    return result


def keycap() -> cq.Workplane:
    """Kappe mit flacher Oberseite, ohne Zeichen.

    Druck auf dem Kopf (Oberseite auf dem Druckbett): Stößel und Wände wachsen
    nach oben, es sind keine Stützen nötig. Die Kennzeichnung kommt als
    aufgeklebtes Plättchen dazu (``label_plate``).
    """
    cap = _shell(18.0, 18.0, CAP_TOP, CAP_TOP, CAP_H)
    stem, cross = _stem(0, 0, CAP_H - 1.4)
    return cap.union(stem).cut(cross)


def ptt_cap(p: Params) -> cq.Workplane:
    """Breite PTT-Kappe für zwei Schalter, oben flach (Druck auf dem Kopf)."""
    cap = _shell(p.ptt_width, 18.0, p.ptt_width - 3.5, CAP_TOP, CAP_H)
    for dx in (-p.ptt_switch_gap / 2, p.ptt_switch_gap / 2):
        stem, cross = _stem(dx, 0, CAP_H - 1.4)
        cap = cap.union(stem).cut(cross)
    return cap


# ---------------------------------------------------------------- Kennzeichnungs-Plättchen

LABEL_SIZE = 14.3          # etwas kleiner als die Kappenoberseite (14,5)
LABEL_T = 1.2              # Grundplatte
LABEL_T_DISH = 2.0         # „Beenden“: dicker wegen der Mulde
RELIEF = 0.8               # Höhe der Symbole


def _label_base(thickness: float) -> cq.Workplane:
    return (cq.Workplane("XY").rect(LABEL_SIZE, LABEL_SIZE).extrude(thickness)
            .edges("|Z").fillet(1.0))


def label_plate(symbol: str) -> tuple[cq.Workplane, cq.Workplane]:
    """Plättchen als (Grundplatte, Zeichen) – zwei Teile für zwei Farben.

    Gedruckt flach mit dem Zeichen nach oben, ohne Stützen. Grundplatte z. B.
    schwarz, Zeichen weiß. Braille nach Standardmaß (Punkt Ø1,5, 0,5 hoch,
    Abstand 2,5, Zellenabstand 6,0).
    """
    z = LABEL_T
    if symbol == "mulde":
        base = _label_base(LABEL_T_DISH)
        insert_z = 0.6
        pocket = cq.Workplane("XY").circle(5.0).extrude(LABEL_T_DISH).translate((0, 0, insert_z))
        base = base.cut(pocket)
        sign = cq.Workplane("XY").circle(5.0).extrude(LABEL_T_DISH - insert_z).translate((0, 0, insert_z))
        sign = sign.cut(cq.Workplane("XY").sphere(12).translate((0, 0, LABEL_T_DISH + 12 - 1.0)))
        return base, sign
    base = _label_base(LABEL_T)
    if symbol.startswith("braille"):
        sign = _braille("#" + symbol[-1], z)
    elif symbol == "links":
        sign = cq.Workplane("XY").polyline([(-4, 0), (3, 4), (3, -4)]).close().extrude(RELIEF).translate((0, 0, z))
    elif symbol == "rechts":
        sign = cq.Workplane("XY").polyline([(4, 0), (-3, 4), (-3, -4)]).close().extrude(RELIEF).translate((0, 0, z))
    elif symbol == "minus":
        sign = _box(-4.5, 4.5, -1, 1, z, z + RELIEF)
    elif symbol == "plus":
        sign = _box(-4.5, 4.5, -1, 1, z, z + RELIEF).union(_box(-1, 1, -4.5, 4.5, z, z + RELIEF))
    elif symbol == "noppe":
        # Kugelkappe: Ø ca. 4, 1,2 hoch
        sign = cq.Workplane("XY").sphere(2.3).translate((0, 0, z - 1.1)).intersect(_box(-3, 3, -3, 3, z, z + 3))
    elif symbol == "kreuz":
        bar = _box(-5, 5, -0.9, 0.9, z, z + RELIEF)
        sign = bar.rotate((0, 0, 0), (0, 0, 1), 45).union(bar.rotate((0, 0, 0), (0, 0, 1), -45))
    else:
        raise ValueError(f"Unbekanntes Symbol: {symbol}")
    return base, sign


PTT_RIB_LEN, PTT_RIB_W = 40.0, 2.4


def ptt_label(p: Params) -> tuple[cq.Workplane, cq.Workplane]:
    """Langes Plättchen für die PTT-Kappe mit erhabener Längsrippe in der Mitte."""
    w = p.ptt_width - 3.5 - (CAP_TOP - LABEL_SIZE)        # wie Kappenoberseite, etwas kleiner
    base = (cq.Workplane("XY").rect(w, LABEL_SIZE).extrude(LABEL_T).edges("|Z").fillet(1.0))
    rib = (cq.Workplane("XY").rect(PTT_RIB_LEN, PTT_RIB_W).extrude(RELIEF)
           .edges("|Z").fillet(PTT_RIB_W / 2 - 0.01).translate((0, 0, LABEL_T)))
    return base, rib


def labels(p: Params) -> dict[str, tuple[cq.Workplane, cq.Workplane]]:
    result = {name: label_plate(symbol) for name, _, _, symbol in p.keys()}
    result["ptt"] = ptt_label(p)
    return result


def labels_sheet(p: Params, pitch: float = 20.0, columns: int = 4) -> tuple[cq.Workplane, cq.Workplane]:
    """Alle Plättchen nebeneinander für einen Druckauftrag."""
    base_all = sign_all = None
    items = list(labels(p).items())
    small = [item for item in items if item[0] != "ptt"]
    rows = (len(small) + columns - 1) // columns
    placed = [(item, (i % columns) * pitch, -(i // columns) * pitch) for i, item in enumerate(small)]
    placed += [(item, (columns - 1) * pitch / 2, -rows * pitch) for item in items if item[0] == "ptt"]
    for (_, (base, sign)), dx, dy in placed:
        b, s = base.translate((dx, dy, 0)), sign.translate((dx, dy, 0))
        base_all = b if base_all is None else base_all.union(b)
        sign_all = s if sign_all is None else sign_all.union(s)
    return base_all, sign_all


# ---------------------------------------------------------------- Kleinteile

TEST_CUTS = (13.8, 13.9, 14.0, 14.1, 14.2)


def test_strip(p: Params) -> cq.Workplane:
    """Probestreifen: Ausschnitte 13,8 … 14,2; Kerben am Rand zählen 1 … 5."""
    pitch = 20.0
    strip = _box(0, pitch * len(TEST_CUTS), 0, 24, 0, p.plate_t)
    for i, c in enumerate(TEST_CUTS):
        x = pitch / 2 + i * pitch
        strip = strip.cut(_box(x - c / 2, x + c / 2, 12 - c / 2, 12 + c / 2, -1, p.plate_t + 1))
        for n in range(i + 1):
            nx = x - (i * 1.6) / 2 + n * 1.6
            strip = strip.cut(_box(nx - 0.4, nx + 0.4, -1, 1.5, -1, p.plate_t + 1))
    return strip


def foot(p: Params) -> cq.Workplane:
    return cq.Workplane("XY").circle(p.foot_d / 2).extrude(p.foot_h)


# ---------------------------------------------------------------- Export

def parts(p: Params) -> dict[str, cq.Workplane]:
    return {
        "unterteil": housing(p),
        "tastenplatte": key_plate(p),
        "blende": bezel(p),
        "podestdeckel": lid(p),
        "kappe": keycap(),
        "kappe_ptt": ptt_cap(p),
        "probestreifen_ausschnitt": test_strip(p),
        "fuss_tpu": foot(p),
    }


def assembly(p: Params, built: dict[str, cq.Workplane]) -> cq.Assembly:
    asm = cq.Assembly(name="carendmr_tastenfeld")
    asm.add(built["unterteil"], name="unterteil", color=cq.Color(0.85, 0.88, 0.92))
    # Tastenplatte auf die Schräge setzen
    seat_drop = p.plate_t / p.cos
    slope = cq.Location((p.wall, p.wall, p.top_z(p.wall) - seat_drop), (1, 0, 0), p.angle)
    asm.add(built["tastenplatte"], name="tastenplatte", loc=slope, color=cq.Color(0.55, 0.65, 0.78))
    asm.add(built["blende"], name="blende", loc=slope * cq.Location((0, 0, p.plate_t)),
            color=cq.Color(0.15, 0.15, 0.15))
    asm.add(built["podestdeckel"], name="podestdeckel",
            loc=cq.Location((0, 0, p.h_pod - p.lid_t)), color=cq.Color(0.6, 0.7, 0.8))
    plates = labels(p)
    for name, u, v, _ in p.keys():
        cap_loc = slope * cq.Location((u, v, p.plate_t + 5.0))
        asm.add(built["kappe"], name=f"kappe_{name}", loc=cap_loc, color=cq.Color(0.95, 0.95, 0.95))
        base, sign = plates[name]
        top = cap_loc * cq.Location((0, 0, CAP_H))
        asm.add(base, name=f"plaettchen_{name}_basis", loc=top, color=cq.Color(0.1, 0.1, 0.1))
        asm.add(sign, name=f"plaettchen_{name}_zeichen", loc=top, color=cq.Color(1, 1, 1))
    ptt_loc = slope * cq.Location((p.plate_w / 2, p.key_rows()[3], p.plate_t + 5.0))
    asm.add(built["kappe_ptt"], name="kappe_ptt", loc=ptt_loc, color=cq.Color(1.0, 0.85, 0.6))
    base, sign = plates["ptt"]
    top = ptt_loc * cq.Location((0, 0, CAP_H))
    asm.add(base, name="plaettchen_ptt_basis", loc=top, color=cq.Color(0.1, 0.1, 0.1))
    asm.add(sign, name="plaettchen_ptt_zeichen", loc=top, color=cq.Color(1, 1, 1))
    return asm


def _mesh(part: cq.Workplane, tolerance: float = 0.02) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Dreiecksnetz mit zusammengeführten Eckpunkten (für 3MF)."""
    vertices: list[tuple[float, float, float]] = []
    index: dict[tuple[float, float, float], int] = {}
    triangles: list[tuple[int, int, int]] = []
    for solid in part.solids().vals():
        points, faces = solid.tessellate(tolerance, 0.2)
        remap = []
        for point in points:
            key = (round(point.x, 4), round(point.y, 4), round(point.z, 4))
            if key not in index:
                index[key] = len(vertices)
                vertices.append(key)
            remap.append(index[key])
        for a, b, c in faces:
            tri = (remap[a], remap[b], remap[c])
            if len(set(tri)) == 3:
                triangles.append(tri)
    return vertices, triangles


def write_3mf(path: Path, name: str, parts_: list[tuple[str, cq.Workplane, str]]) -> Path:
    """Ein Objekt aus mehreren Teilen (je Teil eine Farbe) als 3MF.

    ``parts_``: (Teilname, Körper, Anzeigefarbe #RRGGBB). Slicer laden das als
    ein Objekt mit mehreren Teilen; die Filamente weist man im Slicer zu.
    """
    import zipfile
    from xml.sax.saxutils import escape

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<model unit="millimeter" xml:lang="de-DE" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
             '<resources>', '<basematerials id="1">']
    for _, _, colour in parts_:
        lines.append(f'<base name="{colour}" displaycolor="{colour}FF"/>')
    lines.append('</basematerials>')
    for i, (part_name, body, _) in enumerate(parts_):
        vertices, triangles = _mesh(body)
        lines.append(f'<object id="{i + 2}" type="model" name="{escape(part_name)}" pid="1" pindex="{i}"><mesh><vertices>')
        lines += [f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in vertices]
        lines.append('</vertices><triangles>')
        lines += [f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in triangles]
        lines.append('</triangles></mesh></object>')
    group = len(parts_) + 2
    lines.append(f'<object id="{group}" type="model" name="{escape(name)}"><components>')
    lines += [f'<component objectid="{i + 2}"/>' for i in range(len(parts_))]
    lines += ['</components></object>', '</resources>',
              f'<build><item objectid="{group}"/></build>', '</model>']
    content_types = ('<?xml version="1.0" encoding="UTF-8"?>'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    path = Path(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("3D/3dmodel.model", "\n".join(lines))
    return path


def _export(part: cq.Workplane, step: Path | None, stl: Path | None) -> list[Path]:
    written = []
    if step is not None:
        cq.exporters.export(part, str(step))
        written.append(step)
    if stl is not None:
        cq.exporters.export(part, str(stl), tolerance=0.05, angularTolerance=0.2)
        written.append(stl)
    return written


def export_all(out: Path, p: Params | None = None) -> list[Path]:
    p = p or Params()
    out = Path(out)
    dirs = [out / "step", out / "stl", out / "step" / "plaettchen", out / "stl" / "plaettchen", out / "3mf"]
    for folder in dirs:
        folder.mkdir(parents=True, exist_ok=True)
        # alte, nicht mehr erzeugte Dateien entfernen
        for old in list(folder.glob("*.step")) + list(folder.glob("*.stl")) + list(folder.glob("*.3mf")):
            old.unlink()
    built = parts(p)
    written: list[Path] = []
    for name, part in built.items():
        written += _export(part, out / "step" / f"{name}.step", out / "stl" / f"{name}.stl")
    for name, (base, sign) in labels(p).items():
        stem = f"plaettchen_{name}"
        written += _export(base, None, out / "stl" / "plaettchen" / f"{stem}_basis.stl")
        written += _export(sign, None, out / "stl" / "plaettchen" / f"{stem}_zeichen.stl")
        label_asm = cq.Assembly(name=stem)
        label_asm.add(base, name="basis", color=cq.Color(0.1, 0.1, 0.1))
        label_asm.add(sign, name="zeichen", color=cq.Color(1, 1, 1))
        step = out / "step" / "plaettchen" / f"{stem}.step"
        label_asm.export(str(step))
        written.append(step)
        written.append(write_3mf(out / "3mf" / f"{stem}.3mf", stem,
                                 [("basis", base, "#1A1A1A"), ("zeichen", sign, "#FFFFFF")]))
    base_all, sign_all = labels_sheet(p)
    written += _export(base_all, None, out / "stl" / "plaettchen_alle_basis.stl")
    written += _export(sign_all, None, out / "stl" / "plaettchen_alle_zeichen.stl")
    written.append(write_3mf(out / "3mf" / "plaettchen_alle.3mf", "plaettchen_alle",
                             [("basis", base_all, "#1A1A1A"), ("zeichen", sign_all, "#FFFFFF")]))
    asm_path = out / "step" / "baugruppe.step"
    assembly(p, built).export(str(asm_path))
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
