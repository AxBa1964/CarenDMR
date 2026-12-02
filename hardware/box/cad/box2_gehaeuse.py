"""CarenDMR-Box, Neuentwurf (0.2.1.109): Unterteil und Deckel.

Vorne das Tastenteil wie beim Tastenfeld (145 breit, vorne 20 hoch, 7° Schräge,
vorhandene Tastenplatte 140 × 112 und Blende). Hinten das Podest, 45 hoch,
Pi 4B in der hinteren linken Ecke mit allen Anschlüssen außen (Lage und
Öffnungen wie die geprüfte Schablone ``box2.py``).

- Wände 3 mm (Tastenteil 2,5, weil die Tastenplatte 140 breit ist und außen
  145 bleibt), an den Pi-Anschlüssen 2 mm.
- Auflage für Tastenplatte und Deckel als schmale Leiste, unten 45° angeschrägt.
- Podest-Vorderwand unten offen: Pi mit gesteckten Kabeln von vorne einschieben.
  Keine Säulen im Schiebeweg; Deckelschrauben in hängenden Haltern.
- Rechts im Podest: Lautsprecher (geklebt, unter dem Lochgitter), darunter Platz
  für MAX98357A und Vibrationsmodul.
- Schwanenhals vorne Mitte im Deckel, verstärkt.

    python box2_gehaeuse.py   → out/stl/box2_unterteil.stl, box2_deckel.stl (+ STEP, Baugruppe)
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "keypad" / "cad"))
import box2  # noqa: E402
import tastenfeld as tf  # noqa: E402

_box = box2._box


@dataclass(frozen=True)
class Box2HousingParams:
    wall: float = 3.0                # Podest
    wall_front: float = 2.5          # Tastenteil (Tastenplatte 140 in 145 außen)
    base: float = 2.5
    h_pod: float = 45.0
    lid_t: float = 2.5
    ledge: float = 3.0               # Breite der Auflageleiste
    fit: float = 0.2
    pi_front_gap: float = 35.0       # Podest-Vorderwand innen ↔ Pi-Vorderkante (GPIO, Mutter Schwanenhals)
    opening_top: float = 30.0        # Einschiebeöffnung: Boden bis hier (Pi mit Lüfter 23 + Luft)
    opening_x: tuple = (13.0, 132.0)
    opening_r: float = 5.0
    # Deckelschrauben M3 in hängenden Haltern
    boss: float = 8.0
    boss_h: float = 6.0             # Eckhalter: Spitze über den Pi-Taschen (0.2.1.110)
    boss_h_beam: float = 5.0         # Halter an der Vorderwand über der Öffnung
    # Lautsprecher 70 × 30 × 15 (geklebt), rechts im Podest
    spk_l: float = 70.0
    spk_w: float = 30.0
    spk_h: float = 15.0
    spk_y_from_front: float = 12.0
    # Lüftung
    vent_w: float = 2.5
    vent_h: float = 14.0
    fan_lx: float = 26.0             # Lüftermitte, Zeichnungskoordinaten (nach Foto geschätzt)
    fan_ly: float = 27.0
    fan_hole: float = 3.0
    fan_pitch: float = 5.0
    fan_nx: int = 9
    fan_ny: int = 8
    # Schwanenhals
    goose_hole: float = 10.5
    goose_boss_d: float = 30.0
    goose_boss_h: float = 6.0
    goose_gap: float = 2.0           # Abstand Verstärkung ↔ Auflageleiste
    # Mutter M10×1 (geliefert: SW 14, 5 hoch) von unten eingelassen; Schwanenhals
    # hat oben einen Anschlag – Gewinde belegt nur Deckel über der Mutter + Mutter
    nut_sw: float = 14.0
    nut_h: float = 5.0
    nut_clear: float = 0.3           # Spiel auf die Schlüsselweite
    nut_depth_extra: float = 0.5
    # Mikrofonhalter statt Schwanenhals (0.2.1.183), Maße passend zu
    # hardware/mikrofon/cad/mikrofonhalter.py (ArmParams: foot_screw_x/y, Fuß 32 × 24)
    mic_screw_fwd: float = 12.0      # Fußschrauben: so weit vor der Fußmitte (zur Vorderseite)
    mic_screw_side: float = 7.0      # und ± so weit seitlich
    mic_foot_fwd: float = 16.0       # Fuß reicht 16 nach vorne/hinten, 12 zur Seite
    mic_foot_side: float = 12.0
    mic_open_x: float = 13.0         # Durchführung für 6 Dupont-Stecker samt Kabel
    mic_open_y: float = 11.0
    mic_insert_d: float = 4.0        # Einschmelzmutter M3, Loch Ø4,0, von unten
    mic_insert_len: float = 6.0       # wie die übrigen M3-Einschmelzmuttern der Box (Ø4, 6 tief)
    mic_pad_h: float = 5.0           # Verstärkung unter dem Deckel (+ 2,5 Deckel = 7,5)
    mic_pad_margin: float = 3.0
    mic_foot_back: float = 3.0       # Fuß hinter der Schwanenhals-Mitte (Wand um die Einschmelzmuttern)


class Layout:
    """Alle abgeleiteten Maße an einer Stelle."""

    def __init__(self, h: Box2HousingParams | None = None):
        self.h = h or Box2HousingParams()
        self.kp = tf.Params()                                   # Tastenteil unverändert
        self.pi = replace(box2.Box2Params(), floor_t=self.h.base)
        h, kp, pi = self.h, self.kp, self.pi
        self.width = kp.width                                   # 145
        self.y1 = kp.plate_y1                                   # Ende Tastenplatte
        self.pod_in_y0 = self.y1 + h.wall                       # Innenfläche Podest-Vorderwand
        self.pi_front = self.pod_in_y0 + h.pi_front_gap
        self.depth = self.pi_front + pi.pi_d + pi.back_gap + pi.wall_thin
        self.pi_dy = self.depth - pi.outer_d                   # Schablone → Gehäuse
        self.pod_x0, self.pod_x1 = h.wall, self.width - h.wall
        self.pod_y1 = self.depth - h.wall
        self.lid_z = h.h_pod - h.lid_t                          # Unterseite Deckel = Oberkante Leisten

    # Tastenplatte
    def plate_under(self, y: float) -> float:
        return self.kp.top_z(y) - self.kp.plate_t / self.kp.cos

    # Pi
    def pi_world(self, lx: float, ly: float) -> tuple[float, float]:
        x, y = self.pi.to_world(lx, ly)
        return x, y + self.pi_dy

    def lid_screws(self) -> list[tuple[float, float]]:
        h = self.h
        c = h.boss / 2
        x0, x1, y0, y1 = self.pod_x0, self.pod_x1, self.pod_in_y0, self.pod_y1
        mid = self.width / 2
        return [(x0 + c, y0 + c), (x1 - c, y0 + c), (x0 + c, y1 - c), (x1 - c, y1 - c),
                (mid - 24, y0 + c), (mid + 24, y0 + c)]

    def goose_xy(self) -> tuple[float, float]:
        h = self.h
        return self.width / 2, self.pod_in_y0 + h.ledge + h.goose_gap + h.goose_boss_d / 2

    def fan_xy(self) -> tuple[float, float]:
        return self.pi_world(self.h.fan_lx, self.h.fan_ly)

    def speaker_box(self) -> tuple[float, float, float, float, float, float]:
        h = self.h
        x1 = self.pod_x1 - h.ledge - 1
        y0 = self.pod_in_y0 + h.spk_y_from_front
        return (x1 - h.spk_w, x1, y0, y0 + h.spk_l, self.lid_z - h.spk_h, self.lid_z)


# ---------------------------------------------------------------- Hilfen

def _loft_tri(p_a: list, p_b: list) -> cq.Workplane:
    """Körper zwischen zwei Dreiecken (je drei Punkte, parallel verschoben)."""
    wa = cq.Wire.makePolygon([cq.Vector(*p) for p in p_a], close=True)
    wb = cq.Wire.makePolygon([cq.Vector(*p) for p in p_b], close=True)
    return cq.Workplane("XY").add(cq.Solid.makeLoft([wa, wb], True))


def _ledge_x(x_wall: float, inward: float, ya: float, yb: float, za: float, zb: float, w: float):
    """Leiste an einer Wand parallel zu Y; Oberkante za (bei ya) … zb (bei yb), unten 45°."""
    xi = x_wall + inward * w
    return _loft_tri([(x_wall, ya, za), (xi, ya, za), (x_wall, ya, za - w)],
                     [(x_wall, yb, zb), (xi, yb, zb), (x_wall, yb, zb - w)])


def _ledge_y(y_wall: float, inward: float, xa: float, xb: float, z: float, w: float):
    """Leiste an einer Wand parallel zu X, waagerecht, unten 45°."""
    yi = y_wall + inward * w
    return _loft_tri([(xa, y_wall, z), (xa, yi, z), (xa, y_wall, z - w)],
                     [(xb, y_wall, z), (xb, yi, z), (xb, y_wall, z - w)])


def _hanging_boss(x: float, y: float, s: float, top: float, h: float,
                  anchor: tuple[float, float]) -> cq.Workplane:
    """Quadratischer Halter s × s, Oberkante top, Höhe h, darunter 45° zur Wand.

    ``anchor`` = Richtung zur tragenden Wand (dx, dy je −1/0/+1); bei einer Ecke
    beide gesetzt.
    """
    block = _box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, top - h, top)
    ax, ay = anchor
    # Unterseite: Pyramidenstumpf von s × s auf eine schmale Kante an der Wand
    bot = top - h
    tip_w = 0.6
    x0, x1 = (x - s / 2, x + s / 2)
    y0, y1 = (y - s / 2, y + s / 2)
    if ax:
        x0n = x1 - tip_w if ax > 0 else x0
        x1n = x0n + tip_w
    else:
        x0n, x1n = x0, x1
    if ay:
        y0n = y1 - tip_w if ay > 0 else y0
        y1n = y0n + tip_w
    else:
        y0n, y1n = y0, y1
    drop = s - tip_w
    w_top = cq.Wire.makePolygon([cq.Vector(x0, y0, bot), cq.Vector(x1, y0, bot),
                                 cq.Vector(x1, y1, bot), cq.Vector(x0, y1, bot)], close=True)
    w_bot = cq.Wire.makePolygon([cq.Vector(x0n, y0n, bot - drop), cq.Vector(x1n, y0n, bot - drop),
                                 cq.Vector(x1n, y1n, bot - drop), cq.Vector(x0n, y1n, bot - drop)], close=True)
    cone = cq.Workplane("XY").add(cq.Solid.makeLoft([w_bot, w_top], True))
    return block.union(cone)


def _below_plate(L: "Layout", solid: cq.Workplane, x0: float, x1: float) -> cq.Workplane:
    """Teil oberhalb der (schrägen) Unterseite der Tastenplatte abschneiden."""
    kp = L.kp
    ya, yb = -1.0, L.y1 - 0.5
    above = tf._profile_solid(kp, [(ya, L.plate_under(ya)), (yb, L.plate_under(yb)), (yb, 200), (ya, 200)], x0, x1)
    return solid.cut(above)


# ---------------------------------------------------------------- Unterteil

def housing(L: Layout | None = None) -> cq.Workplane:
    L = L or Layout()
    h, kp = L.h, L.kp
    w, d, y1 = L.width, L.depth, L.y1
    wf = h.wall_front
    # Außenform: Keil vorne, Podest hinten
    outer = tf._profile_solid(kp, [(0, 0), (0, kp.h_front), (y1, kp.h_back), (y1, h.h_pod),
                                   (d, h.h_pod), (d, 0)], 0, w)
    body = outer
    # Innenraum Tastenteil (Wand 2,5) und Podest (Wand 3)
    body = body.cut(_box(wf, w - wf, wf, y1 + 0.01, h.base, 200))
    body = body.cut(_box(h.wall, w - h.wall, y1 + h.wall, d - h.wall, h.base, 200))
    # Podest-Vorderwand y1 … y1 + 3 bleibt stehen (oben), unten Einschiebeöffnung
    ox0, ox1 = h.opening_x
    # Öffnung mit gerundeten oberen Ecken: Rechteck nach unten verlängert (dort
    # liegen die unteren Rundungen), dann auf z ≥ Boden begrenzt
    z_lo = h.base - 2 * h.opening_r
    opening = (cq.Workplane("XZ", origin=(0, y1 + h.wall + 1, 0))
               .center((ox0 + ox1) / 2, (z_lo + h.opening_top) / 2)
               .rect(ox1 - ox0, h.opening_top - z_lo).extrude(h.wall + 2)
               .edges("|Y").fillet(h.opening_r))
    opening = opening.intersect(_box(ox0 - 1, ox1 + 1, y1 - 2, y1 + h.wall + 2, h.base, h.opening_top + 1))
    body = body.cut(opening)
    # Auflageleisten Tastenplatte (links, rechts, vorne)
    za, zb = L.plate_under(wf), L.plate_under(y1)
    body = body.union(_ledge_x(wf, +1, wf, y1, za, zb, h.ledge))
    body = body.union(_ledge_x(w - wf, -1, wf, y1, za, zb, h.ledge))
    zf = L.plate_under(wf + h.ledge)
    body = body.union(_below_plate(L, _ledge_y(wf, +1, wf, w - wf, zf, h.ledge), wf - 1, w - wf + 1))
    # Auflageleisten Deckel (rundum im Podest)
    zl = L.lid_z
    body = body.union(_ledge_x(h.wall, +1, y1 + h.wall, d - h.wall, zl, zl, h.ledge))
    body = body.union(_ledge_x(w - h.wall, -1, y1 + h.wall, d - h.wall, zl, zl, h.ledge))
    body = body.union(_ledge_y(y1 + h.wall, +1, h.wall, w - h.wall, zl, h.ledge))
    body = body.union(_ledge_y(d - h.wall, -1, h.wall, w - h.wall, zl, h.ledge))
    # Dome für die Tastenplatte (wie bisher, an den Seiten), oben bündig mit dem Plattensitz
    seat_drop = kp.plate_t / kp.cos
    for u, v in kp.plate_screws():
        x, y = tf._plate_to_world(kp, u, v)
        top = kp.top_z(y) - seat_drop
        dome = cq.Workplane("XY").circle(kp.dome_d / 2).extrude(top + 1 - h.base).translate((x, y, h.base))
        body = body.union(_below_plate(L, dome, x - kp.dome_d, x + kp.dome_d))
    for u, v in kp.plate_screws():
        x, y = tf._plate_to_world(kp, u, v)
        z = kp.top_z(y) - seat_drop
        body = body.cut(cq.Workplane("XY").circle(kp.insert_d / 2).extrude(kp.insert_depth + 1)
                        .translate((x, y, z - kp.insert_depth)))
    # Deckelhalter (hängend) mit Einschmelzmuttern
    anchors = [(-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (0, -1)]
    for (x, y), anchor in zip(L.lid_screws(), anchors):
        # Halter an der Podest-Vorderwand: Spitze der Schräge nicht unter die
        # Oberkante der Einschiebeöffnung (sonst „schwebt“ sie, 0.2.1.110)
        bh = h.boss_h if anchor[0] else h.boss_h_beam
        body = body.union(_hanging_boss(x, y, h.boss, zl, bh, anchor))
        body = body.cut(cq.Workplane("XY").circle(kp.insert_d / 2).extrude(kp.insert_depth + 1)
                        .translate((x, y, zl - kp.insert_depth)))
    # Pi: Wände an den Anschlüssen auf 2 mm (Taschen innen), Säulen, Öffnungen
    pi = L.pi
    pocket_y0 = L.pi_front - 2
    # Taschen nur so hoch wie nötig: darüber trägt die volle Wand die Eckhalter (0.2.1.110)
    pocket_top = pi.top_z + pi.usb_h + pi.side_open_extra_top + 1.0
    body = body.cut(_box(pi.wall_thin, h.wall + 0.01, pocket_y0, d - pi.wall_thin, h.base, pocket_top))
    body = body.cut(_box(pi.wall_thin, pi.x0 + pi.pi_w + 4, d - h.wall - 0.01, d - pi.wall_thin,
                         h.base, pocket_top))
    # Oberkante der Taschen 45° angeschrägt (kein waagerechter Überhang)
    t = h.wall - pi.wall_thin
    body = body.cut(_loft_tri([(pi.wall_thin, pocket_y0, pocket_top), (h.wall + 0.01, pocket_y0, pocket_top),
                               (h.wall + 0.01, pocket_y0, pocket_top + t)],
                              [(pi.wall_thin, d - pi.wall_thin, pocket_top), (h.wall + 0.01, d - pi.wall_thin, pocket_top),
                               (h.wall + 0.01, d - pi.wall_thin, pocket_top + t)]))
    xb1 = pi.x0 + pi.pi_w + 4
    body = body.cut(_loft_tri([(pi.wall_thin, d - pi.wall_thin, pocket_top), (pi.wall_thin, d - h.wall - 0.01, pocket_top),
                               (pi.wall_thin, d - h.wall - 0.01, pocket_top + t)],
                              [(xb1, d - pi.wall_thin, pocket_top), (xb1, d - h.wall - 0.01, pocket_top),
                               (xb1, d - h.wall - 0.01, pocket_top + t)]))
    body = box2.pi_mount(body, pi, L.pi_dy)
    # Lüftung: rechte Wand (unter dem Lautsprecher) und Rückwand rechts der Pi-Anschlüsse
    z0 = h.base + 6
    for i in range(7):
        y = L.pod_in_y0 + 18 + i * 8
        body = body.cut(_box(w - h.wall - 1, w + 1, y - h.vent_w / 2, y + h.vent_w / 2, z0, z0 + h.vent_h))
    xs0 = pi.x0 + pi.pi_w + 10
    for i in range(5):
        x = xs0 + i * 8
        body = body.cut(_box(x - h.vent_w / 2, x + h.vent_w / 2, d - h.wall - 1, d + 1, z0, z0 + h.vent_h))
    # Vertiefungen für TPU-Füße
    for x, y in ((12, 12), (w - 12, 12), (12, d - 12), (w - 12, d - 12)):
        body = body.cut(cq.Workplane("XY").circle(kp.foot_d / 2 + 0.3).extrude(kp.foot_recess)
                        .translate((x, y, 0)))
    return body


# ---------------------------------------------------------------- Deckel

def mic_foot_xy(L: Layout) -> tuple[float, float]:
    """Fußmitte des Mikrofonhalters: bisherige Schwanenhals-Mitte, etwas nach hinten."""
    gx, gy = L.goose_xy()
    return gx, gy + L.h.mic_foot_back


def mic_screws(L: Layout) -> list[tuple[float, float]]:
    """Fußschrauben; „vorne" (zu den Tasten) ist −y im Gehäuse."""
    h = L.h
    mx, my = mic_foot_xy(L)
    return [(mx - h.mic_screw_side, my - h.mic_screw_fwd), (mx + h.mic_screw_side, my - h.mic_screw_fwd)]


