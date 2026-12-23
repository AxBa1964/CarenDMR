"""DigiFunkPortable – Entwurf 3, Passproben (0.2.1.408).

Fünf kleine Druckteile, bevor die Schalen gedruckt werden (Axel 21./23.12.2026). Jedes Teil benutzt dieselben
Maße und Halter wie später das Gehäuse (aus ``kloetzchen.py`` bzw. dem DigiFunk-CAD), damit das Ergebnis
übertragbar ist.

  1 passprobe_1_display      Display-Rahmen: Fenster, Führungsrippen, 2 Dome + 2 Niederhalter
  2 passprobe_2_tasten_mic   Frontstück mit 2 Gateron-Öffnungen, RJ45-Ausschnitt mit Auflagen; Tastenträger extra
  3 passprobe_3_lautsprecher Gitter, Tasche, 2 Schraubdome außerhalb des Körpers (Mitte 37,0)
  4 passprobe_4_schalenecke  Ecke Vorder- und Rückschale: Zentrierrand, Clip, Schraubdom
  5 passprobe_5_akku_lade    Akkufach und 4 Stifte im (geschätzten) Lochbild der IP5328P

Alle Teile liegen flach so auf der Platte, wie sie gedruckt werden (Sichtseite bzw. Boden unten), sind ohne
Stützen druckbar und geschlossene Netze aus einem Stück (``check()``). Druck: Bambu Lab H2S, PETG, 0,2 mm.

Benötigt: ``pip install manifold3d trimesh lxml networkx`` (Pillow für die Vorschau).

Aufruf (PC):  python hardware/portable/cad/entwurf3/passproben.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kloetzchen as K  # noqa: E402  (gemeinsame Maße)

SEG = 48                     # Kreissegmente
FRONT_T = K.FRONT            # 3,0 wie DigiFunk-Blende
CLEAR = 0.3                  # Spiel Bauteil ↔ Rippe/Ausschnitt
RIB_W = 1.6
SCREW_PILOT = 2.2            # M2,5 × 8 selbstschneidend (DigiFunk)
SCREW_THROUGH = 2.8
SCREW_PILOT_H = 2.0          # 0.2.1.410: waagerecht gedruckte Gewindelöcher rund Ø 2,0 (Tropfen waren zu groß, Axel 23.12.)
BOSS_D = 6.0
SPK_PILOT = 1.8              # M2 selbstschneidend in die Lautsprecherdome
SPK_BOSS_D = 5.0
SPK_CABLE_NOTCH = 12.0       # 0.2.1.410: Kabel mit Vergussklecks tritt mittig an den Seiten ohne Laschen aus (Axel 23.12.)

# IP5328P-Lochbild: aus dem Foto vom 19.12. geschätzt (Lochmitten ≈ 2,6 mm von den Kanten) → Probe klärt es
IP_HOLE_INSET = 2.6          # kurze Richtung: passt (Probe 5, Axel 23.12.)
IP_HOLE_INSET_LONG = 3.25    # 0.2.1.410: lange Richtung gemessen 61,5 außen − 3,0 Loch = 58,5 Mitte → (65 − 58,5) / 2
IP_HOLE_D = 3.0              # gemessen (Axel 23.12.)
IP_PIN_D = 2.6               # 0,4 Spiel zum Loch 3,0
IP_STANDOFF_H = 3.0          # Bauteile oben; 3 mm Luft für die Lötstellen unter der Platine


def _m():
    import manifold3d as m
    return m


def box(x0, x1, y0, y1, z0, z1):
    m = _m()
    return m.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl(x, y, z0, z1, d):
    m = _m()
    return m.Manifold.cylinder(z1 - z0, d / 2, d / 2, SEG).translate([x, y, z0])


def union(parts):
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def prism_x(pts_yz, x0, x1):
    """Konvexes Prisma entlang X aus einem Profil (y, z)."""
    m = _m()
    return m.Manifold.hull_points([(x, y, z) for x in (x0, x1) for y, z in pts_yz])


def prism_xz(pts, y0, y1):
    """Prisma aus einem Profil in der XZ-Ebene, entlang Y von y0 bis y1."""
    m = _m()
    cs = m.CrossSection([pts])
    # extrude: Profil (x, y) entlang z → drehen, damit das Profil in XZ liegt
    solid = m.Manifold.extrude(cs, y1 - y0)            # Profil x,y; Höhe z
    solid = solid.rotate([90, 0, 0])                    # (x, y, z) → (x, -z, y)
    return solid.translate([0, y1, 0])


# ---------------------------------------------------------------- 1 Display-Rahmen

# Display-Halter (0.2.1.409): gleiche Lage wie im Gehäuse (Werte relativ zur Displaykante)
DISP_TOP_GAP = 1.0           # Displayoberkante ↔ Decke
DISP_WEDGE = 3.5             # 45°-Keil über der oberen Rückkante
DISP_BOSS_OFF = CLEAR + BOSS_D / 2   # Dom unter dem Display, berührt es nicht
DISP_BOSS_X = (0.25, 0.75)   # Anteil der Displaybreite


def display_wedge_profile(top_face: float, back: float):
    """45°-Keil: hält die obere Rückkante, Fläche läuft 0,2 hinter der Display-Rückseite durch die Oberkante.

    ``top_face`` = Innenfläche der Decke (Höhe), ``back`` = Tiefe der Display-Rückseite.
    Rückgabe: Punkte (Tiefe, Höhe)."""
    d0 = back - DISP_TOP_GAP + 0.2
    return [(d0, top_face), (d0 + DISP_WEDGE, top_face - DISP_WEDGE), (d0 + DISP_WEDGE, top_face)]


def display_frame():
    """Ausschnitt des Gehäuses um das Display: Fenster, Führungsrippen, oben 2 Keile, unten 2 Dome + Niederhalter."""
    mw, mh = K.DISPLAY_MODULE
    bl, br, bb, bt = K.DISPLAY_BORDER
    m = _m()
    ox = 3.5 + RIB_W + CLEAR                           # Modulecke im Teil
    oy = DISP_BOSS_OFF + BOSS_D / 2 + 2.0              # unten Platz für die Dome
    top = oy + mh + DISP_TOP_GAP                       # entspricht der Decke im Gehäuse
    W = mw + 2 * ox
    H = top + RIB_W + 1.0
    z1 = FRONT_T + K.DISPLAY_T                         # Rückseite Display-Platine
    plate = box(0, W, 0, H, 0, FRONT_T)
    win = box(ox + bl, ox + mw - br, oy + bb, oy + mh - bt, -1, FRONT_T + 1)
    gap = 14.0
    parts = [plate]
    for (x0, x1, y0, y1) in (
            (ox - CLEAR - RIB_W, ox - CLEAR, oy + gap / 2, oy + mh - gap / 2),
            (ox + mw + CLEAR, ox + mw + CLEAR + RIB_W, oy + gap / 2, oy + mh - gap / 2),
            (ox + gap / 2, ox + mw - gap / 2, oy - CLEAR - RIB_W, oy - CLEAR)):
        parts.append(box(x0, x1, y0, y1, FRONT_T - 0.01, z1 - 1.0))
    wedge_top = z1 - DISP_TOP_GAP + 0.2 + DISP_WEDGE
    parts.append(box(ox, ox + mw, top, top + RIB_W, FRONT_T - 0.01, wedge_top))      # steht für die Decke
    prof = display_wedge_profile(top, z1)
    for xa in (ox + 2.0, ox + mw - 8.0):
        parts.append(prism_x([(h, d) for d, h in prof], xa, xa + 6.0))     # (y = Höhe, z = Tiefe)
    holes = []
    for f in DISP_BOSS_X:
        x, y = ox + f * mw, oy - DISP_BOSS_OFF
        parts.append(cyl(x, y, FRONT_T - 0.01, z1, BOSS_D))
        holes.append(cyl(x, y, FRONT_T + 0.8, z1 + 1, SCREW_PILOT))
    body = union(parts) - win
    for h in holes:
        body = body - h
    return body, (W, H)


def clamp_tab():
    """Niederhalter: liegt auf dem Dom und ≈ 4,7 mm auf dem unteren Rand der Display-Platine (Rückseite)."""
    t = box(0, 8.0, 0, 12.0, 0, 2.0)
    return t - cyl(4.0, 4.0, -1, 3, SCREW_THROUGH)


# ---------------------------------------------------------------- 2 Tasten + MIC

def keys_mic():
    pitch, opening = K.SW_PITCH, K.SW_OPENING
    rj_w, rj_d, rj_t = K.RJ_PCB
    cut_w, cut_h = K.RJ_CUT
    H = 46.0
    kx = (10.0 + K.CAP_BODY / 2, 10.0 + K.CAP_BODY / 2 + pitch)    # 2 Tasten
    ky = H - 8.0 - K.CAP_BODY / 2
    rjx = kx[1] + K.CAP_BODY / 2 + 8.0 + rj_w / 2
    W = rjx + rj_w / 2 + 6.0
    plate = box(0, W, 0, H, 0, FRONT_T)
    parts = [plate]
    cuts = [box(x - opening / 2, x + opening / 2, ky - opening / 2, ky + opening / 2, -1, FRONT_T + 1) for x in kx]
    # Pfosten für den Tastenträger (später Leisten an Decke/Boden): Oberkante 12,3 hinter der Blende
    plate_back = FRONT_T + K.CAP_GAP + K.CAP_SHELL_H + K.CAP_BOTTOM_ABOVE_PLATE   # 15,3
    posts = [(kx[0] - K.CAP_BODY / 2 - 4.5, ky), (kx[1] + K.CAP_BODY / 2 + 4.5, ky)]
    for x, y in posts:
        parts.append(cyl(x, y, FRONT_T - 0.01, plate_back, BOSS_D))
        cuts.append(cyl(x, y, plate_back - 8.5, plate_back + 1, SCREW_PILOT))
    # RJ45: Ausschnitt; Platine liegt mit der Oberseite an der Unterkante der Buchse, zwei Auflagen darunter
    jack_bottom = 6.0 + 7.0 + rj_t + CLEAR                  # Platz für die Auflagen unter der Platine
    pcb_top = jack_bottom - CLEAR
    cuts.append(box(rjx - cut_w / 2, rjx + cut_w / 2, jack_bottom - CLEAR, jack_bottom - CLEAR + cut_h, -1, FRONT_T + 1))
    pcb_bottom = pcb_top - rj_t
    for sx in (-1, 1):
        a, b = sorted((rjx + sx * 12.0, rjx + sx * (rj_w / 2 + 0.4)))
        parts.append(box(a, b, pcb_bottom - 7.0, pcb_bottom, FRONT_T - 0.01, FRONT_T + 20.0))
        for hy in (5.0, 16.0):                                 # Lochmitten hinter der Platinen-Vorderkante
            x = rjx + sx * 28.0 / 2                           # Löcher 28 auseinander (DigiFunk)
            cuts.append(_hole_y(x, pcb_bottom - 6.0, pcb_bottom + 1, FRONT_T + hy))
    body = union(parts)
    for c in cuts:
        body = body - c
    return body, (W, H), plate_back


def _hole_y(x, y0, y1, z):
    """Gewindeloch für M2,5 entlang Y (in der Gerätelage senkrecht von oben in die Auflage).

    Im Druck liegt es waagerecht. 0.2.1.410: rund Ø 2,0 statt Tropfen Ø 2,2 – der Tropfen druckte zu groß, die
    Schraube fasste nicht (Axel, Probe 2). Die kleine Rundung oben überbrückt der Drucker ohne Stützen."""
    m = _m()
    c = m.Manifold.cylinder(y1 - y0, SCREW_PILOT_H / 2, SCREW_PILOT_H / 2, SEG).rotate([-90, 0, 0])
    return c.translate([x, y0, z])


def small_hole_faces(tm, down):
    """Abwärts zeigende Flächen, die nur Kuppen kleiner waagerechter Löcher sind (Breite ≤ 1,6 mm, gekrümmt)."""
    import numpy as np
    import trimesh
    idx = np.nonzero(down)[0]
    if len(idx) == 0:
        return np.zeros(len(down), bool)
    pos = {f: k for k, f in enumerate(idx)}
    edges = [(pos[a], pos[b]) for a, b in tm.face_adjacency if a in pos and b in pos]
    comps = trimesh.graph.connected_components(edges, nodes=np.arange(len(idx)), min_len=1)
    out = np.zeros(len(down), bool)
    for comp in comps:
        faces = idx[comp]
        pts = tm.triangles[faces].reshape(-1, 3)
        ext = pts.max(axis=0) - pts.min(axis=0)
        nz = tm.face_normals[faces][:, 2]
        if min(ext[0], ext[1]) <= 1.6 and ext[2] <= 0.6 and nz.max() - nz.min() > 0.05:
            out[faces] = True
    return out


def key_carrier():
    """Tastenträger 3 mm wie DigiFunk: Durchbruch 14,0, von hinten Tasche 15,5 (Sitz 1,5)."""
    pitch = K.SW_PITCH
    kx = (10.0 + K.CAP_BODY / 2, 10.0 + K.CAP_BODY / 2 + pitch)
    posts = (kx[0] - K.CAP_BODY / 2 - 4.5, kx[1] + K.CAP_BODY / 2 + 4.5)
    x0, x1 = posts[0] - 5.0, posts[1] + 5.0
    W, H = x1 - x0, 24.0
    t = box(0, W, 0, H, 0, K.CARRIER_T)
    for x in kx:
        cx = x - x0
        t = t - box(cx - 7.0, cx + 7.0, H / 2 - 7.0, H / 2 + 7.0, -1, 4)
        t = t - box(cx - 7.75, cx + 7.75, H / 2 - 7.75, H / 2 + 7.75, K.SW_SEAT_T, 4)   # Tasche oben (Rückseite)
    for x in posts:
        t = t - cyl(x - x0, H / 2, -1, 4, SCREW_THROUGH)
    return t


# ---------------------------------------------------------------- 3 Lautsprecher

def speaker():
    bw, bh = K.SPEAKER_BODY                    # 31 breit, 28 hoch (Laschen an den 31er-Seiten)
    W, H = bw + 16.0, K.SPEAKER_WITH_LUGS + 8.0
    cx, cy = W / 2, H / 2
    plate = box(0, W, 0, H, 0, FRONT_T)
    pocket_in = (bw + 1.0, bh + 1.0)           # 0,5 Luft rundum
    wall_h = FRONT_T + K.SPEAKER_LUG_DEPTH - 1.4   # unter der Laschenebene
    outer = box(cx - pocket_in[0] / 2 - 1.2, cx + pocket_in[0] / 2 + 1.2, cy - pocket_in[1] / 2 - 1.2,
                cy + pocket_in[1] / 2 + 1.2, FRONT_T - 0.01, wall_h)
    inner = box(cx - pocket_in[0] / 2, cx + pocket_in[0] / 2, cy - pocket_in[1] / 2, cy + pocket_in[1] / 2,
                FRONT_T - 0.5, wall_h + 1)
    parts = [plate, outer - inner]
    cuts = []
    for sx in (-1, 1):                                  # Kabelöffnung an beiden Seiten ohne Lasche, bis zur Platte
        x = cx + sx * (pocket_in[0] / 2 + 0.6)
        cuts.append(box(x - 1.5, x + 1.5, cy - SPK_CABLE_NOTCH / 2, cy + SPK_CABLE_NOTCH / 2, FRONT_T - 0.01, wall_h + 1))
    for s in (-1, 1):
        y = cy + s * K.SPEAKER_LUG_PITCH / 2
        parts.append(cyl(cx, y, FRONT_T - 0.01, FRONT_T + K.SPEAKER_LUG_DEPTH, SPK_BOSS_D))
        cuts.append(cyl(cx, y, FRONT_T + 0.8, FRONT_T + K.SPEAKER_LUG_DEPTH + 1, SPK_PILOT))
    pitch = 3.2
    nx, ny = int((bw - 6) / pitch), int((bh - 6) / pitch)
    for i in range(nx + 1):
        for j in range(ny + 1):
            x = cx - nx * pitch / 2 + i * pitch
            y = cy - ny * pitch / 2 + j * pitch
            cuts.append(cyl(x, y, -1, FRONT_T + 1, 2.0))
    body = union(parts)
    for c in cuts:
        body = body - c
    return body, (W, H)


# ---------------------------------------------------------------- 4 Schalenecke

SHELL_WALL = 2.0
LIP_T, LIP_GAP, LIP_H = 1.2, 0.1, 4.0   # 0.2.1.410: Spiel je Seite 0,2 → 0,1 (Axel: etwas weniger Spalt)
BUMP = 0.5
CORNER = 34.0


def _corner_walls(h, floor_t):
    a = box(0, CORNER, 0, SHELL_WALL, 0, h)
    b = box(0, SHELL_WALL, 0, CORNER, 0, h)
    floor = box(0, CORNER, 0, CORNER, 0, floor_t)
    return a + b + floor


def shell_corner_front():
    """Vorderschale: Boden = Blende 3 mm, Wand 2 mm, oben Zentrierrand mit Clip (Trennebene bei z = 15)."""
    h = 15.0
    body = _corner_walls(h, FRONT_T)
    i0, i1 = SHELL_WALL + LIP_GAP, SHELL_WALL + LIP_GAP + LIP_T
    lip = []
    for along_x in (True, False):
        if along_x:
            lip.append(box(SHELL_WALL - 0.01, CORNER, SHELL_WALL - 0.01, i1, FRONT_T - 0.01, h))
            lip.append(box(i0, CORNER, i0, i1, h - 0.01, h + LIP_H))
        else:
            lip.append(box(SHELL_WALL - 0.01, i1, SHELL_WALL - 0.01, CORNER, FRONT_T - 0.01, h))
            lip.append(box(i0, i1, i0, CORNER, h - 0.01, h + LIP_H))
    body = body + union(lip)
    # Clip an der X-Wand: Zunge zwischen zwei Schlitzen, außen eine 45°-Nase
    cx = 22.0
    body = body - box(cx - 5.0, cx - 4.4, i0 - 0.1, i1 + 0.1, h - 1.0, h + LIP_H + 1)
    body = body - box(cx + 4.4, cx + 5.0, i0 - 0.1, i1 + 0.1, h - 1.0, h + LIP_H + 1)
    nose = _nose(cx - 4.0, cx + 4.0, i0, h + 1.2)
    body = body + nose
    # Schraubdom (Gewinde M2,5 selbstschneidend)
    bx = by = 8.5
    body = body + cyl(bx, by, FRONT_T - 0.01, h, 7.0)
    body = body - cyl(bx, by, FRONT_T + 1.0, h + 1, SCREW_PILOT)
    return body


def _nose(x0, x1, y_face, z0):
    """45°-Nase an der Außenseite des Zentrierrands (y < y_face), druckbar ohne Stützen."""
    m = _m()
    prof = m.CrossSection([[(0.0, 0.0), (BUMP, BUMP), (BUMP, BUMP + 1.0), (0.0, 2 * BUMP + 1.0)]])
    # Profil (u = Vorsprung, v = Höhe) → extrudieren entlang X
    s = m.Manifold.extrude(prof, x1 - x0)          # u→x, v→y, Länge→z
    s = s.rotate([0, 90, 0])                       # (x,y,z) → (z, y, -x): Länge entlang X, u entlang -Z
    s = s.rotate([90, 0, 0])                       # v entlang Z, u entlang Y
    s = s.mirror([0, 1, 0])                        # schmale Seite (Spitze) zeigt nach außen, keine Schwalbe
    bb = s.bounding_box()
    s = s.translate([x0 - bb[0], 0, 0])
    bb = s.bounding_box()
    s = s.translate([0, y_face - bb[4] + 0.01, z0 - bb[2]])
    return s


def shell_corner_rear():
    """Rückschale: Boden = Rückwand 2 mm, Wand 2 mm, oben offen (Trennebene); innen Rast-Nut, Schraube von hinten."""
    h = 14.0
    body = _corner_walls(h, SHELL_WALL)
    # Nut für die Nase: 45° oben und unten, 0,6 tief
    cx = 22.0
    groove = _nose(cx - 4.6, cx + 4.6, SHELL_WALL + 0.0, h - LIP_H + 0.8)
    groove = groove.translate([0, 0.1, 0])
    body = body - groove.scale([1, 1, 1])
    bx = by = 8.5
    body = body + cyl(bx, by, SHELL_WALL - 0.01, h, 7.0)
    body = body - cyl(bx, by, -1, h + 1, SCREW_THROUGH)
    # Schraube von hinten: Kopf sitzt tief im Dom, 3 mm Dom bleiben zum Klemmen → M2,5 × 8 reicht.
    # Oberer Abschluss der Bohrung als 45°-Kegel, damit nichts in der Luft gedruckt wird.
    m = _m()
    seat = h - 3.0
    prof = m.CrossSection([[(0.0, -1.0), (2.8, -1.0), (2.8, seat - 1.4), (1.4, seat), (0.0, seat)]])
    body = body - m.Manifold.revolve(prof, SEG).translate([bx, by, 0])
    # Zentrierrand braucht innen Platz: Ecke für die Lippe frei, Dom steht weiter innen
    return body


# ---------------------------------------------------------------- 5 Akku + Ladeplatine

def battery_ip():
    bw, bh = K.BATTERY[0], K.BATTERY[1]          # 65 × 40 Grundfläche
    iw, ih = K.IP5328P[0], K.IP5328P[1]          # 65 × 32,5
    m = 4.0
    W = bw + 2 * (1.6 + 0.5) + 2 * m
    H = m + ih + 8.0 + bh + 2 * (1.6 + 0.5) + m
    plate = box(0, W, 0, H, 0, 2.0)
    parts = [plate]
    # Ladeplatine: 4 Dome mit Stift Ø 2,0 im geschätzten Lochbild
    x0, y0 = (W - iw) / 2, m
    for hx in (IP_HOLE_INSET_LONG, iw - IP_HOLE_INSET_LONG):
        for hy in (IP_HOLE_INSET, ih - IP_HOLE_INSET):
            parts.append(cyl(x0 + hx, y0 + hy, 1.99, 2.0 + IP_STANDOFF_H, 4.5))
            parts.append(cyl(x0 + hx, y0 + hy, 2.0 + IP_STANDOFF_H - 0.01, 2.0 + IP_STANDOFF_H + 2.5, IP_PIN_D))
    # Akkufach: 0,5 Luft rundum, Wand 1,6, 8 hoch (Akku 12 dick), Grifflücken an den langen Seiten
    ax0, ay0 = m, y0 + ih + 8.0
    aw, ah = bw + 2 * 0.5, bh + 2 * 0.5
    outer = box(ax0, ax0 + aw + 3.2, ay0, ay0 + ah + 3.2, 1.99, 10.0)
    inner = box(ax0 + 1.6, ax0 + 1.6 + aw, ay0 + 1.6, ay0 + 1.6 + ah, 1.0, 11.0)
    tray = outer - inner
    tray = tray - box(ax0 + aw / 2 - 8, ax0 + aw / 2 + 8, ay0 - 1, ay0 + ah + 5, 5.0, 11.0)   # Griffmulden
    parts.append(tray)
    return union(parts), (W, H)


# ---------------------------------------------------------------- Ausgabe

def parts() -> dict:
    disp, _ = display_frame()
    keys, _, _ = keys_mic()
    spk, _ = speaker()
    bat, _ = battery_ip()
    return {
        "passprobe_1_display": [("rahmen", disp), ("niederhalter_a", clamp_tab().translate([0, -14, 0])),
                                ("niederhalter_b", clamp_tab().translate([12, -14, 0]))],
        "passprobe_2_tasten_mic": [("front", keys), ("traeger", key_carrier().translate([0, -30, 0]))],
        "passprobe_3_lautsprecher": [("front", spk)],
        "passprobe_4_schalenecke": [("vorne", shell_corner_front()), ("hinten", shell_corner_rear().translate([40, 0, 0]))],
        "passprobe_5_akku_lade": [("platte", bat)],
    }


def to_trimesh(man):
    import numpy as np
    import trimesh
    mesh = man.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3], faces=np.asarray(mesh.tri_verts),
                           process=True)


def check(p: dict | None = None) -> dict:
    """Je Körper: geschlossen, ein Stück, liegt auf z = 0, steilste nicht gestützte Unterseite."""
    import numpy as np
    p = p or parts()
    res = {}
    for name, bodies in p.items():
        for sub, man in bodies:
            tm = to_trimesh(man)
            pieces = len(man.decompose())
            zmin = float(tm.bounds[0][2])
            n = tm.face_normals
            centers = tm.triangles_center
            down = (n[:, 2] < -0.72) & (centers[:, 2] > 0.05)       # flacher als 44° nach unten, nicht auf der Platte
            down &= ~small_hole_faces(tm, down)
            area = float(tm.area_faces[down].sum())
            res[f"{name}/{sub}"] = {"watertight": bool(tm.is_watertight), "pieces": pieces, "zmin": zmin,
                                    "overhang_mm2": round(area, 1), "size": [round(float(v), 1) for v in tm.extents]}
    return res


def corner_overlap() -> float:
    """Überschneidung (mm³) der beiden Schalenecken, zusammengesteckt: Rückschale gewendet auf die Trennebene."""
    f = shell_corner_front()
    r = shell_corner_rear().mirror([0, 0, 1]).translate([0, 0, 15.0 + 14.0])
    return float((f ^ r).volume())


def export(out: Path) -> list[Path]:
    import trimesh
    (out / "stl").mkdir(parents=True, exist_ok=True)
    (out / "3mf").mkdir(parents=True, exist_ok=True)
    files = []
    for name, bodies in parts().items():
        scene = trimesh.Scene()
        for sub, man in bodies:
            tm = to_trimesh(man)
            stl = out / "stl" / f"{name}_{sub}.stl"
            tm.export(stl)
            files.append(stl)
            scene.add_geometry(tm, node_name=sub, geom_name=sub)
        f3 = out / "3mf" / f"{name}.3mf"
        scene.export(f3, file_type="3mf")
        files.append(f3)
    return files


def preview(out: Path) -> Path:
    """Alle Teile in einem Bild (Schrägansicht von oben), ohne OpenGL."""
    from PIL import Image, ImageDraw
    import numpy as np
    p = parts()
    tiles = []
    for name, bodies in p.items():
        meshes = [to_trimesh(man) for _, man in bodies]
        tiles.append((name, meshes))
    tw, th = 700, 520
    img = Image.new("RGB", (tw * 3, th * 2), "white")
    f = K._font(20)
    v = np.array([-0.45, -0.75, 1.0])
    v = v / np.linalg.norm(v)
    r = np.array([-v[1], v[0], 0.0])
    r /= np.linalg.norm(r)
    u = np.cross(v, r)
    if u[2] < 0:
        u = -u
    light = np.array([0.3, -0.5, 1.0])
    light /= np.linalg.norm(light)
    for idx, (name, meshes) in enumerate(tiles):
        ox, oy = (idx % 3) * tw, (idx // 3) * th
        tri = np.concatenate([m.triangles for m in meshes])
        nrm = np.concatenate([m.face_normals for m in meshes])
        pts = tri.reshape(-1, 3)
        sx, sy = pts @ r, pts @ u
        s = min((tw - 60) / (sx.max() - sx.min()), (th - 90) / (sy.max() - sy.min()))
        X = (ox + 30 + (sx - sx.min()) * s).reshape(-1, 3)
        Y = (oy + th - 30 - (sy - sy.min()) * s).reshape(-1, 3)
        depth = (tri.mean(axis=1) @ v)
        d = ImageDraw.Draw(img)
        for i in np.argsort(depth):
            if nrm[i] @ v <= 0:
                continue
            k = 0.35 + 0.65 * max(0.0, float(nrm[i] @ light))
            col = (int(70 + 150 * k), int(80 + 140 * k), int(95 + 130 * k))
            d.polygon([(X[i, j], Y[i, j]) for j in range(3)], fill=col)
        d.text((ox + 15, oy + 10), name.replace("_", " "), fill=(0, 0, 0), font=f)
    d = ImageDraw.Draw(img)
    d.text((tw * 2 + 30, th + 40), "Druckteile so, wie sie auf der Platte liegen.\nH2S, PETG 0,2 mm, ohne Stützen.\n"
           "Prüfliste: README.md, Abschnitt Passproben.", fill=(0, 0, 0), font=f)
    path = out / "passproben_vorschau.png"
    img.save(path)
    return path


if __name__ == "__main__":
    out = HERE / "out"
    for k, r in check().items():
        print(k, r)
    for fpath in export(out):
        print(fpath)
    print(preview(HERE))
