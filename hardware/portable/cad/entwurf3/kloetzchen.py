"""DigiFunkPortable – Entwurf 3, Klötzchenmodell (0.2.1.405, ergänzt 0.2.1.406/0.2.1.407).

Nur zum Anschauen: alle Teile als Quader in Originalgröße, keine Druckdateien.
Axel 23.12.2026: portable Box quer, Front so eng wie möglich (Display links, 3 × 3 Gateron,
rechts Lautsprecher über der RJ45-Buchse), nach hinten großzügig (Axel 23.12.: lieber 1–2 cm tiefer und Platz zum Montieren → 87 mm), Zero bleibt aufs
Display gesteckt, nur Yaesu-Handmikro (kein Relais, keine Kapsel).

Koordinaten (mm): X = Breite von links (von vorn gesehen), Y = Tiefe ab Sichtseite der Front,
Z = Höhe ab Boden. Jeder Quader ist (x0, x1, y0, y1, z0, z1).

``check()`` prüft rechnerisch: alle Teile im Gehäuse, keine Überschneidung, Engstellen < 2 mm.
``render(out_dir)`` schreibt die Bilder (nur Pillow nötig).

Aufruf (PC):  python hardware/portable/cad/entwurf3/kloetzchen.py
"""
from __future__ import annotations

import itertools
import math
import sys
from dataclasses import dataclass
from pathlib import Path

# ------------------------------------------------------------------ Gehäuse
W, D, H = 192.0, 87.0, 72.0          # außen: Breite × Tiefe × Höhe
WALL = 2.0                           # Seiten, Boden, Decke, Rückwand
FRONT = 3.0                          # Blende wie DigiFunk (front_t 3,0), Kappen bündig
IN_X = (WALL, W - WALL)
IN_Y = (FRONT, D - WALL)
IN_Z = (WALL, H - WALL)

# ------------------------------------------------------------------ gemessene Maße (Quelle)
DISPLAY_MODULE = (85.5, 56.0)        # quer, HARDWARE_PORTABLE.md 19.12.
DISPLAY_T = 6.4                      # Display + Platine
GLASS_TO_ZERO_CONTACTS = 29.0        # Glas bis Unterseite Zero-Steckkontakte, 20.12.
DISPLAY_BORDER = (8.0, 2.5, 2.5, 2.5)  # Rand links (quer: früher oben), rechts, unten, oben
ZERO = (65.0, 30.0)
SW_PITCH = 19.5                      # DigiFunk frontblende_pruefschablone.py
SW_OPENING = 15.2                    # Kappe 14,4 + 2 × 0,4 (Lage im Raster wie DigiFunk)
SW_CUT_EXTRA = 0.5                   # 0.2.1.416: Ausschnitt je Seite 0,5 mehr (Axel 24.12., Kappen klemmten)
SW_CUT = SW_OPENING + 2 * SW_CUT_EXTRA   # 16,2 in der Vorderschale
CAP_HEAD = 14.4
CAP_BODY = 18.0                      # Unterteil 18 → 14,5, 7 hoch
CAP_SHELL_H = 7.0
CAP_GAP = 0.3
CAP_BOTTOM_ABOVE_PLATE = 5.0
CARRIER_T = 3.0
SW_SEAT_T = 1.5
SW_BELOW_PLATE = 5.0                 # MX-Norm (Datenblatt), im Repo nicht gemessen → Schätzwert
SW_PINS = 3.3                        # MX-Norm (Datenblatt)
SPEAKER_BODY = (31.0, 28.0)          # Breite × Höhe, Laschen an den 31er-Seiten (Axel 23.12.)
SPEAKER_DEPTH = 15.0                 # 20.12.
SPEAKER_LUG_PITCH = 37.0             # 39,2 außen − 2,2 Loch (Axel 23.12.)
SPEAKER_LUG_HOLE = 2.2
SPEAKER_LUG_DEPTH = 6.4              # Lasche 6,4 hinter der Vorderkante
SPEAKER_WITH_LUGS = 46.0             # Schätzwert (Foto 19.12.)
RJ_PCB = (34.2, 27.0, 1.5)           # DigiFunk, gemessen 07.12.
RJ_JACK = (16.0, 13.0)
RJ_CUT = (16.6, 13.6)
RJ_STANDOFF = 5.0                    # 0.2.1.409: Auflagen unter der RJ45-Platine (Schrauben M2,5 × 8)
LTE_STANDOFF = 6.0                   # 0.2.1.409: Dome an der Rückwand, damit M2,5 × 8 nicht durchsticht
LTE = (65.0, 30.5, 28.0)             # mit Leiste und Buchse 28 hoch (Axel 23.12.)
LTE_HOLES = (58.0, 23.0)             # Mitte–Mitte, Fotos 23.12.
BATTERY = (65.0, 40.0, 12.0)
IP5328P = (65.0, 32.5, 5.7)
SABRENT = (60.0, 24.4, 12.0)         # lang mit Stecker × breit × dick
JACK_LEN, JACK_D = 35.0, 9.8         # gerade Klinken
DISTRIBUTOR = (22.0, 14.0, 22.0)     # lang × breit × hoch
PAM8302 = (24.0, 15.0, 2.0)
KCD11 = (14.8, 10.3, 16.5)           # Ausschnitt, Gesamthöhe
ANTENNA = (72.0, 21.0, 0.3)
OTG_CABLE = 115.0
ZERO_PORTS_X = {"HDMI": 12.4, "USB": 41.4, "PWR": 54.0}   # Raspberry-Pi-Maßzeichnung Zero 2 W, ab SD-Seite
MICRO_USB_PLUG = (8.0, 6.0, 20.0)   # gerader Stecker B × T × L mit Knickschutz – Schätzwert
CABLE_BEND = 10.0                    # Biegeraum hinter einem Stecker – Schätzwert
USB_A_STRAIGHT = (16.0, 8.0, 37.0)  # gerader USB-A-Stecker mit Knickschutz – Schätzwert
IP_OVERHANG = 3.0                    # USB-A steht 3 mm über die Platine (20.12.)
USB_C_PLUG_GRIP = (13.0, 8.0)        # Wandöffnung für den Griff eines USB-C-Ladesteckers – Schätzwert
OTG_SOCKET = (9.0, 20.0, 12.0)      # USB-A-Buchse am OTG-Kabel (X × Y × Z im Modell) – Schätzwert

