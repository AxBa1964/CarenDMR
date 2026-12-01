"""Vorschaubilder für das Mikrofongehäuse.

    python vorschau.py

- ``vorschau_schnitt.png``: Schnitt durch die Mitte (Ebene y = 0), gerastert
  über Punkt-in-Körper-Tests – zeigt die echten Teile, keine Zeichnung.
- ``vorschau_sockel.svg``, ``vorschau_kappe.svg``, ``vorschau_halbschnitt.svg``:
  Ansichten mit Kanten (CadQuery-SVG).
"""
from __future__ import annotations

from pathlib import Path

import cadquery as cq
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

import mikrofon_gehaeuse as g  # noqa: E402

HERE = Path(__file__).resolve().parent
STEP = 0.1  # mm Raster


def _solids(m: g.MicParams) -> list[tuple[str, str, cq.Shape]]:
    built = g.parts(m)
    asm = g.assembly(m, built)
    colors = {"sockel": "#8fa9c8", "ring": "#c88f8f", "kappe": "#3a3a3a", "platzhalter_platine": "#1a7a3a",
              "platzhalter_inmp441": "#d9b310", "platzhalter_mutter": "#a0a0a0",
              "platzhalter_schwanenhals": "#6b5b4b"}
    out = []
    for child in asm.children:
        shape = child.obj.val() if isinstance(child.obj, cq.Workplane) else child.obj
        shape = shape.moved(child.loc)
        out.append((child.name, colors[child.name], shape))
    return out


def section_png(m: g.MicParams, path: Path) -> Path:
    xs = np.arange(-13.0, 13.0 + STEP / 2, STEP)
    zs = np.arange(-6.0, m.cap_z1() + 1.0, STEP)
    grid = np.zeros((len(zs), len(xs)), dtype=int)
    solids = _solids(m)
    for idx, (_name, _color, shape) in enumerate(solids, start=1):
        bb = shape.BoundingBox()
        for i, z in enumerate(zs):
            if not bb.zmin - STEP <= z <= bb.zmax + STEP:
                continue
            for j, x in enumerate(xs):
                if grid[i, j] or not bb.xmin - STEP <= x <= bb.xmax + STEP:
                    continue
                if shape.isInside(cq.Vector(float(x), 0.0, float(z)), 1e-4):
                    grid[i, j] = idx
    cmap = ListedColormap(["#ffffff"] + [c for _n, c, _s in solids])
    fig, ax = plt.subplots(figsize=(9, 7), dpi=140)
    ax.imshow(grid, origin="lower", cmap=cmap, vmin=0, vmax=len(solids), interpolation="nearest",
              extent=(xs[0] - STEP / 2, xs[-1] + STEP / 2, zs[0] - STEP / 2, zs[-1] + STEP / 2))
    ax.set_aspect("equal")
    ax.set_xlabel("mm")
    ax.set_ylabel("mm (Schwanenhals unten, Mikrofon oben)")
    ax.set_title(f"Mikrofongehäuse INMP441 – Schnitt durch die Mitte\n"
                 f"außen Ø{m.cap_d():.1f} × {m.cap_z1():.1f} mm")
    ax.grid(color="#dddddd", linewidth=0.4)
    ax.set_axisbelow(True)
    notes = [
        (m.cap_z1() - m.front_t / 2, "Lochgitter (Kappe, Tastrille darunter)"),
        (m.sock_h() + m.foam_h / 2, "Schaumstoff 3 mm (zusammengedrückt 2)"),
        (m.sock_h() - m.pcb_t / 2, "Platine Ø14 im Ring (rot), 0,7 mm Auflage"),
        (m.seat_z0() - 0.5, "INMP441 (Rückseite)"),
        ((m.nut_z1() + m.ring_z0()) / 2, "Kabelraum Ø16,9"),
        ((m.nut_z0() + m.nut_z1()) / 2, "Mutter M10×1, SW14 × 5 (von oben)"),
        (m.floor_t / 2, "Boden 2 mm, klemmt auf der Endhülse"),
        (-3, "Schwanenhals: Gewinde 8 lang, Kabel Ø6,5"),
    ]
    for z, text in notes:
        ax.annotate(text, xy=(12.4, z), xytext=(14.0, z), fontsize=8, va="center",
                    arrowprops=dict(arrowstyle="-", color="#888888", linewidth=0.6),
                    annotation_clip=False)
    fig.subplots_adjust(right=0.62)
    fig.savefig(path)
    plt.close(fig)
    return path


def svg_views(m: g.MicParams) -> list[Path]:
    built = g.parts(m)
    opts = dict(width=500, height=420, marginLeft=40, marginTop=30, showAxes=False,
                projectionDir=(1.2, 1.6, -0.9), strokeWidth=0.25, hiddenColor=(170, 170, 170))
    half = (built["mic_sockel"].union(built["mic_kappe"])
            .cut(cq.Workplane("XY").box(40, 20, 60, centered=(True, False, True)).translate((0, -20, 0))))
    views = {"vorschau_sockel.svg": (built["mic_sockel"], True),
             "vorschau_kappe.svg": (built["mic_kappe"], False),
             "vorschau_halbschnitt.svg": (half, False)}
    written = []
    for name, (part, hidden) in views.items():
        path = HERE / name
        # Der SVG-Export stellt Z nach unten dar → Teil auf den Kopf stellen
        flipped = part.rotate((0, 0, 0), (1, 0, 0), 180)
        cq.exporters.export(flipped, str(path), opt=dict(opts, showHidden=hidden))
        written.append(path)
    return written


def main() -> None:
    m = g.MicParams()
    for path in [section_png(m, HERE / "vorschau_schnitt.png"), *svg_views(m)]:
        print(path)


if __name__ == "__main__":
    main()
