"""DigiFunkPortable – Entwurf 3, Gehäuse (0.2.1.409).

Axel 23.12.2026: „Konstruiere jetzt schon mal das Gehäuse auf Basis dessen, wie du die Teile erprobt hast.“
Alle Lagen kommen aus dem Klötzchenmodell (``kloetzchen.py``), alle Halter-Maße aus den Passproben
(``passproben.py``) – ändert sich eine Probe, ändert sich das Gehäuse mit.

Teile (Gerätelage: X Breite 0…192, Y Tiefe ab Front 0…87, Z Höhe 0…72):

  schale_vorne   Blende 3 mm mit Schrift, Display-, Tasten-, RJ45- und Lautsprecherhalter, Zentrierrand mit 4 Clips,
                 4 Schraubblöcke (Schrauben seitlich durch die Rückschale)
  schale_hinten  Rückwand, Nuten für die Clips, LTE-Dome, Akkufach, Sabrent-Sockel, Rippen für den IP-Träger,
                 Ausschnitt Ein/Aus (Decke) und USB-C-Ladeöffnung (linke Wand)
  trennwand      steckt im Zentrierrand der Vorderschale, Taschen für Verteiler und PAM8302, Durchbrüche D1–D3
  ip_traeger     Platte mit 4 Stiften für die IP5328P (Lochbild wie Passprobe 5, geschätzt) und 4 Fingern, die den Akku halten
  tastentraeger  wie DigiFunk (Durchbruch 14,0, Sitz 1,5), unten verschraubt, oben in einer Nut
  niederhalter   2 Stück fürs Display (wie Passprobe 1)
  kappe_*        9 Kappen wie DigiFunk (Form aus ``hardware/digifunk/cad``), Zeichen weiß eingelegt

Druckdateien liegen druckfertig auf der Platte (Sichtseite bzw. Rückwand unten), ohne Stützen druckbar
(einzige Brücke: Ausschnitt Ein/Aus 14,8 mm). Prüfung: ``check()``.

Aufruf (PC):  python hardware/portable/cad/entwurf3/gehaeuse.py
Benötigt: manifold3d, trimesh, matplotlib, Pillow; für die Kappen CadQuery (wie DigiFunk).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kloetzchen as K  # noqa: E402
import passproben as P  # noqa: E402

W, D, H = K.W, K.D, K.H
WALL, FRONT = K.WALL, K.FRONT
RIM = K.WALL_Y                     # Trennebene der Schalen = Vorderseite der Trennwand
SEG = P.SEG

# Zentrierrand (aus Passprobe 4)
LIP_IN, LIP_OUT, LIP_TOP = WALL + P.LIP_GAP + P.LIP_T, WALL + P.LIP_GAP, RIM + P.LIP_H      # 3,4 / 2,2 / 46
THICK_IN = LIP_IN                                  # Wand unter dem Rand auf 3,4 verstärkt
LEDGE_IN = 4.4                                     # Auflage der Trennwand
TW_IN = 3.6                                        # Trennwand-Umriss (Abstand zur Außenkante)
TW_T = 1.5
CLIPS_X = (50.0, 140.0)                            # je oben und unten
BUMPS = (("oben", 100.0), ("oben", 170.0), ("unten", 70.0), ("unten", 170.0))   # Rastnasen für die Trennwand

# Schrauben seitlich (M2,5 × 8 durch die Rückschale in Blöcke am Rand der Vorderschale)
SIDE_SCREW_Y = RIM + 2.5
SIDE_SCREW_Z = (20.0, 50.0)
BLOCK_IN = 9.4
BLOCK_Z = 4.0                                      # halbe Höhe des Blocks

# IP-Träger
IPT_Y0 = RIM + TW_T + 1.0                          # 44,5 (1 mm Luft hinter der Trennwand)
IPT_T = 2.0
IPT_PIN_D_STANDOFF = 4.0


def part(prefix: str):
    return next(p for p in K.PARTS if p.name.startswith(prefix)).box


# ---------------------------------------------------------------- Werkzeuge

def _m():
    import manifold3d as m
    return m


box, cyl, union = P.box, P.cyl, P.union


def hull(points):
    return _m().Manifold.hull_points([tuple(map(float, p)) for p in points])


def _basis(axis):
    a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
    u = {"x": (0, 1, 0), "y": (0, 0, 1), "z": (1, 0, 0)}[axis]
    v = (a[1] * u[2] - a[2] * u[1], a[2] * u[0] - a[0] * u[2], a[0] * u[1] - a[1] * u[0])
    return a, u, v


def rod(p0, axis: str, length: float, d: float, up: tuple | None = None):
    """Zylinder entlang einer Achse; mit ``up`` (Richtung „oben“ im Druck) als Tropfen mit 45°-Spitze."""
    a, u, v = _basis(axis)
    if up is not None:
        u = up
        v = (a[1] * u[2] - a[2] * u[1], a[2] * u[0] - a[0] * u[2], a[0] * u[1] - a[1] * u[0])
    r = d / 2
    ring = [(r * math.cos(2 * math.pi * i / SEG), r * math.sin(2 * math.pi * i / SEG)) for i in range(SEG)]
    if up is not None:
        ring.append((r * math.sqrt(2), 0.0))
    pts = []
    for t in (0.0, length):
        for cu, cv in ring:
            pts.append(tuple(p0[k] + a[k] * t + u[k] * cu + v[k] * cv for k in range(3)))
    return hull(pts)


def prism(profile, axis: str, a0: float, a1: float):
    """Konvexes Prisma: Profil in den beiden anderen Achsen (Reihenfolge x,y,z ohne ``axis``)."""
    pts = []
    for t in (a0, a1):
        for p in profile:
            q = list(p)
            q.insert("xyz".index(axis), t)
            pts.append(q)
    return hull(pts)


def inset_box(n0: float, y0: float, y1: float):
    """Quader um n0 von allen Außenkanten (X, Z) eingerückt, Tiefe y0…y1."""
    return box(n0, W - n0, y0, y1, n0, H - n0)


def taper(y0: float, n0: float, y1: float, n1: float):
    """Pyramidenstumpf: bei y0 um n0 eingerückt, bei y1 um n1 (45°-Übergang, wenn |n1-n0| = |y1-y0|)."""
    pts = []
    for y, n in ((y0, n0), (y1, n1)):
        pts += [(n, y, n), (W - n, y, n), (n, y, H - n), (W - n, y, H - n)]
    return hull(pts)


def wall_feature(side: str, profile_ny, along: tuple[float, float]):
    """Prisma an einer Wand. ``profile_ny``: Punkte (Einrückung n von außen, Tiefe y); ``along``: Erstreckung.

    Seiten: links/rechts (n entlang X, Länge entlang Z), unten/oben (n entlang Z, Länge entlang X)."""
    pts = []
    for t in along:
        for n, y in profile_ny:
            if side == "links":
                pts.append((n, y, t))
            elif side == "rechts":
                pts.append((W - n, y, t))
            elif side == "unten":
                pts.append((t, y, n))
            else:
                pts.append((t, y, H - n))
    return hull(pts)


# ---------------------------------------------------------------- Schrift (weiß eingelegt)

def _text_polys(text: str, font: str, size: float):
    """Umrisse wie im Font (Nonzero-Regel): Außenkonturen positiv drehen, Löcher bleiben gegenläufig."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    tp = TextPath((0, 0), text, size=size, prop=FontProperties(fname=font))
    polys = [[tuple(map(float, x)) for x in p] for p in tp.to_polygons() if len(p) >= 3]

    def area(p):
        return 0.5 * sum(p[k - 1][0] * p[k][1] - p[k][0] * p[k - 1][1] for k in range(len(p)))
    big = max(polys, key=lambda p: abs(area(p)))
    if area(big) < 0:
        polys = [p[::-1] for p in polys]
    return polys


