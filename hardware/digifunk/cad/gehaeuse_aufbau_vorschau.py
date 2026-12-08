"""DigiFunk – Ansichtsmodell des Gehäuse-Aufbaus (nur zum Anschauen, kein Druckmodell).

Vorschlag vom 08.12.2026: drei Hauptteile
  * Chassis: Boden + Rückwand (Pi 5 im Gehäuse mittig, Soundkarte, Netzkabel mit Zugentlastung),
  * Frontblende als Montageplatte (L-Anordnung, Display, Tasten, Expander, Drehgeber, RJ45,
    Lautsprecher-Halter hinter dem Display), unten an den Boden geschraubt,
  * Haube: Deckel + beide Seiten, von oben übergestülpt, nur Lautsprechergitter, kein Kabel.
Tiefe 200 mm, Standgerät ohne Bügel (Nutzer 08.12.2026). Innenbauteile sind vereinfachte Platzhalter
(Soundkarte: Größe noch offen; Expander-/Drehgeber-Platinen angenähert).

    python gehaeuse_aufbau_vorschau.py   → vorschau_aufbau_*.png

Koordinaten wie ``gehaeuse_vorschau.py``: X rechts (von vorn), Y nach hinten, Z oben.
Braucht ``cadquery`` und ``pyvista``.
"""
from __future__ import annotations

import importlib.util
import math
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

# Pi 5 ohne Gehäuse, nur Platine mit Active Cooler, mittig auf dem Boden (Nutzer 08.12.2026): USB nach links
# (Touch-USB des Displays, Soundkarte), HDMI und USB-C nach hinten. Platzbedarf mit Steckern:
# 135 mm quer (X) einschließlich USB-Steckern, 120 mm (Y) einschließlich HDMI-Steckern.
PI_ZONE = (135.0, 120.0)
PI_ZX0 = (W - PI_ZONE[0]) / 2                 # 91,5
PI_ZY0 = 60.0                                 # vor der Zone Platz für Frontbauteile (RJ45 bis 43)
PCB = (85.0, 56.0)                            # Pi 5: Platine 85 × 56, Löcher 58 × 49, 3,5 vom Rand, M2,5
PI_X0 = PI_ZX0 + PI_ZONE[0] - PCB[0]           # Platine rechts in der Zone, USB-Stecker links davor
PI_Z = 6.0                                     # Abstandshalter
CASE_X0 = PI_X0
STRAIN = (PI_ZX0 + 135.0 - 11.2, 30.0)              # Kabeleinführung mit Zugentlastung in der Rückwand (X, Z)


def chassis():
    floor = box(0, W, 0, D, -FLOOR, 0)
    rear = box(0, W, D - REAR, D, 0, H)
    c = floor.union(rear)
    # Rückwand: Durchführung für das Netzteilkabel, Lüftung
    c = c.cut(gv.ycyl(STRAIN[0], STRAIN[1], 8.0, D - REAR - 1, D + 1))
    for i in range(10):
        c = c.cut(box(40 + i * 9, 44 + i * 9, D - REAR - 1, D + 1, 40, 110))
    # Lüftung im Boden unter dem Pi-Gehäuse
    for i in range(6):
        y = PI_ZY0 + 12 + i * 7
        c = c.cut(box(PI_X0 + 20, PI_X0 + 77, y, y + 3, -FLOOR - 1, 1))
    # Zugentlastung innen: Sockel mit Klemmbügel
    c = c.union(box(STRAIN[0] - 12, STRAIN[0] + 12, D - REAR - 14, D - REAR, 0, STRAIN[1] - 6))
    return c


