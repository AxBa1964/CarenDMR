"""DigiFunk – Ansichtsmodell von Frontblende und Gehäuse (nur zum Anschauen).

Kein Druckmodell: zeigt, wie das Gerät nach Skizze 06.12.2026 und den Maßen vom
07.12.2026 aussehen würde, unter der Annahme, dass die Prüfschablonen passen.
Tastensymbole sind Platzhalter (Belegung noch offen).

    python gehaeuse_vorschau.py      → vorschau_gehaeuse_{vorn,schraeg}[_3spalten].png

Variante 2 Spalten (2 × 6 Tasten rechts) und 3 Spalten (3 × 6, Drehknopf und
Lautsprecher weiter links), Wunsch 08.12.2026: rechte Tastenreihe bis unten.
Seit 08.12.2026 sitzt der kleine Lautsprecher hinter dem Display unter dem Deckel (Gitter oben).

Koordinaten wie ``frontblende_pruefschablone.py``: X rechts (von vorn),
Y nach hinten (Y = 0 Sichtseite), Z oben. Braucht zusätzlich ``pyvista``.
"""
from __future__ import annotations

import math
from pathlib import Path

import cadquery as cq

# ---------------------------------------------------------------- Maße
W, H, T = 318.0, 140.0, 3.0          # Frontblende
D = 120.0                            # Gehäusetiefe (Annahme)
WALL, LIP = 2.5, 1.5                 # Gehäusewand, Rand vor der Blende
GLASS_X0 = 34.0                      # linke Glaskante
GLASS_W, GLASS_H = 165.0, 100.0
GX, GZ = GLASS_X0 + GLASS_W / 2, H / 2
WINDOW = (GX - 79.5, GX + 76.5, GZ - 42.0, GZ + 47.0)   # wie Schablone
LEFT_X = 17.0
KNOB = (236.0, 92.0)
KNOB_D, KNOB_H = 35.0, 16.0
SPK = (236.0, 38.0)
LEDS = ((228.0, 124.0, "#2ecc40", "RX"), (244.0, 124.0, "#ff3b30", "TX"))
KEY_COLS = (280.0, 299.5)
KEY_PITCH = 19.5
KEY_ROWS = tuple(H / 2 + (2.5 - i) * KEY_PITCH for i in range(6))   # 6 Reihen, oben und unten gleicher Rand
PLACEHOLDER = ["<", ">", "+", "-", "F1", "F2", "M", "PTT"] + [f"F{i}" for i in range(3, 13)]


TOP_SPK = (70.0, 50.0)                # Lautsprecher unter dem Deckel hinter dem Display (X, Y), Ausgabe nach oben
# Freiraum hinter der Blende für die Display-Stecker (Nutzer 08.12.2026): HDMI 25, USB 30 zur Seite
PLUG_ZONE_X = GLASS_X0 + GLASS_W + 30.0


KEYS_EXTRA = ()                       # zusätzliche Tasten (X, Z), z. B. L unter dem Drehknopf


def use_variant(columns) -> None:
    """Rechts 2 oder 3 Tastenspalten; Lautsprecher oben (08.12.2026), vorn kein Gitter mehr.

    Drehgeber und Tasten bleiben rechts von ``PLUG_ZONE_X`` oder unterhalb der Stecker.
    """
    global KNOB, SPK, LEDS, KEY_COLS, KEYS_EXTRA
    SPK = None
    KEYS_EXTRA = ()
    if columns == "L":
        # L um den Drehknopf (Wunsch 08.12.2026): rechts 2 Spalten × 6, unter dem Knopf 3 × 3
        KEY_COLS = (280.0, 299.5)
        KNOB = (245.0, 98.0)
        LEDS = ((236.0, 130.0, "#2ecc40", "RX"), (254.0, 130.0, "#ff3b30", "TX"))
        KEYS_EXTRA = tuple((x, z) for z in KEY_ROWS[3:] for x in (221.5, 241.0, 260.5))
    elif columns == 3:
        KEY_COLS = (260.5, 280.0, 299.5)
        KNOB = (228.0, 58.0)             # unter den Steckern (USB endet ca. Z 88)
        LEDS = ((214.0, 128.0, "#2ecc40", "RX"), (232.0, 128.0, "#ff3b30", "TX"))
    else:
        KEY_COLS = (280.0, 299.5)
        KNOB = (245.0, 80.0)             # rechts neben den Steckern
        LEDS = ((236.0, 125.0, "#2ecc40", "RX"), (254.0, 125.0, "#ff3b30", "TX"))


CAP, CAP_CLEAR = 14.4, 0.4

ANTHRAZIT, SCHWARZ, KAPPE, WEISS = "#3b3f45", "#17181a", "#222326", "#f2f2f2"


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def ycyl(x, z, d, y0, y1):
    return cq.Workplane("XZ").circle(d / 2).extrude(-(y1 - y0)).translate((x, y0, z))


def yrect(x, z, w, h, y0, y1, r=0.0):
    wp = cq.Workplane("XZ").rect(w, h).extrude(-(y1 - y0))
    if r:
        wp = wp.edges("|Y").fillet(r)
    return wp.translate((x, y0, z))