LABEL_DEPTH = 0.6                                  # wie DigiFunk-Gehäuse (weiße Schrift 0,6 tief)
BOLD_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def logo():
    """„DigiFunk Portable“ (Pacifico) + „by DK7EE“ (fett) in der Sichtseite, Lage wie im Klötzchenmodell."""
    m = _m()
    lay = K.logo_layout()

    def solid(text, font, em, target_w):
        cs = m.CrossSection(_text_polys(text, font, em))
        s = m.Manifold.extrude(cs, LABEL_DEPTH + 0.01)
        bb = s.bounding_box()
        k = target_w / (bb[3] - bb[0])
        s = s.scale([k, k, 1.0])
        bb = s.bounding_box()
        return s.translate([-bb[0], -bb[1], 0])

    a = solid(K.LOGO_TEXT, str(K.LOGO_FONT), K.LOGO_EM, lay["logo_w"])
    b = solid(K.BY_TEXT, BOLD_FONT, K.BY_EM, lay["by_w"])
    a = a.translate([lay["x0"], lay["z0"], 0])
    b = b.translate([lay["x0"] + lay["logo_w"] + K.LOGO_GAP, lay["z0"], 0])
    t = a + b
    # Text liegt in XY (y = Höhe, z = Tiefe 0…0,6) → Gerätelage: Höhe = Z, Tiefe = Y; von vorn lesbar
    t = t.rotate([90, 0, 0])                       # (x, y, z) → (x, -z, y)
    t = t.translate([0, LABEL_DEPTH + 0.01, 0])   # Tiefe 0…0,61
    return t - box(-1, W + 1, LABEL_DEPTH, 5, -1, H + 1)


# ---------------------------------------------------------------- Vorderschale

def _cap_centres():
    caps = [p for p in K.PARTS if p.name.startswith("Kappe")]
    return [((c.box[0] + c.box[1]) / 2, (c.box[4] + c.box[5]) / 2) for c in caps]