def chassis_inside():
    """Pi 5 (Platine, Active Cooler angenähert, Buchsen), Stecker, Soundkarte (Platzhalter), Netzkabel."""
    x0, y0, z = PI_X0, PI_ZY0, PI_Z
    pw, pd = PCB
    items = [(box(x0, x0 + pw, y0, y0 + pd, z, z + 1.6), PCB_GRUEN)]
    # Abstandshalter M2,5 (Lochbild 58 × 49, Löcher 3,5 vom Rand, USB-Seite links)
    for hx in (x0 + pw - 3.5, x0 + pw - 61.5):
        for hy in (y0 + 3.5, y0 + 52.5):
            items.append((zcyl(hx, hy, 5.0, 0, z), "#c9a227"))
    items.append((box(x0 + pw - 65, x0 + pw - 8, y0 + 8, y0 + 48, z + 1.6, z + 14), "#9aa0a6"))   # Active Cooler (angenähert)
    # Buchsen links: LAN, 2 × USB-Doppelbuchse (angenähert)
    for i, h in enumerate((13.5, 16.0, 16.0)):
        yy = y0 + 3 + i * 17.5
        items.append((box(x0 - 3, x0 + 18, yy, yy + 15, z + 1.6, z + 1.6 + h), METALL))
    # USB-Stecker links (Touch, Soundkarte), Kabel weiter nach links
    for i in range(2):
        yy = y0 + 21 + i * 17.5
        items.append((box(PI_ZX0 + 25, x0 - 3, yy + 1, yy + 14, z + 4, z + 11), SCHWARZ))
        items.append((box(PI_ZX0, PI_ZX0 + 25, yy + 5, yy + 9, z + 6, z + 9), SCHWARZ))
    # hinten: USB-C und 2 × Micro-HDMI mit Steckern (Lage angenähert)
    for cx in (x0 + pw - 11.2, x0 + pw - 25.8, x0 + pw - 39.2):
        items.append((box(cx - 4.5, cx + 4.5, y0 + pd - 1, y0 + pd + 30, z + 1.6, z + 7), SCHWARZ))
    cw, cd = pw, pd
    # Netzkabel: von der Rückwand durch die Zugentlastung zum USB-C-Stecker
    sx, sz = STRAIN
    ux = x0 + pw - 11.2
    items.append((gv.ycyl(sx, sz, 5.0, D - REAR - 20, D + 25), SCHWARZ))
    items.append((box(sx - 14, sx + 14, D - REAR - 20, D - REAR - 14, sz - 6, sz + 6), METALL))   # Klemmbügel
    items.append((box(min(ux, sx) - 2, max(ux, sx) + 2, D - REAR - 22, D - REAR - 18, z + 2, z + 6), SCHWARZ))
    items.append((gv.ycyl(sx, z + 4, 4.0, D - REAR - 22, D - REAR - 20).union(box(sx - 2, sx + 2, D - REAR - 22, D - REAR - 18, z + 2, sz)), SCHWARZ))
    items.append((box(ux - 2, ux + 2, y0 + pd + 30, D - REAR - 18, z + 2, z + 6), SCHWARZ))
    # Soundkarte (UGREEN, Maße noch offen – Platzhalter) links vom Pi
    items.append((box(25, 85, y0 + 30, y0 + 55, 0, 15), "#2f3338"))
    # Platzbedarf des Pi (135 × 120) als dünner Rahmen auf dem Boden
    zx1, zy1 = PI_ZX0 + PI_ZONE[0], PI_ZY0 + PI_ZONE[1]
    frame = box(PI_ZX0, zx1, PI_ZY0, zy1, 0, 0.6).cut(box(PI_ZX0 + 1.5, zx1 - 1.5, PI_ZY0 + 1.5, zy1 - 1.5, -1, 1))
    items.append((frame, "#f0c040"))
    return items


def feet():
    f = None
    for x in (22.0, W - 22.0):
        for y in (12.0, D - 16.0):
            c = zcyl(x, y, 16.0, -FLOOR - 14, -FLOOR)
            f = c if f is None else f.union(c)
    return f


# ---------------------------------------------------------------- Beschriftung (Wunsch 08.12.2026)

# links: Ein/Aus, Stumm, REC; rechts 2 × 6 Zeile für Zeile; 3 × 3 unter dem Knopf F1–F9; PTT ganz unten rechts
LEFT_KEYS = ("power", "mute", "REC")
RIGHT_KEYS = ("tg_back", "tg_fwd", "minus", "plus", "disk", "heart", "DMR", "YSF", "FN", "AGC", "FUNC", "PTT")
MIC = (206.0, 24.0)               # eingebautes Mikrofon: unten rechts neben dem Display, weit weg vom Lautsprecher


def key_positions():
    left = [(gv.LEFT_X, z, s) for z, s in zip((118.0, 97.0, 77.0), LEFT_KEYS)]
    right = [(x, z, RIGHT_KEYS[i * 2 + j]) for i, z in enumerate(gv.KEY_ROWS) for j, x in enumerate(gv.KEY_COLS)]
    right += [(x, z, f"F{k + 1}") for k, (x, z) in enumerate(gv.KEYS_EXTRA)]
    return left + right


gv.key_positions = key_positions          # damit die Blende die Öffnungen an denselben Stellen schneidet


def _flat(wp):
    """2D-Form in der Ebene XZ (absolute X, Z) als weißes Zeichen bündig in der Kappenfront."""
    return wp.extrude(-0.35).translate((0, -0.05, 0))


def _poly(pts):
    return _flat(cq.Workplane("XZ").polyline(pts).close())


def _rect(x, z, w, h):
    return _flat(cq.Workplane("XZ").center(x, z).rect(w, h))