def lid(L: Layout | None = None, mount: str = "schwanenhals") -> cq.Workplane:
    """Deckel, Unterseite z = 0, Oberseite z = lid_t; Druck mit der Oberseite auf dem Bett.

    mount = "schwanenhals" (bisher) oder "mikrofonhalter" (0.2.1.183): statt Ring,
    Bohrung und Mutter-Tasche eine Verstärkung mit Durchführung für die Stecker
    und zwei Einschmelzmuttern M3 für den Fuß des Mikrofonhalters."""
    L = L or Layout()
    h, kp = L.h, L.kp
    x0, x1 = L.pod_x0 + h.fit, L.pod_x1 - h.fit
    y0, y1 = L.pod_in_y0 + h.fit, L.pod_y1 - h.fit
    part = _box(x0, x1, y0, y1, 0, h.lid_t)
    # Lautsprecher-Lochgitter (Lochmaß wie Tastenfeld: 13 × 5, Ø2, Abstand 4), längs
    sx0, sx1, sy0, sy1, _, _ = L.speaker_box()
    sx, sy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
    pts = [(sx + (j - (kp.grille_ny - 1) / 2) * kp.grille_pitch, sy + (i - (kp.grille_nx - 1) / 2) * kp.grille_pitch)
           for i in range(kp.grille_nx) for j in range(kp.grille_ny)]
    part = part.cut(cq.Workplane("XY").pushPoints(pts).circle(kp.grille_hole / 2).extrude(h.lid_t + 2)
                    .translate((0, 0, -1)))
    # Lochgitter über dem Lüfter
    fx, fy = L.fan_xy()
    pts = [(fx + (i - (h.fan_nx - 1) / 2) * h.fan_pitch, fy + (j - (h.fan_ny - 1) / 2) * h.fan_pitch)
           for i in range(h.fan_nx) for j in range(h.fan_ny)]
    part = part.cut(cq.Workplane("XY").pushPoints(pts).circle(h.fan_hole / 2).extrude(h.lid_t + 2)
                    .translate((0, 0, -1)))
    # Schwanenhals: Verstärkung unten mit Kreuzrippen (innerhalb der Auflageleisten)
    gx, gy = L.goose_xy()
    if mount == "mikrofonhalter":
        mx, my = mic_foot_xy(L)     # Rippen bleiben an der alten Mitte (gx, gy)
        m = h.mic_pad_margin
        # vorne nicht über die Auflageleiste (Abstand wie beim Schwanenhals-Ring)
        pad_y0 = max(my - h.mic_foot_fwd - m, L.pod_in_y0 + h.ledge + h.goose_gap)
        boss = _box(mx - h.mic_foot_side - m, mx + h.mic_foot_side + m,
                    pad_y0, my + h.mic_foot_fwd + m, -h.mic_pad_h, 0)
    else:
        boss = cq.Workplane("XY").circle(h.goose_boss_d / 2).extrude(h.goose_boss_h).translate((gx, gy, -h.goose_boss_h))
    inner = (L.pod_x0 + h.ledge + 1, L.pod_x1 - h.ledge - 1, L.pod_in_y0 + h.ledge + 1, L.pod_y1 - h.ledge - 1)
    ribs = (_box(inner[0], inner[1], gy - 1.5, gy + 1.5, -4, 0)
            .union(_box(gx - 1.5, gx + 1.5, inner[2], inner[3], -4, 0)))
    gw = h.fan_nx * h.fan_pitch / 2 + 2
    gh = h.fan_ny * h.fan_pitch / 2 + 2
    ribs = ribs.cut(_box(fx - gw, fx + gw, fy - gh, fy + gh, -10, 1))
    ribs = ribs.cut(_box(sx0 - 2, sx1 + 2, sy0 - 2, sy1 + 2, -10, 1))
    for x, y in L.lid_screws():
        ribs = ribs.cut(_box(x - h.boss / 2 - 1, x + h.boss / 2 + 1, y - h.boss / 2 - 1, y + h.boss / 2 + 1, -10, 1))
    part = part.union(boss).union(ribs)
    if mount == "mikrofonhalter":
        part = part.cut(_box(mx - h.mic_open_x / 2, mx + h.mic_open_x / 2,
                             my - h.mic_open_y / 2, my + h.mic_open_y / 2, -20, 20))
        for x, y in mic_screws(L):
            part = part.cut(cq.Workplane("XY").circle(kp.screw_clear / 2).extrude(30).translate((x, y, -15)))
            part = part.cut(cq.Workplane("XY").circle(h.mic_insert_d / 2).extrude(h.mic_insert_len + 1)
                            .translate((x, y, -h.mic_pad_h - 1)))
    else:
        part = part.cut(cq.Workplane("XY").circle(h.goose_hole / 2).extrude(30).translate((gx, gy, -15)))
        # Sechskant-Tasche für die Mutter, von unten (0.2.1.111)
        corner_d = (h.nut_sw + h.nut_clear) / math.cos(math.radians(30))
        depth = h.nut_h + h.nut_depth_extra
        part = part.cut(cq.Workplane("XY").polygon(6, corner_d).extrude(depth + 1)
                        .translate((gx, gy, -h.goose_boss_h - 1)))
    for x, y in L.lid_screws():
        part = part.cut(cq.Workplane("XY").circle(kp.screw_clear / 2).extrude(30).translate((x, y, -15)))
    return part