def front_shell():
    dsp = part("Display")
    rj_pcb, jack = part("RJ45-Platine"), part("RJ45-Buchse")
    spk = part("Lautsprecher")
    carrier = part("Tastenträger")
    ccx = (rj_pcb[0] + rj_pcb[1]) / 2
    shell = box(0, W, 0, RIM, 0, H)
    t0 = RIM - 2.0 - (LEDGE_IN - WALL)                                     # 37,6: hinter den Zero-Drähten
    void = [box(WALL, W - WALL, FRONT, t0, WALL, H - WALL),
            taper(t0, WALL, RIM - 2.0, LEDGE_IN),                           # 45° auf 4,4 (trägt Rand + Trennwand)
            inset_box(LEDGE_IN, RIM - 2.0, RIM + 1.0)]
    for v in void:
        shell = shell - v
    add, cut = [], []
    # Zentrierrand
    add.append(inset_box(LIP_OUT, RIM - 0.01, LIP_TOP) - inset_box(LIP_IN, RIM - 1, LIP_TOP + 1))
    # ---- Display: Fenster, Rippen, Keile, Dome
    mw, mh = K.DISPLAY_MODULE
    bl, br, bb, bt = K.DISPLAY_BORDER
    dx0, dx1, _, dback, dz0, dz1 = dsp
    cut.append(box(dx0 + bl, dx1 - br, -1, FRONT + 1, dz0 + bb, dz1 - bt))
    gap = 14.0
    rib_y1 = dback - 1.0
    add.append(box(WALL - 0.01, dx0 - P.CLEAR, FRONT - 0.01, rib_y1, dz0 + gap / 2, dz1 - gap / 2))
    add.append(box(dx1 + P.CLEAR, dx1 + P.CLEAR + P.RIB_W, FRONT - 0.01, rib_y1, dz0 + gap / 2, dz1 - gap / 2))
    add.append(box(dx0 + gap / 2, dx1 - gap / 2, FRONT - 0.01, rib_y1, dz0 - P.CLEAR - P.RIB_W, dz0 - P.CLEAR))
    prof = P.display_wedge_profile(H - WALL, dback)                       # (Tiefe, Höhe)
    for xa in (dx0 + 2.0, dx1 - 8.0):
        add.append(prism([(d, h + 0.01) for d, h in prof], "x", xa, xa + 6.0))
    for f in P.DISP_BOSS_X:
        x, z = dx0 + f * mw, dz0 - P.DISP_BOSS_OFF
        add.append(rod((x, FRONT - 0.01, z), "y", dback - FRONT + 0.01, P.BOSS_D))
        cut.append(rod((x, FRONT + 0.8, z), "y", dback - FRONT, P.SCREW_PILOT))
    # ---- Tasten: Öffnungen, Block unten (2 Schrauben), Nut oben
    for cx, cz in _cap_centres():
        o = K.SW_OPENING / 2
        cut.append(rounded_opening(cx, cz, K.SW_OPENING, KEY_OPEN_R))
    plate_y = carrier[2]
    kx0, kx1 = carrier[0] + 1.9, carrier[1] - 1.9
    caps_z0 = min(c[1] for c in _cap_centres()) - K.CAP_BODY / 2
    add.append(box(kx0, kx1, FRONT - 0.01, plate_y, WALL - 0.01, caps_z0 - 1.0))
    for x in carrier_screws_x():
        cut.append(rod((x, plate_y - 8.5, CARRIER_SCREW_Z), "y", 9.0, P.SCREW_PILOT))
    top = H - WALL
    add.append(prism([(plate_y - 2.7, top + 0.01), (plate_y - 1.5, top - 1.2), (plate_y - 0.1, top - 1.2),
                      (plate_y - 0.1, top + 0.01)], "x", kx0, kx1))
    cy1 = plate_y + K.CARRIER_T
    add.append(prism([(cy1 + 0.2, top + 0.01), (cy1 + 1.7, top - 1.5), (cy1 + 1.7, top + 0.01)], "x", kx0, kx1))
    # ---- RJ45: Ausschnitt, 2 Auflagen, 4 Löcher (Tropfen)
    cw, ch = K.RJ_CUT
    jcx = (jack[0] + jack[1]) / 2
    cut.append(box(jcx - cw / 2, jcx + cw / 2, -1, FRONT + 1, jack[4] - P.CLEAR, jack[4] - P.CLEAR + ch))
    pcb_bottom = rj_pcb[4]
    for sx in (-1, 1):
        a, b = sorted((ccx + sx * 12.0, ccx + sx * (K.RJ_PCB[0] / 2 + 0.4)))
        add.append(box(a, b, FRONT - 0.01, FRONT + 20.0, WALL - 0.01, pcb_bottom))
        for hy in (5.0, 16.0):
            cut.append(rod((ccx + sx * 14.0, FRONT + hy, 0.8), "z", pcb_bottom - 0.8 + 1.0, P.SCREW_PILOT_H))
    # ---- Lautsprecher: Tasche, 2 Dome außerhalb des Körpers, Gitter
    bx0, bx1, _, _, bz0, bz1 = spk
    scx, scz = (bx0 + bx1) / 2, (bz0 + bz1) / 2
    wall_y1 = FRONT + K.SPEAKER_LUG_DEPTH - 1.4
    add.append(box(bx0 - 0.5 - 1.2, bx1 + 0.5 + 1.2, FRONT - 0.01, wall_y1, bz0 - 0.5 - 1.2, bz1 + 0.5 + 1.2)
               - box(bx0 - 0.5, bx1 + 0.5, FRONT - 1, wall_y1 + 1, bz0 - 0.5, bz1 + 0.5))
    for sx in (-1, 1):                                  # Kabelöffnung (Passprobe 3, Axel 23.12.)
        x = scx + sx * ((bx1 - bx0) / 2 + 0.5 + 0.6)
        cut.append(box(x - 1.5, x + 1.5, FRONT - 0.01, wall_y1 + 1, scz - P.SPK_CABLE_NOTCH / 2, scz + P.SPK_CABLE_NOTCH / 2))
    for s in (-1, 1):
        z = scz + s * K.SPEAKER_LUG_PITCH / 2
        add.append(rod((scx, FRONT - 0.01, z), "y", K.SPEAKER_LUG_DEPTH + 0.01, P.SPK_BOSS_D))
        cut.append(rod((scx, FRONT + 0.8, z), "y", K.SPEAKER_LUG_DEPTH, P.SPK_PILOT))
    pitch = 3.2
    nx, nz = int((bx1 - bx0 - 6) / pitch), int((bz1 - bz0 - 6) / pitch)
    for i in range(nx + 1):
        for j in range(nz + 1):
            cut.append(rod((scx - nx * pitch / 2 + i * pitch, -1, scz - nz * pitch / 2 + j * pitch), "y",
                           FRONT + 2, 2.0))
    # ---- Schraubblöcke seitlich
    for side in ("links", "rechts"):
        for z in SIDE_SCREW_Z:
            add.append(wall_feature(side, [(WALL - 0.01, RIM - 8.4), (BLOCK_IN, RIM - 1.0), (BLOCK_IN, RIM + 0.01),
                                           (WALL - 0.01, RIM + 0.01)], (z - BLOCK_Z, z + BLOCK_Z)))
            add.append(box(*((LIP_OUT - 0.01, BLOCK_IN) if side == "links" else (W - BLOCK_IN, W - LIP_OUT + 0.01)),
                           RIM - 0.01, RIM + 6.0, z - BLOCK_Z, z + BLOCK_Z))
            x0 = WALL - 0.5 if side == "links" else W - BLOCK_IN + 0.4
            cut.append(rod((x0, SIDE_SCREW_Y, z), "x", BLOCK_IN - WALL + 0.1, P.SCREW_PILOT_H))
    # ---- Clips im Zentrierrand: Zunge zwischen zwei Schlitzen, Nase außen
    for side in ("unten", "oben"):
        for xc in CLIPS_X:
            for xs in (xc - 5.0, xc + 4.4):
                cut.append(wall_feature(side, [(LIP_OUT - 0.1, RIM - 1.0), (LEDGE_IN + 0.1, RIM - 1.0),
                                               (LEDGE_IN + 0.1, LIP_TOP + 1), (LIP_OUT - 0.1, LIP_TOP + 1)],
                                        (xs, xs + 0.6)))
            add.append(nose(side, xc, 4.0, LIP_OUT + 0.01, RIM + 1.2))
    # ---- Rastnasen für die Trennwand (innen am Rand)
    for side, xb in BUMPS:
        y0 = RIM + TW_T + 0.1
        add.append(wall_feature(side, [(LIP_IN - 0.01, y0), (LIP_IN + 0.5, y0 + 0.5), (LIP_IN - 0.01, y0 + 1.0)],
                                (xb - 3.0, xb + 3.0)))
    body = union([shell] + add)
    for c in cut:
        body = body - c
    return body - logo_pocket()