DISPLAY_Z0 = 13.0                    # Display oben, darunter Platz für den Schriftzug (0.2.1.407)
LOGO_FONT = Path(__file__).resolve().parents[3] / "digifunk" / "cad" / "fonts" / "Pacifico-Regular.ttf"
LOGO_TEXT, LOGO_EM = "DigiFunk Portable", 7.0     # Schreibschrift wie DigiFunk (dort 11 mm)
BY_TEXT, BY_EM = "by DK7EE", 4.2                  # wie DigiFunk: Blockschrift fett, damit die 7 Versalhöhe hat
LOGO_GAP = 4.0

# Durchbrüche in der Trennwand (x0, x1, z0, z1): durch D1 muss die OTG-Buchse samt Sabrent-Stecker passen
PASSAGES = {
    "D1 OTG-Kabel": (48.0, 80.0, 4.0, 20.0),
    "D2 LTE/Ton/Strom rechts": (139.0, 151.0, 50.0, 66.0),   # 0.2.1.409: 1 mm nach links (Tasche Verteiler)
    "D3 Akku/Schalter → Verteiler": (90.0, 102.0, 58.0, 68.0),
}

WALL_Y = 42.0                        # Trennwand: 6 mm Luft hinter den Zero-Drähten

LABELS = (("F1", "F2", "F3"), ("F4", "+", "−"), ("◀", "OK", "▶"))   # Vorschlag Belegung


@dataclass(frozen=True)
class Part:
    nr: int
    name: str
    box: tuple[float, float, float, float, float, float]
    color: str
    est: bool = False            # Maß oder Lage geschätzt
    in_wall: bool = False        # ragt planmäßig in eine Wand (Kappen, Buchse, Schalter)
    note: str = ""
    group: str = ""              # Baugruppe: Berührung innerhalb der Gruppe ist gewollt

    def size(self) -> tuple[float, float, float]:
        x0, x1, y0, y1, z0, z1 = self.box
        return (x1 - x0, y1 - y0, z1 - z0)


GROUPS = (("Display", "display"), ("Zero", "display"), ("Drähte unter", "display"), ("Kappe", "tasten"),
          ("Gateron", "tasten"), ("Tastenträger", "tasten"), ("Drähte Tasten", "tasten"), ("RJ45", "rj45"),
          ("Drähte RJ45", "rj45"), ("Lautsprecher", "ls"), ("Schraubdom LS", "ls"), ("Lasche LS", "ls"),
          ("IP5328P", "strom"), ("USB-A LED-Seite", "strom"), ("Micro-USB", "display"), ("SD-Karte", "display"), ("OTG", "ton"), ("Sabrent", "ton"), ("Klinke", "ton"),
          ("LTE", "lte"), ("Dupont", "lte"), ("u.FL", "lte"), ("Verteiler", "trennwand"),
          ("PAM8302", "trennwand"), ("Trennwand", "trennwand"))


def _group(name: str) -> str:
    return next((g for prefix, g in GROUPS if name.startswith(prefix)), "")


