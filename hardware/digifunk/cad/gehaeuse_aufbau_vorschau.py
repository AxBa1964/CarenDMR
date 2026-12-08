"""DigiFunk – Ansichtsmodell des Gehäuse-Aufbaus (nur zum Anschauen, kein Druckmodell).

Vorschlag vom 08.12.2026: drei Hauptteile
  * Chassis: Boden + Rückwand (Pi 5, Soundkarte, USB-C-Einbaubuchse, Blöcke für den Bügel),
  * Frontblende als Montageplatte (L-Anordnung, Display, Tasten, Expander, Drehgeber, RJ45,
    Lautsprecher-Halter hinter dem Display), unten an den Boden geschraubt,
  * Haube: Deckel + beide Seiten, von oben übergestülpt, nur Lautsprechergitter, kein Kabel.
Tiefe 200 mm (Nutzer 08.12.2026). Innenbauteile sind vereinfachte Platzhalter
(Soundkarte: Größe noch offen; Expander-/Drehgeber-Platinen angenähert).

    python gehaeuse_aufbau_vorschau.py   → vorschau_aufbau_*.png

Koordinaten wie ``gehaeuse_vorschau.py``: X rechts (von vorn), Y nach hinten, Z oben.
Braucht ``cadquery`` und ``pyvista``.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import cadquery as cq

_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("_gehaeuse_vorschau", _here / "gehaeuse_vorschau.py")
gv = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gv
_spec.loader.exec_module(gv)
gv.use_variant("L")

W, H, T = gv.W, gv.H, gv.T
D = 200.0                     # Gehäusetiefe (Nutzer 08.12.2026)
WALL = 2.5                    # Haube
FLOOR = 3.0                   # Boden
REAR = 3.0                    # Rückwand
box, ycyl = gv.box, gv.ycyl

CHASSIS, HAUBE = "#5a6069", gv.ANTHRAZIT
PCB_GRUEN, PCB_BLAU, METALL, SCHWARZ = "#1f7a3a", "#1d4f9a", "#b8bcc2", "#17181a"


def zcyl(x, y, d, z0, z1):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


# ---------------------------------------------------------------- Chassis

PI_X0, PI_Y1 = 150.0, D - REAR - 1.0          # Pi 5: 56 breit (X), 85 lang (Y), USB/LAN zur Rückwand
PI_Y0, PI_Z = PI_Y1 - 85.0, 6.0
BRACKET_Y = (95.0, 165.0)                    # Bügel-Blöcke
BRACKET_SCREW = ((BRACKET_Y[0] + BRACKET_Y[1]) / 2, 52.0)


def chassis():
    floor = box(0, W, 0, D, -FLOOR, 0)
    rear = box(0, W, D - REAR, D, 0, H)
    c = floor.union(rear)
    # Ausschnitte Rückwand: 2 × USB, LAN (über dem Pi), USB-C-Einbaubuchse, Lüftung
    x = PI_X0
    for x0, x1, z1 in ((x + 3, x + 18, PI_Z + 18), (x + 21, x + 36, PI_Z + 18), (x + 38, x + 55, PI_Z + 16)):
        c = c.cut(box(x0, x1, D - REAR - 1, D + 1, PI_Z + 1, z1))
    c = c.cut(gv.yrect(240.0, 20.0, 10.0, 4.5, D - REAR - 1, D + 1, r=2.0))
    for i in range(10):
        c = c.cut(box(40 + i * 9, 44 + i * 9, D - REAR - 1, D + 1, 40, 110))
    # Lüftung im Boden unter dem Pi-Lüfter
    for i in range(6):
        c = c.cut(box(PI_X0 + 8, PI_X0 + 48, PI_Y0 + 25 + i * 6, PI_Y0 + 28 + i * 6, -FLOOR - 1, 1))
    # Pi-Abstandshalter (Raster 49 × 58), Soundkarten-Halter, Bügel-Blöcke, Halter für Blenden-Schrauben
    for dx in (3.5, 52.5):
        for dy in (3.5, 61.5):
            c = c.union(zcyl(PI_X0 + dx, PI_Y0 + 85 - dy, 6.0, 0, PI_Z).cut(zcyl(PI_X0 + dx, PI_Y0 + 85 - dy, 2.5, 0, PI_Z + 1)))
    c = c.union(box(225, 229, 120, 180, 0, 14)).union(box(281, 285, 120, 180, 0, 14))
    for x0, x1 in ((0, 10), (W - 10, W)):
        c = c.union(box(x0, x1, BRACKET_Y[0], BRACKET_Y[1], 0, 70))
    return c


def chassis_inside():
    """Pi 5 mit Lüfter und Buchsen, Soundkarte (Platzhalter), USB-C-Buchse."""
    x, y0, z = PI_X0, PI_Y0, PI_Z
    items = [(box(x, x + 56, y0, y0 + 85, z, z + 1.6), PCB_GRUEN),
             (box(x + 8, x + 48, y0 + 25, y0 + 65, z + 1.6, z + 10), "#9aa0a6")]       # aktiver Kühler
    for x0, x1, h in ((x + 3, x + 18, 16), (x + 21, x + 36, 16), (x + 38, x + 55, 14)):
        items.append((box(x0, x1, y0 + 85 - 17, y0 + 85 + 1, z + 1.6, z + 1.6 + h), METALL))
    items.append((box(x - 1, x + 9, y0 + 20, y0 + 30, z + 1.6, z + 4.8), METALL))         # USB-C am Pi
    items.append((box(227, 283, 125, 175, 2, 14), "#2f3338"))                              # Soundkarte (Platzhalter)
    items.append((gv.yrect(240.0, 20.0, 9.0, 3.6, D - REAR - 6, D - REAR, r=1.6), METALL))  # USB-C-Einbaubuchse
    return items


def feet():
    f = None
    for x in (22.0, W - 22.0):
        for y in (12.0, D - 16.0):
            c = zcyl(x, y, 16.0, -FLOOR - 14, -FLOOR)
            f = c if f is None else f.union(c)
    return f


def bracket():
    """Bügel unter dem Gerät, Arme außen an der Haube, Rändelschrauben in die Chassis-Blöcke."""
    y0, y1 = BRACKET_Y[0] + 5, BRACKET_Y[1] - 5
    o = WALL
    parts = box(-o - 6, W + o + 6, y0, y1, -FLOOR - 13, -FLOOR - 10)
    knobs = None
    ys, zs = BRACKET_SCREW
    for x0, x1, kx in ((-o - 6, -o - 3, -o - 12), (W + o + 3, W + o + 6, W + o + 6)):
        parts = parts.union(box(x0, x1, y0, y1, -FLOOR - 13, zs + 8))
        k = cq.Workplane("YZ").circle(9).extrude(6).translate((kx, ys, zs))
        knobs = k if knobs is None else knobs.union(k)
    return parts, knobs


# ---------------------------------------------------------------- Frontblende als Baugruppe

def front_assembly():
    caps, syms = gv.caps_and_symbols()
    glass, screen = gv.display()
    nut, _ = gv.jack_parts()
    knob_body, dot = gv.knob()
    panel = gv.front_panel()
    # Montage-Leiste unten (Schrauben von unten durch den Boden) und Seitenleisten (Haubenschrauben)
    panel = panel.union(box(8, W - 8, T, T + 12, 0, 6))
    for x0, x1 in ((0, 8), (W - 8, W)):
        panel = panel.union(box(x0, x1, T, T + 10, 8, H - 8))
    glass = box(gv.GLASS_X0, gv.GLASS_X0 + gv.GLASS_W, T, T + 6.2, gv.GZ - 50, gv.GZ + 50)
    pcb = box(gv.GLASS_X0 - 2, gv.GLASS_X0 + gv.GLASS_W + 2, T + 6.2, T + 9, gv.GZ - 60, gv.GZ + 60)
    plugs = box(gv.GLASS_X0 + gv.GLASS_W - 25, gv.GLASS_X0 + gv.GLASS_W + 25, T + 9, T + 17, gv.GZ + 20, gv.GZ + 40)
    items = [(panel, gv.SCHWARZ), (caps, gv.KAPPE), (syms, gv.WEISS), (gv.labels(), gv.WEISS),
             (glass, "#0b0c0e"), (screen, "#1d4f7a"), (pcb, PCB_BLAU), (plugs, METALL),
             (nut, METALL), (knob_body, "#2a2c30"), (dot, gv.WEISS)]
    items += gv.leds()
    # Tastenträger und Schalter hinter den Tasten
    keys = gv.key_positions()
    carriers = sw = None
    for x, z, _ in keys:
        c = box(x - 9.75, x + 9.75, 12.3, 15.3, z - 9.75, z + 9.75)
        s = box(x - 7, x + 7, 15.3, 23.0, z - 7, z + 7)
        carriers = c if carriers is None else carriers.union(c)
        sw = s if sw is None else sw.union(s)
    items += [(carriers, "#3a3d42"), (sw, "#8a6d3b")]
    # 2 × MCP23017 hinter den Tasten, Drehgeber-Platine hinter dem Knopf
    for z in (85.0, 30.0):
        items.append((box(272, 307, 32, 33.6, z, z + 30), PCB_BLAU))
    kx, kz = gv.KNOB
    items.append((box(kx - 10, kx + 10, T + 8, T + 9.6, kz - 13, kz + 13), PCB_GRUEN))
    # RJ45-Modul links unten (Platine waagerecht, 40 tief)
    x = gv.LEFT_X
    items.append((box(x - 17.1, x + 17.1, T, T + 40, 14.8, 16.4), PCB_GRUEN))
    items.append((box(x - 8, x + 8, T, T + 20, 16.4, 29.4), METALL))
    # Lautsprecher hinter dem Display, strahlt nach oben; Halter an der Blendenrückseite
    sx, sy = gv.TOP_SPK
    sy += 10
    items.append((box(sx - 34.75, sx + 34.75, sy - 15.5, sy + 15.5, H - 20, H - 2.5), "#2b2b2b"))
    holder = box(sx - 38, sx + 38, T, sy + 18, H - 23, H - 20).union(box(sx - 38, sx + 38, T, T + 3, H - 40, H - 20))
    items.append((holder, gv.SCHWARZ))
    return items


# ---------------------------------------------------------------- Haube

def hood():
    o = WALL
    shell = box(-o, W + o, -gv.LIP, D, -FLOOR, H + o).edges("|Y").fillet(6.0)
    shell = shell.faces("<Y").edges().chamfer(1.0)
    shell = shell.cut(box(0, W, -gv.LIP - 1, D + 1, -FLOOR - 1, H))
    for side in (-o - 1, W - 1):
        for i in range(14):
            y = 40 + i * 9
            if BRACKET_Y[0] - 4 < y < BRACKET_Y[1] + 4:
                continue
            shell = shell.cut(box(side, side + o + 2, y, y + 4, 35, 110))
        shell = shell.cut(cq.Workplane("YZ").circle(2.0).extrude(o + 2).translate((side, *BRACKET_SCREW)))
    sx, sy = gv.TOP_SPK
    sy += 10
    for gx, gy in gv.grille_points(18.0, 12.0):
        shell = shell.cut(zcyl(sx + gx, sy + gy, 2.0, H - 1, H + o + 1))
    return shell


# ---------------------------------------------------------------- Szenen

def _moved(items, dx=0.0, dy=0.0, dz=0.0):
    return [(part.translate((dx, dy, dz)), colour) for part, colour in items]


def scenes():
    front = front_assembly()
    base = [(chassis(), CHASSIS), (feet(), "#202124")] + chassis_inside()
    br, knobs = bracket()
    bracket_items = [(br, HAUBE), (knobs, "#555a61")]
    top = [(hood(), HAUBE)]
    return {
        "explosion": _moved(front, dy=-130) + base + _moved(top, dz=150) + _moved(bracket_items, dz=-70),
        "offen": front + base,
        "zu": front + base + bracket_items + top,
        "blende_hinten": front,
    }


VIEWS = {
    "explosion": ((-330, -620, 520), (W / 2, D / 3, H / 2), 1.0),
    "offen": ((W + 380, D * 0.3, 560), (W / 2, D / 2, 40), 0.9),
    "zu": ((-260, -560, 330), (W / 2, D / 3, H / 3), 1.2),
    "rueckseite": ((W + 200, D + 480, 260), (W / 2, D / 2, H / 3), 1.2),
    "blende_hinten": ((W + 120, 420, 260), (W / 2, 0, H / 2), 1.25),
}


def render(out_dir: Path) -> list[Path]:
    import pyvista as pv

    cache: dict[int, object] = {}

    def mesh(part):
        key = id(part)
        if key not in cache:
            verts, tris = part.val().tessellate(0.1, 0.25)
            cache[key] = pv.PolyData([(v.x, v.y, v.z) for v in verts], [c for t in tris for c in (3, *t)])
        return cache[key]

    sc = scenes()
    sc["rueckseite"] = sc["zu"]
    written = []
    for name, (pos, focal, zoom) in VIEWS.items():
        plot = pv.Plotter(off_screen=True, window_size=(1800, 1100))
        plot.set_background("white")
        for part, colour in sc[name]:
            plot.add_mesh(mesh(part), color=colour, smooth_shading=False, specular=0.25, ambient=0.25)
        plot.camera.position, plot.camera.focal_point, plot.camera.up = pos, focal, (0, 0, 1)
        plot.reset_camera_clipping_range()
        plot.camera.zoom(zoom)
        path = out_dir / f"vorschau_aufbau_{name}.png"
        plot.screenshot(str(path))
        plot.close()
        written.append(path)
    return written


if __name__ == "__main__":
    for p in render(_here):
        print(p)
