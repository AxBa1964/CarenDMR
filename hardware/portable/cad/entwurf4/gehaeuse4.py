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
# 0.2.1.428 nach Axels Skizze 25.12.: nichts übereinander. Vorn liegt der Pi (links, USB-C-Kante vorn,
# Sabrent rechts daneben im Pi), rechts daneben liegt das LTE-Modul, ganz hinten stehen Akku und
# Ladeplatine hochkant. Deckel schräg: vorn 72 hoch wie die Vorderschale, hinten 48.

CHAMFER = 15.0                                # 45°-Fase an der hinteren Oberkante (Teil des Unterteils)
H_REAR = H - CHAMFER                          # 57: Rückwand außen
SLOPE_Y0 = D - CHAMFER                        # 107: Hinterkante des flachen Deckels
SLOPE = 1.0                                   # 45° – druckt im Unterteil ohne Stützen


ANT_X = (30.0, 102.0)                         # Klebeantenne 72 × 21 innen auf der Fase, Rest auf die Rückwand


def fase_z(y: float) -> float:
    """Innenseite der 45°-Fase: Höhe an der Tiefe y."""
    return H_REAR + (D - IN_Y1) - WALL * math.sqrt(2) + (IN_Y1 - y)


def fase_y(z: float) -> float:
    return IN_Y1 - (z - (H_REAR + (D - IN_Y1) - WALL * math.sqrt(2)))


def top_at(y: float) -> float:
    """Außenhöhe des Gehäuses an der Tiefe y (Oberseite Deckel)."""
    return H - max(0.0, y - SLOPE_Y0) * SLOPE


LID_T = 2.0
PI_X0, PI_Y0 = 7.0, 48.5                      # Pi 4: USB-C-Kante vorn, GPIO hinten, USB rechts
PI_STANDOFF = 5.0
PI_BOARD_Z = WALL + PI_STANDOFF               # 7,0
PI_T = 1.4
PI_TOP = PI_BOARD_Z + PI_T
PI_HOLES = [(PI_X0 + x, PI_Y0 + y) for x in (3.5, 61.5) for y in (3.5, 52.5)]
SAB_Y = PI_Y0 + 9.0                           # vordere USB-Buchse (Herstellerzeichnung: 9 von der USB-C-Kante)
SAB_Z = PI_TOP + 4.0                          # untere Buchse des Stapels (geschätzt)
LTE = (120.0, 185.0, 70.0, 100.5, 9.0, 37.0)  # A7670X liegend auf 7-mm-Domen, mit 40-pol. Leiste
LTE_DOME_H = 7.0
AKKU = (10.0, 75.0, 107.0, 119.0, 2.5, 42.5)  # 124065 hochkant: 65 lang, 12 dick, 40 hoch
IP = (123.5, 188.5, 107.0, 112.7, 8.0, 40.5)  # IP5328P hochkant, Bauteile nach vorn; Micro-USB-Kante an der rechten Wand
#   Lochbild symmetrisch: die Platine passt mit USB-Kante oben oder unten (unten 6 mm frei für die Litzen)
IP_PLATE_Y = (113.2, 115.2)                   # Halteplatte hinter der IP-Platine (3 mm für Lötstellen)
SWITCH = (92.0, 106.8, IN_Y1 - 14.0, IN_Y1, 8.0, 18.3)    # KCD11 in der Rückwand, zwischen Akku und IP5328P
MICRO_WIN = (IP[2] - 2.5, IP[3] + 1.5, IP[4] - 0.5, IP[5] + 0.5)  # Fenster rechte Wand: Micro-USB laden + Taster
BUEGEL_Y, BUEGEL_Z = 82.0, 28.0               # Aufnahme für den Gerätebügel, je Seite
BUEGEL_PAD_D, BUEGEL_PAD_T = 24.0, 6.0
INSERT_M5 = (6.5, 9.5)    # Einschmelzmutter M5 (ruthex M5×9,5: außen 7,1, Loch 6,4, Wand ≥ 2,6; CNC Kitchen/Prusa
#                           gleiche Länge): 6,4 + 0,1, weil waagerecht gedruckte Löcher 0,1–0,2 enger werden
BUEGEL_BOSS = (13.0, 4.0)                     # Innendom Ø / Länge, damit die Mutter ganz Halt hat
# Lautsprecher im Deckel (Axel 26.12.: alter Funkgeräte-Lautsprecher, rund Ø 56,7, 14 tief, ohne Laschen)
SPK_C = (150.0, 76.3)                         # Mitte (über der LTE-Platine, wie auf Axels Foto)
SPK_D, SPK_T = 56.7, 14.0
SPK_PAD = 1.0                                 # Auflagen: Membran bleibt 1 mm vom Deckel weg
SPK_AIR = 0.6                                 # Luft im Durchmesser je Seite (Rand teils beschädigt)
SPK_HOLE_D, SPK_HOLE_R = 3.0, 22.0            # Schalllöcher Ø 3 innerhalb r 22 (Sicke bleibt frei)
SPK_ANG = (45.0, 135.0, 225.0, 315.0)         # Zentrierbögen und Klemmen auf den Diagonalen
SPK_BOSS_R, SPK_BOSS_D, SPK_BOSS_H = SPK_D / 2 + 6.5, 7.0, 2.0
CLAMP_L, CLAMP_W, CLAMP_T = 13.5, 7.0, 2.0    # Klemme: greift 2,5 mm (1–4 mit Langloch) über den Rand
LID_SCREWS = [(5.5, 54.0), (5.5, 102.0), (W - 5.5, 54.0), (W - 5.5, 102.0)]


