"""DigiFunk – drei Alternativen zum Gehäuse (Ansichtsmodelle, keine Druckmodelle).

Die Frontblende behält die Tastenfeld-Schablonen von ``gehaeuse.py`` 1:1:
Dreierblock links (Ein/Aus, Stumm, REC), Neunerblock F1–F9 und Zweierreihe (2 × 6) rechts,
Drehknopf über dem Neunerblock, Display 7" dazwischen. Geändert wird nur die Hülle:

* **A „Pult“** – Keilgehäuse, Blende 35° nach hinten geneigt, Tiefe 200 → 115.
* **B „Stele“** – flache Platte (48 tief, ohne Tasche) 15° geneigt in einem Standfuß.
* **C „Kompakt“** – Blende senkrecht wie jetzt, Tiefe 200 → 120, Klappfüße vorn (10° Neigung).

Alle Maße außer der Blende sind **Schätzungen** (Platzbedarf Pi 5 mit Active Cooler, Gateron-Tiefe,
Display-Tiefe), nicht geprüft. Erzeugt ``vorschlag_gehaeuse_<A|B|C>.png`` und
``vorschlag_gehaeuse_vergleich.png`` (Seitenansichten im gleichen Maßstab).

    python gehaeuse_alternativen_vorschau.py      (braucht pyvista und matplotlib)
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pyvista as pv

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- Blende (aus gehaeuse.py übernommen)
W, H = 318.0, 140.0
PITCH = 19.5
CAP = 14.4
LEFT_X = 17.0
LEFT_KEYS = ((118.0, "ON"), (97.0, "MUTE"), (77.0, "REC"))
KEY_COLS = (280.0, 299.5)
KEY_ROWS = tuple(H / 2 + (2.5 - i) * PITCH for i in range(6))
RIGHT_KEYS = ("<", ">", "-", "+", "SAVE", "FAV", "DMR", "YSF", "FN", "AGC", "FUNC", "PTT")
F_COLS = (221.5, 241.0, 260.5)
F_ROWS = KEY_ROWS[3:]
KNOB = (245.0, 98.0)
LEDS = ((236.0, 130.0, "#2ecc40"), (254.0, 130.0, "#ff4136"))
GLASS = (34.0, 199.0, 20.0, 120.0)          # x0, x1, z0, z1
WINDOW = (39.0, 193.0, 29.0, 116.0)         # Sichtbereich (angenähert)
JACK = (LEFT_X, 52.0)
RJ45 = (LEFT_X + 2.0, 12.0)

C_BODY, C_PANEL, C_KEY, C_TXT = "#34373c", "#151515", "#222222", "#f2f2f2"
C_SCREEN, C_FOOT = "#0e1a2b", "#101010"


def _box(x0, x1, y0, y1, z0, z1):
    return pv.Box(bounds=(x0, x1, y0, y1, z0, z1))


def _text(s, x, z, h, y=-0.01):
    t = pv.Text3D(s, depth=0.4, height=h, center=(x, y - 0.2, z), normal=(0, -1, 0))
    return t


def _ycyl(x, z, d, y0, y1, res=48):
    return pv.Cylinder(center=(x, (y0 + y1) / 2, z), direction=(0, 1, 0), radius=d / 2,
                       height=abs(y1 - y0), resolution=res)


def panel() -> list[tuple[pv.PolyData, str]]:
    """Blende im eigenen System: X = Breite, Z = Höhe, Sichtseite bei Y = 0, Y nach innen."""
    m: list[tuple[pv.PolyData, str]] = [(_box(0, W, 0, 3, 0, H), C_PANEL)]
    # Display: Glas, Sichtbereich mit angedeuteter Oberfläche
    m.append((_box(GLASS[0], GLASS[1], -0.3, 0, GLASS[2], GLASS[3]), "#050505"))
    x0, x1, z0, z1 = WINDOW
    m.append((_box(x0, x1, -0.4, -0.3, z0, z1), C_SCREEN))
    m.append((_box(x0 + 3, x1 - 3, -0.5, -0.4, z1 - 12, z1 - 3), "#1f3b5c"))         # Kopfzeile
    m.append((_text("TG 262  Deutschland", x0 + 50, z1 - 7.5, 4.2, -0.5), "#cfe3ff"))
    m.append((_text("DK7EE", (x0 + x1) / 2, (z0 + z1) / 2 + 6, 13, -0.5), "#ffffff"))
    m.append((_text("Hans - JO52", (x0 + x1) / 2, (z0 + z1) / 2 - 10, 5.5, -0.5), "#9fb8d6"))
    for i in range(10):
        h = 3 + 9 * abs(math.sin(i * 1.3))
        m.append((_box(x0 + 8 + i * 6, x0 + 12 + i * 6, -0.5, -0.4, z0 + 5, z0 + 5 + h), "#2ecc40"))

    def key(x, z, label):
        m.append((_box(x - CAP / 2, x + CAP / 2, -2.0, 0, z - CAP / 2, z + CAP / 2), C_KEY))
        if label == "-":
            m.append((_box(x - 3, x + 3, -2.4, -2.0, z - 0.6, z + 0.6), C_TXT))
            return
        size = 4.6 if len(label) <= 2 else (3.4 if len(label) <= 3 else 2.7)
        m.append((_text(label, x, z, size, -2.0), C_TXT))

    for z, s in LEFT_KEYS:
        key(LEFT_X, z, s)
    for i, z in enumerate(KEY_ROWS):
        for j, x in enumerate(KEY_COLS):
            key(x, z, RIGHT_KEYS[i * 2 + j])
    for i, z in enumerate(F_ROWS):
        for j, x in enumerate(F_COLS):
            key(x, z, f"F{i * 3 + j + 1}")
    # Drehknopf mit Marke
    m.append((_ycyl(KNOB[0], KNOB[1], 30, -16, 0, 64), "#1b1b1b"))
    m.append((_box(KNOB[0] - 0.8, KNOB[0] + 0.8, -16.2, -16, KNOB[1] + 5, KNOB[1] + 13), C_TXT))
    for x, z, c in LEDS:
        m.append((_ycyl(x, z, 5, -1.5, 0, 24), c))
    m.append((_ycyl(*JACK, 8, -0.3, 0, 24), "#050505"))
    m.append((_box(RJ45[0] - 8.3, RJ45[0] + 8.3, -0.3, 0, RJ45[1] - 6.8, RJ45[1] + 6.8), "#050505"))
    m.append((_text("PHONES", JACK[0], JACK[1] - 8, 3.0), C_TXT))
    m.append((_text("MIC", RJ45[0], RJ45[1] + 10, 3.0), C_TXT))
    m.append((_text("DigiFunk", 95.0, 10.0, 9.0), C_TXT))
    m.append((_text("by DK7EE", 140.0, 9.0, 3.6), C_TXT))
    return m


# ---------------------------------------------------------------- Werkzeuge für die Hülle
def _profile(pts_yz, x0, x1) -> pv.PolyData:
    """Seitenprofil (y, z) entlang X extrudiert."""
    pts = np.array([(x0, y, z) for y, z in pts_yz], dtype=float)
    n = len(pts)
    poly = pv.PolyData(pts, faces=np.array([n, *range(n)]))
    return poly.extrude((x1 - x0, 0, 0), capping=True).triangulate()


def _tilt(mesh: pv.PolyData, deg: float, y: float, z: float) -> pv.PolyData:
    """Um die X-Achse nach hinten kippen (Oberkante nach hinten), dann verschieben."""
    mesh = mesh.copy()
    mesh.rotate_x(-deg, point=(0, 0, 0), inplace=True)
    mesh.translate((0, y, z), inplace=True)
    return mesh


def _rot_pts(pts_yz, deg, y, z):
    a = math.radians(deg)
    return [(y + py * math.cos(a) + pz * math.sin(a), z - py * math.sin(a) + pz * math.cos(a))
            for py, pz in pts_yz]


def _grille(x0, x1, y0, y1, z, rows=4) -> list[tuple[pv.PolyData, str]]:
    out = []
    for i in range(rows):
        yy = y0 + (i + 0.5) * (y1 - y0) / rows
        out.append((_box(x0, x1, yy - 1.2, yy + 1.2, z, z + 0.3), "#0a0a0a"))
    return out


def _feet(xs, ys, z_top, h) -> list[tuple[pv.PolyData, str]]:
    return [(pv.Cylinder(center=(x, y, z_top - h / 2), direction=(0, 0, 1), radius=9, height=h), C_FOOT)
            for x in xs for y in ys]


# ---------------------------------------------------------------- Varianten
def variant_a():
    """Pult: Blende 35° geneigt, vorn 14 hoch, hinten 129, Tiefe 115."""
    a, lip, depth = 35.0, 14.0, 115.0
    top_y = H * math.sin(math.radians(a))
    top_z = lip + H * math.cos(math.radians(a))
    prof = [(1.5, 0), (1.5, lip), (top_y + 1.5, top_z), (depth - 18, top_z), (depth, top_z - 18), (depth, 0)]
    meshes = [(_profile(prof, -4, W + 4), C_BODY)]
    meshes += [(_tilt(mm, a, 0, lip), c) for mm, c in panel()]
    meshes += _grille(30, 140, top_y + 6, depth - 20, top_z)
    meshes += _feet((25, W - 25), (18, depth - 18), 0, 6)
    side = {"Gehäuse": prof, "Blende": [(0, lip), (top_y, top_z)], "Neigung": a,
            "pi": (top_y - 30, 8, 56, 24), "Maße": (W + 8, depth, top_z)}
    return meshes, side


def variant_b():
    """Stele: Platte 48 tief ohne Tasche, 15° geneigt, Standfuß 118 tief (Stand 09.12.).

    Innenleben siehe ``stele_innen_vorschau.py``: Pi hinter dem Display, Lautsprecher oben (Gitter in der
    Oberkante), Soundkarte rechts daneben, Expander hinter der Zweierreihe.
    """
    b, base_y, base_z, slab_d = 15.0, 12.0, 16.0, 48.0
    slab_local = [(0, 0), (0, H), (slab_d - 10, H), (slab_d, H - 10), (slab_d, 0)]
    slab = _rot_pts(slab_local, b, base_y, base_z)
    foot = [(0, 0), (0, 12), (4, 16), (112, 16), (118, 10), (118, 0)]
    meshes = [(_profile(slab, -3, W + 3), C_BODY), (_profile(foot, 20, W - 20), C_FOOT)]
    local = panel()
    local += _grille(72, 138, 14, 36, H, rows=5)                    # Lautsprecher: Gitter in der Oberkante
    for i in range(6):                                              # Lüftungsschlitze hinten
        z = 20 + i * 8
        local.append((_box(60, 150, slab_d, slab_d + 0.3, z, z + 3), "#0a0a0a"))
    meshes += [(_tilt(mm, b, base_y, base_z), c) for mm, c in local]
    meshes += _feet((35, W - 35), (12, 106), 0, 3)
    top_z = max(z for _, z in slab)
    pi_local = [(16, 28), (40, 28), (40, 84), (16, 84)]    # Pi 5 mit Kühler 24 hoch (gemessen 09.12.)
    side = {"Gehäuse": slab, "Fuß": foot, "Blende": [(base_y, base_z), _rot_pts([(0, H)], b, base_y, base_z)[0]],
            "Neigung": b, "pi_poly": _rot_pts(pi_local, b, base_y, base_z), "Maße": (W + 6, 118, top_z)}
    return meshes, side


def variant_c():
    """Kompakt: Blende senkrecht, Tiefe 120, Oberkante hinten abgeschrägt, Klappfüße vorn (10°)."""
    c, depth, lift = 10.0, 120.0, 22.0
    body_local = [(0, 0), (0, H), (depth - 30, H), (depth, H - 30), (depth, 0)]
    # ganzes Gerät um die hintere Unterkante kippen: vorn auf Klappfüßen, hinten auf flachen Füßen
    def place(pts):
        return _rot_pts(pts, c, 0, lift)
    body = place(body_local)
    dy = -min(y for y, _ in body)
    body = [(y + dy, z) for y, z in body]
    meshes = [(_tilt(_profile(body_local, -4, W + 4), c, dy, lift), C_BODY)]
    meshes += [(_tilt(mm, c, dy, lift), col) for mm, col in panel()]
    for mm, col in _grille(30, 150, 20, depth - 35, H):
        meshes.append((_tilt(mm, c, dy, lift), col))
    back_z = min(z for y, z in body if y > 100)
    # Klappbügel vorn, flache Füße hinten
    for x in (25, W - 25):
        meshes.append((_box(x - 6, x + 6, 14, 22, 0, lift + 4), C_FOOT))
        meshes.append((pv.Cylinder(center=(x, body[-1][0] - 15, back_z / 2), direction=(0, 0, 1),
                                   radius=9, height=back_z + 1), C_FOOT))
    pi_local = [(45, 6), (90, 6), (90, 92), (45, 92)]
    side = {"Gehäuse": body, "Blende": [place([(0, 0)])[0], place([(0, H)])[0]], "Neigung": c,
            "pi_poly": [(y + dy, z) for y, z in place(pi_local)], "Maße": (W + 8, max(y for y, _ in body),
                                                                         max(z for _, z in body))}
    side["Blende"] = [(y + dy, z) for y, z in side["Blende"]]
    side["Bügel"] = [(14, 0), (22, 0), (22, lift + 4), (14, lift + 4)]
    return meshes, side


VARIANTS = {
    "A": ("Pult (Keil, 35° geneigt)", variant_a),
    "B": ("Stele (Platte 48 tief, 15° im Standfuß)", variant_b),
    "C": ("Kompakt (senkrecht, 120 tief, Klappbügel)", variant_c),
}


def render_variant(key: str) -> Path:
    title, fn = VARIANTS[key]
    meshes, side = fn()
    plot = pv.Plotter(off_screen=True, window_size=(1800, 1150))
    plot.set_background("#eef0f3", top="#ffffff")
    for mesh, colour in meshes:
        plot.add_mesh(mesh, color=colour, smooth_shading=False, specular=0.3, specular_power=20,
                      ambient=0.3, diffuse=0.75)
    b = np.array([mm.bounds for mm, _ in meshes])
    cx, cy, cz = (b[:, 0].min() + b[:, 1].max()) / 2, (b[:, 2].min() + b[:, 3].max()) / 2, b[:, 5].max() / 2
    plot.camera.position = (cx - 230, cy - 560, cz + 330)
    plot.camera.focal_point = (cx, cy, cz)
    plot.camera.up = (0, 0, 1)
    plot.camera.zoom(1.15)
    w, d, h = side["Maße"]
    plot.add_text(f"Vorschlag {key}: {title}", position="upper_left", font_size=16, color="#202020")
    plot.add_text(f"ca. {w:.0f} breit × {d:.0f} tief × {h:.0f} hoch (mm)   ·   jetzt 318 × 200 × 140",
                  position="lower_left", font_size=12, color="#404040")
    path = HERE / f"vorschlag_gehaeuse_{key}.png"
    plot.screenshot(str(path))
    plot.close()
    return path


def render_comparison() -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle

    fig, axes = plt.subplots(1, 4, figsize=(18, 5.6), sharey=True)
    now = {"Gehäuse": [(0, 0), (0, H), (200, H), (200, 0)], "Blende": [(0, 0), (0, H)], "Neigung": 0,
           "pi": (120, 8, 56, 24), "Maße": (318, 200, H)}
    items = [("Jetzt (0.2.1.305)", now)] + [(f"{k}: {t}", fn()[1]) for k, (t, fn) in VARIANTS.items()]
    for ax, (title, s) in zip(axes, items):
        ax.add_patch(Polygon(s["Gehäuse"], closed=True, fc="#9aa0a8", ec="#202020", lw=1.2))
        if "Fuß" in s:
            ax.add_patch(Polygon(s["Fuß"], closed=True, fc="#555", ec="#202020", lw=1.2))
        if "Bügel" in s:
            ax.add_patch(Polygon(s["Bügel"], closed=True, fc="#555", ec="#202020", lw=1.2))
        (y0, z0), (y1, z1) = s["Blende"]
        ax.plot([y0, y1], [z0, z1], color="#e8590c", lw=4, solid_capstyle="butt", label="Blende")
        if "pi" in s:
            y, z, dy, dz = s["pi"]
            ax.add_patch(Rectangle((y, z), dy, dz, fc="#ffd43b", ec="#806000"))
        if "pi_poly" in s:
            ax.add_patch(Polygon(s["pi_poly"], closed=True, fc="#ffd43b", ec="#806000"))
        w, d, h = s["Maße"]
        ax.set_title(f"{title}\n{d:.0f} tief × {h:.0f} hoch · Neigung {s['Neigung']:.0f}°", fontsize=11)
        ax.axhline(0, color="#444", lw=0.8)
        ax.set_xlim(-20, 230)
        ax.set_ylim(-10, 190)
        ax.set_aspect("equal")
        ax.grid(alpha=0.25)
        ax.set_xlabel("Tiefe (mm), vorn = 0")
    axes[0].set_ylabel("Höhe (mm)")
    fig.suptitle("DigiFunk – Seitenansichten im gleichen Maßstab (orange = Frontblende, gelb = Pi 5 mit Kühler)",
                 fontsize=13)
    fig.tight_layout()
    path = HERE / "vorschlag_gehaeuse_vergleich.png"
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def main() -> None:
    for key in VARIANTS:
        print(render_variant(key))
    print(render_comparison())


if __name__ == "__main__":
    main()