def front_text(s, x, z, h, y0=-0.05, depth=0.3):
    """Weißer Schriftzug bündig in der Sichtseite (von vorn lesbar)."""
    plane = cq.Plane(origin=(x, y0, z), xDir=(1, 0, 0), normal=(0, -1, 0))
    return cq.Workplane(plane).text(s, h, -depth, combine=False, halign="center", valign="center", kind="bold")


def key_positions():
    left = [(LEFT_X, 118.0, "power"), (LEFT_X, 97.0, "A"), (LEFT_X, 77.0, "B")]
    n = len(KEY_COLS)
    right = [(x, z, PLACEHOLDER[i * n + j]) for i, z in enumerate(KEY_ROWS) for j, x in enumerate(KEY_COLS)]
    right += [(x, z, f"F{11 + k}") for k, (x, z) in enumerate(KEYS_EXTRA)]
    return left + right


def power_symbol(x, z):
    ring = ycyl(x, z, 8.0, -0.05, 0.3).cut(ycyl(x, z, 5.6, -1, 1))
    gap = box(x - 1.8, x + 1.8, -1, 1, z + 1, z + 5)
    return ring.cut(gap).union(box(x - 0.6, x + 0.6, -0.05, 0.3, z - 0.5, z + 4.8))


# ---------------------------------------------------------------- Teile

def housing():
    o = WALL
    shell = box(-o, W + o, -LIP, D, -o, H + o).edges("|Y").fillet(6.0)
    shell = shell.faces("<Y").edges().chamfer(1.0)
    shell = shell.cut(box(0, W, -LIP - 1, D - o, 0, H))
    # Lüftungsschlitze an den Seiten
    for side in (-o - 1, W - 1):
        for i in range(9):
            y = 40 + i * 7
            shell = shell.cut(box(side, side + o + 2, y, y + 3.5, 35, 105))
    # Lautsprechergitter im Deckel über dem Lautsprecher (Oval 39 × 27, quer)
    sx, sy = TOP_SPK
    for gx, gy in grille_points(18.0, 12.0):
        shell = shell.cut(cq.Workplane("XY").circle(1.0).extrude(o + 2).translate((sx + gx, sy + gy, H - 1)))
    return shell


def grille_points(a, b, pitch=3.2):
    pts = []
    for j in range(-6, 7):
        dv = j * pitch * math.sqrt(3) / 2
        for i in range(-8, 9):
            du = i * pitch + (pitch / 2 if j % 2 else 0)
            if (du / a) ** 2 + (dv / b) ** 2 <= 1:
                pts.append((du, dv))
    return pts


def bracket():
    """Bügel wie beim Mobilfunkgerät: Bodenplatte, Seitenarme, Rändelschrauben."""
    o = WALL
    plate = box(-o - 6, W + o + 6, 25, 95, -o - 10, -o - 7)
    parts = plate
    knobs = None
    for x0, x1, kx in ((-o - 6, -o - 3, -o - 9), (W + o + 3, W + o + 6, W + o + 9)):
        parts = parts.union(box(x0, x1, 25, 95, -o - 10, 60))
        k = (cq.Workplane("YZ").circle(9).extrude(6).translate((min(kx, kx + 0) - 3, 60, 52)))
        knobs = k if knobs is None else knobs.union(k)
    return parts, knobs


def front_panel():
    p = box(0, W, 0, T, 0, H)
    x0, x1, z0, z1 = WINDOW
    p = p.cut(box(x0, x1, -1, T + 1, z0, z1))
    w = CAP + 2 * CAP_CLEAR
    for x, z, _ in key_positions():
        p = p.cut(yrect(x, z, w, w, -1, T + 1, r=1.4))
    p = p.cut(ycyl(LEFT_X, 55.0, 7.0, -1, T + 1))                      # Klinke
    p = p.cut(box(LEFT_X - 8.3, LEFT_X + 8.3, -1, T + 1, 16.0, 29.6))  # RJ45
    p = p.cut(ycyl(*KNOB, 7.5, -1, T + 1))
    for x, z, _, _ in LEDS:
        p = p.cut(ycyl(x, z, 5.2, -1, T + 1))
    if SPK:
        for dx, dz in grille_points(18.0, 12.0):
            p = p.cut(ycyl(SPK[0] + dx, SPK[1] + dz, 2.0, -1, T + 1))
    return p


def labels():
    t = front_text("DigiFunk", GX, 14.0, 7.0)
    t = t.union(front_text("DK7EE", GX + 60, 14.0, 4.0))
    t = t.union(front_text("PHONES", LEFT_X, 46.0, 3.2))
    t = t.union(front_text("MIC", LEFT_X, 9.0, 3.2))
    for x, z, _, name in LEDS:
        t = t.union(front_text(name, x, z + 8, 3.2))
    return t