def _parts() -> list[Part]:
    p: list[Part] = []

    def add(name, box, color, **k):
        p.append(Part(len(p) + 1, name, box, color, group=_group(name), **k))

    # --- Frontschicht: Display mit Zero
    dx0, dz0 = 4.0, DISPLAY_Z0
    dx1, dz1 = dx0 + DISPLAY_MODULE[0], dz0 + DISPLAY_MODULE[1]
    add("Display 3,5\" quer", (dx0, dx1, FRONT, FRONT + DISPLAY_T, dz0, dz1), "#1b3f8f")
    zx0 = dx0 + 10.0
    add("Zero 2 W + Kühlkörper", (zx0, zx0 + ZERO[0], FRONT + DISPLAY_T, FRONT + GLASS_TO_ZERO_CONTACTS,
                                  dz1 - ZERO[1], dz1), "#1a7a3a", note="Lage oben = Annahme (Drehrichtung)")
    pb = FRONT + DISPLAY_T + 10.0                          # Zero-Platine ≈ 10 mm hinter dem Display – Schätzwert
    for port in ("USB", "PWR"):
        cx = zx0 + ZERO_PORTS_X[port]
        add(f"Micro-USB {port} + Knick", (cx - MICRO_USB_PLUG[0] / 2, cx + MICRO_USB_PLUG[0] / 2, pb, pb + MICRO_USB_PLUG[1],
                                          dz1 - ZERO[1] - MICRO_USB_PLUG[2] - CABLE_BEND, dz1 - ZERO[1]), "#5d6d7e",
            est=True, note="gerader Stecker; 90° knickte nach innen")
    add("SD-Karte (Zugang nur offen)", (zx0 - 2.5, zx0, pb - 1.0, pb + 1.0, dz1 - 20.0, dz1 - 9.0), "#f4d03f",
        est=True, note="SD-Seite = Annahme")
    add("Drähte unter dem Zero", (zx0, zx0 + ZERO[0], FRONT + GLASS_TO_ZERO_CONTACTS, FRONT + GLASS_TO_ZERO_CONTACTS + 4.0,
                                  dz1 - ZERO[1], dz1), "#7dcea0", est=True)

    # --- Tastenfeld 3 × 3 (DigiFunk-Maße)
    field = 2 * SW_PITCH + SW_OPENING                      # 54,2
    kx0 = dx1 + 4.0
    kz0 = dz0 + (DISPLAY_MODULE[1] - field) / 2          # mittig zum Display
    plate_y = FRONT + CAP_GAP + CAP_SHELL_H + CAP_BOTTOM_ABOVE_PLATE   # 15,3 wie DigiFunk
    for r in range(3):
        for c in range(3):
            cx = kx0 + SW_OPENING / 2 + c * SW_PITCH
            cz = kz0 + field - SW_OPENING / 2 - r * SW_PITCH
            add(f"Kappe {LABELS[r][c]}", (cx - CAP_BODY / 2, cx + CAP_BODY / 2, 0.0, FRONT + CAP_GAP + CAP_SHELL_H,
                                          cz - CAP_BODY / 2, cz + CAP_BODY / 2), "#222222", in_wall=True)
    sw_y1 = plate_y + SW_SEAT_T + SW_BELOW_PLATE + SW_PINS
    add("Gateron über dem Träger", (kx0 - 1.4, kx0 + field + 1.4, FRONT + CAP_GAP + CAP_SHELL_H, plate_y,
                                    kz0 - 1.4, kz0 + field + 1.4), "#a04000")
    add("Tastenträger 3 mm", (kx0 - 2.4, kx0 + field + 2.4, plate_y, plate_y + CARRIER_T, IN_Z[0], IN_Z[1]),
        "#5d6d7e", note="an Leisten von Decke/Boden geschraubt")
    add("Gateron unter dem Träger", (kx0 - 1.4, kx0 + field + 1.4, plate_y + CARRIER_T, sw_y1,
                                     kz0 - 1.4, kz0 + field + 1.4), "#d35400", est=True, note="MX-Norm")
    add("Drähte Tasten", (kx0 - 1.4, kx0 + field + 1.4, sw_y1, sw_y1 + 4.0, kz0 - 1.4, kz0 + field + 1.4),
        "#f5b041", est=True)

    # --- rechte Spalte: RJ45 unten, Lautsprecher darüber
    cx0 = kx0 + field + 2.4 + 2.0
    ccx = cx0 + RJ_PCB[0] / 2
    pcb_z0 = IN_Z[0] + RJ_STANDOFF
    add("RJ45-Platine", (cx0, cx0 + RJ_PCB[0], FRONT, FRONT + RJ_PCB[1], pcb_z0, pcb_z0 + RJ_PCB[2]), "#117864")
    jz0 = pcb_z0 + RJ_PCB[2]
    add("RJ45-Buchse (MIC)", (ccx - RJ_JACK[0] / 2, ccx + RJ_JACK[0] / 2, 0.5, FRONT + 18.0, jz0, jz0 + RJ_JACK[1]),
        "#0e6655", in_wall=True, note="Buchsenlänge geschätzt")
    add("Drähte RJ45", (cx0 + 2.0, cx0 + RJ_PCB[0] - 2.0, FRONT + RJ_PCB[1], FRONT + RJ_PCB[1] + 5.0,
                        pcb_z0, pcb_z0 + 8.0), "#76d7c4", est=True)
    lug_z0 = jz0 + RJ_JACK[1] + 2.0
    lz_c = lug_z0 + SPEAKER_WITH_LUGS / 2
    add("Lautsprecher", (ccx - SPEAKER_BODY[0] / 2, ccx + SPEAKER_BODY[0] / 2, FRONT, FRONT + SPEAKER_DEPTH,
                         lz_c - SPEAKER_BODY[1] / 2, lz_c + SPEAKER_BODY[1] / 2), "#111111")
    for s, nm in ((-1, "unten"), (1, "oben")):
        zc = lz_c + s * SPEAKER_LUG_PITCH / 2
        add(f"Schraubdom LS {nm}", (ccx - 2.5, ccx + 2.5, FRONT, FRONT + SPEAKER_LUG_DEPTH, zc - 2.5, zc + 2.5),
            "#7f8c8d", note="außerhalb des Körpers")
        lz = (lug_z0, lz_c - SPEAKER_BODY[1] / 2) if s < 0 else (lz_c + SPEAKER_BODY[1] / 2, lug_z0 + SPEAKER_WITH_LUGS)
        add(f"Lasche LS {nm}", (ccx - 4.0, ccx + 4.0, FRONT + SPEAKER_LUG_DEPTH, FRONT + SPEAKER_LUG_DEPTH + 0.8, *lz),
            "#34495e", est=True)
    # 0.2.1.409: Verteiler und PAM8302 sitzen in Taschen auf der Vorderseite der Trennwand (dort druckbar)
    vx0 = cx0 + 1.0
    vy0 = WALL_Y - 0.5 - DISTRIBUTOR[1]
    add("Verteiler +5 V", (vx0, vx0 + DISTRIBUTOR[0], vy0, vy0 + DISTRIBUTOR[1], 20.0, 20.0 + DISTRIBUTOR[2]), "#e74c3c")
    add("Verteiler GND", (vx0, vx0 + DISTRIBUTOR[0], vy0, vy0 + DISTRIBUTOR[1], 44.0, 44.0 + DISTRIBUTOR[2]), "#2c3e50")
    px = vx0 + DISTRIBUTOR[0] + 2.0
    py0 = WALL_Y - 0.5 - PAM8302[1]
    add("PAM8302 (hochkant)", (px, px + PAM8302[2], py0, py0 + PAM8302[1], 20.0, 20.0 + PAM8302[0]), "#8e44ad",
        note="neben den Verteilern, kurze Wege zum Lautsprecher")

    # --- Trennwand
    wall_y = WALL_Y
    add("Trennwand (mit Kabeldurchbrüchen)", (IN_X[0], IN_X[1], wall_y, wall_y + 1.5, IN_Z[0], IN_Z[1]), "#bdc3c7")
    ty = wall_y + 1.5                                       # Technikschicht ab hier

    # --- Technikschicht links: IP5328P, Akku im eigenen Fach
    # Fotos 19./23.12.: an einer langen Kante USB-A (LED-Seite), USB-C (Mitte), USB-A; Micro-USB + Taster an der einen,
    # Lade-LEDs an der anderen kurzen Kante. Axel 23.12.: geladen wird über USB-C → Platine hochkant, Buchsenkante zur
    # linken Wand, USB-C mittig in der linken Wand. Kein USB-A-Stecker: Plus/Minus sind direkt an die Lötfahnen der
    # USB-A-Buchse auf der LED-Seite (oben) gelötet.
    ipx0 = IN_X[0] + 1.0 + IP_OVERHANG
    iy0 = ty + 6.0                                          # 0.2.1.409: davor die IP-Trägerplatte
    add("IP5328P (hochkant)", (ipx0, ipx0 + IP5328P[1], iy0, iy0 + IP5328P[2], IN_Z[0] + 1.0, IN_Z[0] + 1.0 + IP5328P[0]),
        "#c0392b", note="LEDs oben, Micro-USB + Taster unten")
    add("IP5328P Buchsen-Überstand", (IN_X[0] + 1.0, ipx0, iy0, iy0 + IP5328P[2], IN_Z[0] + 1.0,
                                      IN_Z[0] + 1.0 + IP5328P[0]), "#922b21")
    add("USB-A LED-Seite, Litzen +/−", (ipx0, ipx0 + 18.0, iy0 + IP5328P[2], iy0 + IP5328P[2] + 2.8,
                                        IN_Z[0] + 1.0 + IP5328P[0] - 18.0, IN_Z[0] + 1.0 + IP5328P[0] - 2.0), "#922b21",
        est=True, note="Lötfahnen hinten, Knick zwischen Platine und Akkufach")
    by0 = iy0 + IP5328P[2] + 7.0                          # Litzen 2,8 + Fachwand 1,2 + 3 Luft
    add("Akku (eigenes Fach)", (4.0, 4.0 + BATTERY[0], by0, by0 + BATTERY[2], 26.0, 26.0 + BATTERY[1]), "#e5a823")
    add("Ein/Aus KCD11 (Decke)", (74.0, 74.0 + KCD11[0], by0, by0 + KCD11[1], H - KCD11[2], H), "#111111",
        in_wall=True)

    # --- Technikschicht unten: Soundkarte quer, Klinken nach rechts
    sz0 = IN_Z[0] + 2.0
    sy0 = ty + 0.5                                          # 0.2.1.409: Sabrent liegt an der Trennwand an
    add("OTG-Buchse", (85.0 - OTG_SOCKET[0], 85.0, sy0 + 1.5, sy0 + 1.5 + OTG_SOCKET[1], sz0, sz0 + OTG_SOCKET[2]), "#566573",
        est=True)
    add("Sabrent", (85.0, 85.0 + SABRENT[0], sy0, sy0 + SABRENT[1], sz0, sz0 + SABRENT[2]), "#7f8c8d")
    for i, (nm, col) in enumerate((("Klinke Kopfhörer", "#27ae60"), ("Klinke Mikrofon", "#e84393"))):
        y = sy0 + 1.5 + i * 11.5
        add(nm, (145.0, 145.0 + JACK_LEN, y, y + JACK_D, sz0 + 1.0, sz0 + 1.0 + JACK_D), col)


    # --- Technikschicht rechts oben: LTE an der Rückwand, Leiste zeigt nach vorn
    lx1 = IN_X[1] - 5.0                                     # 5 mm für u.FL-Kabel
    lx0 = lx1 - LTE[0]
    lz1 = IN_Z[1] - 1.0
    add("LTE A7670X mit Leiste", (lx0, lx1, IN_Y[1] - LTE_STANDOFF - LTE[2], IN_Y[1] - LTE_STANDOFF, lz1 - LTE[1], lz1), "#16325c",
        note="4 Dome M2,5 im Raster 58 × 23 an der Rückwand")
    add("LTE-Dome", (lx0 + 3.5, lx1 - 3.5, IN_Y[1] - LTE_STANDOFF, IN_Y[1], lz1 - LTE[1] + 3.5, lz1 - 3.5), "#2e4a7a")
    add("Dupont + Knick (6-pol.)", (lx0 - 15.0, lx0, IN_Y[1] - LTE_STANDOFF - 22.0, IN_Y[1] - LTE_STANDOFF, lz1 - 20.0, lz1 - 4.0), "#f1c40f",
        est=True)
    add("u.FL-Kabel", (lx1, IN_X[1], IN_Y[1] - LTE_STANDOFF - 6.0, IN_Y[1] - LTE_STANDOFF, lz1 - 20.0, lz1 - 4.0), "#b7950b", est=True)
    add("LTE-Klebeantenne", (112.0, 112.0 + ANTENNA[0], IN_Y[1] - ANTENNA[2], IN_Y[1], sz0 + SABRENT[2] + 1.0,
                             sz0 + SABRENT[2] + 1.0 + ANTENNA[1]), "#d4ac0d", note="Rückwand innen, weg vom Akku")
    return p