def symbol(x, z, s):
    if s == "power":
        return gv.power_symbol(x, z)
    if s in ("tg_back", "tg_fwd"):
        d = -1 if s == "tg_back" else 1
        return _poly([(x - 3.5 * d, z - 4), (x - 3.5 * d, z + 4), (x + 3.5 * d, z)])
    if s == "plus":
        return _rect(x, z, 8, 1.6).union(_rect(x, z, 1.6, 8))
    if s == "minus":
        return _rect(x, z, 8, 1.6)
    if s == "disk":                         # Diskette: Umriss mit Ecke, Schieber oben, Etikett unten
        outer = _poly([(x - 4.5, z - 4.5), (x + 4.5, z - 4.5), (x + 4.5, z + 3.2), (x + 3.2, z + 4.5), (x - 4.5, z + 4.5)])
        hole = _rect(x - 0.4, z + 2.6, 5.2, 3.0).union(_rect(x, z - 2.0, 6.4, 3.6))
        return outer.cut(hole.translate((0, -0.5, 0)).union(hole)).union(_rect(x + 1.2, z + 2.6, 1.1, 2.2))
    if s == "heart":
        lobes = (_flat(cq.Workplane("XZ").center(x - 2.0, z + 1.4).circle(2.35))
                 .union(_flat(cq.Workplane("XZ").center(x + 2.0, z + 1.4).circle(2.35))))
        return lobes.union(_poly([(x - 4.2, z + 0.6), (x + 4.2, z + 0.6), (x, z - 4.6)]))
    if s == "mute":                         # Lautsprecher mit Kreuz
        spk = _poly([(x - 5, z - 1.6), (x - 3, z - 1.6), (x, z - 4), (x, z + 4), (x - 3, z + 1.6), (x - 5, z + 1.6)])
        a = cq.Workplane("XZ").center(x + 3, z).rect(5.2, 1.1).extrude(-0.35)
        cross = a.rotate((x + 3, 0, z), (x + 3, 1, z), 45).union(a.rotate((x + 3, 0, z), (x + 3, 1, z), -45))
        return spk.union(cross.translate((0, -0.05, 0)))
    size = 4.2 if len(s) >= 4 else 4.6 if len(s) == 3 else 5.5
    return gv.front_text(s, x, z, size)


def caps_and_symbols():
    caps = syms = None
    for x, z, s in key_positions():
        c = gv.yrect(x, z, gv.CAP, gv.CAP, 0, 3.3, r=1.0)
        caps = c if caps is None else caps.union(c)
        sym = symbol(x, z, s)
        syms = sym if syms is None else syms.union(sym)
    return caps, syms


def mic_holes(panel):
    """Mikrofon: 7 Löcher Ø 1,5 vorn, hinten Tasche Ø 6,4 für die Kapsel (6 × 4,5) in Schaumstoff."""
    x, z = MIC
    pts = [(0.0, 0.0)] + [(2.2 * math.cos(math.radians(a)), 2.2 * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    for dx, dz in pts:
        panel = panel.cut(ycyl(x + dx, z + dz, 1.5, -1, T + 1))
    return panel


# ---------------------------------------------------------------- Frontblende als Baugruppe

def front_assembly():
    caps, syms = caps_and_symbols()
    glass, screen = gv.display()
    nut, _ = gv.jack_parts()
    knob_body, _ = gv.knob()
    kx, kz = gv.KNOB                                                  # weißer Strich statt Punkt
    dot = box(kx - 0.9, kx + 0.9, -gv.KNOB_H - 0.05, -gv.KNOB_H + 0.5, kz + 6.0, kz + 15.5)
    panel = mic_holes(gv.front_panel())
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
    mx, mz = MIC
    items.append((ycyl(mx, mz, 14.0, T, T + 6), "#4a4a4a"))           # Schaumstoff-Ring hinter der Blende
    items.append((ycyl(mx, mz, 6.0, T, T + 4.5), METALL))              # Kapsel Ø 6 × 4,5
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
    # 2 × MCP23017 (Platine 27 × 22 × 3) mit aufgesteckten Dupont-Steckern
    for z in (85.0, 30.0):
        items.append((box(278, 300, 30, 33, z, z + 27), PCB_BLAU))
        items.append((box(279, 299, 33, 47, z + 2, z + 6), SCHWARZ))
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
            shell = shell.cut(box(side, side + o + 2, y, y + 4, 35, 110))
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
    top = [(hood(), HAUBE)]
    return {
        "explosion": _moved(front, dy=-130) + base + _moved(top, dz=150),
        "offen": front + base,
        "zu": front + base + top,
        "blende_hinten": front,
        "vorn": front + base + top,
    }


VIEWS = {
    "explosion": ((-330, -620, 520), (W / 2, D / 3, H / 2), 1.0),
    "offen": ((W + 380, D * 0.3, 560), (W / 2, D / 2, 40), 0.9),
    "zu": ((-260, -560, 330), (W / 2, D / 3, H / 3), 1.2),
    "rueckseite": ((W + 200, D + 480, 260), (W / 2, D / 2, H / 3), 1.2),
    "blende_hinten": ((W + 120, 420, 260), (W / 2, 0, H / 2), 1.25),
    "grundriss": ((W / 2, D / 2, 900), (W / 2, D / 2, 0), 1.0),
    "vorn": ((W / 2, -1200, H / 2), (W / 2, 0, H / 2), 2.6),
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
    sc["grundriss"] = sc["offen"]
    written = []
    for name, (pos, focal, zoom) in VIEWS.items():
        plot = pv.Plotter(off_screen=True, window_size=(1800, 1100))
        plot.set_background("white")
        for part, colour in sc[name]:
            plot.add_mesh(mesh(part), color=colour, smooth_shading=False, specular=0.25, ambient=0.25)
        up = (0, 1, 0) if name == "grundriss" else (0, 0, 1)      # Draufsicht: vorn unten im Bild
        plot.camera.position, plot.camera.focal_point, plot.camera.up = pos, focal, up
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