def groove(side: str, xc: float):
    """Nut für die Nase, rundum 0,2–0,3 größer, damit die Schalen sicher ganz zusammengehen (0.2.1.410)."""
    b = P.BUMP
    y0 = RIM + 1.2
    prof = [(0.0, -0.45), (b + 0.2, b - 0.25), (b + 0.2, b + 1.25), (0.0, 2 * b + 1.45)]
    return wall_feature(side, [(WALL + 0.11 - u, y0 + v) for u, v in prof], (xc - 4.6, xc + 4.6))


def nose(side: str, xc: float, half: float, face_in: float, y0: float):
    """Trapez wie Passprobe 4: schmale Seite außen, 45°-Flanken (Profil: Vorsprung u, Tiefe v)."""
    b = P.BUMP
    prof = [(0.0, 0.0), (b, b), (b, b + 1.0), (0.0, 2 * b + 1.0)]
    return wall_feature(side, [(face_in - u, y0 + v) for u, v in prof], (xc - half, xc + half))


KEY_OPEN_R = 1.4            # 0.2.1.410: Ecken der Tastenöffnung gerundet (Kappenkopf r 1,0 + 0,4 Luft)
KEY_OPEN_CHAMFER = 0.4      # Fase außen an der Öffnung


def rounded_opening(cx: float, cz: float, size: float, r: float):
    """Quadratische Öffnung mit runden Ecken durch die Blende, außen 0,4 × 45° angefast."""
    h = size / 2 - r
    pts = []
    for y, grow in ((-1.0, KEY_OPEN_CHAMFER), (0.0, KEY_OPEN_CHAMFER), (KEY_OPEN_CHAMFER, 0.0), (FRONT + 1, 0.0)):
        rr = r + grow
        for sx in (-1, 1):
            for sz in (-1, 1):
                for i in range(12):
                    a = math.pi / 2 * i / 11
                    pts.append((cx + sx * (h + rr * math.cos(a)), y, cz + sz * (h + rr * math.sin(a))))
    lo = [p for p in pts if p[1] <= KEY_OPEN_CHAMFER + 1e-9]
    hi = [p for p in pts if p[1] >= KEY_OPEN_CHAMFER - 1e-9]
    return hull(lo) + hull(hi)


def logo_pocket():
    return logo()


CARRIER_SCREW_Z = 6.75


def carrier_screws_x():
    c = part("Tastenträger")
    return (c[0] + 9.0, c[1] - 9.0)


# ---------------------------------------------------------------- Rückschale