PARTS = _parts()


def _overlap(a, b) -> float:
    v = 1.0
    for i in range(3):
        lo, hi = max(a[2 * i], b[2 * i]), min(a[2 * i + 1], b[2 * i + 1])
        if hi <= lo:
            return 0.0
        v *= hi - lo
    return v


def _gap(a, b) -> float:
    """Abstand zweier Quader (0 bei Berührung/Überschneidung)."""
    d = [max(0.0, max(a[2 * i], b[2 * i]) - min(a[2 * i + 1], b[2 * i + 1])) for i in range(3)]
    return math.sqrt(sum(x * x for x in d))


INTENDED_CONTACT = (("Trennwand", "Sabrent"),)   # 0.2.1.409: Trennwand hält die Sabrent nach vorn (0,5 Spiel)


def _intended(a: str, b: str) -> bool:
    return any((a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)) for x, y in INTENDED_CONTACT)


def check(parts: list[Part] = PARTS, tight_mm: float = 2.0) -> dict:
    outside, overlaps, tight = [], [], []
    for p in parts:
        x0, x1, y0, y1, z0, z1 = p.box
        lim = ((0, W), (0, D), (0, H)) if p.in_wall else (IN_X, IN_Y, IN_Z)
        for (lo, hi), (a, b) in zip(lim, ((x0, x1), (y0, y1), (z0, z1))):
            if a < lo - 1e-6 or b > hi + 1e-6:
                outside.append(p.name)
                break
    for a, b in itertools.combinations(parts, 2):
        if a.name.startswith("Kappe") and b.name.startswith("Kappe"):
            continue
        if _overlap(a.box, b.box) > 1e-3:
            overlaps.append((a.name, b.name))
        elif not (a.group and a.group == b.group) and not _intended(a.name, b.name):
            g = _gap(a.box, b.box)
            if g < tight_mm:
                tight.append((a.name, b.name, round(g, 2)))
    # Durchbrüche: frei von Teilen in der Trennwand-Ebene, OTG-Buchse passt durch D1
    wall = next(p for p in parts if p.name.startswith("Trennwand"))
    blocked = []
    for name, (x0, x1, z0, z1) in PASSAGES.items():
        hole = (x0, x1, wall.box[2] - 1.0, wall.box[3] + 1.0, z0, z1)
        blocked += [(name, p.name) for p in parts if p is not wall and _overlap(hole, p.box) > 1e-3]
    ip = next(p for p in parts if p.name.startswith("IP5328P (hochkant)")).box
    cz = (ip[4] + ip[5]) / 2
    cy = (ip[2] + ip[3]) / 2
    path = (0.0, IN_X[0] + 1.0, cy - USB_C_PLUG_GRIP[1] / 2, cy + USB_C_PLUG_GRIP[1] / 2,
            cz - USB_C_PLUG_GRIP[0] / 2, cz + USB_C_PLUG_GRIP[0] / 2)
    blocked += [("USB-C-Ladezugang", p.name) for p in parts if _overlap(path, p.box) > 1e-3]
    x0, x1, z0, z1 = PASSAGES["D1 OTG-Kabel"]
    otg_fits = (x1 - x0) >= OTG_SOCKET[1] + 2.0 and (z1 - z0) >= OTG_SOCKET[2] + 2.0
    return {"outside": outside, "overlaps": overlaps, "tight": tight, "blocked": blocked, "otg_fits": otg_fits}


