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


def export_all(out_dir: Path) -> list[Path]:
    paths = []
    for sub in ("step", "stl"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    part = kopf_pruefschablone()
    step = out_dir / "step" / "mic_kopf_pruefschablone.step"
    stl = out_dir / "stl" / "mic_kopf_pruefschablone.stl"
    cq.exporters.export(part, str(step))
    cq.exporters.export(part, str(stl), tolerance=0.02, angularTolerance=0.1)
    paths += [step, stl]
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    k = KopfParams()
    for path in export_all(Path(args.out)):
        print(path)
    print(f"Außen Ø{k.outer_d():.1f} × {k.height():.1f} hoch; Platinensitz Ø{k.seat_d():.1f}, "
          f"Schacht {k.shaft_x():.2f} × {k.shaft_y():.2f} × {k.shaft_h():.1f} tief")


if __name__ == "__main__":
    main()