def caps_and_symbols():
    caps = syms = None
    for x, z, s in key_positions():
        c = yrect(x, z, CAP, CAP, 0, 3.3, r=1.0)
        caps = c if caps is None else caps.union(c)
        if s == "power":
            sym = power_symbol(x, z)
        elif s == "PTT":
            sym = front_text(s, x, z, 4.2)
        else:
            sym = front_text(s, x, z, 7.0 if len(s) == 1 else 5.5)
        syms = sym if syms is None else syms.union(sym)
    return caps, syms


def knob():
    x, z = KNOB
    k = ycyl(x, z, KNOB_D, -KNOB_H, -1.0).faces("<Y").edges().fillet(2.0)
    for i in range(36):
        a = 2 * math.pi * i / 36
        k = k.cut(ycyl(x + (KNOB_D / 2) * math.cos(a), z + (KNOB_D / 2) * math.sin(a), 2.0, -KNOB_H + 3, -1.0))
    skirt = ycyl(x, z, KNOB_D + 4, -2.0, 0.0)
    dot = ycyl(x, z + 12.0, 3.0, -KNOB_H - 0.05, -KNOB_H + 0.5)
    return k.union(skirt), dot


def display():
    glass = box(GLASS_X0, GLASS_X0 + GLASS_W, T, T + 2, GZ - GLASS_H / 2, GZ + GLASS_H / 2)
    x0, x1, z0, z1 = WINDOW
    screen = box(x0 + 1, x1 - 1, T - 0.05, T, z0 + 1, z1 - 1)
    return glass, screen


def jack_parts():
    nut = ycyl(LEFT_X, 55.0, 10.0, -1.2, 0).cut(ycyl(LEFT_X, 55.0, 6.0, -2, 1))
    hole = ycyl(LEFT_X, 55.0, 3.6, -0.5, 6)
    rj = box(LEFT_X - 8, LEFT_X + 8, T, T + 20, 16.3, 29.3).cut(box(LEFT_X - 6, LEFT_X + 6, T - 1, T + 15, 18.0, 27.0))
    insert = box(LEFT_X - 6, LEFT_X + 6, T + 8, T + 15, 18.0, 27.0)
    return nut, rj.union(insert)


def leds():
    return [(cq.Workplane("XZ").sphere(2.6).translate((x, -0.5, z)), c) for x, z, c, _ in LEDS]


def feet():
    """4 Füße unter dem Gehäuse, höher als der Bügel darunter."""
    f = None
    for x in (22.0, W - 22.0):
        for y in (8.0, D - 14.0):
            c = cq.Workplane("XY").circle(8).extrude(14).translate((x, y, -WALL - 14))
            f = c if f is None else f.union(c)
    return f


def scene():
    caps, syms = caps_and_symbols()
    br, knobs = bracket()
    glass, screen = display()
    nut, rj = jack_parts()
    knob_body, dot = knob()
    items = [(housing(), ANTHRAZIT), (br, ANTHRAZIT), (knobs, "#555a61"), (front_panel(), SCHWARZ),
             (caps, KAPPE), (syms, WEISS), (labels(), WEISS), (glass, "#0b0c0e"), (screen, "#1d4f7a"),
             (nut, "#b8bcc2"), (rj, "#8f959c"), (knob_body, "#2a2c30"), (dot, WEISS)]
    items += leds()
    items.append((feet(), "#202124"))
    return items


# ---------------------------------------------------------------- Ausgabe

def render(out_dir: Path, suffix: str = "") -> list[Path]:
    import pyvista as pv

    meshes = []
    for part, colour in scene():
        verts, tris = part.val().tessellate(0.08, 0.2)
        pts = [(v.x, v.y, v.z) for v in verts]
        faces = [c for t in tris for c in (3, *t)]
        meshes.append((pv.PolyData(pts, faces), colour))
    written = []
    views = {f"vorschau_gehaeuse_vorn{suffix}.png": ((W / 2, -900, H / 2), (W / 2, 0, H / 2), True),
             f"vorschau_gehaeuse_schraeg{suffix}.png": ((-260, -520, 330), (W / 2, D / 3, H / 3), False),
             f"vorschau_gehaeuse_oben{suffix}.png": ((W / 2, -330, 520), (W / 2, D / 2, H / 2), False)}
    for name, (pos, focal, parallel) in views.items():
        plot = pv.Plotter(off_screen=True, window_size=(1800, 1000))
        plot.set_background("white")
        for mesh, colour in meshes:
            plot.add_mesh(mesh, color=colour, smooth_shading=False, specular=0.25, ambient=0.25)
        plot.camera.position, plot.camera.focal_point, plot.camera.up = pos, focal, (0, 0, 1)
        if parallel:
            plot.enable_parallel_projection()
            plot.camera.parallel_scale = (W + 50) / 2 / 1.8
        else:
            plot.camera.zoom(1.25)
        path = out_dir / name
        plot.screenshot(str(path))
        plot.close()
        written.append(path)
    return written


if __name__ == "__main__":
    for cols, suffix in ((2, ""), (3, "_3spalten"), ("L", "_L")):
        use_variant(cols)
        for p in render(Path(__file__).parent, suffix):
            print(p)