# ------------------------------------------------------------------ Bilder (Pillow)

def _font(size: int):
    from PIL import ImageFont
    for name in ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _rgb(c: str, k: float = 1.0) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(int(c[i:i + 2], 16) * k))) for i in (1, 3, 5))


def _hatch(draw, x0, y0, x1, y1, col):
    step = 6
    for t in range(int(x0 - (y1 - y0)), int(x1), step):
        a = (max(x0, t), y1 - (max(x0, t) - t))
        b = (min(x1, t + (y1 - y0)), y1 - (min(x1, t + (y1 - y0)) - t))
        if a[0] < b[0]:
            draw.line([a, b], fill=col, width=1)


def _legend(draw, x, y, parts, f):
    for p in parts:
        sx, sy, sz = p.size()
        mark = "≈ " if p.est else ""
        draw.rectangle([x, y + 3, x + 14, y + 17], fill=_rgb(p.color), outline=(0, 0, 0))
        draw.text((x + 20, y), f"{p.nr:2d} {mark}{p.name}  {sx:.1f} × {sy:.1f} × {sz:.1f}", fill=(0, 0, 0), font=f)
        y += 21
    draw.text((x, y + 6), "≈ = Maß oder Lage geschätzt (schraffiert)", fill=(120, 0, 0), font=f)
    draw.text((x, y + 27), "Maße B × T × H in mm", fill=(0, 0, 0), font=f)