def rear_shell():
    shell = box(0, W, RIM, D, 0, H) - box(WALL, W - WALL, RIM - 1, D - WALL, WALL, H - WALL)
    add, cut = [], []
    # Nuten für die Clips (wie Passprobe 4: etwas größer als die Nase)
    for side in ("unten", "oben"):
        for xc in CLIPS_X:
            cut.append(groove(side, xc))
    # Schraublöcher seitlich (Tropfen, Spitze im Druck nach oben = −Y)
    for side in ("links", "rechts"):
        for z in SIDE_SCREW_Z:
            x0 = -1.0 if side == "links" else W - WALL - 0.5
            cut.append(rod((x0, SIDE_SCREW_Y, z), "x", WALL + 1.5, P.SCREW_THROUGH, up=(0, -1, 0)))
    # USB-C-Ladeöffnung links (Giebel 45° statt Brücke)
    ip = part("IP5328P (hochkant)")
    cy, cz = (ip[2] + ip[3]) / 2, (ip[4] + ip[5]) / 2
    gw, gh = K.USB_C_PLUG_GRIP                       # 13 (Z) × 8 (Y)
    cut.append(prism([(cy - gh / 2, cz - gw / 2), (cy + gh / 2, cz - gw / 2), (cy + gh / 2, cz + gw / 2),
                      (cy - gh / 2, cz + gw / 2), (cy - gh / 2 - gw / 2, cz)], "x", -1, WALL + 1))
    # Ein/Aus in der Decke (einzige Brücke, 14,8 mm)
    sw = part("Ein/Aus")
    cut.append(box(sw[0], sw[1], sw[2], sw[3], H - WALL - 1, H + 1))
    # LTE: 4 Dome im Raster 58 × 23
    lte = part("LTE A7670X")
    lcx, lcz = (lte[0] + lte[1]) / 2, (lte[4] + lte[5]) / 2
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = lcx + sx * K.LTE_HOLES[0] / 2, lcz + sz * K.LTE_HOLES[1] / 2
            add.append(rod((x, lte[3], z), "y", D - WALL - lte[3] + 0.01, 5.5))
            cut.append(rod((x, lte[3] - 1.0, z), "y", 7.5, P.SCREW_PILOT))
    # Akku: Fachwände (0,5 Luft) und 2 Auflagen an der Rückwand
    ak = part("Akku")
    fy0 = ak[2] + 1.0
    inner = box(ak[0] - 0.5, ak[1] + 0.5, fy0 - 1, D, ak[4] - 0.5, ak[5] + 0.5)
    add.append(box(WALL - 0.01, ak[1] + 0.5 + 1.6, fy0, D - WALL + 0.01, ak[4] - 0.5 - 1.6, ak[5] + 0.5 + 1.6) - inner)
    for x0 in (ak[0] + 8.0, ak[1] - 14.0):
        add.append(box(x0, x0 + 6.0, ak[3], D - WALL + 0.01, ak[4] + 4.0, ak[5] - 4.0))
    # IP-Träger: Anschlagrippen an Boden und Decke (oben flach, unten 45°)
    ry = IPT_Y0 + IPT_T + 0.2
    for xa, xb in ((12.0, 32.0),):
        add.append(prism([(ry, WALL - 0.01), (ry, WALL + 3.0), (ry + 3.0, WALL - 0.01)], "x", xa, xb))
    for xa, xb in ((12.0, 32.0), (40.0, 70.0)):          # zwischen den Stiften des Trägers
        add.append(prism([(ry, H - WALL + 0.01), (ry, H - WALL - 3.0), (ry + 3.0, H - WALL + 0.01)], "x", xa, xb))
    # Sabrent: Bodenrippen, Sockel hinten, Nase über der Hinterkante
    sab = part("Sabrent")
    sock_y = sab[3] + 0.3
    for x in (90.0, 115.0, 140.0):
        add.append(box(x - 0.8, x + 0.8, RIM + 4.5, sock_y + 0.01, WALL - 0.01, sab[4]))
    add.append(box(sab[0] + 2.0, sab[1] - 2.0, sock_y, D - WALL + 0.01, WALL - 0.01, sab[5] - 1.0))
    add.append(box(sab[0] + 3.0, sab[0] + 23.0, sab[3] - 2.5, D - WALL + 0.01, sab[5] + 0.2, sab[5] + 2.0))
    body = union([shell] + add)
    for c in cut:
        body = body - c
    return body


# ---------------------------------------------------------------- Trennwand, IP-Träger, Kleinteile

SIDE_NOTCH = BLOCK_IN + 0.2


def trennwand():
    t = box(TW_IN, W - TW_IN, RIM, RIM + TW_T, TW_IN, H - TW_IN)
    for x0, x1, z0, z1 in K.PASSAGES.values():
        t = t - box(x0, x1, RIM - 1, RIM + TW_T + 1, z0, z1)
    for z in SIDE_SCREW_Z:
        for x0, x1 in ((0, SIDE_NOTCH), (W - SIDE_NOTCH, W)):
            t = t - box(x0, x1, RIM - 1, RIM + TW_T + 1, z - BLOCK_Z - 0.2, z + BLOCK_Z + 0.2)
    pockets = []
    for name in ("Verteiler +5 V", "Verteiler GND", "PAM8302"):
        b = part(name)
        c, w = 0.3, 1.2
        outer = box(b[0] - c - w, b[1] + c + w, RIM - 7.0, RIM + 0.01, b[4] - c - w, b[5] + c + w)
        pockets.append(outer - box(b[0] - c, b[1] + c, RIM - 8, RIM + 1, b[4] - c, b[5] + c))
    return union([t] + pockets)


