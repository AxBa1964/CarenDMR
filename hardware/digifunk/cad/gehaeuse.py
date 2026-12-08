"""DigiFunk – Gehäuse als Druckmodelle (CadQuery), Stand 08.12.2026.

Grundlage: geprüfte Schablonen (0.2.1.304) und die Entscheidungen vom 08.12.2026
(``docs/offene-punkte-digifunk.md``, Punkt „Gehäuse mit Display“):

1. Prüfteile    – ``kappen/*`` (Kopf 2 mm vorstehend), ``pruef_pi_sockel``, ``pruef_kabel``, ``pruef_knopf``
2. Drehknopf    – ``drehknopf`` (Ø 35, weißer Strich)
3. Frontblende  – ``frontblende`` (L-Anordnung, weiße Schrift), ``traeger_*``, ``lautsprecher``-Halter angeformt
4. Chassis      – ``chassis`` (Boden + Rückwand), ``haube`` (Deckel + Seiten), ``fuss`` (4 ×),
                  ``zugentlastung`` (Klemmbügel für das Netzkabel)

    python gehaeuse.py              → Dateien in ./out_gehaeuse
    python gehaeuse.py --out DIR

Koordinaten in **Einbaulage**: X rechts (von vorn gesehen), Y nach hinten (Y = 0
Sichtseite der Blende), Z oben (Z = 0 Oberseite des Bodens). STL/3MF liegen in
**Drucklage**, immer durch Drehung (keine Spiegelung):

* Frontblende: Sichtseite aufs Bett (Drehung um X, +90°) – weiße Schrift zuerst.
* Haube: Deckel aufs Bett (Drehung um X, 180°).
* Kappen, Knopf: auf dem Kopf (Zeichen aufs Bett).
* Chassis, Träger, Füße, Prüfteile: so wie sie liegen.

Schriftart „Pacifico“ (SIL OFL 1.1) liegt in ``fonts/``.
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
FONT_SCRIPT = HERE / "fonts" / "Pacifico-Regular.ttf"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module          # nötig für @dataclass
    spec.loader.exec_module(module)
    return module


ps = _load("_digifunk_pruefschablone", HERE / "frontblende_pruefschablone.py")
tf = ps._tastenfeld()
P = ps.Params(jack_hole=8.0)                  # Klinke 3,5 mm: Loch Ø 8 in 3 mm Wand (geprüft 08.12.)
_box, _ycyl, _zcyl, _yrect = ps._box, ps._ycyl, ps._zcyl, ps._yrect

# ---------------------------------------------------------------- Hauptmaße
W, H, T = 318.0, 140.0, P.front_t             # Frontblende
D = 200.0                                     # Gehäusetiefe (Nutzer 08.12.)
FLOOR = 3.0                                   # Boden Z −3 … 0
REAR = 3.0                                    # Rückwand Y 197 … 200
HOOD_WALL, HOOD_CLEAR, HOOD_LIP = 2.5, 0.3, 1.5
INSERT_M3 = (4.0, 6.0)                        # Bohrung Ø / Tiefe für M3-Einschmelzmuttern
SCREW_M3 = 3.4

# ---------------------------------------------------------------- Display
GLASS_X0 = 34.0
GX, GZ = GLASS_X0 + P.glass_w / 2, H / 2
LUG_RIGHT = GX + P.lug_pitch_x / 2            # HDMI-Seite: geprüft, bleibt
LUG_LEFT = GX - P.lug_pitch_x / 2 - 1.5       # gegenüber: 1,5 mm nach außen (Prüfung 08.12.)
LUG_Z = (GZ - P.lug_pitch_z / 2, GZ + P.lug_pitch_z / 2)

# ---------------------------------------------------------------- Bedienteile (L-Anordnung)
LEFT_X = 17.0
LEFT_KEYS = ((118.0, "power"), (97.0, "mute"), (77.0, "REC"))
KEY_COLS = (280.0, 299.5)
KEY_ROWS = tuple(H / 2 + (2.5 - i) * P.sw_pitch for i in range(6))      # 118,75 … 21,25
RIGHT_KEYS = ("tg_back", "tg_fwd", "minus", "plus", "disk", "heart",
              "DMR", "YSF", "FN", "AGC", "FUNC", "PTT")                 # Zeile für Zeile, PTT unten rechts
F_COLS = (221.5, 241.0, 260.5)
F_ROWS = KEY_ROWS[3:]
KNOB = (245.0, 98.0)
LEDS = ((236.0, 130.0, "RX"), (254.0, 130.0, "TX"))
JACK = (LEFT_X, 52.0)
RJ_X, RJ_TOP = 19.0, 5.6                      # RJ45 unter dem Glas: Buchse Z 5,6 … 18,6
MIC = (206.5, 24.0)                           # eingebautes Mikrofon (Kapsel Ø 6 × 4,5)
SPK = (70.0, 60.0)                            # Lautsprecher (X, Y) unter dem Deckel, strahlt nach oben

CAP_HEAD = P.cap_prism_h + 2.0                # Kappe steht in Ruhe 2 mm vor (Wunsch 08.12.)
CAP_TOP_FILLET = 0.8
OPENING_CHAMFER = 0.5
LABEL_DEPTH = 0.6                             # weiße Schrift in der Blende


def key_positions() -> list[tuple[float, float, str]]:
    keys = [(LEFT_X, z, s) for z, s in LEFT_KEYS]
    keys += [(x, z, RIGHT_KEYS[i * 2 + j]) for i, z in enumerate(KEY_ROWS) for j, x in enumerate(KEY_COLS)]
    keys += [(x, z, f"F{i * 3 + j + 1}") for i, z in enumerate(F_ROWS) for j, x in enumerate(F_COLS)]
    return keys


# Tastenträger: Platten 15,3 hinter der Sichtseite, Dome an der Blende (außerhalb der Kappen)
CARRIERS = {
    "traeger_rechts": {"x": (270.5, 309.5), "z": (3.0, 137.0),
                       "domes": ((280.0, 9.0), (299.5, 9.0), (280.0, 131.5), (299.5, 131.5))},
    "traeger_f": {"x": (211.0, 270.0), "z": (3.0, 78.0),
                  "domes": ((231.25, 9.0), (250.75, 9.0), (231.25, 72.5), (250.75, 72.5))},
    "traeger_links": {"x": (7.5, 26.5), "z": (60.0, 137.0),
                      "domes": ((LEFT_X, 131.5), (LEFT_X, 64.5))},
}


def carrier_keys(name: str) -> list[tuple[float, float]]:
    c = CARRIERS[name]
    return [(x, z) for x, z, _ in key_positions() if c["x"][0] < x < c["x"][1] and c["z"][0] < z < c["z"][1]]


# Befestigung Blende ↔ Chassis ↔ Haube
FRONT_STRIP = (40.0, 310.0)                   # Leiste unten an der Blende, Y 3 … 15, Z 0 … 8
FRONT_SCREWS_X = (60.0, 159.0, 258.0)         # von unten durch den Boden
RIB_W = 7.0
FRONT_RIBS = {"left": (44.0, 132.0, (60.0, 120.0)), "right": (8.0, 132.0, (30.0, 110.0))}
REAR_RIB_Z = (30.0, 110.0)
FRONT_RIB_Y, REAR_RIB_Y = 7.5, D - REAR - 6.0

# Innenleben auf dem Boden
PI_PCB = (85.0, 56.0)
PI_X1, PI_Y0 = 226.5, 60.0                    # rechte Kante (SD-Seite), Vorderkante (Platine 85 × 56)
PI_HOLES_FROM_SD = (3.6, 61.5)                # gemessen 08.12.: 2,3 + 1,3 / 60,2 + 1,3
PI_HOLE_PITCH_Y = 49.1                        # Prüfung 08.12.: außen 51,7 − Loch 2,6 (Datenblatt 49)
PI_SOCKET = (6.0, 6.0, 2.2)                   # Ø, Höhe, Loch (M2,5 selbstschneidend)
USB_C_X = PI_X1 - 11.2                        # Lage am Pi angenähert – Kabel läuft gerade nach hinten
CABLE_Z = 30.0
CABLE_OPENING = (14.0, 8.0)                   # Durchführung Rückwand: Prüfung 08.12. je Seite 1 mm kleiner
CABLE_OPENING_R = 2.0                         # Eckenradius (vorher 3 bei 16 × 10)
SOUND = {"pcb": (22.0, 39.6), "x": 55.0, "y0": 90.0}          # Platine, Stecker nach vorn
EXPANDERS = ({"x": 261.5, "y0": 70.0}, {"x": 295.5, "y0": 70.0})   # Platinen 22 × 27
FEET = ((22.0, 50.0), (W - 22.0, 50.0), (22.0, 180.0), (W - 22.0, 180.0))


# ---------------------------------------------------------------- Zeichen (Kappen: Ebene XY, von +Z lesbar)

def _txt(s: str, size: float, z0: float, depth: float, font_path: str | None = None) -> cq.Workplane:
    kw = {"fontPath": font_path} if font_path else {"kind": "bold"}
    sign = cq.Workplane("XY").workplane(offset=z0).text(s, size, depth, combine=False,
                                                         halign="center", valign="center", **kw)
    bb = sign.val().BoundingBox()
    return sign.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, 0))


def _poly(pts, z0, depth):
    return cq.Workplane("XY").workplane(offset=z0).polyline(pts).close().extrude(depth)


def _rect(cx, cy, w, h, z0, depth):
    return cq.Workplane("XY").workplane(offset=z0).center(cx, cy).rect(w, h).extrude(depth)


def _circ(cx, cy, d, z0, depth):
    return cq.Workplane("XY").workplane(offset=z0).center(cx, cy).circle(d / 2).extrude(depth)


def cap_symbol(kind: str, z0: float, depth: float) -> cq.Workplane:
    if kind == "plus":
        return _rect(0, 0, 9, 1.8, z0, depth).union(_rect(0, 0, 1.8, 9, z0, depth))
    if kind == "minus":
        return _rect(0, 0, 9, 1.8, z0, depth)
    if kind in ("tg_back", "tg_fwd"):
        d = -1 if kind == "tg_back" else 1
        return _poly([(-3.8 * d, -4.4), (-3.8 * d, 4.4), (4.2 * d, 0)], z0, depth)
    if kind == "power":
        ring = _circ(0, -0.6, 8.6, z0, depth).cut(_circ(0, -0.6, 6.0, z0 - 1, depth + 2))
        ring = ring.cut(_rect(0, 3.0, 3.6, 4.0, z0 - 1, depth + 2))
        return ring.union(_rect(0, 1.6, 1.3, 5.6, z0, depth))
    if kind == "mute":
        spk = _poly([(-5.2, -1.7), (-3.2, -1.7), (-0.4, -4.2), (-0.4, 4.2), (-3.2, 1.7), (-5.2, 1.7)], z0, depth)
        bar = _rect(3.0, 0, 5.4, 1.2, z0, depth)
        cross = bar.rotate((3, 0, 0), (3, 0, 1), 45).union(bar.rotate((3, 0, 0), (3, 0, 1), -45))
        return spk.union(cross)
    if kind == "disk":                     # Diskette: Umriss mit abgeschrägter Ecke, Schieber, Etikett
        outer = _poly([(-4.6, -4.6), (4.6, -4.6), (4.6, 3.3), (3.3, 4.6), (-4.6, 4.6)], z0, depth)
        outer = outer.cut(_rect(-0.3, 2.6, 5.4, 3.0, z0 - 1, depth + 2))
        outer = outer.cut(_rect(0, -1.9, 6.6, 3.8, z0 - 1, depth + 2))
        return outer.union(_rect(1.0, 2.6, 1.2, 2.2, z0, depth))
    if kind == "heart":
        lobes = _circ(-2.05, 1.4, 4.8, z0, depth).union(_circ(2.05, 1.4, 4.8, z0, depth))
        return lobes.union(_poly([(-4.35, 0.5), (4.35, 0.5), (0, -4.8)], z0, depth))
    size = 7.0 if len(kind) == 1 else 5.6 if len(kind) == 2 else 4.6 if len(kind) == 3 else 3.9
    return _txt(kind, size, z0, depth)


def keycap(kind: str) -> tuple[cq.Workplane, cq.Workplane]:
    """Kappe (Körper, Zeichen); Unterkante Z = 0. Kopf 2 mm höher als geprüft, Oberkante gerundet."""
    shell = tf._shell(18.0, 18.0, tf.CAP_TOP, tf.CAP_TOP, P.cap_shell_h)
    stem, cross = tf._stem(0, 0, P.cap_shell_h - 1.4)
    head = (cq.Workplane("XY").rect(P.cap_top, P.cap_top).extrude(CAP_HEAD)
            .edges("|Z").fillet(P.cap_corner).faces(">Z").edges().fillet(CAP_TOP_FILLET)
            .translate((0, 0, P.cap_shell_h - 0.01)))
    body = shell.union(stem).union(head).cut(cross)
    top = cap_top_z()
    sign = cap_symbol(kind, top - P.sym_depth, P.sym_depth)
    return body.cut(sign), sign


def cap_top_z() -> float:
    return P.cap_shell_h - 0.01 + CAP_HEAD


def cap_in_place(part: cq.Workplane, x: float, z: float) -> cq.Workplane:
    """Einbaulage: Kopf nach vorn (−Y), Oberfläche 2 mm vor der Blende (Y = −2)."""
    return part.rotate((0, 0, 0), (1, 0, 0), 90).translate((x, cap_top_z() - 2.0, z))


# ---------------------------------------------------------------- Schrift auf der Blende (von vorn lesbar)

def _front_text(s: str, x: float, z: float, size: float, font_path: str | None = None,
                halign: str = "center") -> cq.Workplane:
    plane = cq.Plane(origin=(x, -0.01, z), xDir=(1, 0, 0), normal=(0, -1, 0))
    kw = {"fontPath": font_path} if font_path else {"kind": "bold"}
    return cq.Workplane(plane).text(s, size, -(LABEL_DEPTH + 0.01), combine=False,
                                    halign=halign, valign="center", **kw)


def front_labels() -> cq.Workplane:
    items = [_front_text(name, x, z + 7.5, 3.4) for x, z, name in LEDS]
    items.append(_front_text("PHONES", JACK[0], JACK[1] - 9.0, 3.2))
    items.append(_front_text("MIC", RJ_X, RJ_TOP + 13.0 + 5.2, 3.2))           # Handmikrofon (RJ45)
    items.append(_front_text("MIC", MIC[0], MIC[1] + 8.0, 3.0))                 # eingebautes Mikrofon
    # „DigiFunk“ (Schreibschrift) und „by DK7EE“ als Paar mittig unter dem Glas, unten 3 mm Rand
    logo = _front_text("DigiFunk", 0.0, 0.0, 11.0, font_path=str(FONT_SCRIPT))
    by = _front_text("by DK7EE", 0.0, 0.0, 4.2, halign="left")
    lb, bb_by = logo.val().BoundingBox(), by.val().BoundingBox()
    gap = 4.0
    width = (lb.xmax - lb.xmin) + gap + (bb_by.xmax - bb_by.xmin)
    x0 = GX - width / 2
    dz = 3.0 - lb.zmin
    items.append(logo.translate((x0 - lb.xmin, 0, dz)))
    items.append(by.translate((x0 + (lb.xmax - lb.xmin) + gap - bb_by.xmin, 0, 3.0 + 1.6 - bb_by.zmin)))
    out = items[0]
    for it in items[1:]:
        out = out.union(it)
    return out


# ---------------------------------------------------------------- 3. Frontblende

def _rj45(body: cq.Workplane) -> cq.Workplane:
    c, top = P.rj_clear, RJ_TOP
    body = body.cut(_box(RJ_X - P.rj_jack_w / 2 - c, RJ_X + P.rj_jack_w / 2 + c, -1, T + 1,
                         top - c, top + P.rj_jack_h + c))
    bottom = top - P.rj_pcb_t                  # Platine liegt auf zwei Leisten bis zum Boden
    for sx in (-1, 1):
        a, b = sorted((RJ_X + sx * 12.0, RJ_X + sx * (P.rj_pcb_w / 2 + 0.4)))
        body = body.union(_box(a, b, T - 0.01, T + P.rj_rail_len, 0.0, bottom))
        for hy in P.rj_hole_y:
            body = body.cut(_zcyl(RJ_X + sx * P.rj_hole_pitch_x / 2, T + hy, P.rj_screw_hole, 0.6, bottom + 1))
    return body


def _display(body: cq.Workplane) -> cq.Workplane:
    x0, x1, z0, z1 = P.window
    body = body.cut(_box(GX + x0, GX + x1, -1, T + 1, GZ + z0, GZ + z1))
    gx, gz = P.glass_w / 2 + P.glass_clear, P.glass_h / 2 + P.glass_clear
    t, ln, y0, y1 = P.stop_t, P.stop_len, T - 0.01, T + P.stop_h
    for sx in (-1, 1):
        a, b = sorted((GX + sx * gx, GX + sx * (gx + t)))
        body = body.union(_box(a, b, y0, y1, GZ - ln / 2, GZ + ln / 2))
    for sz in (-1, 1):
        a, b = sorted((GZ + sz * gz, GZ + sz * (gz + t)))
        body = body.union(_box(GX - ln / 2, GX + ln / 2, y0, y1, a, b))
    for x in (LUG_LEFT, LUG_RIGHT):
        for z in LUG_Z:
            body = body.union(_ycyl(x, z, P.pillar_d, T - 0.01, P.lug_front_y))
            body = body.cut(_ycyl(x, z, P.pillar_hole, P.lug_front_y - 5.5, P.lug_front_y + 1))
    return body


def _key_openings(body: cq.Workplane) -> cq.Workplane:
    w = P.cap_top + 2 * P.cap_clear
    r = P.cap_corner + P.cap_clear
    for x, z, _ in key_positions():
        hole = _yrect(x, z, w, w, -1, T + 1, r=r)
        cham = (cq.Workplane("XZ").rect(w + 2 * OPENING_CHAMFER, w + 2 * OPENING_CHAMFER)
                .workplane(offset=-OPENING_CHAMFER).rect(w, w).loft().translate((x, 0, z)))
        body = body.cut(hole).cut(cham)
    for c in CARRIERS.values():
        for x, z in c["domes"]:
            body = body.union(_ycyl(x, z, P.boss_d, T - 0.01, P.sw_y_plate))
            body = body.cut(_ycyl(x, z, P.boss_hole, P.sw_y_plate - 8.5, P.sw_y_plate + 1))
    return body


def _mic(body: cq.Workplane) -> cq.Workplane:
    x, z = MIC
    body = body.union(_ycyl(x, z, 13.0, T - 0.01, T + 6.0)).cut(_ycyl(x, z, 11.0, T, T + 7.0))
    for a in [None] + list(range(0, 360, 60)):
        dx, dz = (0.0, 0.0) if a is None else (2.2 * math.cos(math.radians(a)), 2.2 * math.sin(math.radians(a)))
        body = body.cut(_ycyl(x + dx, z + dz, 1.5, -1, T + 1))
    return body


def _speaker_bracket(body: cq.Workplane) -> cq.Workplane:
    """Platte oben an der Blende, Lautsprecher von unten (Flansch in Tasche, M3 × 6), Schall nach oben."""
    x, y = SPK
    z0, z1 = H - 7.0, H - 1.0
    pw, ph = P.spk_w + 2 * P.spk_clear, P.spk_h + 2 * P.spk_clear
    body = body.union(_box(x - pw / 2 - 5, x + pw / 2 + 5, T - 0.01, y + ph / 2 + 5, z0, z1))
    body = body.cut(_box(x - pw / 2, x + pw / 2, y - ph / 2, y + ph / 2, z0 - 1, z0 + P.spk_flange_t))
    oval = (cq.Workplane("XY").ellipse(P.spk_oval_w / 2, P.spk_oval_h / 2).extrude(z1 - z0 + 2)
            .translate((x, y, z0 - 1)))
    body = body.cut(oval)
    for dx in (-P.spk_hole_pitch_x / 2, P.spk_hole_pitch_x / 2):
        for dy in (-P.spk_hole_pitch_z / 2, P.spk_hole_pitch_z / 2):
            body = body.cut(_zcyl(x + dx, y + dy, P.spk_screw_hole, z0, z1 - 0.8))
    return body


def _xcyl(y: float, z: float, d: float, x0: float, x1: float) -> cq.Workplane:
    return cq.Workplane("YZ").circle(d / 2).extrude(x1 - x0).translate((x0, y, z))


def frontblende_body() -> cq.Workplane:
    body = _box(0, W, 0, T, 0, H)
    body = _display(body)
    body = _key_openings(body)
    body = _rj45(body)
    body = _mic(body)
    body = body.cut(_ycyl(*KNOB, P.enc_hole, -1, T + 1))
    for x, z, _ in LEDS:
        body = body.cut(_ycyl(x, z, P.led_hole, -1, T + 1))
    body = body.cut(_ycyl(*JACK, P.jack_hole, -1, T + 1))
    # Leiste unten: M3-Einschmelzmuttern von unten (Schrauben durch den Boden)
    body = body.union(_box(FRONT_STRIP[0], FRONT_STRIP[1], T - 0.01, 15.0, 0.0, 8.0))
    for x in FRONT_SCREWS_X:
        body = body.cut(_zcyl(x, 9.0, INSERT_M3[0], -1, INSERT_M3[1]))
    # Seitenleisten: Haube wird seitlich angeschraubt
    for side, (z0, z1, screws) in FRONT_RIBS.items():
        x0 = 0.0 if side == "left" else W - RIB_W
        body = body.union(_box(x0, x0 + RIB_W, T - 0.01, 12.0, z0, z1))
        for z in screws:
            xs, xe = (-1, INSERT_M3[1]) if side == "left" else (W - INSERT_M3[1], W + 1)
            body = body.cut(_xcyl(FRONT_RIB_Y, z, INSERT_M3[0], xs, xe))
    body = _speaker_bracket(body)
    return body


def frontblende() -> tuple[cq.Workplane, cq.Workplane]:
    """(Blende schwarz, Schrift weiß) – die Schrift ist 0,6 tief eingelegt, bündig."""
    labels = front_labels()
    return frontblende_body().cut(labels), labels


def traeger(name: str) -> cq.Workplane:
    c = CARRIERS[name]
    y0, y1 = P.sw_y_plate, P.sw_y_plate + P.carrier_t
    body = _box(c["x"][0], c["x"][1], y0, y1, c["z"][0], c["z"][1])
    cut, pocket = P.sw_cut / 2, P.sw_pocket / 2
    for x, z in carrier_keys(name):
        body = body.cut(_box(x - cut, x + cut, y0 - 1, y1 + 1, z - cut, z + cut))
        body = body.cut(_box(x - pocket, x + pocket, y0 + P.sw_seat_t, y1 + 1, z - pocket, z + pocket))
    for x, z in c["domes"]:
        body = body.cut(_ycyl(x, z, P.carrier_hole, y0 - 1, y1 + 1))
    return body


# ---------------------------------------------------------------- 2. Drehknopf

KNOB_D, KNOB_HEIGHT = 35.0, 17.5
KNOB_GAP = 1.5                                 # Unterkante über der Blende
SHAFT_TIP = 17.0                               # Achsspitze vor der Blende (3-mm-Wand, gemessen 08.12.)
D_VARIANTS = ((6.0, 4.5), (6.1, 4.6), (6.2, 4.7))   # (Ø, Fläche bis gegenüber) – Passungsprobe 1, 2, 3
D_CHOICE = 1                                   # Index nach der Passungsprobe (Vorgabe: 2 = mittel)
D_DEPTH = 9.5                                  # D-Teil (Achsfläche 10 lang)
NUT_RECESS = (13.0, 2.5)                       # Unterlegscheibe Ø 11,5, Mutter + Scheibe 2,5 hoch


def _d_profile(d: float, across: float, z0: float, z1: float) -> cq.Workplane:
    """D-Loch: Kreis Ø d, Fläche auf −Y in Abstand (across − d/2) von der Mitte."""
    circle = _zcyl(0, 0, d, z0, z1)
    return circle.cut(_box(-d, d, -d, -(across - d / 2), z0 - 1, z1 + 1))


def drehknopf(variant: int = D_CHOICE) -> tuple[cq.Workplane, cq.Workplane]:
    """(Knopf, Strich); Z = 0 Unterkante, +Z zeigt nach vorn. Strich gegenüber der D-Fläche (+Y)."""
    h = KNOB_HEIGHT
    body = _zcyl(0, 0, KNOB_D, 0, h).faces(">Z").edges().fillet(2.0)
    for i in range(36):                         # Griffrillen
        a = 2 * math.pi * i / 36
        body = body.cut(_zcyl(KNOB_D / 2 * math.cos(a), KNOB_D / 2 * math.sin(a), 2.0, 2.5, h - 2.5))
    tip = SHAFT_TIP - KNOB_GAP                  # Achsspitze im Knopf
    d, across = D_VARIANTS[variant]
    body = body.cut(_zcyl(0, 0, 6.4, -1, tip - D_DEPTH + 0.01))          # unten rund mit Luft
    body = body.cut(_d_profile(d, across, tip - D_DEPTH, tip))
    body = body.cut(_zcyl(0, 0, NUT_RECESS[0], -1, NUT_RECESS[1]))
    line = _box(-0.9, 0.9, 6.0, 15.5, h - P.sym_depth, h)
    return body.cut(line), line


def pruef_knopf() -> cq.Workplane:
    """Passungsprobe: 3 D-Löcher (1 eng, 2 mittel, 3 weit), 10,5 tief, Nummern eingeprägt."""
    body = _box(-27, 27, -9, 9, 0, 12)
    for i, (d, across) in enumerate(D_VARIANTS):
        x = (i - 1) * 17.0
        body = body.cut(_d_profile(d, across, 12 - 10.5, 13).translate((x, 0, 0)))
        body = body.cut(_txt(str(i + 1), 4.0, 11.4, 0.7).translate((x + 6.0, 5.0, 0)))
    return body


# ---------------------------------------------------------------- 4. Chassis, Haube, Füße

def _pi_holes() -> list[tuple[float, float]]:
    y0 = PI_Y0 + (PI_PCB[1] - PI_HOLE_PITCH_Y) / 2
    return [(PI_X1 - dx, y) for dx in PI_HOLES_FROM_SD for y in (y0, y0 + PI_HOLE_PITCH_Y)]


def _tie_slots(body, x0, x1, y):
    """Zwei Schlitze für einen Kabelbinder quer über eine Platine (Kopf unter dem Boden)."""
    for x in (x0 - 3.0, x1 + 3.0):
        body = body.cut(_box(x - 1.0, x + 1.0, y - 2.5, y + 2.5, -FLOOR - 1, 1))
    return body


def _cradle(body, x, y0, w, length, wall=1.6, h=4.0):
    """Flache Mulde für eine Platine (vorn und hinten offen), Kabelbinder-Schlitze."""
    x0, x1 = x - w / 2 - 0.3, x + w / 2 + 0.3
    for a, b in ((x0 - wall, x0), (x1, x1 + wall)):
        body = body.union(_box(a, b, y0, y0 + length, 0, h))
    return _tie_slots(body, x0 - wall, x1 + wall, y0 + length / 2)


def chassis() -> cq.Workplane:
    body = _box(0, W, 0, D, -FLOOR, 0).union(_box(0, W, D - REAR, D, 0, H))
    # Seitenleisten an der Rückwand (Haubenschrauben)
    for x0 in (0.0, W - RIB_W):
        body = body.union(_box(x0, x0 + RIB_W, D - REAR - 12.0, D - REAR + 0.01, 0, 132.0))
        for z in REAR_RIB_Z:
            xs, xe = (-1, INSERT_M3[1]) if x0 == 0 else (W - INSERT_M3[1], W + 1)
            body = body.cut(_xcyl(REAR_RIB_Y, z, INSERT_M3[0], xs, xe))
    # Lüftung Rückwand
    for i in range(10):
        body = body.cut(_box(40 + i * 9, 44 + i * 9, D - REAR - 1, D + 1, 40, 110))
    # Pi 5: 4 Sockel, Lüftung darunter
    for x, y in _pi_holes():
        body = body.union(_zcyl(x, y, PI_SOCKET[0], -0.01, PI_SOCKET[1]))
        body = body.cut(_zcyl(x, y, PI_SOCKET[2], 0.0, PI_SOCKET[1] + 1))
    for i in range(6):
        y = PI_Y0 + 10 + i * 6.5
        body = body.cut(_box(PI_X1 - 70, PI_X1 - 15, y, y + 3, -FLOOR - 1, 1))
    # Netzkabel: Durchführung und Zugentlastung (Sockel mit 2 Einschmelzmuttern, Klemmbügel separat)
    ow, oh = CABLE_OPENING
    body = body.cut(_yrect(USB_C_X, CABLE_Z, ow, oh, D - REAR - 1, D + 1, r=CABLE_OPENING_R))
    sock_top = CABLE_Z + 0.5                   # Kabel liegt 2,7 tief in der Rinne
    body = body.union(_box(USB_C_X - 12, USB_C_X + 12, D - REAR - 16, D - REAR + 0.01, 0, sock_top))
    body = body.cut(_ycyl(USB_C_X, CABLE_Z, 4.4, D - REAR - 17, D - REAR + 1))   # Rinne Ø 4,4
    for dx in (-8.5, 8.5):
        body = body.cut(_zcyl(USB_C_X + dx, D - REAR - 8, INSERT_M3[0], sock_top - INSERT_M3[1], sock_top + 1))
    # Soundkarte und 2 Expander: Mulden mit Kabelbinder-Schlitzen
    sw, sl = SOUND["pcb"]
    body = _cradle(body, SOUND["x"], SOUND["y0"], sw, sl)
    for e in EXPANDERS:
        body = _cradle(body, e["x"], e["y0"], 22.0, 27.0)
    # Füße: Dome mit Einschmelzmutter von unten
    for x, y in FEET:
        body = body.union(_zcyl(x, y, 9.0, -0.01, 6.0))
        body = body.cut(_zcyl(x, y, INSERT_M3[0], -FLOOR - 1, -FLOOR + INSERT_M3[1]))
    # Schrauben zur Blende
    for x in FRONT_SCREWS_X:
        body = body.cut(_zcyl(x, 9.0, SCREW_M3, -FLOOR - 1, 1))
    return body


def zugentlastung() -> cq.Workplane:
    """Klemmbügel 24 × 12 × 5 mit Rinne, 2 × M3 in die Einschmelzmuttern des Sockels."""
    body = _box(-12, 12, -6, 6, 0, 5)
    body = body.cut(cq.Workplane("XZ").circle(1.8).extrude(-14).translate((0, -7, 0)))   # Rinne klemmt Ø 3,6 … 4,4
    for dx in (-8.5, 8.5):
        body = body.cut(_zcyl(dx, 0, SCREW_M3, -1, 6))
    return body


def haube() -> cq.Workplane:
    o, c = HOOD_WALL, HOOD_CLEAR
    shell = _box(-c - o, W + c + o, -HOOD_LIP, D, -FLOOR, H + c + o).edges("|Y and >Z").fillet(5.0)
    shell = shell.faces("<Y").edges().chamfer(0.8)
    shell = shell.cut(_box(-c, W + c, -HOOD_LIP - 1, D + 1, -FLOOR - 1, H + c))
    # Seitliche Lüftung
    for xs in (-c - o - 1, W + c - 1):
        for i in range(13):
            y = 40 + i * 9
            shell = shell.cut(_box(xs, xs + o + 2, y, y + 4, 35, 110))
    # Schraublöcher in die Leisten von Blende und Rückwand
    holes = [(FRONT_RIB_Y, z, "left") for z in FRONT_RIBS["left"][2]]
    holes += [(FRONT_RIB_Y, z, "right") for z in FRONT_RIBS["right"][2]]
    holes += [(REAR_RIB_Y, z, s) for z in REAR_RIB_Z for s in ("left", "right")]
    for y, z, side in holes:
        x0 = -c - o - 1 if side == "left" else W + c - 1
        shell = shell.cut(_xcyl(y, z, SCREW_M3, x0, x0 + o + 2))
    # Lautsprechergitter über dem Lautsprecher (Wabenraster im Oval 39 × 27)
    x, y = SPK
    a, b = P.spk_oval_w / 2 - 1.5, P.spk_oval_h / 2 - 1.5
    row = P.grille_pitch * math.sqrt(3) / 2
    for j in range(-10, 11):
        for i in range(-15, 16):
            dx = i * P.grille_pitch + (P.grille_pitch / 2 if j % 2 else 0.0)
            dy = j * row
            if (dx / a) ** 2 + (dy / b) ** 2 <= 1.0:
                shell = shell.cut(_zcyl(x + dx, y + dy, P.grille_hole, H, H + c + o + 1))
    return shell


def fuss() -> cq.Workplane:
    """Fuß Ø 16 × 10, Schraube M3 × 12 von unten (Kopf versenkt)."""
    body = _zcyl(0, 0, 16.0, 0, 10.0).faces("<Z").edges().fillet(1.5)
    return body.cut(_zcyl(0, 0, SCREW_M3, -1, 11)).cut(_zcyl(0, 0, 6.5, -1, 3.5))


def pruef_pi_sockel() -> cq.Workplane:
    """Prüfteil schlank (Wunsch 08.12.): nur die 4 Pi-Sockel auf einem Rahmen aus Stegen, der die Abstände hält."""
    holes = [(x - PI_X1 + 80.0, y - PI_Y0) for x, y in _pi_holes()]
    xs = sorted({x for x, _ in holes})
    ys = sorted({y for _, y in holes})
    t, w = 1.5, 4.0
    body = _box(xs[0], xs[1], ys[0] - w / 2, ys[0] + w / 2, 0, t)
    body = body.union(_box(xs[0], xs[1], ys[1] - w / 2, ys[1] + w / 2, 0, t))
    for x in xs:
        body = body.union(_box(x - w / 2, x + w / 2, ys[0], ys[1], 0, t))
    for x, y in holes:
        body = body.union(_zcyl(x, y, 10.0, 0, t)).union(_zcyl(x, y, PI_SOCKET[0], t - 0.01, t + PI_SOCKET[1]))
        body = body.cut(_zcyl(x, y, PI_SOCKET[2], -1, t + PI_SOCKET[1] + 1))
    return body


def pruef_kabel() -> cq.Workplane:
    """Plättchen mit der Kabeldurchführung der Rückwand (14 × 8), 3 dick wie die Rückwand."""
    ow, oh = CABLE_OPENING
    body = _box(-(ow / 2 + 5), ow / 2 + 5, -(oh / 2 + 5), oh / 2 + 5, 0, REAR)
    return body.cut(cq.Workplane("XY").rect(ow, oh).extrude(REAR + 2)
                    .edges("|Z").fillet(CABLE_OPENING_R).translate((0, 0, -1)))


# ---------------------------------------------------------------- Ausgabe

def to_print_front(part: cq.Workplane, ref: cq.Workplane | None = None) -> cq.Workplane:
    """Sichtseite aufs Bett (Drehung um X, +90°); ``ref`` gibt die Verschiebung vor (Schrift wie Blende)."""
    turned = part.rotate((0, 0, 0), (1, 0, 0), 90)
    bb = (ref if ref is not None else part).rotate((0, 0, 0), (1, 0, 0), 90).val().BoundingBox()
    return turned.translate((-bb.xmin, -bb.ymin, -bb.zmin))


def to_print_hood(part: cq.Workplane) -> cq.Workplane:
    turned = part.rotate((0, 0, 0), (1, 0, 0), 180)
    bb = turned.val().BoundingBox()
    return turned.translate((-bb.xmin, -bb.ymin, -bb.zmin))


def to_print_carrier(part: cq.Workplane) -> cq.Workplane:
    """Träger flach: Vorderseite (Schalter-Seite) aufs Bett, Drehung um X um +90°."""
    return ps.to_print(part)


def to_print_cap(part: cq.Workplane, top: float) -> cq.Workplane:
    return part.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, top))


def _place(part: cq.Workplane) -> cq.Workplane:
    bb = part.val().BoundingBox()
    return part.translate((-bb.xmin, -bb.ymin, -bb.zmin))


CAP_NAMES = {"power": "ein_aus", "mute": "stumm", "tg_back": "tg_zurueck", "tg_fwd": "tg_vor",
             "minus": "leiser", "plus": "lauter", "disk": "speichern", "heart": "buddy"}


def export_all(out: Path) -> list[Path]:
    out = Path(out)
    written: list[Path] = []
    for sub in ("step", "stl", "3mf"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    def single(name, part, print_part):
        step, stl = out / "step" / f"{name}.step", out / "stl" / f"{name}.stl"
        cq.exporters.export(part, str(step))
        cq.exporters.export(print_part, str(stl), tolerance=0.05, angularTolerance=0.2)
        written.extend([step, stl])

    def two_colour(name, body, sign, colour="#1A1A1A"):
        for part, suffix in ((body, "koerper"), (sign, "schrift")):
            stl = out / "stl" / f"{name}_{suffix}.stl"
            cq.exporters.export(part, str(stl), tolerance=0.03, angularTolerance=0.15)
            written.append(stl)
        written.append(tf.write_3mf(out / "3mf" / f"{name}.3mf", name,
                                    [("koerper", body, colour), ("schrift", sign, "#FFFFFF")]))

    # 1. Prüfteile
    single("pruef_pi_sockel", pruef_pi_sockel(), _place(pruef_pi_sockel()))
    single("pruef_kabel", pruef_kabel(), _place(pruef_kabel()))
    single("pruef_knopf", pruef_knopf(), pruef_knopf())
    top = cap_top_z()
    for _, _, kind in key_positions():
        body, sign = (to_print_cap(x, top) for x in keycap(kind))
        two_colour(f"kappe_{CAP_NAMES.get(kind, kind.lower())}", body, sign)
    # 2. Drehknopf (auf dem Kopf)
    kb, kl = (to_print_cap(x, KNOB_HEIGHT) for x in drehknopf())
    two_colour("drehknopf", kb, kl, "#202124")
    # 3. Frontblende und Träger
    fb, fl = frontblende()
    cq.exporters.export(fb, str(out / "step" / "frontblende.step"))
    written.append(out / "step" / "frontblende.step")
    two_colour("frontblende", to_print_front(fb), to_print_front(fl, ref=fb))
    for name in CARRIERS:
        part = traeger(name)
        single(name, part, to_print_carrier(part))
    # 4. Chassis, Haube, Füße, Zugentlastung
    ch = chassis()
    single("chassis", ch, _place(ch))
    hd = haube()
    single("haube", hd, to_print_hood(hd))
    single("fuss", fuss(), _place(fuss()))
    single("zugentlastung", zugentlastung(), _place(zugentlastung()))
    return written


# ---------------------------------------------------------------- Kontrollbilder (braucht pyvista)

def scene(explode: float = 0.0) -> list[tuple[cq.Workplane, str]]:
    fb, fl = frontblende()
    dy = -explode * 130
    items = [(fb, "#17181a"), (fl, "#f2f2f2")]
    for x, z, kind in key_positions():
        body, sign = keycap(kind)
        items += [(cap_in_place(body, x, z), "#222326"), (cap_in_place(sign, x, z), "#f2f2f2")]
    kb, kl = drehknopf()
    for part, colour in ((kb, "#2a2c30"), (kl, "#f2f2f2")):
        items.append((part.rotate((0, 0, 0), (1, 0, 0), 90).translate((KNOB[0], -KNOB_GAP, KNOB[1])), colour))
    items += [(traeger(n), "#3a3d42") for n in CARRIERS]
    items = [(p.translate((0, dy, 0)), c) for p, c in items]
    items += [(chassis(), "#5a6069"), (zugentlastung().translate((USB_C_X, D - REAR - 8, CABLE_Z + 0.5 + 6 * explode)), "#9aa0a6")]
    items += [(fuss().rotate((0, 0, 0), (1, 0, 0), 180).translate((x, y, -FLOOR - explode * 40)), "#202124") for x, y in FEET]
    items.append((haube().translate((0, 0, explode * 160)), "#3b3f45"))
    return items


def render(out_dir: Path) -> list[Path]:
    import pyvista as pv

    views = {"druckmodell_vorn": (0.0, (W / 2, -1200, H / 2), (W / 2, 0, H / 2), 2.6, False),
             "druckmodell_explosion": (1.0, (-330, -620, 560), (W / 2, D / 3, H / 2), 0.95, False),
             "druckmodell_innen": (1.0, (W + 380, D * 0.3, 620), (W / 2, D / 2, 40), 0.9, True)}
    written = []
    cache: dict[float, list] = {}
    for name, (explode, pos, focal, zoom, no_hood) in views.items():
        if explode not in cache:
            meshes = []
            for part, colour in scene(explode):
                verts, tris = part.val().tessellate(0.1, 0.25)
                meshes.append((pv.PolyData([(v.x, v.y, v.z) for v in verts], [c for t in tris for c in (3, *t)]), colour))
            cache[explode] = meshes
        plot = pv.Plotter(off_screen=True, window_size=(1800, 1100))
        plot.set_background("white")
        meshes = cache[explode][:-1] if no_hood else cache[explode]
        for mesh, colour in meshes:
            plot.add_mesh(mesh, color=colour, smooth_shading=False, specular=0.25, ambient=0.25)
        plot.camera.position, plot.camera.focal_point, plot.camera.up = pos, focal, (0, 0, 1)
        plot.reset_camera_clipping_range()
        plot.camera.zoom(zoom)
        path = out_dir / f"vorschau_{name}.png"
        plot.screenshot(str(path))
        plot.close()
        written.append(path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(HERE / "out_gehaeuse"))
    parser.add_argument("--bilder", action="store_true", help="nur Kontrollbilder (pyvista)")
    args = parser.parse_args()
    paths = render(HERE) if args.bilder else export_all(Path(args.out))
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