def _section(out: Path, axes: str, title: str) -> Path:
    """Projektion aller Teile; axes 'xy' (von oben) oder 'yz' (von rechts)."""
    from PIL import Image, ImageDraw
    s, m = 6.0, 60
    ia, ib = {"xy": (0, 1), "yz": (1, 2)}[axes]
    ext = (W, D, H)
    w_mm, h_mm = ext[ia], ext[ib]
    legend_w = 620
    img = Image.new("RGB", (int(w_mm * s) + 2 * m + legend_w, max(int(h_mm * s) + 2 * m + 40, 30 + 21 * len(PARTS) + 80)),
                    "white")
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d, od = ImageDraw.Draw(img), ImageDraw.Draw(over)
    f, fb = _font(15), _font(20)

    def pt(a, b):   # Bild: a nach rechts, b nach oben (xy: Front unten)
        return m + a * s, m + 30 + (h_mm - b) * s
    x0, y0 = pt(0, h_mm)
    x1, y1 = pt(w_mm, 0)
    d.rectangle([x0, y0, x1, y1], outline=(0, 0, 0), width=3)
    if axes == "xy":
        d.rectangle([*pt(WALL, D - WALL), *pt(W - WALL, FRONT)], outline=(150, 150, 150), width=1)
    else:
        d.rectangle([*pt(FRONT, H - WALL), *pt(D - WALL, WALL)], outline=(150, 150, 150), width=1)
    depth = 2 if axes == "xy" else 0     # nach Sichttiefe sortieren (oben: Z, rechts: X)
    for p in sorted(PARTS, key=lambda q: q.box[2 * depth + 1]):
        b = p.box
        ax0, ay0 = pt(b[2 * ia], b[2 * ib + 1])
        ax1, ay1 = pt(b[2 * ia + 1], b[2 * ib])
        od.rectangle([ax0, ay0, ax1, ay1], fill=(*_rgb(p.color), 150), outline=(0, 0, 0, 255))
        if p.est:
            _hatch(od, ax0, ay0, ax1, ay1, (255, 255, 255, 200))
    img.paste(over, (0, 0), over)
    d = ImageDraw.Draw(img)
    for p in PARTS:
        if p.name.startswith("Kappe") and not p.name.endswith("OK"):
            continue
        b = p.box
        cx, cy = pt((b[2 * ia] + b[2 * ia + 1]) / 2, (b[2 * ib] + b[2 * ib + 1]) / 2)
        d.text((cx - 8, cy - 9), str(p.nr), fill=(255, 255, 255), font=fb, stroke_width=2, stroke_fill=(0, 0, 0))
    d.text((m, 10), title, fill=(0, 0, 0), font=fb)
    lab = ("vorn (Front)", "hinten") if axes == "xy" else ("vorn", "hinten")
    if axes == "xy":
        d.text((x0, y1 + 6), "▼ Front (Sichtseite)", fill=(0, 0, 0), font=f)
    else:
        d.text((x0, y1 + 6), f"◀ {lab[0]}                    {lab[1]} ▶", fill=(0, 0, 0), font=f)
    _legend(d, int(x1) + 30, 40, PARTS, f)
    path = out / f"kloetzchen_{'oben' if axes == 'xy' else 'seite'}.png"
    img.save(path)
    return path


def logo_layout() -> dict:
    """Lage des Schriftzugs (mm): mittig unter dem Display, 3 mm Rand unten (wie DigiFunk)."""
    from PIL import ImageFont
    em = 1000
    lf = ImageFont.truetype(str(LOGO_FONT), em)
    bf = _font_bold(em)
    lb, bb = lf.getbbox(LOGO_TEXT), bf.getbbox(BY_TEXT)
    lw, lh = (lb[2] - lb[0]) / em * LOGO_EM, (lb[3] - lb[1]) / em * LOGO_EM
    bw, bh = (bb[2] - bb[0]) / em * BY_EM, (bb[3] - bb[1]) / em * BY_EM
    width = lw + LOGO_GAP + bw
    disp = PARTS[0].box
    x0 = (disp[0] + disp[1]) / 2 - width / 2
    z0 = 3.0
    return {"x0": x0, "x1": x0 + width, "z0": z0, "z1": z0 + lh, "logo_w": lw, "logo_h": lh, "by_w": bw, "by_h": bh,
            "seven_ratio": _seven_ratio(bf)}