def ip_traeger():
    ip = part("IP5328P (hochkant)")
    y0, y1 = IPT_Y0, IPT_Y0 + IPT_T
    plate = box(TW_IN + 0.4, 40.0, y0, y1, TW_IN, H - TW_IN) + box(40.0 - 0.01, 70.0, y0, y1, 24.0, H - TW_IN)
    for z in SIDE_SCREW_Z:
        plate = plate - box(0, SIDE_NOTCH, y0 - 1, y1 + 1, z - BLOCK_Z - 0.2, z + BLOCK_Z + 0.2)
    parts_ = [plate]
    for hx in (ip[0] + P.IP_HOLE_INSET, ip[1] - P.IP_HOLE_INSET):
        for hz in (ip[4] + P.IP_HOLE_INSET_LONG, ip[5] - P.IP_HOLE_INSET_LONG):   # lange Seite 58,5 (gemessen)
            parts_.append(rod((hx, y1 - 0.01, hz), "y", P.IP_STANDOFF_H + 0.01, IPT_PIN_D_STANDOFF))
            parts_.append(rod((hx, y1 + P.IP_STANDOFF_H - 0.01, hz), "y", 2.5, P.IP_PIN_D))
    ak = part("Akku")
    for x in (48.0, 64.0):
        for z in (32.0, 60.0):
            parts_.append(box(x - 1.5, x + 1.5, y1 - 0.01, ak[2] - 0.5, z - 1.5, z + 1.5))
    return union(parts_)


def tastentraeger():
    """Wie DigiFunk ``switch_carrier``: Durchbruch 14,0, von hinten Tasche 15,5, Sitz 1,5 vorn; 2 Schraublöcher unten."""
    c = part("Tastenträger")
    x0, x1, y0, y1 = c[0], c[1], c[2], c[3]
    t = box(x0, x1, y0, y1, WALL + 0.5, H - WALL - 0.2)
    for cx, cz in _cap_centres():
        t = t - box(cx - 7.0, cx + 7.0, y0 - 1, y1 + 1, cz - 7.0, cz + 7.0)
        t = t - box(cx - 7.75, cx + 7.75, y0 + K.SW_SEAT_T, y1 + 1, cz - 7.75, cz + 7.75)
    for x in carrier_screws_x():
        t = t - rod((x, y0 - 1, CARRIER_SCREW_Z), "y", K.CARRIER_T + 2, P.SCREW_THROUGH)
    return t


# ---------------------------------------------------------------- Kappen (DigiFunk-Form, CadQuery)

CAP_TOP_CHAMFER = 0.4      # 0.2.1.410 (Axel: Kanten leicht abrunden, damit nichts klemmt)
CAP_KINDS = {"F1": "F1", "F2": "F2", "F3": "F3", "F4": "F4", "+": "plus", "−": "minus", "◀": "left", "OK": "OK",
             "▶": "right"}


