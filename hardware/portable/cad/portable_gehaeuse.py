"""DigiFunkPortable – erster Gehäuseentwurf (0.2.1.393, Wunsch Axel 19.12.2026).

Handgerät hochkant wie ein Handy, Anordnung nach AnyTone: vorne oben das 3,5"-Display,
darunter Lautsprecher und Mikrofon, links nur die PTT (groß, eigene Farbe), vorn unter dem Display „DK7EE“ in Schreibschrift, oben links Ein/Aus, oben rechts Antenne,
rechts USB-C zum Laden. Zwei Schalen (vorne/hinten), 4 Schrauben M2,5 von hinten.

Maße aus ``docs/portable/hardware/HARDWARE_PORTABLE.md``. Geschätzt (nicht gemessen):
LTE ohne Steckleiste 8 mm, Sabrent ohne Gehäuse, Lochabstand der Lautsprecherlaschen
(Lautsprecher wird vorerst eingeklebt).

Annahme: Die Steckleiste des Displays liegt hochkant rechts, der Zero sitzt also hinter der
rechten Displayhälfte; links bleibt Platz für Soundkarte, Verstärker und die PTT.

Koordinaten: X nach rechts (von vorn gesehen), Y nach hinten (Y = 0 Sichtseite), Z nach oben.

    python portable_gehaeuse.py          → out/stl/*.stl, out/step/*.step
    python portable_gehaeuse.py --bilder → zusätzlich vorschau_*.png (braucht pyvista)
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "keypad" / "cad"))
import tastenfeld as tf  # noqa: E402  (write_3mf)

# Schreibschrift wie beim DigiFunk („Pacifico“, SIL OFL 1.1)
FONT_SCRIPT = HERE.parents[1] / "digifunk" / "cad" / "fonts" / "Pacifico-Regular.ttf"
LOGO_TEXT, LOGO_MAX_W, LOGO_DEPTH = "DK7EE", 40.0, 0.6

# ---------------------------------------------------------------- Außenmaß
W, T, L = 64.0, 36.0, 158.0          # Breite, Dicke, Länge
WALL = 2.0
CORNER_R = 6.0                       # Ecken von vorn gesehen
SPLIT = 20.0                         # Trennfuge vordere/hintere Schale


@dataclass(frozen=True)
class Part:
    name: str
    x: float
    y: float
    z: float
    w: float                         # X
    d: float                         # Y (Dicke)
    h: float                         # Z
    colour: str

    def box(self) -> cq.Workplane:
        return (cq.Workplane("XY").box(self.w, self.d, self.h, centered=False)
                .translate((self.x, self.y, self.z)))


# ---------------------------------------------------------------- Bauteile (Platzhalter)
DISPLAY = Part("display", (W - 56.0) / 2, WALL, L - WALL - 1.5 - 85.5, 56.0, 6.4, 85.5, "#1b3f8f")
# sichtbare Fläche: Rand unten 2,5, seitlich je 2,5, oben 8 mm (gemessen 19.12.)
WINDOW = (DISPLAY.x + 2.5, DISPLAY.x + 56.0 - 2.5, DISPLAY.z + 2.5, DISPLAY.z + 85.5 - 8.0)
ZERO = Part("zero_2w", DISPLAY.x + 56.0 - 30.0, DISPLAY.y + 6.4, 83.0, 30.0, 25.5 - 6.4, 65.0, "#1a7a3a")
IP5328P = Part("ip5328p", W - WALL - 0.5 - 32.5, ZERO.y + ZERO.d + 0.5, 80.0, 32.5, 5.7, 65.0, "#c0392b")
SOUND = Part("sabrent_pam8302", 9.5, DISPLAY.y + 6.4 + 1.0, 95.0, 20.0, 8.0, 45.0, "#7f8c8d")
BATTERY = Part("akku", (W - 40.0) / 2, T - WALL - 12.0, 8.0, 40.0, 12.0, 65.0, "#e5a823")
LTE = Part("lte_a7670x", WALL + 1.0, BATTERY.y - 0.5 - 8.0, 8.0, 30.5, 8.0, 65.0, "#16325c")
SPEAKER = Part("lautsprecher", W - WALL - 0.5 - 28.0, WALL, 12.0, 28.0, 15.0, 31.0, "#222222")
PTT_SWITCH = Part("ptt_schalter", WALL + 1.2, 9.0, 100.0, 5.8, 6.5, 12.8, "#bdc3c7")
POWER = Part("ein_aus_kcd11", 9.5, 9.5, L - 14.0, 14.8, 10.3, 14.0, "#111111")

PARTS = (DISPLAY, ZERO, IP5328P, SOUND, BATTERY, LTE, SPEAKER, PTT_SWITCH, POWER)

# Öffnungen
PTT_SLOT = (9.0, 36.0)               # Y-Breite, Z-Länge der Seitentaste (links), Enden rund
PTT_Y = 12.0                         # Mitte der Taste hinter der Front
PTT_Z = PTT_SWITCH.z + PTT_SWITCH.h / 2
USBC = (9.5, 3.8)                    # Z × Y, rechts in Höhe der IP5328P-Mitte
USBC_Z = IP5328P.z + IP5328P.h / 2
ANT_X, ANT_Y, ANT_D = 46.0, 30.0, 6.5  # SMA-Buchse oben rechts hinten (LTE-Antenne, Option)
MIC = (16.0, 20.0, 1.5)              # X, Z, Ø (vorn unten links)
LED_Z = IP5328P.z + 20.0             # Fenster für die Lade-LEDs hinten
BOSSES = ((5.5, 4.5), (W - 5.5, 4.5), (5.5, L - 4.5), (W - 5.5, L - 4.5))   # X, Z


def outer() -> cq.Workplane:
    return (cq.Workplane("XZ").rect(W, L, centered=False).extrude(-T)
            .edges("|Y").fillet(CORNER_R).faces("<Y or >Y").edges().fillet(1.5))


def cavity() -> cq.Workplane:
    return (cq.Workplane("XZ").center(WALL, WALL).rect(W - 2 * WALL, L - 2 * WALL, centered=False)
            .extrude(-(T - 2 * WALL)).translate((0, WALL, 0)).edges("|Y").fillet(CORNER_R - WALL))


def _ycyl(x: float, z: float, d: float, y0: float, y1: float) -> cq.Workplane:
    return cq.Workplane("XZ").center(x, z).circle(d / 2).extrude(-(y1 - y0)).translate((0, y0, 0))


def _box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def shell() -> cq.Workplane:
    body = outer().cut(cavity())
    for x, z in BOSSES:
        body = body.union(_ycyl(x, z, 6.0, 9.0, T - WALL))
    return body


def openings(body: cq.Workplane) -> cq.Workplane:
    x0, x1, z0, z1 = WINDOW
    body = body.cut(_box(x0, x1, -1, WALL + 0.1, z0, z1))                       # Displayfenster
    for i in range(7):                                                          # Lautsprechergitter
        for j in range(6):
            x = SPEAKER.x + 4.0 + j * 4.0
            z = SPEAKER.z + 4.0 + i * 3.9
            body = body.cut(_ycyl(x, z, 2.2, -1, WALL + 0.1))
    body = body.cut(_ycyl(MIC[0], MIC[1], MIC[2], -1, WALL + 0.1))             # Mikrofon
    body = body.cut(_ptt_slot(0.0).extrude(WALL + 2).translate((-1, 0, 0)))    # PTT links
    body = body.cut(logo())                                                     # Schrift vertieft
    uz, uy = USBC                                                               # USB-C rechts
    yc = IP5328P.y + IP5328P.d / 2
    body = body.cut(_box(W - WALL - 0.1, W + 1, yc - uy / 2, yc + uy / 2, USBC_Z - uz / 2, USBC_Z + uz / 2))
    body = body.cut(_box(POWER.x, POWER.x + POWER.w, POWER.y, POWER.y + POWER.d, L - WALL - 0.1, L + 1))
    body = body.cut(cq.Workplane("XY").center(ANT_X, ANT_Y).circle(ANT_D / 2).extrude(WALL + 2)
                    .translate((0, 0, L - WALL - 1)))                           # Antenne oben
    for k in range(4):                                                          # Lade-LEDs hinten
        body = body.cut(_ycyl(IP5328P.x + 8.0 + k * 5.0, LED_Z, 1.8, T - WALL - 0.1, T + 1))
    for x, z in BOSSES:                                                         # Schrauben M2,5
        body = body.cut(_ycyl(x, z, 2.2, 9.0, SPLIT))
        body = body.cut(_ycyl(x, z, 2.8, SPLIT, T + 1))
        body = body.cut(_ycyl(x, z, 5.0, T - 2.0, T + 1))
    return body


def halves() -> dict[str, cq.Workplane]:
    body = openings(shell())
    front = body.intersect(_box(-5, W + 5, -5, SPLIT, -5, L + 5))
    back = body.intersect(_box(-5, W + 5, SPLIT, T + 5, -5, L + 5))
    return {"schale_vorne": front, "schale_hinten": back}


def _ptt_slot(grow: float) -> cq.Workplane:
    pw, pl = PTT_SLOT
    return (cq.Workplane("YZ").center(PTT_Y, PTT_Z)
            .slot2D(pl + 2 * grow, pw + 2 * grow, angle=90))


def ptt_key() -> cq.Workplane:
    """Große Seitentaste (eigene Farbe): 1,5 mm außen vorstehend, innen ein Kragen, der sie hält."""
    cap = _ptt_slot(-0.3).extrude(WALL + 1.5).translate((-1.5, 0, 0))
    collar = _ptt_slot(1.2).extrude(1.0).translate((WALL, 0, 0))
    key = cap.union(collar)
    for k in range(5):                                                          # Noppen
        key = key.union(cq.Workplane("YZ").center(PTT_Y, PTT_Z - 12 + k * 6).circle(1.2).extrude(-0.8)
                        .translate((-1.5, 0, 0)))
    return key


def logo() -> cq.Workplane:
    """„DK7EE“ in Schreibschrift mittig zwischen Display und Lautsprechergitter, 0,6 mm tief (2. Farbe)."""
    plane = cq.Plane(origin=(0, -0.01, 0), xDir=(1, 0, 0), normal=(0, -1, 0))
    size = 12.0
    text = cq.Workplane(plane).text(LOGO_TEXT, size, -(LOGO_DEPTH + 0.01), combine=False,
                                    halign="center", valign="center", fontPath=str(FONT_SCRIPT))
    bb = text.val().BoundingBox()
    if bb.xlen > LOGO_MAX_W:
        size *= LOGO_MAX_W / bb.xlen
        text = cq.Workplane(plane).text(LOGO_TEXT, size, -(LOGO_DEPTH + 0.01), combine=False,
                                        halign="center", valign="center", fontPath=str(FONT_SCRIPT))
        bb = text.val().BoundingBox()
    grille_top = SPEAKER.z + 4.0 + 6 * 3.9 + 1.1
    zc = (WINDOW[2] + grille_top) / 2
    return text.translate((W / 2 - (bb.xmin + bb.xmax) / 2, 0, zc - (bb.zmin + bb.zmax) / 2))


def export(out: Path) -> list[Path]:
    written = []
    h = halves()
    parts = {**h, "ptt_taste": ptt_key(), "schale_vorne_schrift": logo()}
    for name, wp in parts.items():
        for ext, sub in (("stl", "stl"), ("step", "step")):
            path = out / sub / f"{name}.{ext}"
            path.parent.mkdir(parents=True, exist_ok=True)
            cq.exporters.export(wp, str(path))
            written.append(path)
    (out / "3mf").mkdir(parents=True, exist_ok=True)                            # zweifarbig: Schale + Schrift
    written.append(tf.write_3mf(out / "3mf" / "schale_vorne.3mf", "schale_vorne",
                                [("koerper", h["schale_vorne"], "#D0D3D4"), ("schrift", logo(), "#1A1A1A")]))
    return written


def scene(explode: float = 0.0, without_back: bool = False):
    h = halves()
    items = [(h["schale_vorne"], "#d0d3d4", 1.0)]
    if not without_back:
        items.append((h["schale_hinten"].translate((0, explode, 0)), "#aab2b7", 1.0))
    items.append((ptt_key(), "#e67e22", 1.0))
    items.append((logo(), "#1a1a1a", 1.0))
    for p in PARTS:
        items.append((p.box().translate((0, explode * 0.5 if p.y > SPLIT - 6 else 0, 0)), p.colour, 1.0))
    return items


def render(out_dir: Path) -> list[Path]:
    import pyvista as pv

    def meshes(items):
        result = []
        for wp, colour, opacity in items:
            verts, tris = wp.val().tessellate(0.05, 0.2)
            pts = [(v.x, v.y, v.z) for v in verts]
            faces = [c for t in tris for c in (3, *t)]
            result.append((pv.PolyData(pts, faces), colour, opacity))
        return result

    closed = meshes(scene())
    views = {
        "vorschau_vorn.png": (closed, (W / 2, -600, L / 2), (W / 2, 0, L / 2), True),
        "vorschau_schraeg.png": (closed, (-260, -330, L + 120), (W / 2, T / 2, L / 2), False),
        "vorschau_hinten.png": (closed, (W + 240, T + 300, L + 60), (W / 2, T / 2, L / 2), False),
        "vorschau_innen.png": (meshes(scene(without_back=True)), (W + 200, T + 320, L + 40),
                               (W / 2, T / 2, L / 2), False),
        "vorschau_explosion.png": (meshes(scene(explode=60.0)), (-300, 260, L + 80),
                                   (W / 2, T / 2 + 40, L / 2), False),
    }
    written = []
    for name, (ms, pos, focal, parallel) in views.items():
        plot = pv.Plotter(off_screen=True, window_size=(1200, 1400))
        plot.set_background("white")
        for mesh, colour, opacity in ms:
            plot.add_mesh(mesh, color=colour, opacity=opacity, smooth_shading=False, specular=0.25, ambient=0.3)
        plot.camera.position, plot.camera.focal_point, plot.camera.up = pos, focal, (0, 0, 1)
        if parallel:
            plot.enable_parallel_projection()
            plot.camera.parallel_scale = L / 2 + 10
        else:
            plot.reset_camera_clipping_range()
            plot.camera.zoom(1.1)
        path = out_dir / name
        plot.screenshot(str(path))
        plot.close()
        written.append(path)
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bilder", action="store_true")
    args = ap.parse_args()
    for p in export(HERE / "out"):
        print(p)
    if args.bilder:
        for p in render(HERE):
            print(p)