def parts() -> list[Part]:
    p = []
    a = p.append
    px1, py1 = PI_X0 + 85.0, PI_Y0 + 56.0
    a(Part("Pi 4 Platine", (PI_X0, px1, PI_Y0, py1, PI_BOARD_Z, PI_TOP), "#2e8b57"))
    a(Part("Pi 4 Bauteile (Hülle, USB 16 hoch)", (PI_X0, px1, PI_Y0, py1, PI_TOP, PI_TOP + 16.0), "#3cb371", True))
    a(Part("Pi 4 USB-Überstand", (px1, px1 + 2.5, PI_Y0 + 1.0, py1 - 1.0, PI_TOP, PI_TOP + 16.0), "#3cb371", True))
    a(Part("Flachband zum Display (Stecker + Bogen)", (PI_X0 + 7.0, PI_X0 + 58.0, py1 - 8.0, py1, PI_TOP + 16.0,
                                                       PI_TOP + 30.0), "#999999", True))
    a(Part("USB-C-Stecker Pi (Strom)", (PI_X0 + 5.2, PI_X0 + 17.2, 22.0, PI_Y0 - 0.2, PI_TOP - 2.0,
                                         PI_TOP + 5.0), "#555555", True))
    a(Part("Sabrent", (px1 + 2.5, px1 + 50.5, SAB_Y - 12.2, SAB_Y + 12.2, SAB_Z - 6.0, SAB_Z + 6.0), "#d4ac0d", True))
    a(Part("Klinkenstecker 2×", (px1 + 50.5, px1 + 85.5, SAB_Y - 9.0, SAB_Y + 9.0, SAB_Z - 4.9, SAB_Z + 4.9), "#7d6608"))
    a(Part("Kabelbogen Klinken", (px1 + 85.5, px1 + 94.0, SAB_Y - 9.0, SAB_Y + 9.0, SAB_Z - 4.9, SAB_Z + 4.9), "#7d6608", True))
    a(Part("LTE A7670X mit Leiste", LTE, "#2874a6"))
    a(Part("Verteiler +5 V", (96.0, 118.0, 73.0, 87.0, 2.0, 24.0), "#e74c3c"))
    a(Part("Verteiler GND", (96.0, 118.0, 89.0, 103.0, 2.0, 24.0), "#34495e"))
    a(Part("PAM8302", (160.0, 184.0, 48.5, 63.5, 2.0, 4.0), "#8e44ad"))
    a(Part("Akku 4000 mAh (hochkant)", AKKU, "#c0392b"))
    a(Part("IP5328P (hochkant)", IP, "#a04000"))
    a(Part("Micro-USB-Ladestecker (Körper außen)", (W, W + 20.0, IP[2] - 1.5, IP[3] + 0.5, 20.0, 31.0), "#555555", True))
    a(Part("Ein/Aus KCD11 (Körper)", (SWITCH[0] + 0.8, SWITCH[1] - 0.8, SWITCH[2], SWITCH[3], SWITCH[4] + 0.6,
                                       SWITCH[5] - 0.6), "#222222"))
    sx, sy = SPK_C
    a(Part("Lautsprecher rund Ø 56,7", (sx - SPK_D / 2, sx + SPK_D / 2, sy - SPK_D / 2, sy + SPK_D / 2,
                                         H - LID_T - SPK_PAD - SPK_T, H - LID_T - SPK_PAD), "#c0392b"))
    # Antenne innen auf der 45°-Fase des Unterteils (Klötzchen als Hülle unter der Fase)
    a(Part("LTE-Klebeantenne (Fase innen)", (ANT_X[0], ANT_X[1], fase_y(H - LID_T - 0.3), IN_Y1,
                                             fase_z(IN_Y1) - 1.6, H - LID_T - 0.3), "#5dade2"))
    return p