def caps_3mf(out: Path) -> list[Path]:
    """9 Kappen wie DigiFunk (Körper schwarz, Zeichen weiß 0,8 tief bündig), Zeichen aufs Druckbett."""
    import importlib.util
    import cadquery as cq
    spec = importlib.util.spec_from_file_location(
        "_df_schablone", HERE.parents[2] / "digifunk" / "cad" / "frontblende_pruefschablone.py")
    df = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = df
    spec.loader.exec_module(df)
    p = df.Params()
    tf = df._tastenfeld()
    top = p.cap_shell_h - 0.01 + p.cap_prism_h

    def symbol(kind: str, z0: float, depth: float):
        if kind == "minus":
            return df._box(-4.5, 4.5, -0.9, 0.9, z0, z0 + depth)
        if kind in ("left", "right"):
            s = 1 if kind == "right" else -1
            pts = [(-s * 3.2, -3.8), (-s * 3.2, 3.8), (s * 3.6, 0.0)]
            return cq.Workplane("XY").workplane(offset=z0).polyline(pts).close().extrude(depth)
        return df._symbol(kind, z0, depth)

    written, alle = [], []
    for i, (label, kind) in enumerate(CAP_KINDS.items()):
        shell = tf._shell(18.0, 18.0, tf.CAP_TOP, tf.CAP_TOP, p.cap_shell_h)
        stem, cross = tf._stem(0, 0, p.cap_shell_h - 1.4)
        head = (cq.Workplane("XY").rect(p.cap_top, p.cap_top).extrude(p.cap_prism_h)
                .edges("|Z").fillet(p.cap_corner).edges(">Z").chamfer(CAP_TOP_CHAMFER)   # 0.2.1.410: Kante außen gebrochen
                .translate((0, 0, p.cap_shell_h - 0.01)))
        body = shell.union(stem).union(head).cut(cross)
        sign = symbol(kind, top - p.sym_depth, p.sym_depth)
        body = body.cut(sign)
        name = f"kappe_{kind.lower()}"
        b, s = (df.cap_to_print(x, top) for x in (body, sign))
        written.append(tf.write_3mf(out / "3mf" / f"{name}.3mf", name, [("koerper", b, "#1A1A1A"), ("zeichen", s, "#FFFFFF")]))
        dx, dy = (i % 3) * 24.0, (i // 3) * 24.0
        alle += [(f"{name}_koerper", b.translate((dx, dy, 0)), "#1A1A1A"), (f"{name}_zeichen", s.translate((dx, dy, 0)), "#FFFFFF")]
    written.append(tf.write_3mf(out / "3mf" / "kappen_alle.3mf", "kappen_alle", alle))
    return written


# ---------------------------------------------------------------- Druckausrichtung, Prüfung, Ausgabe

def _rot_x(man, deg):
    return man.rotate([deg, 0, 0])


def _to_bed(man):
    bb = man.bounding_box()
    return man.translate([-bb[0], -bb[1], -bb[2]])


def print_parts() -> dict:
    """Druckfertige Körper: {Datei: [(Teilname, Körper, Farbe)]}."""
    fs = front_shell()
    lg = logo()
    turn_front = lambda m: _rot_x(m, 90)           # Gerät +Y → Druck +Z (Sichtseite unten)
    turn_back = lambda m: _rot_x(m, -90)           # Gerät −Y → Druck +Z (Rückwand unten)
    f, l = turn_front(fs), turn_front(lg)
    bb = f.bounding_box()
    shift = [-bb[0], -bb[1], -bb[2]]
    f, l = f.translate(shift), l.translate(shift)
    clamps = [_to_bed(P.clamp_tab()), _to_bed(P.clamp_tab()).translate([12, 0, 0])]
    return {
        "schale_vorne": [("schale", f, "#1A1A1A"), ("schrift", l, "#FFFFFF")],
        "schale_hinten": [("schale", _to_bed(turn_back(rear_shell())), "#1A1A1A")],
        "trennwand": [("trennwand", _to_bed(turn_back(trennwand())), "#5D6D7E")],
        "ip_traeger": [("ip_traeger", _to_bed(turn_front(ip_traeger())), "#5D6D7E")],
        "tastentraeger": [("tastentraeger", _to_bed(turn_front(tastentraeger())), "#5D6D7E")],
        "niederhalter": [("niederhalter_a", clamps[0], "#5D6D7E"), ("niederhalter_b", clamps[1], "#5D6D7E")],
    }


BRIDGES = {"schale_hinten": 14.8 * 2.0 + 1.0}      # Ausschnitt Ein/Aus: einzige Brücke (mm²)


def check(pp: dict | None = None) -> dict:
    pp = pp or print_parts()
    res = {}
    for name, bodies in pp.items():
        for sub, man, _ in bodies:
            tm = P.to_trimesh(man)
            n, c = tm.face_normals, tm.triangles_center
            floor_z = LABEL_DEPTH + 0.05 if sub == "schale" and name == "schale_vorne" else 0.05   # Schrift füllt die Tasche
            down = (n[:, 2] < -0.72) & (c[:, 2] > floor_z)
            down &= ~P.small_hole_faces(tm, down)
            res[f"{name}/{sub}"] = {"watertight": bool(tm.is_watertight), "pieces": len(man.decompose()),
                                    "zmin": round(float(tm.bounds[0][2]), 4),
                                    "overhang_mm2": round(float(tm.area_faces[down].sum()), 1),
                                    "size": [round(float(v), 1) for v in tm.extents]}
    return res


def assembly() -> dict:
    """Gerätelage: Schalen, Trennwand, IP-Träger, Tastenträger und alle Klötzchen-Teile gegeneinander."""
    solids = {"schale_vorne": front_shell(), "schale_hinten": rear_shell(), "trennwand": trennwand(),
              "ip_traeger": ip_traeger(), "tastentraeger": tastentraeger()}
    names = list(solids)
    clash = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (solids[a] ^ solids[b]).volume()
            if v > 0.01:
                clash[f"{a} × {b}"] = round(v, 2)
    skip = ("Kappe", "RJ45-Buchse", "Ein/Aus", "Gateron", "Tastenträger", "Trennwand", "Schraubdom", "LTE-Dome")
    comps = [(p.name, box(*_xyz(p.box))) for p in K.PARTS if not p.name.startswith(skip)]
    comps += _switch_boxes()
    for pname, pb in comps:
        for sname, s in solids.items():
            v = (pb ^ s).volume()
            if pname.startswith("IP5328P (hochkant)") and sname == "ip_traeger":
                v -= 4 * math.pi * (P.IP_PIN_D / 2) ** 2 * 2.5      # Stifte stecken planmäßig in den Löchern
            if v > 0.05:
                clash[f"{pname} × {sname}"] = round(v, 2)
    return clash


def _xyz(b):
    return b


def _switch_boxes():
    """Gateron je Taste: über dem Träger 15,6 × 15,6 (5 mm), darunter 14 × 14 (MX-Norm) + Beinchen."""
    c = part("Tastenträger")
    out = []
    for i, (cx, cz) in enumerate(_cap_centres()):
        out.append((f"Gateron {i + 1} oben", box(cx - 7.8, cx + 7.8, c[2] - 5.0, c[2], cz - 7.8, cz + 7.8)))
        out.append((f"Gateron {i + 1} unten", box(cx - 7.0, cx + 7.0, c[3], c[3] + K.SW_BELOW_PLATE + K.SW_PINS,
                                                   cz - 7.0, cz + 7.0)))
    return out


def write_3mf(path: Path, name: str, parts_: list) -> Path:
    """Wie ``tastenfeld.write_3mf``, aber für Netze aus manifold3d: ein Objekt, je Teil eine Farbe."""
    import zipfile
    from xml.sax.saxutils import escape
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
             '<resources>', '<basematerials id="1">']
    for _, _, colour in parts_:
        lines.append(f'<base name="{colour}" displaycolor="{colour}FF"/>')
    lines.append('</basematerials>')
    for i, (part_name, man, _) in enumerate(parts_):
        tm = P.to_trimesh(man)
        lines.append(f'<object id="{i + 2}" type="model" name="{escape(part_name)}" pid="1" pindex="{i}"><mesh><vertices>')
        lines += [f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in tm.vertices]
        lines.append('</vertices><triangles>')
        lines += [f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tm.faces]
        lines.append('</triangles></mesh></object>')
    group = len(parts_) + 2
    lines.append(f'<object id="{group}" type="model" name="{escape(name)}"><components>')
    lines += [f'<component objectid="{i + 2}"/>' for i in range(len(parts_))]
    lines += ['</components></object>', '</resources>', f'<build><item objectid="{group}"/></build>', '</model>']
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", "\n".join(lines))
    return path