def _font_bold(size: int):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _seven_ratio(font) -> float:
    """Höhe der 7 im Verhältnis zur Höhe des D (1,0 = Versalhöhe)."""
    s7, sd = font.getbbox("7"), font.getbbox("D")
    return (s7[3] - s7[1]) / (sd[3] - sd[1])


def _logo(d, pt, s):
    from PIL import ImageFont
    lay = logo_layout()
    lf = ImageFont.truetype(str(LOGO_FONT), int(LOGO_EM * s))
    bf = _font_bold(int(BY_EM * s))
    lb = lf.getbbox(LOGO_TEXT)
    X, Y = pt(lay["x0"], lay["z1"])
    d.text((X - lb[0], Y - lb[1]), LOGO_TEXT, fill="white", font=lf)
    bb = bf.getbbox(BY_TEXT)
    X2, Y2 = pt(lay["x0"] + lay["logo_w"] + LOGO_GAP, lay["z0"] + 1.6 + lay["by_h"])
    d.text((X2 - bb[0], Y2 - bb[1]), BY_TEXT, fill="white", font=bf)


def _front(out: Path) -> Path:
    from PIL import Image, ImageDraw
    s, m = 6.0, 50
    img = Image.new("RGB", (int(W * s) + 2 * m, int(H * s) + 2 * m + 60), "white")
    d = ImageDraw.Draw(img)
    f, fb, fk = _font(16), _font(22), _font(34)

    def pt(x, z):
        return m + x * s, m + 40 + (H - z) * s
    d.rounded_rectangle([*pt(0, H), *pt(W, 0)], radius=18, fill=(40, 40, 44), outline=(0, 0, 0), width=3)
    disp = PARTS[0].box
    bl, br, bb, bt = DISPLAY_BORDER
    d.rectangle([*pt(disp[0], disp[5]), *pt(disp[1], disp[4])], fill=(25, 25, 30))
    d.rectangle([*pt(disp[0] + bl, disp[5] - bt), *pt(disp[1] - br, disp[4] + bb)], fill=(60, 110, 190))
    d.text(pt(disp[0] + bl + 4, disp[5] - bt - 3), "Display 480 × 320 (sichtbar ≈ 75 × 51)", fill="white", font=f)
    for p in PARTS:
        if not p.name.startswith("Kappe"):
            continue
        cx, cz = (p.box[0] + p.box[1]) / 2, (p.box[4] + p.box[5]) / 2
        o = SW_OPENING / 2
        d.rectangle([*pt(cx - o, cz + o), *pt(cx + o, cz - o)], fill=(10, 10, 10))
        h = CAP_HEAD / 2
        d.rounded_rectangle([*pt(cx - h, cz + h), *pt(cx + h, cz - h)], radius=6, fill=(30, 30, 30),
                            outline=(90, 90, 90))
        lab = p.name.split(" ", 1)[1]
        X, Y = pt(cx, cz)
        tw = d.textlength(lab, font=fk)
        d.text((X - tw / 2, Y - 20), lab, fill="white", font=fk)
    spk = next(p for p in PARTS if p.name == "Lautsprecher").box
    for i in range(8):
        for j in range(7):
            x = spk[0] + 3.5 + j * 4.0
            z = spk[4] + 2.5 + i * 3.3
            X, Y = pt(x, z)
            d.ellipse([X - 5, Y - 5, X + 5, Y + 5], fill=(12, 12, 12))
    jack = next(p for p in PARTS if p.name.startswith("RJ45-Buchse")).box
    jx, jz = (jack[0] + jack[1]) / 2, (jack[4] + jack[5]) / 2
    d.rectangle([*pt(jx - RJ_CUT[0] / 2, jz + RJ_CUT[1] / 2), *pt(jx + RJ_CUT[0] / 2, jz - RJ_CUT[1] / 2)],
                fill=(5, 5, 5), outline=(120, 120, 120))
    X, Y = pt(jx, jz + RJ_CUT[1] / 2 + 1.0)
    tw = d.textlength("MIC", font=f)
    d.text((X - tw / 2, Y - 20), "MIC", fill="white", font=f)
    _logo(d, pt, s)
    d.text((m, 8), f"Entwurf 3 – Front {W:.0f} × {H:.0f} mm (Tiefe {D:.0f} mm), Tasten Raster {SW_PITCH} wie DigiFunk",
           fill=(0, 0, 0), font=fb)
    d.text((m, int(H * s) + m + 50), "Beschriftung weiß, bündig in der Kappe; Belegung ist ein Vorschlag, später frei belegbar.",
           fill=(0, 0, 0), font=f)
    path = out / "kloetzchen_front.png"
    img.save(path)
    return path