# ---------------------------------------------------------------- Unterteil

def _side_profile(y0, y1, z_bottom, drop):
    """Profil (y, z) unter der Schräge (mit Knick bei SLOPE_Y0): von z_bottom bis top_at(y) − drop."""
    return [(y0, z_bottom), (y1, z_bottom), (y1, top_at(y1) - drop), (SLOPE_Y0, H - drop), (y0, H - drop)]


def _boss(x_wall: float, yc: float, side: int):
    """Schraubdom für den Deckel an der Seitenwand oben, folgt der Schräge, unten 45° (stützfrei)."""
    near, far = x_wall, x_wall + side * 7.0
    pts = []
    for y in (yc - 4.0, yc + 4.0):
        t = top_at(y) - LID_T - 0.05
        pts += [(near, y, t - 19.0), (far, y, t - 12.0), (far, y, t), (near, y, t)]
    return hull(pts)


def _gussets_boss(p0, axis_sign: int, length: float, d: float):
    """Waagerechter Dom entlang −Y aus einer senkrechten Platte, unten 45° abgestützt."""
    x, y, z = p0
    pts = []
    for k in range(G.SEG):
        a = 2 * math.pi * k / G.SEG
        pts.append((x + d / 2 * math.cos(a), y, z + d / 2 * math.sin(a)))
        pts.append((x + d / 2 * math.cos(a), y + axis_sign * length, z + d / 2 * math.sin(a)))
    pts.append((x, y, z - d / 2 - length))
    return hull(pts)