def export(out: Path, with_caps: bool = True) -> list[Path]:
    (out / "stl").mkdir(parents=True, exist_ok=True)
    (out / "3mf").mkdir(parents=True, exist_ok=True)
    files = []
    for name, bodies in print_parts().items():
        for sub, man, _ in bodies:
            stl = out / "stl" / f"{name}_{sub}.stl"
            P.to_trimesh(man).export(stl)
            files.append(stl)
        files.append(write_3mf(out / "3mf" / f"{name}.3mf", name, bodies))
    if with_caps:
        files += caps_3mf(out)
    return files


# ---------------------------------------------------------------- Bilder (ohne OpenGL)

def _render(items, view, size=(1600, 1000), title="", fine: float = 0.0):
    """items: [(trimesh, '#rrggbb')]; einfache Flächenschattierung mit Maleralgorithmus."""
    import numpy as np
    from PIL import Image, ImageDraw
    v = np.asarray(view, float)
    v /= np.linalg.norm(v)
    up = np.array([0.0, 0.0, 1.0])
    r = np.cross(v, up)
    if np.linalg.norm(r) < 1e-6:
        r = np.array([1.0, 0, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, v)
    light = -v + np.array([0.3, 0.2, 0.6])
    light /= np.linalg.norm(light)
    tris, cols = [], []
    for tm, col in items:
        rgb = np.array([int(col[i:i + 2], 16) for i in (1, 3, 5)], float)
        if fine:
            import trimesh
            vv, ff = trimesh.remesh.subdivide_to_size(tm.vertices, tm.faces, max_edge=fine)
            tm = trimesh.Trimesh(vv, ff, process=False)
        vis = tm.face_normals @ v < 0
        tris.append(tm.triangles[vis])
        k = 0.45 + 0.55 * np.clip(tm.face_normals[vis] @ light, 0, 1)
        cols.append(np.clip(rgb[None, :] * k[:, None] + 25, 0, 255).astype(int))
    tri = np.concatenate(tris)
    col = np.concatenate(cols)
    pts = tri.reshape(-1, 3)
    sx, sy = pts @ r, pts @ u
    w, h = size
    s = min((w - 80) / (sx.max() - sx.min()), (h - 120) / (sy.max() - sy.min()))
    X = (40 + (sx - sx.min()) * s).reshape(-1, 3)
    Y = (h - 40 - (sy - sy.min()) * s).reshape(-1, 3)
    depth = tri.mean(axis=1) @ v
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    for i in np.argsort(-depth):
        d.polygon([(X[i, j], Y[i, j]) for j in range(3)], fill=tuple(col[i]))
    d.text((20, 15), title, fill=(0, 0, 0), font=K._font(26))
    return img


def images(out_dir: Path = HERE) -> list[Path]:
    import numpy as np
    tm = P.to_trimesh
    fs, rs, tw, ipt, tt = front_shell(), rear_shell(), trennwand(), ip_traeger(), tastentraeger()
    lg = logo()
    paths = []
    # 1 Front (Gerätelage, von vorn), mit Kappen als Klötzchen
    caps = [box(cx - 7.2, cx + 7.2, 0.0, 1.0, cz - 7.2, cz + 7.2) for cx, cz in _cap_centres()]
    items = [(tm(fs), "#2b2b2b"), (tm(lg), "#ffffff")] + [(tm(c), "#111111") for c in caps]
    img = _render(items, (0.0, 1.0, -0.0001), title="Vorderschale von vorn (Schrift weiß, Kappen schwarz)")
    paths.append(out_dir / "gehaeuse_front.png"); img.save(paths[-1])
    # 2 Explosion schräg von hinten oben
    sh = lambda m, dy: m.translate([0, dy, 0])
    items = [(tm(fs), "#3d3d3d"), (tm(sh(tt, 25)), "#7f8c8d"), (tm(sh(tw, 60)), "#5d6d7e"),
             (tm(sh(ipt, 80)), "#a04000"), (tm(sh(rs, 110)), "#4a4a4a")]
    img = _render(items, (0.55, 1.0, -0.6), size=(1800, 1100), fine=6.0,
                  title="Explosion von vorn oben: Vorderschale, Tastenträger, Trennwand, IP-Träger, Rückschale")
    paths.append(out_dir / "gehaeuse_explosion.png"); img.save(paths[-1])
    # 3 Innenansicht Vorderschale (von hinten) und Rückschale (von vorn)
    img = _render([(tm(fs), "#5a5a5a")], (0.25, -1.0, -0.45), fine=5.0, title="Vorderschale innen (von hinten oben)")
    paths.append(out_dir / "gehaeuse_vorne_innen.png"); img.save(paths[-1])
    img = _render([(tm(rs), "#5a5a5a"), (tm(ipt), "#a04000")], (0.25, 1.0, -0.45), fine=5.0,
                  title="Rückschale innen (von vorn oben), mit IP-Träger")
    paths.append(out_dir / "gehaeuse_hinten_innen.png"); img.save(paths[-1])
    return paths


if __name__ == "__main__":
    for k, r in check().items():
        print(k, r)
    print("Überschneidungen:", assembly())
    for f in export(HERE / "out"):
        print(f)
    for f in images():
        print(f)
