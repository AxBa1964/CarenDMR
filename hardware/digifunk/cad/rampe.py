"""DigiFunk – Aufstell-Rampe für das Gehäuse (CadQuery), Wunsch Axel 12.12.2026.

Zwei gleiche Keile (2 × drucken), je einer unter dem linken und dem rechten Fußpaar.
Vorn 65 hoch, hinten fast auf dem Tisch: das Gehäuse kippt nach hinten, das Display
zeigt schräg nach oben. Jeder Fuß (Ø 16 × 10, ``gehaeuse.py``) steht in einer Tasche
17 × 17 × 4, damit das Gehäuse nicht abrutscht. Seitenansicht als Fachwerk (nicht
vollflächig), gedruckt **auf der Seite liegend** – ohne Stützmaterial.

    python rampe.py              → out_gehaeuse/step|stl/rampe.*, vorschau_rampe.png
    python rampe.py --out DIR

Koordinaten in **Einbaulage**: X quer (Keilbreite, Mitte = Fußmitte), Y nach hinten
(Y = 0 Vorderkante des Keils), Z oben (Z = 0 Tisch). Drucklage: Drehung um Y um 90°
(Seitenfläche aufs Bett), keine Spiegelung. Links und rechts ist dasselbe Teil.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- vom Gehäuse (gehaeuse.py)
FOOT_Y = (50.0, 180.0)            # FEET: Fußmitten ab Sichtseite der Blende
FOOT_D, FOOT_H = 16.0, 10.0       # fuss(): Ø 16 × 10
FLOOR = 3.0                       # Boden des Chassis

# ---------------------------------------------------------------- Rampe
FRONT_H = 65.0                    # Höhe ganz vorn (Axel 12.12.)
REAR_MIN = 3.0                    # Material unter der hinteren Tasche
POCKET = 17.0                     # Tasche 17 × 17 (Fuß Ø 16, 0,5 Luft)
POCKET_DEPTH = 4.0
SIDE_WALL = 3.0                   # Wand links/rechts der Tasche
WIDTH = POCKET + 2 * SIDE_WALL    # 23
END_WALL = 6.0                    # vor der vorderen / hinter der hinteren Tasche
TOP_CHORD = 5.0                   # Fachwerk: Obergurt (unter der Fußebene)
BOTTOM_CHORD = 4.0                # Untergurt
STRUT = 4.0                       # Diagonalen
SOLID_FRONT = 22.0                # vorn voll (unter der vorderen Tasche), ab Vorderkante

# Lage entlang der Schräge (s, ab Sichtseite der Blende) und senkrecht dazu (n, 0 = Fußunterseite)
S_FRONT = FOOT_Y[0] - POCKET / 2 - END_WALL       # 35,5
S_REAR = FOOT_Y[1] + POCKET / 2 + END_WALL        # 194,5


def _tilt() -> tuple[float, float]:
    """Neigung α und Höhe Z0 der Fußebene bei s = 0.

    Bedingungen: hinter der hinteren Tasche (s = FOOT_Y[1] + POCKET/2, n = 0) liegt Z = REAR_MIN;
    die Oberkante ganz vorn (s = S_FRONT, n = POCKET_DEPTH) liegt auf FRONT_H.
    """
    s_low = FOOT_Y[1] + POCKET / 2
    ds = s_low - S_FRONT
    lo, hi = 0.0, math.radians(60)
    for _ in range(80):                            # ds·sin α + d·cos α = FRONT_H − REAR_MIN
        mid = (lo + hi) / 2
        if ds * math.sin(mid) + POCKET_DEPTH * math.cos(mid) < FRONT_H - REAR_MIN:
            lo = mid
        else:
            hi = mid
    alpha = (lo + hi) / 2
    return alpha, REAR_MIN + s_low * math.sin(alpha)


ALPHA, Z0 = _tilt()


def to_table(s: float, n: float) -> tuple[float, float]:
    """(s, n) der geneigten Fußebene → (Y, Z) am Tisch; Y = 0 an der Vorderkante des Keils."""
    ca, sa = math.cos(ALPHA), math.sin(ALPHA)
    y = s * ca + n * sa
    z = Z0 - s * sa + n * ca
    y_front = S_FRONT * ca + POCKET_DEPTH * sa
    return y - y_front, z


def _line_z(y: float, n: float) -> float:
    """Höhe Z der Linie n = const über dem Tischpunkt Y."""
    ca, sa = math.cos(ALPHA), math.sin(ALPHA)
    y_front = S_FRONT * ca + POCKET_DEPTH * sa
    s = ((y + y_front) - n * sa) / ca
    return Z0 - s * sa + n * ca


def _prism(points: list[tuple[float, float]], x0: float, x1: float) -> cq.Workplane:
    """Profil in der Y-Z-Ebene, von X = x0 bis x1 ausgezogen."""
    return (cq.Workplane("YZ").polyline(points).close().extrude(x1 - x0).translate((x0, 0, 0)))


def profile() -> list[tuple[float, float]]:
    y_end, z_end = to_table(S_REAR, POCKET_DEPTH)
    return [(0.0, 0.0), (0.0, FRONT_H), (y_end, z_end), (y_end, 0.0)]


def _pocket(s_mid: float) -> cq.Workplane:
    a, b = s_mid - POCKET / 2, s_mid + POCKET / 2
    pts = [to_table(a, 0.0), to_table(b, 0.0), to_table(b, POCKET_DEPTH + 5), to_table(a, POCKET_DEPTH + 5)]
    return _prism(pts, -POCKET / 2, POCKET / 2)


def _truss_holes() -> cq.Workplane | None:
    """Fachwerk-Öffnungen (durch die ganze Breite) zwischen Ober- und Untergurt."""
    y0 = SOLID_FRONT
    y_end = profile()[2][0]
    # Ende: wo zwischen den Gurten weniger als 8 mm frei bleiben
    y1 = y0
    while y1 < y_end and _line_z(y1, -TOP_CHORD) - BOTTOM_CHORD > 8.0:
        y1 += 0.5
    y1 -= STRUT
    if y1 - y0 < 10:
        return None
    region = _prism([(y0, BOTTOM_CHORD), (y0, _line_z(y0, -TOP_CHORD)),
                     (y1, _line_z(y1, -TOP_CHORD)), (y1, BOTTOM_CHORD)], -WIDTH, WIDTH)
    # Diagonalen im Zickzack (Warren-Fachwerk), Felder etwa 30 lang
    n_fields = max(2, round((y1 - y0) / 30.0))
    step = (y1 - y0) / n_fields
    for i in range(n_fields):
        ya, yb = y0 + i * step, y0 + (i + 1) * step
        if i % 2:                                  # oben → unten
            pa, pb = (ya, _line_z(ya, -TOP_CHORD)), (yb, BOTTOM_CHORD)
        else:                                      # unten → oben
            pa, pb = (ya, BOTTOM_CHORD), (yb, _line_z(yb, -TOP_CHORD))
        dy, dz = pb[0] - pa[0], pb[1] - pa[1]
        length = math.hypot(dy, dz)
        ny, nz = -dz / length * STRUT / 2, dy / length * STRUT / 2
        region = region.cut(_prism([(pa[0] + ny, pa[1] + nz), (pb[0] + ny, pb[1] + nz),
                                    (pb[0] - ny, pb[1] - nz), (pa[0] - ny, pa[1] - nz)], -WIDTH, WIDTH))
    return region


def rampe() -> cq.Workplane:
    body = _prism(profile(), -WIDTH / 2, WIDTH / 2)
    holes = _truss_holes()
    if holes is not None:
        body = body.cut(holes)
    for s in FOOT_Y:
        body = body.cut(_pocket(s))
    return body


def to_print(part: cq.Workplane) -> cq.Workplane:
    """Seitenfläche aufs Bett: Drehung um Y um 90° (keine Spiegelung)."""
    turned = part.rotate((0, 0, 0), (0, 1, 0), 90)
    bb = turned.val().BoundingBox()
    return turned.translate((-bb.xmin, -bb.ymin, -bb.zmin))


def foot_contact(s: float) -> tuple[float, float]:
    """Fußmitte (Unterseite) am Tisch, (Y, Z)."""
    return to_table(s, 0.0)


def export(out: Path) -> list[Path]:
    out = Path(out)
    (out / "step").mkdir(parents=True, exist_ok=True)
    (out / "stl").mkdir(parents=True, exist_ok=True)
    part = rampe()
    step, stl = out / "step" / "rampe.step", out / "stl" / "rampe.stl"
    cq.exporters.export(part, str(step))
    cq.exporters.export(to_print(part), str(stl), tolerance=0.05, angularTolerance=0.2)
    return [step, stl]


def render_side(path: Path) -> Path:
    """Seitenansicht: Keil, Füße und Gehäuse-Umriss (Blende 140 hoch, Tiefe 200)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon

    fig, ax = plt.subplots(figsize=(9, 6), dpi=110)
    verts, tris = rampe().val().tessellate(0.2)      # Projektion entlang X: Fachwerk-Öffnungen bleiben frei
    for a, b, c in tris:
        ax.add_patch(Polygon([(verts[i].y, verts[i].z) for i in (a, b, c)], closed=True,
                             fc="#9aa0a6", ec="#9aa0a6", lw=0.3))
    house = [to_table(s, n) for s, n in ((-1.5, FOOT_H), (200.0, FOOT_H),
                                         (200.0, FOOT_H + FLOOR + 140.0), (-1.5, FOOT_H + FLOOR + 140.0))]
    ax.add_patch(Polygon(house, closed=True, fc="none", ec="#3b3f45", lw=1.5))
    disp = [to_table(0.0, FOOT_H + FLOOR + z) for z in (35.0, 125.0)]
    ax.plot([p[0] for p in disp], [p[1] for p in disp], color="#1a73e8", lw=4, label="Display")
    for s in FOOT_Y:
        pts = [to_table(s + dx, n) for dx, n in ((-8, 0), (8, 0), (8, FOOT_H), (-8, FOOT_H))]
        ax.add_patch(Polygon(pts, closed=True, fc="#202124"))
    ax.axhline(0, color="#555", lw=1)
    ax.annotate(f"{FRONT_H:.0f}", (0, FRONT_H / 2), (-25, FRONT_H / 2), va="center",
                arrowprops={"arrowstyle": "-"})
    ax.set_title(f"DigiFunk – Aufstell-Rampe: Neigung {math.degrees(ALPHA):.1f}°, "
                 f"Länge {profile()[2][0]:.0f}, Breite {WIDTH:.0f} (2 ×)")
    ax.set_aspect("equal")
    ax.set_xlim(-60, 230)
    ax.set_ylim(-10, 230)
    ax.legend(loc="upper right")
    ax.set_xlabel("Y (nach hinten) mm")
    ax.set_ylabel("Z mm")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=HERE / "out_gehaeuse")
    args = parser.parse_args()
    for p in export(args.out):
        print(p)
    print(render_side(HERE / "vorschau_rampe.png"))
    print(f"Neigung {math.degrees(ALPHA):.1f}°, Länge {profile()[2][0]:.1f}, Breite {WIDTH:.1f}")


if __name__ == "__main__":
    main()
