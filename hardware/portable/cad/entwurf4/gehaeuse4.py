"""DigiFunkPortable Entwurf 4 – Unterteil mit Rückwand, Deckel, Pi 4 (0.2.1.427).

Vorgaben Axel (25.12.2026):
- Die gedruckte Vorderschale aus Entwurf 3 bleibt, wie sie ist (``G.front_shell()`` unverändert).
- Dahinter neu: Unterteil (Boden, Seitenwände, Rückwand aus einem Stück) und flacher Deckel von oben.
- Raspberry Pi 4 statt Zero, per Kabel ans Display, alles steckbar.
- Ein/Aus in der Rückwand oben links, USB-C zum Laden links, Ladeplatine auf festen Sockeln am Boden.
- Keine durchgehende Trennwand, alle Halter stehen auf dem Boden.

Koordinaten wie Entwurf 3: X Breite 0…192 (von vorn links), Y Tiefe ab Sichtseite, Z Höhe 0…72.
Anschluss an die Vorderschale wie die alte Rückschale: Zentrierrand, 2 Clips unten (Nut im Boden),
2 Clips oben (Tasche im Deckel), 4 Schrauben seitlich (M2,5 durch die Seitenwände).

Pi-4-Maße aus der Herstellerzeichnung (85 × 56, Löcher 58 × 49, 3,5 vom Rand, USB-C 11,2 vom Rand,
USB/LAN-Mitten 9 / 27 / 45,75). Bauteilhöhen der Buchsen, Kühlkörper und Steckerbögen sind Schätzwerte
und in ``PARTS`` mit ``est=True`` markiert.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
E3 = HERE.parent / "entwurf3"
sys.path.insert(0, str(E3))

import gehaeuse as G  # noqa: E402
import kloetzchen as K  # noqa: E402
import passproben as P  # noqa: E402

box, rod, prism, union, hull = G.box, G.rod, G.prism, G.union, G.hull
W, H, WALL = G.W, G.H, G.WALL
RIM = G.RIM                                   # 42: Hinterkante der Vorderschale
D = 122.0                                     # außen; Entwurf 3: 87
IN_Y1 = D - WALL                              # 120: Innenseite Rückwand
TOP = H - WALL                                # 70: Oberkante Unterteil = Unterseite Deckel


@dataclass
class Part:
    name: str
    box: tuple
    colour: str
    est: bool = False


# ---------------------------------------------------------------- Lage der Teile (Gerätelage)

PI_X0, PI_Y0 = 5.0, 49.0                      # Pi 4: USB-C-Kante vorn, GPIO hinten, USB/LAN rechts
PI_PLATE_Z = (24.0, 27.0)                     # Pi-Träger
PI_STANDOFF = 3.0
PI_BOARD_Z = PI_PLATE_Z[1] + PI_STANDOFF      # 30,0
PI_T = 1.4
PI_TOP = PI_BOARD_Z + PI_T                    # 31,4
PI_HOLES = [(PI_X0 + x, PI_Y0 + y) for x in (3.5, 61.5) for y in (3.5, 52.5)]
PILLARS = [(39.0, 51.5), (39.0, 102.5), (92.0, 51.5), (92.0, 102.5)]   # Säulen für den Pi-Träger
PILLAR_D = 7.0

IP = (3.0, 35.5, 47.0, 112.0, 7.0, 12.7)      # IP5328P flach, USB-Kante zur linken Wand, Sockel 5 mm
IP_STANDOFF_D = 6.0
USB_C_Z = IP[4] + 1.6 + 1.6                   # Mitte Buchse ≈ 10,2 (Platine 1,6 + halbe Buchse)
USB_C_Y = (IP[2] + IP[3]) / 2                 # Mitte der langen Kante
AKKU = (43.0, 83.0, 50.0, 115.0, 2.0, 14.0)   # 124065 flach: 40 × 65 × 12
LTE = (121.0, 186.0, 87.0, 117.5, 9.0, 37.0)  # A7670X auf 7-mm-Domen (Stifte der Leiste darunter), mit 40-pol. Leiste
LTE_DOME_H = 7.0
SAB_Y = PI_Y0 + 27.0                          # mittlere USB-Buchse (Herstellerzeichnung)
SAB_Z = PI_TOP + 11.8                         # obere Buchse des Stapels (geschätzt)
SWITCH = (10.0, 24.8, IN_Y1 - 14.0, IN_Y1, 55.0, 65.3)   # KCD11: Ausschnitt 14,8 × 10,3, 14 tief
SD_SLOT = (PI_Y0 + 22.0, PI_Y0 + 34.0, PI_PLATE_Z[1] + 0.5, PI_BOARD_Z + 1.0)   # Schlitz in der linken Wand
LID_SCREWS = [(5.5, 54.0), (5.5, 114.0), (W - 5.5, 54.0), (W - 5.5, 114.0)]


def parts() -> list[Part]:
    p = []
    a = p.append
    px1, py1 = PI_X0 + 85.0, PI_Y0 + 56.0
    a(Part("Pi 4 Platine", (PI_X0, px1, PI_Y0, py1, PI_BOARD_Z, PI_TOP), "#2e8b57"))
    a(Part("Pi 4 Bauteile (Hülle, USB 16 hoch)", (PI_X0, px1, PI_Y0, py1, PI_TOP, PI_TOP + 16.0), "#3cb371", True))
    a(Part("Pi 4 USB/LAN-Überstand", (px1, px1 + 2.5, PI_Y0 + 1.0, py1 - 1.0, PI_TOP, PI_TOP + 16.0), "#3cb371", True))
    a(Part("SD-Karte", (PI_X0 - 2.5, PI_X0 + 12.0, PI_Y0 + 22.5, PI_Y0 + 33.5, PI_BOARD_Z - 1.4, PI_BOARD_Z), "#1f3a93", True))
    a(Part("Flachband zum Display (Stecker + Bogen)", (PI_X0 + 7.0, PI_X0 + 58.0, py1 - 8.0, py1, PI_TOP + 16.0,
                                                       PI_TOP + 29.0), "#999999", True))
    a(Part("USB-C-Stecker Pi (Strom)", (PI_X0 + 5.2, PI_X0 + 17.2, 22.0, PI_Y0 - 0.2, PI_BOARD_Z - 1.0,
                                         PI_TOP + 5.0), "#555555", True))
    a(Part("Sabrent", (px1 + 2.5, px1 + 50.5, SAB_Y - 12.2, SAB_Y + 12.2, SAB_Z - 6.0, SAB_Z + 6.0), "#d4ac0d", True))
    a(Part("Klinkenstecker 2×", (px1 + 50.5, px1 + 85.5, SAB_Y - 9.0, SAB_Y + 9.0, SAB_Z - 4.9, SAB_Z + 4.9), "#7d6608"))
    a(Part("Kabelbogen Klinken", (px1 + 85.5, px1 + 96.0, SAB_Y - 9.0, SAB_Y + 9.0, SAB_Z - 4.9, SAB_Z + 4.9), "#7d6608", True))
    a(Part("IP5328P", IP, "#a04000"))
    a(Part("Akku 4000 mAh", AKKU, "#c0392b"))
    a(Part("LTE A7670X mit Leiste", LTE, "#2874a6"))
    a(Part("Verteiler +5 V", (124.0, 146.0, 68.0, 82.0, 2.0, 24.0), "#e74c3c"))
    a(Part("Verteiler GND", (150.0, 172.0, 68.0, 82.0, 2.0, 24.0), "#34495e"))
    a(Part("PAM8302", (160.0, 184.0, 50.0, 65.0, 2.0, 4.0), "#8e44ad"))
    a(Part("Ein/Aus KCD11 (Körper)", (SWITCH[0] + 0.8, SWITCH[1] - 0.8, SWITCH[2], SWITCH[3], SWITCH[4] + 0.6,
                                       SWITCH[5] - 0.6), "#222222"))
    a(Part("LTE-Klebeantenne", (W - WALL - 0.4, W - WALL, 48.0, 120.0, 28.0, 49.0), "#5dade2"))
    return p


# ---------------------------------------------------------------- Unterteil

def _boss(x_wall: float, yc: float, side: int):
    """Schraubdom für den Deckel an der Seitenwand oben, unten 45° (stützfrei)."""
    near = x_wall
    far = x_wall + side * 7.0
    pts = []
    for y in (yc - 4.0, yc + 4.0):
        pts += [(near, y, TOP - 19.0), (far, y, TOP - 12.0), (far, y, TOP), (near, y, TOP)]
    return hull(pts)


def tray():
    shell = box(0, W, RIM, D, 0, TOP) - box(WALL, W - WALL, RIM - 1, IN_Y1, WALL, TOP + 1)
    add, cut = [], []
    # Anschluss Vorderschale: Nuten für die unteren Clips, 4 Schrauben seitlich (Tropfen, Spitze im Druck oben)
    for xc in G.CLIPS_X:
        cut.append(G.groove("unten", xc))
    for side in ("links", "rechts"):
        for z in G.SIDE_SCREW_Z:
            x0 = -1.0 if side == "links" else W - WALL - 0.5
            cut.append(rod((x0, G.SIDE_SCREW_Y, z), "x", WALL + 1.5, P.SCREW_THROUGH, up=(0, 0, 1)))
    # Deckel: 4 Dome an den Seitenwänden oben
    for x, y in LID_SCREWS:
        side = 1 if x < W / 2 else -1
        add.append(_boss(WALL - 0.01 if side > 0 else W - WALL + 0.01, y, side))
        cut.append(rod((x, y, TOP - 10.0), "z", 10.5, P.SCREW_PILOT))
    # IP5328P: 4 Sockel 5 mm mit Gewindeloch (M2,5 × 6 selbstschneidend), Lochbild aus Passprobe 5
    for hx in (IP[0] + P.IP_HOLE_INSET, IP[1] - P.IP_HOLE_INSET):
        for hy in (IP[2] + P.IP_HOLE_INSET_LONG, IP[3] - P.IP_HOLE_INSET_LONG):
            add.append(rod((hx, hy, WALL - 0.01), "z", IP[4] - WALL + 0.01, IP_STANDOFF_D))
            cut.append(rod((hx, hy, WALL + 0.8), "z", IP[4], P.SCREW_PILOT))
    # USB-C-Ladeöffnung links: 13 (Y) × 8 (Z), oben 45°-Giebel statt Brücke
    gw, gh = K.USB_C_PLUG_GRIP
    cut.append(prism([(USB_C_Y - gw / 2, USB_C_Z - gh / 2), (USB_C_Y + gw / 2, USB_C_Z - gh / 2),
                      (USB_C_Y + gw / 2, USB_C_Z + gh / 2), (USB_C_Y, USB_C_Z + gh / 2 + gw / 2),
                      (USB_C_Y - gw / 2, USB_C_Z + gh / 2)], "x", -1, WALL + 1))
    # SD-Karte: Schlitz in der linken Wand (Karte mit Pinzette greifbar)
    y0, y1, z0, z1 = SD_SLOT
    cut.append(prism([(y0, z0), (y1, z0), (y1, z1), ((y0 + y1) / 2, z1 + (y1 - y0) / 2), (y0, z1)], "x", -1, WALL + 1))
    # Akku: Rahmen 1,6 × 8, 0,5 Luft
    a = AKKU
    add.append(box(a[0] - 2.1, a[1] + 2.1, a[2] - 2.1, a[3] + 2.1, WALL - 0.01, WALL + 8.0)
               - box(a[0] - 0.5, a[1] + 0.5, a[2] - 0.5, a[3] + 0.5, WALL, WALL + 9.0))
    # Pi-Träger: 4 Säulen mit Gewindeloch, Leiste an der linken Wand (unten 45°)
    for x, y in PILLARS:
        add.append(rod((x, y, WALL - 0.01), "z", PI_PLATE_Z[0] - WALL + 0.01, PILLAR_D))
        cut.append(rod((x, y, PI_PLATE_Z[0] - 9.0), "z", 9.5, P.SCREW_PILOT))
    ly0, ly1 = PI_Y0 + 2.0, PI_Y0 + 56.0
    add.append(prism([(WALL - 0.01, PI_PLATE_Z[0] - 6.0), (WALL + 3.0, PI_PLATE_Z[0] - 3.0),
                      (WALL + 3.0, PI_PLATE_Z[0]), (WALL - 0.01, PI_PLATE_Z[0])], "y", ly0, ly1))
    # Sabrent: Sattel mit Mulde, zugleich Schutzwand zwischen Akku/Pi und LTE
    sz0 = SAB_Z - 6.0 - 0.3
    sad = box(106.0, 116.0, SAB_Y - 14.5, SAB_Y + 14.5, WALL - 0.01, sz0 + 3.0)
    sad = sad - box(105.0, 117.0, SAB_Y - 12.5, SAB_Y + 12.5, sz0, sz0 + 10.0)
    add.append(sad)
    # LTE: 4 Dome im Raster 58 × 23
    lcx, lcy = (LTE[0] + LTE[1]) / 2, (LTE[2] + LTE[3]) / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = lcx + sx * K.LTE_HOLES[0] / 2, lcy + sy * K.LTE_HOLES[1] / 2
            add.append(rod((x, y, WALL - 0.01), "z", LTE_DOME_H + 0.01, 5.5))
            cut.append(rod((x, y, WALL + 1.0), "z", LTE_DOME_H, P.SCREW_PILOT))
    # Verteiler und PAM: Taschen am Boden (0,3 Luft, Rand 1,2 × 7 bzw. × 3)
    for pr in parts():
        if pr.name.startswith(("Verteiler", "PAM")):
            b = pr.box
            hgt = 7.0 if pr.name.startswith("Verteiler") else 3.0
            add.append(box(b[0] - 1.5, b[1] + 1.5, b[2] - 1.5, b[3] + 1.5, WALL - 0.01, WALL + hgt)
                       - box(b[0] - 0.3, b[1] + 0.3, b[2] - 0.3, b[3] + 0.3, WALL, WALL + hgt + 1))
    # Ein/Aus: Ausschnitt in der Rückwand (einzige Brücke 14,8 mm)
    s = SWITCH
    cut.append(box(s[0], s[1], IN_Y1 - 1, D + 1, s[4], s[5]))
    # Lüftung: Schlitze in der Rückwand oben rechts (je 2 × 10, Giebel)
    for i in range(14):
        x = 70.0 + i * 8.0
        pts = []
        for y in (IN_Y1 - 1, D + 1):
            pts += [(x - 1.0, y, 54.0), (x + 1.0, y, 54.0), (x + 1.0, y, 64.0), (x, y, 65.0), (x - 1.0, y, 64.0)]
        cut.append(hull(pts))
    body = union([shell] + add)
    for c in cut:
        body = body - c
    return body


def lid():
    lidb = box(0, W, RIM, D, TOP, H)
    cut = [G.groove("oben", xc) for xc in G.CLIPS_X]                  # Taschen für die oberen Clips
    for x, y in LID_SCREWS:
        cut.append(rod((x, y, TOP - 1), "z", WALL + 2, P.SCREW_THROUGH))
        cut.append(hull([(x + 2.6 * math.cos(a), y + 2.6 * math.sin(a), H - 1.2) for a in
                         [2 * math.pi * i / 24 for i in range(24)]] +
                        [(x + 1.4 * math.cos(a), y + 1.4 * math.sin(a), H - 2.4) for a in
                         [2 * math.pi * i / 24 for i in range(24)]] +
                        [(x + 2.6 * math.cos(a), y + 2.6 * math.sin(a), H + 1) for a in
                         [2 * math.pi * i / 24 for i in range(24)]]))
    for i in range(9):                                                 # Lüftung über dem Pi (Kühlkörper)
        x = PI_X0 + 12.0 + i * 7.0
        cut.append(box(x - 1.0, x + 1.0, PI_Y0 + 10.0, PI_Y0 + 46.0, TOP - 1, H + 1))
    body = lidb
    for c in cut:
        body = body - c
    return body


def pi_plate():
    """Pi-Träger: Platte 3 mm, liegt links auf der Wandleiste, 4 Schrauben in die Säulen, 4 Abstandshalter 3 mm."""
    z0, z1 = PI_PLATE_Z
    plate = box(WALL + 0.4, 96.0, PI_Y0 - 0.5, PI_Y0 + 57.0, z0, z1)
    add = [rod((x, y, z1 - 0.01), "z", PI_STANDOFF + 0.01, 6.0) for x, y in PI_HOLES]
    body = union([plate] + add)
    for x, y in PI_HOLES:
        body = body - rod((x, y, z0 + 0.8), "z", z1 - z0 + PI_STANDOFF, P.SCREW_PILOT)
    for x, y in PILLARS:
        body = body - rod((x, y, z0 - 1), "z", z1 - z0 + 2, P.SCREW_THROUGH)
    for i in range(6):                                                  # Luftschlitze unter dem Pi
        x = PI_X0 + 16.0 + i * 8.0
        body = body - box(x - 1.5, x + 1.5, PI_Y0 + 12.0, PI_Y0 + 44.0, z0 - 1, z1 + 1)
    return body


# ---------------------------------------------------------------- Prüfung, Druck, Bilder

def solids() -> dict:
    return {"schale_vorne": G.front_shell(), "unterteil": tray(), "deckel": lid(), "pi_traeger": pi_plate()}


def assembly(sol: dict | None = None) -> dict:
    sol = sol or solids()
    clash = {}
    names = list(sol)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (sol[a] ^ sol[b]).volume()
            if v > 0.01:
                clash[f"{a} × {b}"] = round(v, 2)
    comps = [(p.name, box(*p.box)) for p in parts()]
    # Teile, die in der Vorderschale bleiben (Entwurf 3), ohne den Zero und seine Kabel
    keep = ("Display", "RJ45-Platine", "Lautsprecher", "Tastenträger")
    comps += [(f"E3 {p.name}", box(*p.box)) for p in K.PARTS if p.name.startswith(keep)]
    comps += G._switch_boxes()
    for pname, pb in comps:
        for sname, s in sol.items():
            if pname.startswith(("E3", "Gateron")) and sname == "schale_vorne":
                continue                                               # in Entwurf 3 geprüft
            v = (pb ^ s).volume()
            if pname.startswith("Ein/Aus") and sname == "unterteil":
                continue                                               # steckt planmäßig im Ausschnitt
            if v > 0.05:
                clash[f"{pname} × {sname}"] = round(v, 2)
    ps = parts()
    for i, a in enumerate(ps):
        for b in ps[i + 1:]:
            if {a.name.split()[0], b.name.split()[0]} <= {"Pi", "Sabrent", "SD-Karte", "Flachband", "USB-C-Stecker"}:
                continue                                               # stecken ineinander bzw. aneinander
            if {a.name, b.name} == {"Sabrent", "Klinkenstecker 2×"} or {a.name, b.name} == {"Klinkenstecker 2×", "Kabelbogen Klinken"}:
                continue
            v = (box(*a.box) ^ box(*b.box)).volume()
            if v > 0.05:
                clash[f"{a.name} × {b.name}"] = round(v, 2)
    return clash


def print_parts(sol: dict | None = None) -> dict:
    sol = sol or solids()
    flip = lambda m: G._to_bed(m.rotate([180, 0, 0]))                  # Deckel: Außenseite aufs Bett
    return {
        "unterteil": [("unterteil", G._to_bed(sol["unterteil"]), "#1A1A1A")],
        "deckel": [("deckel", flip(sol["deckel"]), "#1A1A1A")],
        "pi_traeger": [("pi_traeger", G._to_bed(sol["pi_traeger"]), "#5D6D7E")],
    }


BRIDGES = {"unterteil": 14.8 * WALL + 1.0}     # Oberkante Ein/Aus-Ausschnitt (mm²), einzige Brücke


def check(pp: dict | None = None) -> dict:
    pp = pp or print_parts()
    res = {}
    for name, bodies in pp.items():
        for sub, man, _ in bodies:
            tm = P.to_trimesh(man)
            n, c = tm.face_normals, tm.triangles_center
            down = (n[:, 2] < -0.72) & (c[:, 2] > 0.05)
            down &= ~P.small_hole_faces(tm, down)
            res[f"{name}/{sub}"] = {"watertight": bool(tm.is_watertight), "pieces": len(man.decompose()),
                                    "zmin": round(float(tm.bounds[0][2]), 4),
                                    "overhang_mm2": round(float(tm.area_faces[down].sum()), 1),
                                    "size": [round(float(v), 1) for v in tm.extents]}
    return res


PROBE_USBC = (0.0, 35.2, RIM + 2.0, 116.0, 0.0, 24.0)   # Bodenstück links: USB-C-Öffnung, 4 IP-Sockel, SD-Schlitz fehlt


def probe_usbc(sol: dict | None = None):
    """Passprobe: linke Wand mit USB-C-Öffnung und den 4 Sockeln der IP5328P (prüft die Höhe der Buchse)."""
    t = (sol or {}).get("unterteil") or tray()
    return G._to_bed(t ^ box(*PROBE_USBC))


def export(out: Path, sol: dict | None = None) -> list[Path]:
    (out / "3mf").mkdir(parents=True, exist_ok=True)
    files = [G.write_3mf(out / "3mf" / "passprobe_usbc.3mf", "passprobe_usbc",
                         [("passprobe_usbc", probe_usbc(sol), "#1A1A1A")])]
    for name, bodies in print_parts(sol).items():
        files.append(G.write_3mf(out / "3mf" / f"{name}.3mf", name, bodies))
    return files


def images(out_dir: Path = HERE, sol: dict | None = None) -> list[Path]:
    sol = sol or solids()
    tm = P.to_trimesh
    comp = [(tm(box(*p.box)), p.colour) for p in parts() if not p.name.startswith(("Ein/Aus", "LTE-Klebe"))]
    e3 = [(tm(box(*p.box)), "#cccccc") for p in K.PARTS if p.name.startswith(("Display", "RJ45-Platine", "Lautsprecher"))]
    paths = []
    sh = lambda m, dz=0.0, dy=0.0: m.translate([0, dy, dz])
    img = G._render([(tm(sol["schale_vorne"]), "#3d3d3d"), (tm(sol["unterteil"]), "#4a4a4a"),
                     (tm(sh(sol["pi_traeger"], 45.0)), "#7f8c8d"), (tm(sh(sol["deckel"], 75.0)), "#5a5a5a")],
                    (0.55, 0.9, -0.75), size=(1800, 1200), fine=6.0,
                    title="Explosion: Vorderschale (bleibt), Unterteil mit Rückwand, Pi-Träger, Deckel")
    paths.append(out_dir / "e4_explosion.png"); img.save(paths[-1])
    items = [(tm(sol["schale_vorne"]), "#6b6b6b"), (tm(sol["unterteil"]), "#808080"), (tm(sol["pi_traeger"]), "#95a5a6")]
    img = G._render(items + comp + e3, (0.0, 0.25, -1.0), size=(1800, 1300), fine=8.0,
                    title="Draufsicht ohne Deckel: Pi 4 auf dem Träger über Ladeplatine und Akku, rechts LTE, Sabrent, Verteiler")
    paths.append(out_dir / "e4_draufsicht.png"); img.save(paths[-1])
    img = G._render(items + comp + e3, (0.5, 0.8, -0.8), size=(1800, 1200), fine=8.0,
                    title="Schräg von vorn oben, ohne Deckel (Teile als Klötzchen)")
    paths.append(out_dir / "e4_innen_schraeg.png"); img.save(paths[-1])
    img = G._render([(tm(sol["schale_vorne"]), "#3d3d3d"), (tm(sol["unterteil"]), "#4a4a4a"),
                     (tm(sol["deckel"]), "#5a5a5a")], (0.7, -1.0, -0.45), size=(1800, 1100), fine=6.0,
                    title="Von hinten links: Ein/Aus und Lüftung in der Rückwand, USB-C und SD-Schlitz links")
    paths.append(out_dir / "e4_hinten_links.png"); img.save(paths[-1])
    return paths


def plan(out_dir: Path = HERE) -> Path:
    """Beschriftete Draufsicht und Seitenschnitt in Originalmaßstab-Verhältnis (geschätzte Teile gestrichelt)."""
    from PIL import Image, ImageDraw
    s, m = 6.0, 40
    w = int(W * s) + 2 * m + 420
    h = int((D + 4) * s) + int((H + 4) * s) + 3 * m + 40
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    f, fb = K._font(17), K._font(24)

    def rect(x0, x1, a0, a1, ox, oy, flip, colour, est, label=None):
        X0, X1 = ox + x0 * s, ox + x1 * s
        A0, A1 = (oy - a1 * s, oy - a0 * s) if flip else (oy + a0 * s, oy + a1 * s)
        d.rectangle([X0, A0, X1, A1], outline=colour, width=3 if not est else 2, fill=None)
        if est:
            for t in range(int(X0), int(X1), 12):
                d.line([t, A0, min(t + 6, X1), A0], fill="white", width=3)
        if label:
            d.text((X0 + 4, A0 + 3), label, fill=colour, font=f)

    # Draufsicht (vorn unten)
    ox, oy = m, m + 40 + (D + 2) * s
    d.text((m, 8), "Draufsicht (vorn = unten), Maße in mm, gestrichelt = Schätzwert", fill="black", font=fb)
    rect(0, W, 0, RIM, ox, oy, True, (90, 90, 90), False, "Vorderschale Entwurf 3 (bleibt)")
    rect(0, W, RIM, D, ox, oy, True, (0, 0, 0), False)
    items = [p for p in parts() if p.name not in ("Pi 4 Bauteile (Hülle, USB 16 hoch)",)]
    for i, p in enumerate(items):
        x0, x1, y0, y1 = p.box[:4]
        rect(x0, x1, y0, y1, ox, oy, True, p.colour, p.est, str(i + 1))
    rect(WALL + 0.4, 96.0, PI_Y0 - 0.5, PI_Y0 + 57.0, ox, oy, True, (120, 140, 140), False)
    lx = ox + W * s + 30
    d.text((lx, m + 40), "Teile:", fill="black", font=fb)
    for i, p in enumerate(items):
        d.text((lx, m + 75 + i * 24), f"{i + 1}  {p.name}" + ("  (geschätzt)" if p.est else ""), fill=p.colour, font=f)
    d.text((lx, m + 85 + len(items) * 24), f"Außen {W:.0f} × {D:.0f} × {H:.0f}", fill="black", font=fb)
    # Seitenschnitt von links gesehen (Y nach rechts, Z nach oben)
    oy2 = oy + m + 40 + (H + 2) * s
    d.text((m, oy + m), "Seitenansicht von links (vorn = links), Höhen", fill="black", font=fb)
    ox2 = m
    sy = lambda y: y * s * W / D * 0 + y * s
    d.rectangle([ox2, oy2 - H * s, ox2 + D * s, oy2], outline="black", width=3)
    d.line([ox2 + RIM * s, oy2 - H * s, ox2 + RIM * s, oy2], fill=(90, 90, 90), width=2)
    for i, p in enumerate(items):
        _, _, y0, y1, z0, z1 = p.box
        rect(y0, y1, z0, z1, ox2, oy2, True, p.colour, p.est, str(i + 1))
    rect(PI_Y0 - 0.5, PI_Y0 + 57.0, PI_PLATE_Z[0], PI_PLATE_Z[1], ox2, oy2, True, (120, 140, 140), False)
    path = out_dir / "e4_plan.png"
    img.save(path)
    return path


if __name__ == "__main__":
    s = solids()
    print("Überschneidungen:", assembly(s))
    for k, r in check(print_parts(s)).items():
        print(k, r)
    for f in export(HERE / "out", s):
        print(f)
    for f in images(sol=s):
        print(f)
    print(plan())
