"""DigiFunkPortable – Gehäuseentwurf 2 (0.2.1.401, „jetzt umsetzen“ Axel 20.12.2026).

Gegenüber Entwurf 1 (``../portable_gehaeuse.py``) mit allen am 20.12. gemessenen Maßen:
Display + Zero bis zu den Lötkontakten 29 mm, LTE-Platine mit aufgesteckten Dupont-Steckern 22 mm,
Sabrent mit Stecker 60 mm + 2 gerade Klinkenstecker je 35 mm, 2 Verteiler je 22 × 14 × 22 mm,
PAM8302 24 × 15 × 2 mm, Lautsprecher 15 mm tief mit Schraublaschen (Lochabstand 39,4 mm außen),
LTE-Klebeantenne 72 × 21 mm.

Anordnung (von vorn gesehen):

- oben: Display, dahinter rechts der Zero, dahinter die IP5328P (Ladebuchse rechts außen)
- links hinter dem Display die Soundkarte hochkant (Stecker oben, Klinken nach unten) in einer Rinne
  an der Rückwand, vorn von zwei Keilen gehalten; oben links Ein/Aus; links die PTT
- unten vorn: Lautsprecher (2 Schraubdome), darüber die beiden Verteiler in Rahmen an der Front
- unten hinten: LTE-Platine an der Rückwand (4 Stützen), Akku auf den LTE-Bauteilen, Dupont-Stecker oben
- unten links: PAM8302 in Schienen an der linken Wand, Platz für GPS (später), Mikrofon
- LTE-Klebeantenne innen an der linken Seitenwand oben, weg von Display und Akku (0.2.1.402: Rückwand
  oben links ist von der Soundkarten-Rinne belegt)

Druck ohne Stützen (0.2.1.402): Außenkanten an Front und Rückwand gefast statt gerundet, Schraubensenkungen
mit 45°-Kegel, Schraubdome oben mit 45°-Kegel, unten bis zur Front; nur kurze Brücken (PTT-Schlitz, Ein/Aus,
Ladebuchse).

Koordinaten: X nach rechts (von vorn gesehen), Y nach hinten (Y = 0 Sichtseite), Z nach oben.

    python portable_gehaeuse2.py          → out/stl, out/step, out/3mf
    python portable_gehaeuse2.py --bilder → zusätzlich vorschau_*.png (braucht pyvista)
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
HARDWARE = HERE.parents[2]
sys.path.insert(0, str(HARDWARE / "keypad" / "cad"))
import tastenfeld as tf  # noqa: E402  (write_3mf)

FONT_SCRIPT = HARDWARE / "digifunk" / "cad" / "fonts" / "Pacifico-Regular.ttf"
LOGO_TEXT, LOGO_MAX_W, LOGO_DEPTH = "DK7EE", 40.0, 0.6

# ---------------------------------------------------------------- Außenmaß
W, T, L = 64.0, 42.0, 165.0          # Breite, Dicke, Länge
WALL = 2.0
CORNER_R = 6.0
SPLIT = 20.0                         # Trennfuge vordere/hintere Schale
IN_X0, IN_X1, IN_Y0, IN_Y1, IN_Z0, IN_Z1 = WALL, W - WALL, WALL, T - WALL, WALL, L - WALL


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


# ---------------------------------------------------------------- gemessene Maße (Axel)
DISPLAY_SIZE = (56.0, 6.4, 85.5)     # 19.12.
DISPLAY_TO_ZERO_CONTACTS = 29.0      # Glas bis Unterseite Zero-Lötkontakte, 20.12.
IP5328P_SIZE = (32.5, 5.7, 65.0)
USB_A_OVERHANG = 3.0                 # 20.12.
BATTERY_SIZE = (40.0, 12.0, 65.0)
LTE_BOARD = (30.5, 1.6, 65.0)        # Platine 1,6 mm, 20.12.
LTE_WITH_DUPONT = 22.0               # Platinenunterseite bis Oberkante Dupont, 20.12.
LTE_PARTS_H = 7.0                    # Bauteilhöhe auf der LTE-Platine – GESCHÄTZT, am Gerät messen
SABRENT_SIZE = (12.0, 24.4, 60.0)    # dick × breit × lang mit Stecker, 20.12.
JACK_LEN, JACK_D = 35.0, 9.8         # gerade Klinkenstecker, 20.12.
DISTRIBUTOR = (22.0, 14.0, 22.0)     # lang × breit × hoch, 20.12.
PAM8302_SIZE = (2.0, 15.0, 24.0)     # 24 × 15 × 2, 20.12.
SPEAKER_SIZE = (28.0, 15.0, 31.0)    # Kammer 28 × 31, Tiefe 15, 20.12.
SPEAKER_LUG_SPAN = 39.4              # Außenkante zu Außenkante der Laschenlöcher, 20.12.
SPEAKER_LUG_HOLE = 2.3
SPEAKER_LUG_DEPTH = 6.4              # Oberkante Lasche unter der Vorderkante des Lautsprechers
ANTENNA_FOIL = (21.0, 0.3, 72.0)     # LTE-Klebeantenne 72 × 21, 20.12.

# ---------------------------------------------------------------- Bauteile
DISPLAY = Part("display", (W - 56.0) / 2, WALL, L - WALL - 1.5 - 85.5, *DISPLAY_SIZE, "#1b3f8f")
WINDOW = (DISPLAY.x + 2.5, DISPLAY.x + 56.0 - 2.5, DISPLAY.z + 2.5, DISPLAY.z + 85.5 - 8.0)
ZERO = Part("zero_2w", DISPLAY.x + 56.0 - 30.0, DISPLAY.y + 6.4, L - 75.0,
            30.0, DISPLAY_TO_ZERO_CONTACTS - 6.4, 65.0, "#1a7a3a")
IP5328P = Part("ip5328p", IN_X1 - 32.5, 33.4, 84.0, *IP5328P_SIZE, "#c0392b")
USB_A = Part("usb_a_ueberstand", 39.0, IP5328P.y, IP5328P.z + 65.0, 14.0, 5.7, USB_A_OVERHANG, "#922b21")
USB_A_PLUG = Part("usb_a_winkelstecker", 38.0, 33.0, USB_A.z + USB_A_OVERHANG, 16.0, 7.0,
                  IN_Z1 - USB_A.z - USB_A_OVERHANG, "#5d6d7e")
POWER = Part("ein_aus_kcd11", 9.0, 9.0, L - 14.0, 14.8, 10.3, 14.0, "#111111")
SABRENT = Part("sabrent", 9.5, T - WALL - 24.4, 79.0, *SABRENT_SIZE, "#7f8c8d")       # liegt auf der Rückwand
OTG = Part("otg_buchse", 9.5, 16.0, SABRENT.z + 60.0, 12.0, 20.0, 9.0, "#566573")
JACK_1 = Part("klinke_kopfhoerer", 10.6, 17.0, SABRENT.z - JACK_LEN, JACK_D, 10.5, JACK_LEN, "#27ae60")
JACK_2 = Part("klinke_mikrofon", 10.6, 28.5, SABRENT.z - JACK_LEN, JACK_D, 10.5, JACK_LEN, "#e84393")
PTT_SWITCH = Part("ptt_schalter", WALL + 1.2, 9.0, 104.0, 5.8, 6.5, 12.8, "#bdc3c7")
DIST_5V = Part("verteiler_5v", 4.0, 3.0, 50.0, *DISTRIBUTOR, "#e74c3c")
DIST_GND = Part("verteiler_gnd", 28.0, 3.0, 50.0, *DISTRIBUTOR, "#2c3e50")
SPEAKER = Part("lautsprecher", 27.5, WALL, 8.0, *SPEAKER_SIZE, "#222222")
MIC = Part("mikrofon", 7.0, WALL, 11.0, 6.0, 5.0, 6.0, "#34495e")
PAM8302 = Part("pam8302", WALL + 0.2, 21.0, 9.0, *PAM8302_SIZE, "#8e44ad")
GPS_SPACE = Part("platz_gps_spaeter", 6.0, 17.0, 9.0, 14.8, 22.0, 32.0, "#d5f5e3")
LTE = Part("lte_a7670x", IN_X1 - 30.5, IN_Y1 - 1.6 - 1.6, 18.0, *LTE_BOARD, "#16325c")
LTE_PARTS = Part("lte_bauteile", LTE.x, LTE.y - LTE_PARTS_H, LTE.z, 30.5, LTE_PARTS_H, 55.0, "#2e4a7a")
DUPONT = Part("dupont_stecker", 35.0, LTE.y + 1.6 - LTE_WITH_DUPONT, LTE.z + 57.0, 16.0,
              LTE_WITH_DUPONT - 1.6, 8.0, "#f1c40f")
BATTERY = Part("akku", IN_X1 - 40.0, LTE_PARTS.y - 12.0, 8.0, *BATTERY_SIZE, "#e5a823")
FOIL = Part("lte_klebeantenne", WALL, 18.0, 80.0, 0.3, 21.0, 72.0, "#b7950b")       # linke Wand oben

PARTS = (DISPLAY, ZERO, IP5328P, USB_A, USB_A_PLUG, POWER, SABRENT, OTG, JACK_1, JACK_2, PTT_SWITCH,
         DIST_5V, DIST_GND, SPEAKER, MIC, PAM8302, GPS_SPACE, LTE, LTE_PARTS, DUPONT, BATTERY, FOIL)

# Öffnungen
PTT_SLOT = (9.0, 36.0)
PTT_Y = 12.0
PTT_Z = PTT_SWITCH.z + PTT_SWITCH.h / 2
USBC = (9.5, 3.8)                    # Ladebuchse rechts, Lage wie Entwurf 1 (IP5328P-Mitte)
USBC_Z = IP5328P.z + IP5328P.h / 2
MIC_HOLE = (MIC.x + 3.0, MIC.z + 3.0, 1.5)
LED_Z = IP5328P.z + 20.0
BOSSES = ((5.5, 4.5), (W - 5.5, 4.5), (4.0, L - 4.5), (W - 4.0, L - 4.5))   # X, Z
BOSS_TOP_Y = 12.0                    # oben über dem Display: Dom ab hier, darunter 45°-Schräge zur Seitenwand

# Halter
SPEAKER_CX = SPEAKER.x + SPEAKER.w / 2
SPEAKER_LUG_Z = SPEAKER.z + SPEAKER.h / 2
SPEAKER_POSTS = tuple(SPEAKER_CX + s * (SPEAKER_LUG_SPAN - SPEAKER_LUG_HOLE) / 2 for s in (-1, 1))
LTE_POSTS = tuple((LTE.x + dx, LTE.z + dz) for dx in (3.5, 26.5) for dz in (3.5, 61.5))  # Annahme HAT-Raster
SABRENT_RAIL_Z = (82.0, 136.0)       # Rinne für die Soundkarte (hintere Schale)
SABRENT_WEDGE_Z = (85.0, 131.0)      # Keile vorn an der linken Wand (vordere Schale)


def outer() -> cq.Workplane:
    return (cq.Workplane("XZ").rect(W, L, centered=False).extrude(-T)
            .edges("|Y").fillet(CORNER_R).faces("<Y or >Y").edges().chamfer(1.5))   # Fase: druckbar ohne Stützen


def cavity() -> cq.Workplane:
    return (cq.Workplane("XZ").center(WALL, WALL).rect(W - 2 * WALL, L - 2 * WALL, centered=False)
            .extrude(-(T - 2 * WALL)).translate((0, WALL, 0)).edges("|Y").fillet(CORNER_R - WALL))


def _ycyl(x: float, z: float, d: float, y0: float, y1: float) -> cq.Workplane:
    return cq.Workplane("XZ").center(x, z).circle(d / 2).extrude(-(y1 - y0)).translate((0, y0, 0))


def _box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def holders() -> cq.Workplane:
    """Feste Halter statt Klebepad."""
    h = _box(SPEAKER_POSTS[0] - 1, SPEAKER_POSTS[0] + 1, WALL - 0.1, WALL + 1, SPEAKER_LUG_Z - 1, SPEAKER_LUG_Z + 1)  # Startkörper im Dom
    # Lautsprecher: 2 Schraubdome bis zur Laschen-Oberkante (M2 selbstschneidend)
    for x in SPEAKER_POSTS:
        h = h.union(_ycyl(x, SPEAKER_LUG_Z, 5.0, WALL - 0.1, WALL + SPEAKER_LUG_DEPTH))
    # Verteiler: Rahmen an der Front, 6 mm hoch, 0,2 mm Luft
    for d in (DIST_5V, DIST_GND):
        frame = _box(d.x - 1.4, d.x + d.w + 1.4, WALL - 0.1, WALL + 6.0, d.z - 1.4, d.z + d.h + 1.4)
        h = h.union(frame.cut(_box(d.x - 0.2, d.x + d.w + 0.2, 0, 20, d.z - 0.2, d.z + d.h + 0.2)))
    # Soundkarte: Rinne auf der Rückwand (hintere Schale, Klemmsitz 0,1 mm) und zwei 45°-Keile an der linken
    # Wand der vorderen Schale, die sie beim Zuschrauben nach hinten drücken – alles ohne Stützen druckbar
    s = SABRENT
    z0, z1 = SABRENT_RAIL_Z
    gap = (PTT_SWITCH.z - 1.0, PTT_SWITCH.z + PTT_SWITCH.h + 1.0)            # links Platz für den PTT-Schalter
    for xw, spans in ((s.x - 0.1 - 1.3, ((z0, gap[0]), (gap[1], z1))), (s.x + s.w + 0.1, ((z0, z1),))):
        for za, zb in spans:
            h = h.union(_box(xw, xw + 1.3, SPLIT, IN_Y1 + 0.1, za, zb))
    ys = s.y - 0.1                                                              # Vorderkante der Karte
    for zk in SABRENT_WEDGE_Z:
        wedge = (cq.Workplane("XY").polyline([(IN_X0 - 0.1, WALL - 0.1), (DISPLAY.x - 0.2, WALL - 0.1),
                                              (DISPLAY.x - 0.2, DISPLAY.y + DISPLAY.d + 0.2),
                                              (DISPLAY.x - 0.2 + ys - DISPLAY.y - DISPLAY.d - 0.2, ys),
                                              (IN_X0 - 0.1, ys)]).close().extrude(3.0).translate((0, 0, zk)))
        h = h.union(wedge)
    # PAM8302: zwei Nutschienen an der linken Wand, Platine von hinten einschieben
    p = PAM8302
    for z0, z1, gz0, gz1 in ((p.z - 1.6, p.z, p.z - 0.6, p.z + 0.1), (p.z + p.h, p.z + p.h + 1.6,
                                                                       p.z + p.h - 0.1, p.z + p.h + 0.6)):
        rib = _box(IN_X0 - 0.1, p.x + p.w + 1.3, p.y - 0.5, IN_Y1 + 0.1, z0, z1)
        h = h.union(rib.cut(_box(IN_X0 - 1, p.x + p.w + 0.25, p.y - 1, IN_Y1 + 1, gz0, gz1)))
    # LTE-Platine: 4 Stützen an der Rückwand (Platine liegt nicht mit den Lötstellen auf)
    for x, z in LTE_POSTS:
        h = h.union(_ycyl(x, z, 5.0, LTE.y + LTE.d, IN_Y1 + 0.1))
    # Akku: Anschlag links (hintere Schale)
    h = h.union(_box(BATTERY.x - 1.0, BATTERY.x - 0.1, SPLIT, IN_Y1 + 0.1, BATTERY.z + 2, BATTERY.z + 60))
    # Display: Anschlag unten
    h = h.union(_box(DISPLAY.x + 6, DISPLAY.x + 50, WALL - 0.1, WALL + 4.0, DISPLAY.z - 1.2, DISPLAY.z - 0.2))
    return h


def shell() -> cq.Workplane:
    body = outer().cut(cavity())
    for x, z in BOSSES:
        if z < L / 2:                                       # unten: bis zur Front
            body = body.union(_ycyl(x, z, 6.0, WALL - 0.1, IN_Y1 + 0.1))
        else:                                               # oben über dem Display: 45°-Schräge von der Seitenwand
            body = body.union(_ycyl(x, z, 6.0, BOSS_TOP_Y, IN_Y1 + 0.1))   # (0.2.1.403: Kegelspitze schwebte)
            wall, reach = (IN_X0, x + 3.0) if x < W / 2 else (IN_X1, x - 3.0)
            y0 = BOSS_TOP_Y - abs(reach - wall)
            wedge = (cq.Workplane("XY").polyline([(wall, y0), (reach, BOSS_TOP_Y), (reach, BOSS_TOP_Y + 0.5),
                                                  (wall, BOSS_TOP_Y + 0.5)]).close()
                     .extrude(IN_Z1 + 0.1 - (z - 3.0)).translate((0, 0, z - 3.0)))
            body = body.union(wedge)
    return body.union(holders())


def openings(body: cq.Workplane) -> cq.Workplane:
    x0, x1, z0, z1 = WINDOW
    body = body.cut(_box(x0, x1, -1, WALL + 0.1, z0, z1))                       # Displayfenster
    for i in range(7):                                                          # Lautsprechergitter
        for j in range(6):
            body = body.cut(_ycyl(SPEAKER.x + 4.0 + j * 4.0, SPEAKER.z + 4.0 + i * 3.9, 2.2, -1, WALL + 0.1))
    for x in SPEAKER_POSTS:                                                     # Schraubloch Ø 1,7
        body = body.cut(_ycyl(x, SPEAKER_LUG_Z, 1.7, WALL + 0.6, WALL + SPEAKER_LUG_DEPTH + 0.1))
    for x, z in LTE_POSTS:                                                      # M2,5 selbstschneidend
        body = body.cut(_ycyl(x, z, 2.2, LTE.y, IN_Y1 - 0.5))
    body = body.cut(_ycyl(MIC_HOLE[0], MIC_HOLE[1], MIC_HOLE[2], -1, WALL + 0.1))
    body = body.cut(_ptt_slot(0.0).extrude(WALL + 2).translate((-1, 0, 0)))
    body = body.cut(logo())
    uz, uy = USBC
    yc = IP5328P.y + IP5328P.d / 2
    body = body.cut(_box(W - WALL - 0.1, W + 1, yc - uy / 2, yc + uy / 2, USBC_Z - uz / 2, USBC_Z + uz / 2))
    body = body.cut(_box(POWER.x, POWER.x + POWER.w, POWER.y, POWER.y + POWER.d, L - WALL - 0.1, L + 1))
    for k in range(4):                                                          # Lade-LEDs hinten
        body = body.cut(_ycyl(IP5328P.x + 8.0 + k * 5.0, LED_Z, 1.8, T - WALL - 0.1, T + 1))
    for x, z in BOSSES:                                                         # Schrauben M2,5
        body = body.cut(_ycyl(x, z, 2.2, 9.0, SPLIT))
        body = body.cut(_ycyl(x, z, 2.8, SPLIT, T + 1))
        body = body.cut(_ycyl(x, z, 5.0, T - 2.0, T + 1))                      # Senkung für den Kopf
        body = body.cut(cq.Workplane("XY").add(cq.Solid.makeCone(               # 45°-Decke statt flach
            1.4, 2.5, 1.1, cq.Vector(x, T - 2.0 - 1.1, z), cq.Vector(0, 1, 0))))
    return body


def halves() -> dict[str, cq.Workplane]:
    body = openings(shell())
    front = body.intersect(_box(-5, W + 5, -5, SPLIT, -5, L + 5))
    back = body.intersect(_box(-5, W + 5, SPLIT, T + 5, -5, L + 5))
    return {"schale_vorne": front, "schale_hinten": back}


def _ptt_slot(grow: float) -> cq.Workplane:
    pw, pl = PTT_SLOT
    return cq.Workplane("YZ").center(PTT_Y, PTT_Z).slot2D(pl + 2 * grow, pw + 2 * grow, angle=90)


def ptt_key() -> cq.Workplane:
    cap = _ptt_slot(-0.3).extrude(WALL + 1.5).translate((-1.5, 0, 0))
    collar = _ptt_slot(1.2).extrude(1.0).translate((WALL, 0, 0))
    key = cap.union(collar)
    for k in range(5):
        key = key.union(cq.Workplane("YZ").center(PTT_Y, PTT_Z - 12 + k * 6).circle(1.2).extrude(-0.8)
                        .translate((-1.5, 0, 0)))
    return key


def logo() -> cq.Workplane:
    plane = cq.Plane(origin=(0, -0.01, 0), xDir=(1, 0, 0), normal=(0, -1, 0))
    size = 12.0

    def make(sz):
        return cq.Workplane(plane).text(LOGO_TEXT, sz, -(LOGO_DEPTH + 0.01), combine=False,
                                        halign="center", valign="center", fontPath=str(FONT_SCRIPT))
    text = make(size)
    bb = text.val().BoundingBox()
    if bb.xlen > LOGO_MAX_W:
        text = make(size * LOGO_MAX_W / bb.xlen)
        bb = text.val().BoundingBox()
    grille_top = SPEAKER.z + 4.0 + 6 * 3.9 + 1.1
    zc = (WINDOW[2] + grille_top) / 2
    text = text.translate((W / 2 - (bb.xmin + bb.xmax) / 2, 0, zc - (bb.zmin + bb.zmax) / 2))
    letters = text.solids().vals()                       # Buchstaben überlappen sich → zu einem Körper verschmelzen
    merged = cq.Workplane("XY").add(letters[0])
    for solid in letters[1:]:
        merged = merged.union(cq.Workplane("XY").add(solid))
    return merged.clean()


# Druckrichtung (0.2.1.403): Im Modell zeigt Z entlang der Gerätelänge. Slicer nehmen Z als „oben“ – ohne
# Drehung stand die Schale hochkant auf der Unterkante und die Schrift schwebte (Bambu Studio: „schwebende
# Regionen“). STL und 3MF werden deshalb druckfertig gedreht: Front bzw. Rückwand bzw. PTT-Kragen auf der Platte.
PRINT_ROTATION = {
    "schale_vorne": ((1, 0, 0), 90.0),        # Front (Y = 0) nach unten, Schale öffnet nach oben
    "schale_hinten": ((1, 0, 0), -90.0),      # Rückwand (Y = T) nach unten
    "ptt_taste": ((0, 1, 0), 90.0),           # Kragen nach unten, Noppen nach oben
}


def print_pose(name: str, *bodies: cq.Workplane) -> list[cq.Workplane]:
    """Dreht Körper (gemeinsam, damit Schale und Schrift zusammenpassen) in Druckrichtung, Unterseite auf Z = 0."""
    axis, angle = PRINT_ROTATION[name]
    turned = [b.rotate((0, 0, 0), axis, angle) for b in bodies]
    boxes = [t.val().BoundingBox() for t in turned]
    dx, dy, dz = (-min(getattr(bb, k) for bb in boxes) for k in ("xmin", "ymin", "zmin"))
    return [t.translate((dx, dy, dz)) for t in turned]


def export(out: Path) -> list[Path]:
    """STEP in Modellkoordinaten (für CAD), STL und 3MF druckfertig gedreht."""
    written = []
    h = halves()
    key, text = ptt_key(), logo()
    front, front_text = print_pose("schale_vorne", h["schale_vorne"], text)
    (back,) = print_pose("schale_hinten", h["schale_hinten"])
    (key_p,) = print_pose("ptt_taste", key)
    model = {**h, "ptt_taste": key, "schale_vorne_schrift": text}
    printed = {"schale_vorne": front, "schale_hinten": back, "ptt_taste": key_p, "schale_vorne_schrift": front_text}
    for name in model:
        for ext, wp in (("stl", printed[name]), ("step", model[name])):
            path = out / ext / f"{name}.{ext}"
            path.parent.mkdir(parents=True, exist_ok=True)
            cq.exporters.export(wp, str(path))
            written.append(path)
    d = out / "3mf"
    d.mkdir(parents=True, exist_ok=True)
    written.append(tf.write_3mf(d / "schale_vorne.3mf", "schale_vorne",
                                [("koerper", front, "#D0D3D4"), ("schrift", front_text, "#1A1A1A")]))
    written.append(tf.write_3mf(d / "schale_hinten.3mf", "schale_hinten", [("koerper", back, "#AAB2B7")]))
    written.append(tf.write_3mf(d / "ptt_taste.3mf", "ptt_taste", [("taste", key_p, "#E67E22")]))
    return written


def scene(explode: float = 0.0, without_back: bool = False):
    h = halves()
    items = [(h["schale_vorne"], "#d0d3d4", 1.0)]
    if not without_back:
        items.append((h["schale_hinten"].translate((0, explode, 0)), "#aab2b7", 1.0))
    items.append((ptt_key(), "#e67e22", 1.0))
    items.append((logo(), "#1a1a1a", 1.0))
    for p in PARTS:
        shift = explode * 0.5 if p.y > SPLIT - 6 else 0
        items.append((p.box().translate((0, shift, 0)), p.colour, 0.45 if p is GPS_SPACE else 1.0))
    lug = _box(SPEAKER_CX - SPEAKER_LUG_SPAN / 2 - 1, SPEAKER_CX + SPEAKER_LUG_SPAN / 2 + 1,
               WALL + SPEAKER_LUG_DEPTH, WALL + SPEAKER_LUG_DEPTH + 0.8, SPEAKER_LUG_Z - 3.5, SPEAKER_LUG_Z + 3.5)
    items.append((lug, "#222222", 1.0))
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
    inner = meshes(scene(without_back=True))
    views = {
        "vorschau_vorn.png": (closed, (W / 2, -600, L / 2), (W / 2, 0, L / 2), True),
        "vorschau_schraeg.png": (closed, (-260, -330, L + 120), (W / 2, T / 2, L / 2), False),
        "vorschau_hinten.png": (closed, (W + 240, T + 300, L + 60), (W / 2, T / 2, L / 2), False),
        "vorschau_innen.png": (inner, (W + 200, T + 320, L + 40), (W / 2, T / 2, L / 2), False),
        "vorschau_innen_gerade.png": (inner, (W / 2, T + 600, L / 2), (W / 2, T / 2, L / 2), True),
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
