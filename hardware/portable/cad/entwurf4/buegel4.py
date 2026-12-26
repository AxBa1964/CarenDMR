"""DigiFunkPortable Entwurf 4 – Montagebügel mit aufsteckbaren Füßen (0.2.1.437, verstärkt 0.2.1.438).

Vorgaben Axel (26.12.2026):
- Bügel an den beiden seitlichen Verstärkungen (Einschmelzmutter M5 je Seite, ``gehaeuse4.BUEGEL_*``).
- Stehend auf dem Tisch bis etwa 45° nach oben neigbar, hängend (umgedreht) anschraubbar.
- Grundplatte mit Löchern zum Festschrauben (Tisch, Brett, Armaturenbrett, eigene Halterung).
- Zusätzliche Füße unten zum Einrasten, damit der Bügel nicht nach vorn oder hinten kippt; zum
  Verstauen abziehbar.
- Druck in PETG, alle Teile flach und ohne Stützen.

Klemmung: je Seite eine Sechskantschraube M5 × 20 (DIN 933) im gedruckten Knopf, dazwischen eine gedruckte
Reibscheibe 1 mm. Der Winkel hält per Reibung. Feste Raststufen bräuchten ein neues Unterteil.

Koordinaten wie ``gehaeuse4`` (Gerät gerade auf dem Bügel): X Breite, Y Tiefe ab Sichtseite, Z Höhe.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gehaeuse4 as g  # noqa: E402

G, P = g.G, g.P
box, rod, prism = g.box, g.rod, g.prism

PIV_Y, PIV_Z = g.BUEGEL_Y, g.BUEGEL_Z          # Drehpunkt = Mitte der Einschmelzmutter
PAD_X0, PAD_X1 = -g.BUEGEL_PAD_T, g.W + g.BUEGEL_PAD_T   # Außenflächen der Verstärkungen (−6 / 198)
WASHER_T = 1.0                                 # gedruckte Reibscheibe
ARM_T, ARM_W = 6.0, 20.0                       # Arm: Dicke (X) / Breite (Y)
ARM_L = 62.0                                   # Drehpunkt bis Oberseite Grundplatte
BASE_T, BASE_D = 9.0, ARM_W                    # Grundplatte: Dicke / Tiefe (Y) = Armbreite (liegt im Druck ganz auf)
HOLE_M5 = 5.5
MOUNT_HOLE, MOUNT_SINK = 4.5, 9.0              # Befestigungslöcher, 90°-Senkung oben
MOUNT_X = (20.0, 62.0, 130.0, 172.0)
GUSSET = 12.0                                  # Eckversteifung Arm/Grundplatte

ARM_X = ((PAD_X0 - WASHER_T - ARM_T, PAD_X0 - WASHER_T),
         (PAD_X1 + WASHER_T, PAD_X1 + WASHER_T + ARM_T))
BASE_Z1 = PIV_Z - ARM_L                        # −34: Oberseite Grundplatte
BASE_Z0 = BASE_Z1 - BASE_T                     # −40: Unterseite
BASE_Y = (PIV_Y - BASE_D / 2, PIV_Y + BASE_D / 2)

# Schwalbenschwanz für die Füße: Nut in der Unterseite der Grundplatte, entlang Y
DOVE_X = (-3.0, g.W + 3.0)                     # Nutmitten: unter den Armen (0.2.1.438: 3 nach außen)
DOVE_W0, DOVE_W1, DOVE_H = 8.0, 11.0, 3.0      # Breite an der Unterseite / im Grund / Tiefe
DOVE_GAP = 0.2                                 # Luft je Flanke
DETENT_D, DETENT_H = 3.0, 1.0                  # Rastmulde im Nutgrund / Rastnase am Fuß (0,6 hoch)
FOOT_L, FOOT_W, FOOT_T = 140.0, 16.0, 8.0
FOOT_FRONT = 95.0                              # Fuß steht vom Drehpunkt 95 nach vorn, 45 nach hinten

KNOB_D, KNOB_T = 22.0, 8.0
HEX_AF, HEX_DEPTH = 8.0, 3.6                   # M5-Sechskant SW 8, Kopf 3,5 hoch


def _arm(x0: float, x1: float):
    """Arm mit rundem Kopf um den Drehpunkt, unten bis in die Grundplatte."""
    r = ARM_W / 2
    y0, y1 = PIV_Y - r, PIV_Y + r                       # Kopf mit 45°-Fasen statt rund: druckt liegend ohne Überhang
    prof = [(y0, BASE_Z0), (y1, BASE_Z0), (y1, PIV_Z + 5), (y1 - 5, PIV_Z + r), (y0 + 5, PIV_Z + r), (y0, PIV_Z + 5)]
    arm = prism(prof, "x", x0, x1)
    return arm - rod((x0 - 1, PIV_Y, PIV_Z), "x", ARM_T + 2, HOLE_M5, up=(0, -1, 0))


def bracket():
    """U-Bügel in Gerätelage (gerade, stehend)."""
    xl, xr = ARM_X[0][0], ARM_X[1][1]
    body = box(xl, xr, BASE_Y[0], BASE_Y[1], BASE_Z0, BASE_Z1)
    for (x0, x1), side in zip(ARM_X, (-1, 1)):
        body = body + _arm(x0, x1)
        xi = x1 if side < 0 else x0                                              # Innenseite des Arms
        xg = xi + GUSSET * (-side)
        body = body + prism([(xi, BASE_Z1 - 0.01), (xg, BASE_Z1 - 0.01), (xi, BASE_Z1 + GUSSET)], "y",
                            PIV_Y - ARM_W / 2, PIV_Y + ARM_W / 2)
    cut = []
    for x in MOUNT_X:                                                            # Befestigung, Senkung oben
        cut.append(rod((x, PIV_Y, BASE_Z0 - 1), "z", BASE_T + 2, MOUNT_HOLE, up=(0, -1, 0)))
        r0, r1 = MOUNT_HOLE / 2, MOUNT_SINK / 2
        pts = []
        for i in range(32):
            a = 2 * math.pi * i / 32
            pts += [(x + r0 * math.cos(a), PIV_Y + r0 * math.sin(a), BASE_Z1 - (r1 - r0)),
                    (x + r1 * math.cos(a), PIV_Y + r1 * math.sin(a), BASE_Z1 + 0.01)]
        cut.append(g.hull(pts))
    for xc in DOVE_X:
        cut.append(prism([(xc - DOVE_W0 / 2, BASE_Z0 - 1), (xc + DOVE_W0 / 2, BASE_Z0 - 1),
                          (xc + DOVE_W1 / 2, BASE_Z0 + DOVE_H), (xc - DOVE_W1 / 2, BASE_Z0 + DOVE_H)],
                         "y", BASE_Y[0] - 1, BASE_Y[1] + 1))
        cut.append(rod((xc, PIV_Y, BASE_Z0 + DOVE_H - 0.01), "z", DETENT_H, DETENT_D, up=(0, -1, 0)))
    return body - G.union(cut)


def foot():
    """Fuß in Gerätelage unter der Nut bei X = 0 (Mitte), mit Schwalbenschwanzzunge oben."""
    y0, y1 = PIV_Y - FOOT_FRONT, PIV_Y - FOOT_FRONT + FOOT_L
    z1 = BASE_Z0
    bar = box(-FOOT_W / 2, FOOT_W / 2, y0, y1, z1 - FOOT_T, z1)
    w0, w1, h = DOVE_W0 - 2 * DOVE_GAP, DOVE_W1 - 2 * DOVE_GAP, DOVE_H - DOVE_GAP
    tongue = prism([(-w0 / 2, z1 - 0.01), (w0 / 2, z1 - 0.01), (w1 / 2, z1 + h), (-w1 / 2, z1 + h)],
                   "y", BASE_Y[0], BASE_Y[1])
    nose = rod((0, PIV_Y, z1 + h - 0.01), "z", 0.6, DETENT_D - 0.6)            # Rastnase in die Mulde
    return bar + tongue + nose


def washer():
    return rod((0, 0, 0), "z", WASHER_T, 14.0) - rod((0, 0, -1), "z", WASHER_T + 2, HOLE_M5)


def knob():
    """Knopf für M5 × 20 DIN 933: Sechskanttasche oben, 12 Griffmulden am Rand."""
    k = rod((0, 0, 0), "z", KNOB_T, KNOB_D)
    cut = [rod((0, 0, -1), "z", KNOB_T + 2, HOLE_M5)]
    r = HEX_AF / 2 / math.cos(math.pi / 6) + 0.15
    hexp = [(r * math.cos(math.pi / 3 * i), r * math.sin(math.pi / 3 * i)) for i in range(6)]
    cut.append(prism(hexp, "z", KNOB_T - HEX_DEPTH, KNOB_T + 1))
    for i in range(12):
        a = 2 * math.pi * i / 12
        cut.append(rod((KNOB_D / 2 * math.cos(a), KNOB_D / 2 * math.sin(a), -1), "z", KNOB_T + 2, 3.0))
    return k - G.union(cut)


def groove_walls() -> dict:
    """Dünnste Stellen an der Nut (mm): Platte über dem Nutgrund, an der Rastmulde, außen bis zur Bügelkante."""
    top = BASE_T - DOVE_H
    return {"ueber_nut": top, "rastmulde": top - DETENT_H,
            "aussen": round((DOVE_X[0] - DOVE_W0 / 2) - ARM_X[0][0], 2),
            "innen_unter_versteifung": DOVE_X[0] + DOVE_W1 / 2 < ARM_X[0][1] + GUSSET}


def screw_reach() -> dict:
    """Wie weit die M5 × 20 in die Einschmelzmutter greift (mm)."""
    knob_floor = KNOB_T - HEX_DEPTH
    in_pad = 20.0 - knob_floor - ARM_T - WASHER_T                                 # ab Außenfläche Verstärkung
    hole_len = g.WALL + g.BUEGEL_PAD_T + g.BUEGEL_BOSS[1]
    insert_start = hole_len - g.INSERT_M5[1]
    return {"in_pad": round(in_pad, 2), "engaged": round(in_pad - insert_start, 2),
            "rest_to_inner_end": round(hole_len - in_pad, 2)}


# ---------------------------------------------------------------- Prüfung
def _case():
    sol = g.solids()
    return sol["schale_vorne"] + sol["unterteil"] + sol["deckel"]


def _tilt(man, deg: float):
    """Gerät um den Drehpunkt neigen; positiv = Display schaut nach oben."""
    return man.translate([0, -PIV_Y, -PIV_Z]).rotate([-deg, 0, 0]).translate([0, PIV_Y, PIV_Z])


def _hang(man):
    """Bügel umgedreht (hängend): an der Drehachse gespiegelt."""
    return man.translate([0, -PIV_Y, -PIV_Z]).rotate([180, 0, 0]).translate([0, PIV_Y, PIV_Z])


TILT_STAND = (-30, 45)      # frei schwenkbar stehend (+ = Display schaut nach oben)
TILT_HANG = (-45, 30)       # hängend (− = Display schaut nach unten)


def clearance(case=None, step: int = 5) -> dict:
    """Überschneidung (mm³) zwischen Gerät und Bügel (stehend samt Füßen) über den ganzen Schwenkbereich."""
    case = case or _case()
    br = bracket()
    stand = br + G.union([foot().translate([xc, 0, 0]) for xc in DOVE_X])
    hang = _hang(br)
    res = {}
    for a in range(TILT_STAND[0], TILT_STAND[1] + 1, step):
        res[("stehend", a)] = round((_tilt(case, a) ^ stand).volume(), 2)
    for a in range(TILT_HANG[0], TILT_HANG[1] + 1, step):
        res[("haengend", a)] = round((_tilt(case, a) ^ hang).volume(), 2)
    return res


def tip_margin() -> dict:
    """Kippsicherheit stehend: Abstand Schwerpunkt-Lot zur Fußkante (mm), Gerät als gleichmäßig gefüllt."""
    case = _case()
    out = {}
    y_front = PIV_Y - FOOT_FRONT
    y_back = y_front + FOOT_L
    for a in (0, 45):
        c = _tilt(case, a)
        bb = c.bounding_box()
        # Schwerpunkt über Schichten (Pi, Akku usw. grob gleich verteilt)
        cy = float(P.to_trimesh(c).convex_hull.center_mass[1])
        out[a] = {"vorn": round(cy - y_front, 1), "hinten": round(y_back - cy, 1)}
    return out


def print_parts() -> dict:
    # Bügel liegt auf der Seite (Arm-Fläche −Y aufs Bett): Profil steht, Drehlöcher und Nut stehen senkrecht
    br = G._to_bed(bracket().rotate([-90, 0, 0]))
    ft = [G._to_bed(foot()).translate([i * (FOOT_W + 6), 0, 0]) for i in range(2)]   # flach, Zunge oben
    small = [G._to_bed(knob()), G._to_bed(knob()).translate([KNOB_D + 4, 0, 0]),
             G._to_bed(washer()).translate([0, KNOB_D + 4, 0]),
             G._to_bed(washer()).translate([18, KNOB_D + 4, 0])]
    return {
        "buegel": [("buegel", br, "#E67E22")],
        "buegel_fuesse": [(f"fuss_{i + 1}", m, "#27AE60") for i, m in enumerate(ft)],
        "buegel_kleinteile": [("knopf_1", small[0], "#1A1A1A"), ("knopf_2", small[1], "#1A1A1A"),
                              ("scheibe_1", small[2], "#1A1A1A"), ("scheibe_2", small[3], "#1A1A1A")],
    }


BRIDGES = {"buegel": 0.0, "buegel_fuesse": 0.0, "buegel_kleinteile": 0.0}


def images(out_dir: Path = HERE, case=None) -> list[Path]:
    case = case or _case()
    tm = P.to_trimesh
    br, fl = bracket(), [foot().translate([xc, 0, 0]) for xc in DOVE_X]
    paths = []
    for a, name, title in ((0, "e4_buegel_gerade.png", "Bügel stehend mit Füßen, Gerät gerade"),
                           (45, "e4_buegel_45grad.png", "Bügel stehend, Gerät 45° nach oben geneigt")):
        items = [(tm(_tilt(case, a)), "#4a4a4a"), (tm(br), "#E67E22")] + [(tm(f), "#27AE60") for f in fl]
        img = G._render(items, (0.75, 0.55, -0.45), size=(1800, 1200), fine=6.0, title=title)
        paths.append(out_dir / name); img.save(paths[-1])
    img = G._render([(tm(_hang(br)), "#E67E22"), (tm(_tilt(case, -20)), "#4a4a4a")], (0.75, 0.55, -0.35),
                    size=(1800, 1200), fine=6.0, title="Hängend: Bügel umgedreht unter Brett oder Armaturenbrett, Füße abgezogen, Display 20° nach unten")
    paths.append(out_dir / "e4_buegel_haengend.png"); img.save(paths[-1])
    return paths


def export(out: Path) -> list[Path]:
    (out / "3mf").mkdir(parents=True, exist_ok=True)
    return [G.write_3mf(out / "3mf" / f"{n}.3mf", n, b) for n, b in print_parts().items()]


if __name__ == "__main__":
    case = _case()
    cl = clearance(case)
    print("Überschneidung:", {k: v for k, v in cl.items() if v > 0.0} or "keine")
    print("Schraube:", screw_reach())
    print("Kippen:", tip_margin())
    pp = print_parts()
    res = g.check(pp)
    for k, v in res.items():
        print(k, v)
    for p in export(HERE / "out"):
        print(p)
    for p in images(HERE, case):
        print(p)
