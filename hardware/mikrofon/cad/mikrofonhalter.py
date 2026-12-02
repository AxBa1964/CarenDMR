"""CarenDMR-Box – Mikrofonhalter mit Knickarm (CadQuery), Schritt 1: Kopf.

Ersetzt den Schwanenhals (am ca. 50-cm-Kabelbündel störte das INMP441 den
I2S-Bit-Takt). Entwurf laut Skizze des Nutzers (02.12.2026): Deckelplatte mit
festem unterem Arm (ca. 5 cm), Reibgelenk, oberer Arm (ca. 6 cm) zur
Vorderseite, Mikrofonkopf am Ende. Der Kopf nimmt das Modul **so auf, wie es
ist**: runde Platine Ø14 mit Stiftleisten (2 Reihen × 3, Reihen 8 mm
Mitte–Mitte), gelbe Abstandshalter und 6 schwarze Einzel-Dupont-Stecker –
kein Löten.

Dieser Schritt erzeugt nur die **Prüfschablone für den Kopf**: ein kurzer
Becher mit Platinensitz oben und Steckerschacht darunter, unten offen. Sie
zeigt, ob Modul und Stecker hineinpassen und die Platine plan aufliegt, bevor
Arme, Gelenk und Deckel darauf aufbauen.

    python mikrofonhalter.py            → Dateien in ./out
    python mikrofonhalter.py --out DIR

Koordinaten: Z = Achse des Kopfes, Mikrofon zeigt nach +Z, z = 0 = Unterkante
der Schablone. Druck aufrecht (Platinensitz oben), ohne Stützen. Maße in mm.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq


@dataclass(frozen=True)
class KopfParams:
    # Modul (gemessen 02.12.2026)
    pcb_d: float = 14.0              # Platine rund
    pcb_t: float = 1.0               # Platinendicke
    row_pitch: float = 8.0           # Stiftreihen Mitte–Mitte
    pin_pitch: float = 2.54          # Raster in der Reihe
    pins_per_row: int = 3
    housing: float = 2.54            # Dupont-Gehäuse 2,54 × 2,54
    plug_depth: float = 18.0         # Abstandshalter + Stecker unter der Platine (17–18)
    # Spiel
    seat_clear: float = 0.2          # je Seite Platine ↔ Sitz
    plug_clear: float = 0.4          # je Seite Steckerblock ↔ Schacht
    depth_extra: float = 1.0         # Schacht etwas tiefer als die Stecker
    # Becher
    wall: float = 2.0                # dünnste Wand am Platinensitz
    seat_lip: float = 1.5            # Rand über der Platine (Halt seitlich)

    # ---- abgeleitete Maße
    def seat_d(self) -> float:
        return self.pcb_d + 2 * self.seat_clear

    def shaft_x(self) -> float:
        """Schacht quer zu den Reihen: Reihenabstand + ein Gehäuse + Spiel."""
        return self.row_pitch + self.housing + 2 * self.plug_clear

    def shaft_y(self) -> float:
        """Schacht längs der Reihen: drei Gehäuse nebeneinander + Spiel."""
        return self.pins_per_row * self.pin_pitch + 2 * self.plug_clear

    def shaft_h(self) -> float:
        return self.plug_depth + self.depth_extra

    def outer_d(self) -> float:
        return self.seat_d() + 2 * self.wall

    def seat_z0(self) -> float:
        """Auflage der Platine (Oberkante Schacht)."""
        return self.shaft_h()

    def height(self) -> float:
        return self.seat_z0() + self.pcb_t + self.seat_lip


def kopf_pruefschablone(k: KopfParams = KopfParams()) -> cq.Workplane:
    body = cq.Workplane("XY").circle(k.outer_d() / 2).extrude(k.height())
    shaft = cq.Workplane("XY").rect(k.shaft_x(), k.shaft_y()).extrude(k.seat_z0())
    seat = (cq.Workplane("XY").workplane(offset=k.seat_z0())
            .circle(k.seat_d() / 2).extrude(k.height() - k.seat_z0()))
    part = body.cut(shaft).cut(seat)
    # Markierung „X“ außen: zeigt die Richtung quer zu den Stiftreihen
    mark = (cq.Workplane("XY").workplane(offset=k.height() - 3)
            .center(k.outer_d() / 2, 0).rect(1.2, 1.2).extrude(3))
    return part.cut(mark)


# ======================================================================
# Schritt 2: Kopf, oberer Arm, unterer Arm, Kappe
# ======================================================================
#
# Koordinaten der Baugruppe (Einbaulage): z nach oben, x zur Vorderseite der
# Box (zu den Tasten), y quer. z = 0 = Oberseite Deckel. Der untere Arm steht
# auf dem Deckel und lehnt nach hinten; oben das Reibgelenk (Achse entlang y),
# daran der obere Arm nach vorne mit dem Kopf. Beide Arme sind entlang der
# Ebene y = 0 geteilt (Halbschalen), damit die Kabel samt Steckern eingelegt
# werden – nichts wird gefädelt. Zwischen den Armen läuft das Kabel in einer
# kurzen Schlaufe unter dem Gelenk (Austritt vorne am unteren Arm, Eintritt
# unten am oberen Arm), so wird es im Gelenk nicht gequetscht.


@dataclass(frozen=True)
class ArmParams:
    # unterer Arm
    lean_deg: float = 30.0           # Neigung nach hinten gegen die Senkrechte
    lower_len: float = 50.0          # Fuß-Mitte bis Gelenkachse (≈ 5 cm)
    lower_w: float = 24.0            # Breite quer (y) = Gabel außen
    lower_t: float = 18.0            # Dicke in Armrichtung quer (x/z-Ebene)
    foot_x: float = 32.0
    foot_t: float = 4.0
    foot_screw_x: float = 12.0       # M3 von oben in Einschmelzmuttern im Deckel
    foot_screw_y: float = 7.0
    # Gelenk
    knuckle_r: float = 10.0          # Gelenkscheibe am oberen Arm
    knuckle_w: float = 14.0          # = Breite oberer Arm
    washer_gap: float = 1.0          # je Seite für Gummischeibe Ø12 × 1
    slot_clear: float = 1.0          # radial Gelenkscheibe ↔ Gabelgrund
    notch_depth: float = 20.0        # Freigang vorne unter dem oberen Arm
    bolt_hole: float = 4.3           # M4
    bolt_head_d: float = 8.4
    bolt_head_depth: float = 2.5
    # oberer Arm
    upper_len: float = 30.0          # Gelenkachse bis Kopf
    upper_h: float = 18.0            # Höhe (z)
    head_d: float = 20.0
    # Kabel
    channel: float = 6.0             # Kanal 6 × 6 (Bündel aus 6 Adern)
    loop_slot_x0: float = 12.0       # Eintritt unten im oberen Arm
    loop_slot_x1: float = 22.0
    exit_s0: float = 18.0            # Austritt vorne am unteren Arm (entlang Achse)
    exit_s1: float = 25.0
    # Schrauben der Halbschalen: M3, Einschmelzmutter Loch Ø4,0 × 6 (wie in der Box)
    insert_d: float = 4.0
    insert_len: float = 6.0
    screw_d: float = 3.4
    screw_head_d: float = 6.0
    screw_head_depth: float = 2.5
    # Kappe
    cap_fit: float = 0.15
    cap_wall: float = 1.4
    cap_overlap: float = 6.0
    tip_clear: float = 2.5           # Stiftspitzen über der Platine
    foam_h: float = 2.0              # Schaumstoff 3 mm, gedrückt auf 2
    cap_front: float = 1.6
    grille_hole: float = 1.5
    grille_pitch: float = 2.6
    grille_r: float = 6.0

    def joint(self) -> tuple[float, float, float]:
        a = math.radians(self.lean_deg)
        return (-self.lower_len * math.sin(a), 0.0, self.lower_len * math.cos(a))

    def slot_half(self) -> float:
        return self.knuckle_w / 2 + self.washer_gap


def _ybox(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))


def _ycyl(r, y0, y1, x=0.0, z=0.0) -> cq.Workplane:
    return (cq.Workplane("XZ", origin=(0, y0, 0)).center(x, z).circle(r)
            .extrude(-(y1 - y0)))


def _lower_local(a: ArmParams, s0, s1, u0, u1, y0, y1) -> cq.Workplane:
    """Quader im Armsystem des unteren Arms: s entlang der Achse, u nach vorne-oben."""
    box = _ybox(u0, u1, y0, y1, s0, s1)
    return box.rotate((0, 0, 0), (0, 1, 0), -a.lean_deg)


def lower_arm(a: ArmParams = ArmParams(), k: KopfParams = KopfParams()) -> cq.Workplane:
    jx, _, jz = a.joint()
    hw, ht = a.lower_w / 2, a.lower_t / 2
    foot = _ybox(-a.foot_x / 2, a.foot_x / 2, -hw, hw, 0, a.foot_t)
    body = _lower_local(a, -5, a.lower_len, -ht, ht, -hw, hw)
    cheeks = _ycyl(a.knuckle_r, -hw, hw, jx, jz)
    part = foot.union(body).union(cheeks)
    # alles unter dem Deckel weg
    part = part.cut(_ybox(-60, 60, -60, 60, -60, 0))
    # Gabelschlitz für die Gelenkscheibe, vorne tiefer für den Freigang
    sh = a.slot_half()
    part = part.cut(_ybox(jx - a.knuckle_r - a.slot_clear, 80, -sh, sh,
                          jz - a.knuckle_r - a.slot_clear, 80))
    part = part.cut(_ybox(jx, 80, -sh, sh, jz - a.notch_depth, 80))
    # Achse M4, Kopfsenkung außen auf −y
    part = part.cut(_ycyl(a.bolt_hole / 2, -hw - 1, hw + 1, jx, jz))
    part = part.cut(_ycyl(a.bolt_head_d / 2, -hw - 1, -hw + a.bolt_head_depth, jx, jz))
    # Kabelkanal: senkrecht durch den Fuß, dann entlang der Achse, vorne heraus
    c = a.channel / 2
    part = part.cut(_ybox(-c, c, -c, c, -1, a.foot_t + 2))
    part = part.cut(_lower_local(a, -3, a.exit_s1, -c, c, -c, c))
    part = part.cut(_lower_local(a, a.exit_s0, a.exit_s1, -c, ht + 2, -c, c))
    # Fußschrauben M3 (senkrecht), Kopf oben
    for y in (-a.foot_screw_y, a.foot_screw_y):
        x = a.foot_screw_x
        part = part.cut(cq.Workplane("XY").center(x, y).circle(a.screw_d / 2).extrude(a.foot_t + 1))
    # Halbschalen-Schrauben quer (y), hinten neben dem Kanal
    for s_ in (12.0, 34.0):
        part = part.cut(_lower_screw(a, s_, -hw))
    return part


def _lower_screw(a: ArmParams, s_: float, y_out: float) -> cq.Workplane:
    """Bohrung für M3 quer: links Durchgang + Senkung, rechts Einschmelzmutter."""
    u = -(a.lower_t / 2 - a.insert_d / 2 - 1.0)       # hinten, 1 mm Wand
    loc = (u, 0, s_)
    def place(w):
        return w.translate(loc).rotate((0, 0, 0), (0, 1, 0), -a.lean_deg)
    through = place(_ycyl(a.screw_d / 2, y_out - 1, 0))
    head = place(_ycyl(a.screw_head_d / 2, y_out - 1, y_out + a.screw_head_depth))
    insert = place(_ycyl(a.insert_d / 2, 0, a.insert_len))
    return through.union(head).union(insert)


def upper_arm(a: ArmParams = ArmParams(), k: KopfParams = KopfParams()) -> cq.Workplane:
    """Oberer Arm im eigenen System: Gelenkachse im Ursprung, Arm entlang +x."""
    hw, hh = a.knuckle_w / 2, a.upper_h / 2
    head_x0 = a.upper_len
    head_x1 = head_x0 + k.shaft_h() + k.pcb_t + 2.0
    knuckle = _ycyl(a.knuckle_r, -hw, hw)
    body = _ybox(0, head_x0 + 1, -hw, hw, -hh, hh)
    head = (cq.Workplane("YZ", origin=(head_x0, 0, 0)).circle(a.head_d / 2)
            .extrude(head_x1 - head_x0))
    part = knuckle.union(body).union(head)
    c = a.channel / 2
    shaft_x0 = head_x1 - k.pcb_t - k.shaft_h()
    # Kanal, Eintritt unten, Steckerschacht, Platinensitz
    part = part.cut(_ybox(a.loop_slot_x0, shaft_x0 + 0.5, -c, c, -c, c))
    part = part.cut(_ybox(a.loop_slot_x0, a.loop_slot_x1, -c, c, -hh - 1, 0))
    part = part.cut(_ybox(shaft_x0, head_x1 - k.pcb_t + 0.01,
                          -k.shaft_x() / 2, k.shaft_x() / 2, -k.shaft_y() / 2, k.shaft_y() / 2))
    part = part.cut(cq.Workplane("YZ", origin=(head_x1 - k.pcb_t, 0, 0))
                    .circle(k.seat_d() / 2).extrude(k.pcb_t + 1))
    # Achse M4
    part = part.cut(_ycyl(a.bolt_hole / 2, -hw - 1, hw + 1))
    # Halbschalen-Schrauben quer: Senkung auf −y, Einschmelzmutter auf +y
    for x, z in ((8.0, 6.0), (26.0, -6.0)):
        part = part.cut(_ycyl(a.screw_d / 2, -hw - 1, 0, x, z))
        part = part.cut(_ycyl(a.screw_head_d / 2, -hw - 1, -hw + a.screw_head_depth, x, z))
        part = part.cut(_ycyl(a.insert_d / 2, 0, a.insert_len, x, z))
    return part


def head_front_x(a: ArmParams = ArmParams(), k: KopfParams = KopfParams()) -> float:
    return a.upper_len + k.shaft_h() + k.pcb_t + 2.0


def cap(a: ArmParams = ArmParams(), k: KopfParams = KopfParams()) -> cq.Workplane:
    """Kappe mit Lochgitter, im System des oberen Arms (Front bei +x)."""
    xf = head_front_x(a, k)
    ri = a.head_d / 2 + a.cap_fit
    ro = ri + a.cap_wall
    x0 = xf - a.cap_overlap
    x1 = xf + a.tip_clear + a.foam_h + a.cap_front
    shell = cq.Workplane("YZ", origin=(x0, 0, 0)).circle(ro).extrude(x1 - x0)
    shell = shell.cut(cq.Workplane("YZ", origin=(x0 - 1, 0, 0)).circle(ri)
                      .extrude(x1 - a.cap_front - x0 + 1))
    pts = []
    n = int(a.grille_r // a.grille_pitch) + 1
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            y, z = i * a.grille_pitch, j * a.grille_pitch
            if (y * y + z * z) ** 0.5 <= a.grille_r:
                pts.append((y, z))
    holes = (cq.Workplane("YZ", origin=(x1 - a.cap_front - 1, 0, 0)).pushPoints(pts)
             .circle(a.grille_hole / 2).extrude(a.cap_front + 2))
    return shell.cut(holes)


def place_upper(part: cq.Workplane, a: ArmParams, tilt_deg: float) -> cq.Workplane:
    """Oberen Arm ans Gelenk setzen; tilt > 0 = Kopf nach oben."""
    jx, _, jz = a.joint()
    return part.rotate((0, 0, 0), (0, 1, 0), -tilt_deg).translate((jx, 0, jz))


def halves(part: cq.Workplane) -> tuple[cq.Workplane, cq.Workplane]:
    neg = part.intersect(_ybox(-200, 200, -200, 0, -200, 200))
    pos = part.intersect(_ybox(-200, 200, 0, 200, -200, 200))
    return neg, pos


def _to_bed(part: cq.Workplane) -> cq.Workplane:
    bb = part.val().BoundingBox()
    return part.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def print_parts(a: ArmParams = ArmParams(), k: KopfParams = KopfParams()) -> dict[str, cq.Workplane]:
    """Alle Teile in Drucklage (ohne Stützen)."""
    lo_l, lo_r = halves(lower_arm(a, k))
    up_l, up_r = halves(upper_arm(a, k))
    return {
        # unterer Arm: Außenseite aufs Bett (Gabelwange liegt flach)
        "mic_arm_unten_links": _to_bed(lo_l.rotate((0, 0, 0), (1, 0, 0), 90)),
        "mic_arm_unten_rechts": _to_bed(lo_r.rotate((0, 0, 0), (1, 0, 0), -90)),
        # oberer Arm mit Kopf: Trennfläche aufs Bett
        "mic_arm_oben_links": _to_bed(up_l.rotate((0, 0, 0), (1, 0, 0), -90)),
        "mic_arm_oben_rechts": _to_bed(up_r.rotate((0, 0, 0), (1, 0, 0), 90)),
        # Kappe: Lochgitter aufs Bett
        "mic_kopf_kappe": _to_bed(cap(a, k).rotate((0, 0, 0), (0, 1, 0), 90)),
    }


def assembly(a: ArmParams = ArmParams(), k: KopfParams = KopfParams(), tilt_deg: float = 0.0) -> cq.Workplane:
    up = place_upper(upper_arm(a, k).union(cap(a, k)), a, tilt_deg)
    return lower_arm(a, k).union(up)


def export_all(out_dir: Path) -> list[Path]:
    paths = []
    for sub in ("step", "stl"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    parts = {"mic_kopf_pruefschablone": kopf_pruefschablone()}
    parts.update(print_parts())
    for name, part in parts.items():
        step = out_dir / "step" / f"{name}.step"
        stl = out_dir / "stl" / f"{name}.stl"
        cq.exporters.export(part, str(step))
        cq.exporters.export(part, str(stl), tolerance=0.02, angularTolerance=0.1)
        paths += [step, stl]
    asm = out_dir / "step" / "mic_halter_baugruppe.step"
    cq.exporters.export(assembly(tilt_deg=10.0), str(asm))
    paths.append(asm)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    for path in export_all(Path(args.out)):
        print(path)
    a = ArmParams()
    jx, _, jz = a.joint()
    print(f"Gelenkachse {jz:.1f} über dem Deckel, {-jx:.1f} hinter dem Fuß; "
          f"Kopf-Front {head_front_x():.1f} vor der Achse")


if __name__ == "__main__":
    main()