def tray():
    # außen: bis unter den flachen Deckel, hinten die 45°-Fase bis zur vollen Höhe
    lt = H - LID_T - 0.05
    outer = (box(0, W, RIM, SLOPE_Y0 + 0.01, 0.0, lt)                  # prism() ist konvex → in Stücken
             + prism([(SLOPE_Y0, 0.0), (D, 0.0), (D, H_REAR), (SLOPE_Y0, H)], "x", 0, W))
    ceil = WALL * math.sqrt(2)                                          # Wandstärke senkrecht zur Fase
    inner = prism([(RIM - 1, WALL), (IN_Y1, WALL), (IN_Y1, H_REAR + (D - IN_Y1) - ceil),
                   (SLOPE_Y0 - 30.0 - ceil, H + 30.0), (RIM - 1, H + 30.0)], "x", WALL, W - WALL)
    shell = outer - inner
    add, cut = [], []
    for xc in G.CLIPS_X:
        cut.append(G.groove("unten", xc))
    for side in ("links", "rechts"):
        for z in G.SIDE_SCREW_Z:
            x0 = -1.0 if side == "links" else W - WALL - 0.5
            cut.append(rod((x0, G.SIDE_SCREW_Y, z), "x", WALL + 1.5, P.SCREW_THROUGH, up=(0, 0, 1)))
    # Gerätebügel: außen Verstärkung Ø 24 × 4, innen Mutterfalle M5, Loch 5,5
    for side in (-1, 1):
        xw = 0.0 if side < 0 else W
        xin = xw + (0.01 if side < 0 else -0.01)                        # Wandaußenseite (leicht in der Wand)
        xout = xw - BUEGEL_PAD_T if side < 0 else xw + BUEGEL_PAD_T
        h = BUEGEL_PAD_D / 2                                              # Verstärkung 24 × 24 × 4, unten 45°
        add.append(prism([(xin, BUEGEL_Z - h - BUEGEL_PAD_T), (xout, BUEGEL_Z - h), (xout, BUEGEL_Z + h),
                           (xin, BUEGEL_Z + h)], "y", BUEGEL_Y - h, BUEGEL_Y + h))
        # innen: Dom für die Einschmelzmutter (von innen eingesetzt), unten 45°
        bd, bl = BUEGEL_BOSS
        xi = WALL - 0.01 if side < 0 else W - WALL + 0.01
        xe = xi + (bl if side < 0 else -bl)
        pts = []
        for k in range(G.SEG):
            ang = 2 * math.pi * k / G.SEG
            for xx in (xi, xe):
                pts.append((xx, BUEGEL_Y + bd / 2 * math.cos(ang), BUEGEL_Z + bd / 2 * math.sin(ang)))
        pts += [(xi, BUEGEL_Y, BUEGEL_Z - bd / 2 - bl)]
        add.append(hull(pts))
        # Bohrung durchgehend von außen bis innen (Ø der Einschmelzmutter), Spitze oben gegen Überhang
        x0 = (xw - BUEGEL_PAD_T - 1.0) if side < 0 else (W - WALL - bl - 1.0)
        cut.append(rod((x0, BUEGEL_Y, BUEGEL_Z), "x", WALL + BUEGEL_PAD_T + bl + 2.0, INSERT_M5[0], up=(0, 0, 1)))
    for x, y in LID_SCREWS:
        side = 1 if x < W / 2 else -1
        add.append(_boss(WALL - 0.01 if side > 0 else W - WALL + 0.01, y, side))
        t = top_at(y) - LID_T
        cut.append(rod((x, y, t - 10.0), "z", 10.5, P.SCREW_PILOT))
    # Pi 4: 4 Abstandshalter 5 mm
    for x, y in PI_HOLES:
        add.append(rod((x, y, WALL - 0.01), "z", PI_STANDOFF + 0.01, 6.0))
        cut.append(rod((x, y, WALL + 0.8), "z", PI_STANDOFF + 1.0, P.SCREW_PILOT))
    # Sabrent: Sattel unter dem Körper
    sz0 = SAB_Z - 6.0 - 0.3
    sx0 = PI_X0 + 85.0 + 8.0
    sad = box(sx0, sx0 + 10.0, max(SAB_Y - 14.5, RIM + 7.0), SAB_Y + 13.5, WALL - 0.01, sz0 + 3.0)
    add.append(sad - box(sx0 - 1, sx0 + 11, SAB_Y - 12.5, SAB_Y + 12.5, sz0, sz0 + 10.0))
    # LTE: 4 Dome im Raster 58 × 23
    lcx, lcy = (LTE[0] + LTE[1]) / 2, (LTE[2] + LTE[3]) / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = lcx + sx * K.LTE_HOLES[0] / 2, lcy + sy * K.LTE_HOLES[1] / 2
            add.append(rod((x, y, WALL - 0.01), "z", LTE_DOME_H + 0.01, 5.5))
            cut.append(rod((x, y, WALL + 1.0), "z", LTE_DOME_H, P.SCREW_PILOT))
    # Verteiler und PAM: Taschen am Boden
    for pr in parts():
        if pr.name.startswith(("Verteiler", "PAM")):
            b = pr.box
            hgt = 7.0 if pr.name.startswith("Verteiler") else 3.0
            add.append(box(b[0] - 1.5, b[1] + 1.5, b[2] - 1.5, b[3] + 1.5, WALL - 0.01, WALL + hgt)
                       - box(b[0] - 0.3, b[1] + 0.3, b[2] - 0.3, b[3] + 0.3, WALL, WALL + hgt + 1))
    # Akku hochkant: Schacht 1,6 × 18 hoch, 0,5 Luft
    a = AKKU
    add.append(box(a[0] - 2.1, a[1] + 2.1, a[2] - 2.1, IN_Y1 + 0.01, WALL - 0.01, WALL + 18.0)
               - box(a[0] - 0.5, a[1] + 0.5, a[2] - 0.5, a[3] + 0.5, WALL, WALL + 19.0))
    # IP5328P hochkant: Halteplatte mit 4 waagerechten Domen (unten 45°), Lochbild aus Passprobe 5
    py0, py1 = IP_PLATE_Y
    add.append(box(IP[0] - 2.0, IP[1] + 2.0, py0, IN_Y1 + 0.01, WALL - 0.01, IP[5] + 1.0))
    holes = [(hx, hz) for hx in (IP[0] + P.IP_HOLE_INSET_LONG, IP[1] - P.IP_HOLE_INSET_LONG)
             for hz in (IP[4] + P.IP_HOLE_INSET, IP[5] - P.IP_HOLE_INSET)]
    for hx, hz in holes:
        add.append(_gussets_boss((hx, py0 + 0.01, hz), -1, py0 - IP[3], 5.0))
        cut.append(rod((hx, IP[3] - 0.5, hz), "y", 8.0, P.SCREW_PILOT_H))
    # Rückwand: Ein/Aus (Brücke 14,8)
    s = SWITCH
    cut.append(box(s[0], s[1], IN_Y1 - 1, D + 1, s[4], s[5]))
    # rechte Wand: Fenster vor der kurzen Kante der IP5328P (Micro-USB zum Laden, Taster), oben Giebel
    y0, y1, z0, z1 = MICRO_WIN
    yc = (y0 + y1) / 2
    cut.append(prism([(y0, z0), (y1, z0), (y1, z1), (yc, z1 + (y1 - y0) / 2), (y0, z1)], "x", W - WALL - 1, W + 1))
    # Lüftung: Schlitze in der Rückwand oben (je 2 × 10, Giebel)
    for i in range(12):
        x = 20.0 + i * 11.0
        if SWITCH[0] - 3 < x < SWITCH[1] + 3:
            continue
        pts = []
        for y in (IN_Y1 - 1, D + 1):
            pts += [(x - 1.0, y, 26.0), (x + 1.0, y, 26.0), (x + 1.0, y, 36.0), (x, y, 37.0), (x - 1.0, y, 36.0)]
        cut.append(hull(pts))
    body = union([shell] + add)
    for c in cut:
        body = body - c
    return body