def _iso(out: Path, view: str = "hinten") -> Path:
    """Schrägbild: 'hinten' (Rückwand weg, Technikschicht vorn im Bild) oder 'explosion' (von vorn)."""
    from PIL import Image, ImageDraw
    v = (-0.6, 1.0, 0.9) if view == "hinten" else (0.6, -1.0, 0.8)
    n = math.sqrt(sum(c * c for c in v))
    v = tuple(c / n for c in v)
    r = (-v[1], v[0], 0.0)
    n = math.hypot(r[0], r[1])
    r = (r[0] / n, r[1] / n, 0.0)
    u = (v[1] * r[2] - v[2] * r[1], v[2] * r[0] - v[0] * r[2], v[0] * r[1] - v[1] * r[0])
    if u[2] < 0:
        u = tuple(-c for c in u)
    explode = view == "explosion"

    def shift(p: Part) -> float:
        if not explode:
            return 0.0
        return 0.0 if p.box[2] < 20 else (60.0 if p.box[2] < 38.5 else 130.0)

    def boxof(p: Part):
        x0, x1, y0, y1, z0, z1 = p.box
        return x0, x1, y0 + shift(p), y1 + shift(p), z0, z1

    def raw(x, y, z):
        return (x * r[0] + y * r[1] + z * r[2], x * u[0] + y * u[1] + z * u[2])
    corners = [raw(x, y, z) for p in PARTS for x in boxof(p)[0:2] for y in boxof(p)[2:4] for z in boxof(p)[4:6]]
    corners += [raw(x, y, z) for x in (0, W) for y in (0, D) for z in (0, H)]
    minx, maxx = min(c[0] for c in corners), max(c[0] for c in corners)
    miny, maxy = min(c[1] for c in corners), max(c[1] for c in corners)
    s = min(1300 / (maxx - minx), 760 / (maxy - miny))
    img = Image.new("RGB", (1400, 900), "white")
    d = ImageDraw.Draw(img)
    f, fb = _font(15), _font(19)

    def pr(x, y, z):
        a, b = raw(x, y, z)
        return 50 + (a - minx) * s, 80 + (maxy - b) * s

    if not explode:
        for x in (0, W):
            for z in (0, H):
                d.line([pr(x, 0, z), pr(x, D, z)], fill=(190, 190, 190))
        for y in (0, D):
            d.line([pr(0, y, 0), pr(W, y, 0)], fill=(190, 190, 190))
            d.line([pr(0, y, H), pr(W, y, H)], fill=(190, 190, 190))
            d.line([pr(0, y, 0), pr(0, y, H)], fill=(190, 190, 190))
            d.line([pr(W, y, 0), pr(W, y, H)], fill=(190, 190, 190))
    order = sorted(PARTS, key=lambda p: sum((boxof(p)[2 * i] + boxof(p)[2 * i + 1]) / 2 * v[i] for i in range(3)))
    for p in order:
        x0, x1, y0, y1, z0, z1 = boxof(p)
        c = _rgb(p.color)
        faces = ((((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), (0, -1, 0)),
                 (((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)), (0, 1, 0)),
                 (((x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)), (-1, 0, 0)),
                 (((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (1, 0, 0)),
                 (((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), (0, 0, 1)),
                 (((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)), (0, 0, -1)))
        best, area = None, 0.0
        for pts, nrm in faces:
            dot = sum(a * b for a, b in zip(nrm, v))
            if dot <= 0:
                continue
            k = 0.65 + 0.5 * dot + (0.15 if nrm[2] > 0 else 0)
            col = tuple(min(255, int(ch * k + 20)) for ch in c)
            poly = [pr(*q) for q in pts]
            d.polygon(poly, fill=col, outline=(0, 0, 0))
            if p.est:
                d.line([poly[0], poly[2]], fill=(255, 255, 255), width=1)
            ar = abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(4))) / 2
            if ar > area:
                best, area = poly, ar
        if best and area > 250 and not p.name.startswith("Kappe"):
            cx = sum(q[0] for q in best) / 4
            cy = sum(q[1] for q in best) / 4
            d.text((cx - 8, cy - 9), str(p.nr), fill=(255, 255, 255), font=fb, stroke_width=2, stroke_fill=(0, 0, 0))
    t = ("von hinten oben, Rückwand und Decke weg" if view == "hinten"
         else "Explosion von vorn: Frontschicht – Mitte – Technikschicht")
    d.text((20, 15), f"Entwurf 3 Klötzchenmodell – {t}", fill=(0, 0, 0), font=fb)
    d.text((20, 870), "Nummern wie in kloetzchen_oben.png; diagonaler Strich = Maß/Lage geschätzt", fill=(0, 0, 0), font=f)
    path = out / f"kloetzchen_{view}.png"
    img.save(path)
    return path


def render(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    return [_front(out_dir), _section(out_dir, "xy", "Entwurf 3 – von oben (alle Höhen übereinander)"),
            _section(out_dir, "yz", "Entwurf 3 – von rechts (alle Breiten übereinander)"),
            _iso(out_dir, "hinten"), _iso(out_dir, "explosion")]


def report() -> str:
    r = check()
    lines = [f"Außen {W:.0f} × {D:.0f} × {H:.0f} mm (B × T × H), {len(PARTS)} Teile"]
    lines.append("außerhalb: " + (", ".join(r["outside"]) or "keine"))
    lines.append("Überschneidungen: " + (", ".join(f"{a} / {b}" for a, b in r["overlaps"]) or "keine"))
    lines.append("Durchbrüche verdeckt: " + (", ".join(f"{a} / {b}" for a, b in r["blocked"]) or "keine"))
    lines.append(f"OTG-Buchse passt durch D1: {'ja' if r['otg_fits'] else 'NEIN'}")
    lines.append("Engstellen < 2 mm zwischen Baugruppen:")
    lines += [f"  {a} / {b}: {g} mm" for a, b, g in r["tight"]] or ["  keine"]
    return "\n".join(lines)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    print(report())
    for p in render(Path(sys.argv[1]) if len(sys.argv) > 1 else here):
        print(p)