# ---------------------------------------------------------------- Platzhalter und Export

def placeholders(L: Layout) -> dict[str, cq.Workplane]:
    """Nicht drucken: zeigen Pi, Lautsprecher, Tastenplatte und Blende in Einbaulage."""
    pi = L.pi
    x0, y0 = pi.x0, L.pi_front
    board = _box(x0, x0 + pi.pi_w, y0, y0 + pi.pi_d, pi.board_z, pi.top_z)
    fx, fy = L.fan_xy()
    cooler = _box(x0 + 22, x0 + 80, y0 + 6, y0 + 50, pi.top_z, pi.board_z + 23.0)
    conns = None
    for c in box2.connectors(pi).values():
        c = c.translate((0, L.pi_dy, 0))
        conns = c if conns is None else conns.union(c)
    sx0, sx1, sy0, sy1, sz0, sz1 = L.speaker_box()
    kp = L.kp
    seat_drop = kp.plate_t / kp.cos
    slope = cq.Location((kp.wall, kp.wall, kp.top_z(kp.wall) - seat_drop), (1, 0, 0), kp.angle)
    plate = tf.key_plate(kp).val().moved(slope)
    bezel = tf.bezel(kp).val().moved(slope * cq.Location((0, 0, kp.plate_t)))
    return {
        "pi": board.union(cooler).union(conns),
        "lautsprecher": _box(sx0, sx1, sy0, sy1, sz0, sz1),
        "tastenplatte": cq.Workplane("XY").add(plate),
        "blende": cq.Workplane("XY").add(bezel),
    }