def _arc(cx, cy, r0, r1, a0, a1, z0, z1, seg: int = 8):
    """Ringstück zwischen r0 und r1, Winkel a0…a1 (Grad), Höhe z0…z1 – aus konvexen Teilstücken."""
    parts = []
    for i in range(seg):
        t0 = math.radians(a0 + (a1 - a0) * i / seg)
        t1 = math.radians(a0 + (a1 - a0) * (i + 1) / seg)
        pts = []
        for t in (t0, t1):
            for r in (r0, r1):
                for z in (z0, z1):
                    pts.append((cx + r * math.cos(t), cy + r * math.sin(t), z))
        parts.append(hull(pts))
    return union(parts)


def _speaker_holder():
    """Auflagen, Zentrierbögen und Schraubdome für den runden Lautsprecher (am Deckel innen)."""
    cx, cy = SPK_C
    r = SPK_D / 2
    z = H - LID_T
    add = []
    for ang in SPK_ANG:
        add.append(_arc(cx, cy, r - 2.5, r + SPK_AIR, ang - 10, ang + 10, z - SPK_PAD, z + 0.01))   # Auflage
        add.append(_arc(cx, cy, r + SPK_AIR, r + SPK_AIR + 2.0, ang - 14, ang + 14, z - 6.0, z + 0.01))  # Bogen
        t = math.radians(ang)
        add.append(rod((cx + SPK_BOSS_R * math.cos(t), cy + SPK_BOSS_R * math.sin(t), z - SPK_BOSS_H), "z",
                       SPK_BOSS_H + 0.01, SPK_BOSS_D))
    return add


