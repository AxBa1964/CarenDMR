"""CarenDMR-Box – Mikrofongehäuse für das INMP441 am Schwanenhals (CadQuery).

Zwei Teile:

- **Sockel**: Boden mit Loch für das Gewinde M10×1, darüber eine Tasche für die
  Mutter (SW14, 5 dick), die von der Seite eingeschoben wird. Beim Festdrehen
  klemmt der Boden zwischen Mutter und Endhülse des Schwanenhalses. Darüber
  der Kabelraum und oben der runde Platinensitz (Ø14,4) mit umlaufender
  schmaler Auflage.
- **Kappe**: Hülse über den ganzen Sockel (deckt die Muttertasche ab), vorne
  Lochgitter, innen Platz für eine Schaumstoffscheibe, die Windschutz ist und
  die Platine auf die Auflage drückt. Eine Rippe in der Kappe greift in eine
  Nut im Sockel, damit man das Gehäuse an der Kappe festdrehen kann.

Dazu zwei kleine Prüfschablonen (Mutter + Gewinde, Platinensitz).

    python mikrofon_gehaeuse.py            → Dateien in ./out
    python mikrofon_gehaeuse.py --out DIR

Koordinaten: Z = Achse des Schwanenhalses, z = 0 = Unterseite des Sockels
(liegt auf der Endhülse), Mikrofon zeigt nach +Z. Maße in mm.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq


@dataclass(frozen=True)
class MicParams:
    # INMP441-Modul (gemessen 01.12.2026)
    pcb_d: float = 14.0              # Durchmesser Platine
    pcb_t: float = 1.0               # Platinendicke
    pcb_h: float = 2.0               # Platine mit Mikrofon (Rückseite)
    pad_r_max: float = 6.0           # äußerster Rand der Lötaugen ab Mitte (aus den Fotos)
    seat_d: float = 14.4             # Platinensitz, rund, etwas Luft
    support_d: float = 13.0          # Öffnung unter der Platine → 0,7 breite Auflage
    # Schwanenhals (gemessen): M10×1, Gewinde 8 lang, Mutter SW14 × 5, Kabelbohrung Ø6,5
    thread_d: float = 10.0
    thread_len: float = 8.0
    thread_hole: float = 10.5
    nut_sw: float = 14.0
    nut_t: float = 5.0
    nut_clear: float = 0.3           # Spiel in der Tasche (Schlüsselweite)
    nut_clear_h: float = 0.3
    cable_bore: float = 6.5
    # Sockel
    floor_t: float = 2.0             # klemmt zwischen Mutter und Endhülse
    chamber_d: float = 13.0          # Kabelraum (= Öffnung unter der Platine)
    sock_d: float = 20.0
    # Kappe
    fit: float = 0.15                # Spiel je Seite Kappe ↔ Sockel
    cap_wall: float = 1.4
    foam_h: float = 2.0              # Schaumstoff 3 mm, zusammengedrückt auf 2
    front_t: float = 1.6
    grille_hole: float = 1.5
    grille_pitch: float = 2.6
    grille_r: float = 6.0            # Löcher nur innerhalb dieses Radius
    cap_gap_bottom: float = 0.3      # Kappe endet knapp über der Endhülse
    key_w: float = 2.0               # Rippe/Nut gegen Verdrehen
    key_depth: float = 0.8
    snap_h: float = 0.3              # Rastwulst am Sockel
    snap_z: float = 3.0
    snap_len: float = 1.0
    groove_depth: float = 0.5
    groove_from_front: float = 2.5

    # ---- abgeleitete Höhen
    def nut_pocket_sw(self) -> float:
        return self.nut_sw + self.nut_clear

    def nut_z0(self) -> float:
        return self.floor_t

    def nut_z1(self) -> float:
        return self.floor_t + self.nut_t + self.nut_clear_h

    def seat_z0(self) -> float:
        """Unterseite der Platine (liegt auf der Auflage)."""
        return self.seat_z1() - self.pcb_t

    def seat_z1(self) -> float:
        """Oberseite der Platine = Oberkante Sockel."""
        return self.sock_h()

    def sock_h(self) -> float:
        # Kabelraum: Gewindeende + Bauteile + Lötstellen + Biegeraum für die Drähte
        return 14.0

    def cap_inner_d(self) -> float:
        return self.sock_d + 2 * self.fit

    def cap_d(self) -> float:
        return self.cap_inner_d() + 2 * self.cap_wall

    def cap_z1(self) -> float:
        return self.sock_h() + self.foam_h + self.front_t


KEY_ANGLE = 90.0  # Nut/Rippe: von −X um 90° gedreht → −Y


def _cyl(d: float, z0: float, z1: float) -> cq.Workplane:
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((0, 0, z0))


def _ring(profile: list[tuple[float, float]]) -> cq.Workplane:
    """Rotationskörper um die Z-Achse aus einem Profil (r, z)."""
    return cq.Workplane("XZ").polyline(profile).close().revolve(360, (0, 0, 0), (0, 1, 0))


def _hex_pocket(sw: float, z0: float, z1: float, side_len: float) -> cq.Workplane:
    """Sechskant (Flächen parallel zur X-Achse) mit Einschubkanal nach +X."""
    r = sw / math.sqrt(3)            # Eckenradius
    hexagon = (cq.Workplane("XY").polygon(6, 2 * r).extrude(z1 - z0)
               .translate((0, 0, z0)))
    # CadQuery setzt die erste Ecke auf +X → Flächen liegen bei y = ±sw/2, die Mutter
    # gleitet mit einer Fläche voran, nicht mit einer Ecke, in den Kanal nach +X
    channel = cq.Workplane("XY").box(side_len, sw, z1 - z0, centered=(False, True, False)).translate((0, 0, z0))
    return hexagon.union(channel)


def _hex_to_chamber(m: MicParams) -> cq.Workplane:
    """Sechskant der Tasche, nach oben unter 45° auf den Kabelraum verjüngt."""
    r_corner = m.nut_pocket_sw() / math.sqrt(3)
    h = r_corner - m.chamber_d / 2
    z0 = m.nut_z1() - 0.01
    cone = cq.Workplane("XY").add(
        cq.Solid.makeCone(r_corner + 0.01, m.chamber_d / 2, h + 0.01, cq.Vector(0, 0, z0)))
    prism = _hex_pocket(m.nut_pocket_sw(), z0, z0 + h + 0.02, 0.01)
    return prism.intersect(cone)


# ---------------------------------------------------------------- Teile

def socket(m: MicParams) -> cq.Workplane:
    h = m.sock_h()
    part = _cyl(m.sock_d, 0, h)
    # Rastwulst außen (Kappe hat die passende Rille)
    # Flanken 45°, damit der Wulst ohne Überhang druckt
    r0, zc, a = m.sock_d / 2, m.snap_z + m.snap_len / 2, m.snap_len / 2
    bump = _ring([(r0 - 0.5, zc - a - m.snap_h), (r0, zc - a - m.snap_h), (r0 + m.snap_h, zc - a + m.snap_h),
                  (r0 + m.snap_h, zc + a - m.snap_h), (r0, zc + a + m.snap_h), (r0 - 0.5, zc + a + m.snap_h)])
    part = part.union(bump)
    # Boden: Loch für das Gewinde
    part = part.cut(_cyl(m.thread_hole, -1, m.floor_t + 0.01))
    # Muttertasche mit seitlichem Einschub nach +X
    part = part.cut(_hex_pocket(m.nut_pocket_sw(), m.nut_z0(), m.nut_z1(), m.sock_d))
    # Übergang Muttertasche → Kabelraum mit 45°-Schräge (kein waagerechter Überhang
    # an den Ecken der Tasche; druckt ohne Stützen)
    part = part.cut(_hex_to_chamber(m))
    # Kabelraum bis unter die Platine (Rand bleibt als Auflage stehen)
    part = part.cut(_cyl(m.chamber_d, m.nut_z1() - 0.01, m.seat_z0() + 0.01))
    # Platinensitz
    part = part.cut(_cyl(m.seat_d, m.seat_z0(), h + 1))
    # Nut gegen Verdrehen außen bei −Y (neben einer Schlüsselfläche der Mutter, dort
    # bleibt die dickste Wand; bei ±X sitzen Ecke bzw. Einschub), ganze Höhe
    key = (cq.Workplane("XY").box(m.key_depth * 2, m.key_w, h + 2)
           .translate((-m.sock_d / 2, 0, h / 2)).rotate((0, 0, 0), (0, 0, 1), KEY_ANGLE))
    part = part.cut(key)
    return part


def cap(m: MicParams) -> cq.Workplane:
    z0, z1 = m.cap_gap_bottom, m.cap_z1()
    part = _cyl(m.cap_d(), z0, z1)
    part = part.cut(_cyl(m.cap_inner_d(), z0 - 1, m.sock_h() + m.foam_h))
    # Rille für den Rastwulst (etwas großzügiger)
    # (Trapez mit 45°-Flanken: die Kappe wird kopfüber gedruckt, so hängt nichts über)
    ri, zc = m.cap_inner_d() / 2, m.snap_z + m.snap_len / 2
    ro = m.sock_d / 2 + m.snap_h + m.fit
    a = m.snap_len / 2 - m.snap_h + 0.1          # halbe Höhe der Rillensohle
    part = part.cut(_ring([(ri - 0.5, zc - a - (ro - ri) - 0.5), (ro, zc - a), (ro, zc + a),
                           (ri - 0.5, zc + a + (ro - ri) + 0.5)]))
    # Rippe gegen Verdrehen (greift in die Nut des Sockels)
    rib_w = m.key_w - 2 * m.fit
    rib_d = m.key_depth - m.fit + m.fit + 0.2   # bis an die Innenwand angebunden
    rib = (cq.Workplane("XY").box(rib_d, rib_w, m.sock_h() + m.foam_h - z0, centered=(False, True, False))
           .translate((-m.cap_inner_d() / 2 - 0.2, 0, z0)).rotate((0, 0, 0), (0, 0, 1), KEY_ANGLE))
    part = part.union(rib)
    # Lochgitter vorne
    pts = []
    n = int(m.grille_r // m.grille_pitch) + 1
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x = i * m.grille_pitch + (m.grille_pitch / 2 if j % 2 else 0)
            y = j * m.grille_pitch * math.sqrt(3) / 2
            if math.hypot(x, y) + m.grille_hole / 2 <= m.grille_r:
                pts.append((x, y))
    holes = (cq.Workplane("XY").pushPoints(pts).circle(m.grille_hole / 2)
             .extrude(m.front_t + 2).translate((0, 0, z1 - m.front_t - 1)))
    part = part.cut(holes)
    # Tastrille rundum: zeigt die Sprechseite an
    gz = z1 - m.groove_from_front
    # V-Rille (90°): fühlbar, druckt ohne Überhang
    rc, d = m.cap_d() / 2, m.groove_depth
    part = part.cut(_ring([(rc + 1, gz - d - 1), (rc - d, gz), (rc + 1, gz + d + 1)]))
    return part


def test_nut(m: MicParams) -> cq.Workplane:
    """Prüfschablone 1: Boden und Muttertasche, oben offen (passt die Mutter, greift das
    Gewinde?). Ohne Decke über der Tasche → keine Überhänge, keine Stützen."""
    return socket(m).intersect(_cyl(m.sock_d + 4, -1, m.nut_z1()))


def test_pcb(m: MicParams) -> cq.Workplane:
    """Prüfschablone 2: oberste 3 mm des Sockels (Platinensitz und Auflage), auf z = 0 gesetzt."""
    z0 = m.sock_h() - 3.0
    return socket(m).intersect(_cyl(m.sock_d + 4, z0, m.sock_h() + 1)).translate((0, 0, -z0))


def parts(m: MicParams) -> dict[str, cq.Workplane]:
    return {
        "mic_sockel": socket(m),
        "mic_kappe": cap(m),
        "mic_pruef_mutter": test_nut(m),
        "mic_pruef_platine": test_pcb(m),
    }


def print_orientation(name: str, part: cq.Workplane, m: MicParams) -> cq.Workplane:
    """Kappe mit der Vorderseite nach unten drucken."""
    if name == "mic_kappe":
        return part.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, m.cap_z1()))
    return part


def assembly(m: MicParams, built: dict[str, cq.Workplane]) -> cq.Assembly:
    asm = cq.Assembly(name="mikrofon")
    asm.add(built["mic_sockel"], name="sockel", color=cq.Color(0.85, 0.88, 0.92))
    asm.add(built["mic_kappe"], name="kappe", color=cq.Color(0.15, 0.15, 0.15, 0.6))
    # Platzhalter (nicht drucken)
    asm.add(_cyl(m.pcb_d, m.seat_z0(), m.seat_z1()), name="platzhalter_platine",
            color=cq.Color(0.1, 0.1, 0.1))
    asm.add(cq.Workplane("XY").box(4.7, 3.8, m.pcb_h - m.pcb_t).translate((0, 0, m.seat_z0() - 0.5)),
            name="platzhalter_inmp441", color=cq.Color(0.7, 0.7, 0.7))
    nut = (cq.Workplane("XY").polygon(6, 2 * m.nut_sw / math.sqrt(3)).extrude(m.nut_t)
           .cut(_cyl(m.thread_d, -1, m.nut_t + 1))
           .translate((0, 0, m.nut_z0())))
    asm.add(nut, name="platzhalter_mutter", color=cq.Color(0.6, 0.6, 0.6))
    hals = _cyl(m.thread_d, -30, m.thread_len).cut(_cyl(m.cable_bore, -31, m.thread_len + 1))
    asm.add(hals, name="platzhalter_schwanenhals", color=cq.Color(0.3, 0.3, 0.3, 0.5))
    return asm


def _export(part: cq.Workplane, step: Path, stl: Path) -> list[Path]:
    cq.exporters.export(part, str(step))
    cq.exporters.export(part, str(stl), tolerance=0.02, angularTolerance=0.1)
    return [step, stl]


def export_all(out: Path, m: MicParams | None = None) -> list[Path]:
    m = m or MicParams()
    out = Path(out)
    for folder in (out / "step", out / "stl"):
        folder.mkdir(parents=True, exist_ok=True)
        for old in list(folder.glob("*.step")) + list(folder.glob("*.stl")):
            old.unlink()
    built = parts(m)
    written: list[Path] = []
    for name, part in built.items():
        written += _export(print_orientation(name, part, m), out / "step" / f"{name}.step",
                           out / "stl" / f"{name}.stl")
    asm_path = out / "step" / "mic_baugruppe.step"
    assembly(m, built).export(str(asm_path))
    written.append(asm_path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    for path in export_all(Path(args.out)):
        print(path)


if __name__ == "__main__":
    main()