def parts(L: Layout | None = None) -> dict[str, cq.Workplane]:
    L = L or Layout()
    return {"box2_unterteil": housing(L), "box2_deckel": lid(L),
            "box2_deckel_mikrofonhalter": lid(L, "mikrofonhalter")}


def export_all(out: Path, L: Layout | None = None) -> list[Path]:
    L = L or Layout()
    out = Path(out)
    (out / "stl").mkdir(parents=True, exist_ok=True)
    (out / "step").mkdir(parents=True, exist_ok=True)
    built = parts(L)
    written = []
    for name, part in built.items():
        stl, step = out / "stl" / f"{name}.stl", out / "step" / f"{name}.step"
        cq.exporters.export(part, str(stl), tolerance=0.05, angularTolerance=0.2)
        cq.exporters.export(part, str(step))
        written += [stl, step]
    asm = cq.Assembly(name="carendmr_box2")
    asm.add(built["box2_unterteil"], name="unterteil", color=cq.Color(0.2, 0.2, 0.2))
    asm.add(built["box2_deckel"], name="deckel", loc=cq.Location((0, 0, L.lid_z)), color=cq.Color(0.3, 0.3, 0.3))
    for name, part in placeholders(L).items():
        asm.add(part, name=f"platzhalter_{name}", color=cq.Color(0.2, 0.6, 0.2, 0.6))
    path = out / "step" / "box2_baugruppe.step"
    asm.export(str(path))
    written.append(path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(HERE / "out"))
    args = parser.parse_args()
    for path in export_all(Path(args.out)):
        print(path)


if __name__ == "__main__":
    main()