def _speaker_cuts():
    cx, cy = SPK_C
    z = H - LID_T
    cut = []
    step = 5.0
    n = int(SPK_HOLE_R // step) + 1
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            x = cx + i * step + (step / 2 if j % 2 else 0.0)
            y = cy + j * step * math.sqrt(3) / 2
            if math.hypot(x - cx, y - cy) <= SPK_HOLE_R:
                cut.append(rod((x, y, z - 1.0), "z", LID_T + 2.0, SPK_HOLE_D))
    for ang in SPK_ANG:                                                # Schraublöcher M2,5, 0,6 mm Haut außen
        t = math.radians(ang)
        cut.append(rod((cx + SPK_BOSS_R * math.cos(t), cy + SPK_BOSS_R * math.sin(t), z - SPK_BOSS_H - 1.0), "z",
                       SPK_BOSS_H + 1.0 + LID_T - 0.6, P.SCREW_PILOT))
    return cut


def lid():
    """Flacher Deckel von der Vorderschale bis zur Fase; Taschen für die oberen Clips, Lautsprecher rechts.

    Druck flach auf der Außenseite."""
    body = union([box(0, W, RIM, SLOPE_Y0, H - LID_T, H)] + _speaker_holder())
    cut = [G.groove("oben", xc) for xc in G.CLIPS_X]
    for x, y in LID_SCREWS:
        cut.append(rod((x, y, top_at(y) - LID_T - 1), "z", LID_T + 3, P.SCREW_THROUGH))
    for i in range(9):                                                 # Lüftung über dem Pi
        x = PI_X0 + 12.0 + i * 7.0
        cut.append(box(x - 1.0, x + 1.0, PI_Y0 + 10.0, PI_Y0 + 46.0, H - LID_T - 1, H + 1))
    cut += _speaker_cuts()
    for c in cut:
        body = body - c
    return body


def clamp(foot: float = 0.0):
    """Klemme für den Lautsprecherrand: Leiste mit Langloch (radial ±1,5 verstellbar).

    ``foot`` = Fuß unter dem Schraubende für dicke Ränder. Liegt flach, ohne Stützen."""
    bar = box(0, CLAMP_L, 0, CLAMP_W, 0, CLAMP_T)
    if foot > 0:
        bar = bar + box(CLAMP_L - 7.0, CLAMP_L, 0, CLAMP_W, CLAMP_T - 0.01, CLAMP_T + foot)   # Fuß nur auf dem Dom
    sx = CLAMP_L - 4.5                                                # Schraube 4,5 vom äußeren Ende
    slot = union([rod((sx + dx, CLAMP_W / 2, -1), "z", CLAMP_T + foot + 2, P.SCREW_THROUGH) for dx in (-1.5, 0, 1.5)]
                 + [box(sx - 1.5, sx + 1.5, CLAMP_W / 2 - P.SCREW_THROUGH / 2, CLAMP_W / 2 + P.SCREW_THROUGH / 2,
                        -1, CLAMP_T + foot + 1)])
    return bar - slot


def clamps_plate():
    """4 Klemmen für dünnen Rand (bis 1,5) und 4 mit Fuß 1,5 für dicken Rand (1,5–3,5), nebeneinander."""
    out = []
    for k in range(4):
        out.append((f"klemme_duenn_{k + 1}", clamp(0.0).translate([0, k * (CLAMP_W + 4), 0]), "#1A1A1A"))
        out.append((f"klemme_dick_{k + 1}", clamp(1.5).translate([CLAMP_L + 5, k * (CLAMP_W + 4), 0]), "#1A1A1A"))
    return out


# ---------------------------------------------------------------- Prüfung, Druck, Bilder

def solids() -> dict:
    return {"schale_vorne": G.front_shell(), "unterteil": tray(), "deckel": lid()}


def _part_solid(p):
    """Klötzchen eines Teils; runder Lautsprecher als Zylinder, Antenne als Folie auf Fase und Rückwand."""
    b = p.box
    if p.name.startswith("Lautsprecher rund"):
        return rod(((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, b[4]), "z", b[5] - b[4], b[1] - b[0])
    if p.name.startswith("LTE-Klebeantenne"):
        t, g = 0.4, 0.05                                               # Folie, Abstand zur Wand
        z_top = b[5]
        y_top = fase_y(z_top) - g
        y_bot = IN_Y1 - g
        z_bot = fase_z(IN_Y1) - g
        slant = prism([(y_top, z_top), (y_bot, z_bot), (y_bot - t, z_bot - t * 0.4), (y_top - t, z_top - t)],
                      "x", b[0], b[1])
        wall = box(b[0], b[1], y_bot - t, y_bot, b[4], z_bot)
        return slant + wall
    return box(*b)


def assembly(sol: dict | None = None) -> dict:
    sol = sol or solids()
    clash = {}
    names = list(sol)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (sol[a] ^ sol[b]).volume()
            if v > 0.01:
                clash[f"{a} × {b}"] = round(v, 2)
    comps = [(p.name, _part_solid(p)) for p in parts()]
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
            v = (_part_solid(a) ^ _part_solid(b)).volume()
            if v > 0.05:
                clash[f"{a.name} × {b.name}"] = round(v, 2)
    return clash


def print_parts(sol: dict | None = None) -> dict:
    sol = sol or solids()
    flat = lambda m: G._to_bed(m.rotate([180, 0, 0]))                  # Deckel flach, Außenseite aufs Bett
    return {
        "unterteil": [("unterteil", G._to_bed(sol["unterteil"]), "#1A1A1A")],
        "deckel": [("deckel", flat(sol["deckel"]), "#1A1A1A")],
        "klemmen_lautsprecher": clamps_plate(),
    }


BRIDGES = {"unterteil": 14.8 * WALL + 2 * 10.7 + 8.0,   # Ein/Aus-Ausschnitt + kleine Reste an Domen/Fenstern (mm²)
           "deckel": 2.0, "klemmen_lautsprecher": 0.0}                                   # flach gedruckt


def floating(man, step: float = 0.2) -> list:
    """Schwebende Regionen wie im Slicer: Schichtinsel ohne Verbindung über tragende Inseln bis zum Bett.

    Liefert die Starthöhen (mm) solcher Inseln. Eine Insel trägt nur, wenn sie selbst getragen ist –
    eine 45°-Spitze, die frei in der Luft beginnt, zählt also als schwebend.
    """
    zmax = man.bounding_box()[5]
    bad, held, z = [], None, step / 2
    while z < zmax:
        now = []
        for isl in man.slice(z).decompose():
            if z < step or (held is not None and (isl ^ held).area() > 1e-4):
                now.append(isl)
            elif isl.area() > 0.05 and (not bad or bad[-1] < z - 2 * step):
                bad.append(round(z, 1))
        held = None
        for isl in now:
            held = isl if held is None else held + isl
        z += step
    return bad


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
                                    "floating": floating(man),
                                    "zmin": round(float(tm.bounds[0][2]), 4),
                                    "overhang_mm2": round(float(tm.area_faces[down].sum()), 1),
                                    "size": [round(float(v), 1) for v in tm.extents]}
    return res


def export(out: Path, sol: dict | None = None) -> list[Path]:
    (out / "3mf").mkdir(parents=True, exist_ok=True)
    for old in ("passprobe_usbc", "pi_traeger", "passprobe_rueckwand"):
        (out / "3mf" / f"{old}.3mf").unlink(missing_ok=True)
    files = []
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
                     (tm(sh(sol["deckel"], 60.0)), "#5a5a5a")],
                    (0.55, 0.9, -0.75), size=(1800, 1200), fine=6.0,
                    title="Explosion: Vorderschale (bleibt), Unterteil mit Rückwand und Bügelaufnahme, schräger Deckel")
    paths.append(out_dir / "e4_explosion.png"); img.save(paths[-1])
    items = [(tm(sol["schale_vorne"]), "#6b6b6b"), (tm(sol["unterteil"]), "#808080")]
    img = G._render(items + comp + e3, (0.0, 0.25, -1.0), size=(1800, 1300), fine=8.0,
                    title="Draufsicht ohne Deckel: Pi liegend, Sabrent, Verteiler, LTE liegend, hinten Akku und Ladeplatine hochkant")
    paths.append(out_dir / "e4_draufsicht.png"); img.save(paths[-1])
    img = G._render(items + comp + e3, (0.5, 0.8, -0.8), size=(1800, 1200), fine=8.0,
                    title="Schräg von vorn oben, ohne Deckel (Teile als Klötzchen)")
    paths.append(out_dir / "e4_innen_schraeg.png"); img.save(paths[-1])
    img = G._render([(tm(sol["schale_vorne"]), "#3d3d3d"), (tm(sol["unterteil"]), "#4a4a4a"),
                     (tm(sol["deckel"]), "#5a5a5a")], (0.7, -1.0, -0.45), size=(1800, 1100), fine=6.0,
                    title="Von hinten links: Ein/Aus und Lüftung in der Rückwand, Bügelaufnahme links, hinten 45°-Fase")
    paths.append(out_dir / "e4_hinten_links.png"); img.save(paths[-1])
    img = G._render([(tm(sol["schale_vorne"]), "#3d3d3d"), (tm(sol["unterteil"]), "#4a4a4a"),
                     (tm(sol["deckel"]), "#5a5a5a")], (-0.7, -1.0, -0.45), size=(1800, 1100), fine=6.0,
                    title="Von hinten rechts: Ladefenster (Micro-USB und Taster der Ladeplatine), Bügelaufnahme rechts")
    paths.append(out_dir / "e4_hinten_rechts.png"); img.save(paths[-1])
    # Deckel von innen mit Lautsprecher und Klemmen (dünne Variante), um 180° gedreht wie auf dem Tisch
    cx, cy = SPK_C
    z = H - LID_T
    r = SPK_D / 2
    items = [(tm(sol["deckel"]), "#4a4a4a"),
             (tm(rod((cx, cy, z - SPK_PAD - SPK_T), "z", SPK_T, SPK_D)), "#c0392b")]
    for ang in SPK_ANG:
        c = clamp(0.0).translate([-(CLAMP_L - 4.5), -CLAMP_W / 2, 0])     # Schraube im Ursprung
        c = c.rotate([0, 0, ang])                                       # langes Ende zur Mitte
        c = c.translate([cx + SPK_BOSS_R * math.cos(math.radians(ang)), cy + SPK_BOSS_R * math.sin(math.radians(ang)),
                         z - SPK_PAD - 1.0 - CLAMP_T])
        items.append((tm(c), "#d4ac0d"))
    img = G._render(items, (0.35, 0.55, 1.0), size=(1800, 1100), fine=6.0,
                    title="Deckel von innen: Lautsprecher (rot) mit 4 Klemmen (gelb), Auflagen und Zentrierbögen")
    paths.append(out_dir / "e4_deckel_lautsprecher.png"); img.save(paths[-1])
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
    d.line([(ox2 + SLOPE_Y0 * s, oy2 - H * s), (ox2 + D * s, oy2 - H_REAR * s)], fill=(200, 0, 0), width=3)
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
