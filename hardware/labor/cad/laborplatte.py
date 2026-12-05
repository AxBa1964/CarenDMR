"""Labor-Tastenplatte – 12 Gateron-Schalter, Drehgeber und 4 LEDs (CadQuery).

Versuchsaufbau für Tasten am Steckbrett: Schalter einklipsen, Litzen
anlöten, wieder auslöten. Erzeugt STEP (Einbaulage) und STL (Drucklage):

    python laborplatte.py            → Dateien in ./out
    python laborplatte.py --out DIR

Alle Maße in mm. Koordinaten in Einbaulage: X = Breite (links → rechts),
Y = Tiefe (vorne → hinten), Z = Höhe. Vorne (Y = 0) sitzt man.

Die STL-Dateien liegen schon in **Drucklage**: Oberseite auf dem Druckbett,
Füße zeigen nach oben. So brauchen die Taschen unter den Schaltern keine
Stützen. Gedreht wird um die X-Achse (echte Drehung, keine Spiegelung).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq


@dataclass(frozen=True)
class Params:
    # Platte
    plate_t: float = 3.0             # Plattenstärke
    seat_t: float = 1.5              # Stärke an den Schaltern (Gateron-Klipse brauchen 1,5)
    margin: float = 14.0             # Rand außen bis Mitte der ersten Spalte − pitch/2
    # Schalter
    cut: float = 14.0                # Ausschnitt; Probestreifen 27.11.2026: 14,0 passt
    pocket: float = 15.5             # Tasche unter dem Ausschnitt (Klipse rasten darin ein)
    pitch: float = 24.0              # Mittenabstand, Wunsch Nutzer 04.12.2026
    cols: int = 4
    rows: int = 3
    # Kabelschlitze zwischen den Schaltern
    slot_w: float = 3.5
    slot_l: float = 12.0
    # LEDs (Standard 5 mm, Bund Ø5,8 liegt unten an)
    led_hole: float = 5.2
    led_gap: float = 22.0            # Abstand LED-Reihe ↔ hinterste Schalterreihe
    # Drehgeber-Modul (Gewindehals M7 der üblichen EC11-Drehgeber)
    enc_hole: float = 7.5
    enc_pocket: float = 20.0         # Tasche unten für den Drehgeber-Körper
    enc_gap: float = 32.0            # Abstand letzte Schalterspalte ↔ Drehgeber
    # Gestell
    foot_h: float = 20.0             # Füße unter der Platte (Lötkolben passt darunter)
    foot_w: float = 10.0
    skirt_w: float = 3.0             # umlaufender Rand unter der Platte (Steifigkeit)
    skirt_h: float = 6.0
    # Nummern
    text_h: float = 4.5
    text_depth: float = 0.6

    @property
    def x0(self) -> float:           # Mitte erste Spalte
        return self.margin + self.pitch / 2

    @property
    def y0(self) -> float:           # Mitte vordere Reihe
        return self.margin + self.pitch / 2

    def switch_xy(self) -> list[tuple[int, float, float]]:
        """Nummer 1–12 (vorne links beginnend, zeilenweise) und Mitte."""
        out = []
        for r in range(self.rows):
            for c in range(self.cols):
                out.append((r * self.cols + c + 1, self.x0 + c * self.pitch, self.y0 + r * self.pitch))
        return out

    @property
    def led_y(self) -> float:
        return self.y0 + (self.rows - 1) * self.pitch + self.led_gap

    def led_xy(self) -> list[tuple[int, float, float]]:
        return [(c + 1, self.x0 + c * self.pitch, self.led_y) for c in range(self.cols)]

    @property
    def enc_xy(self) -> tuple[float, float]:
        return (self.x0 + (self.cols - 1) * self.pitch + self.enc_gap,
                self.y0 + (self.rows - 1) * self.pitch / 2)

    @property
    def width(self) -> float:
        return self.enc_xy[0] + self.enc_pocket / 2 + self.margin

    @property
    def depth(self) -> float:
        return self.led_y + self.margin

    @property
    def top(self) -> float:
        return self.foot_h + self.plate_t


def _box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def _cyl(x, y, d, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


def _text(s: str, x: float, y: float, p: Params, z_top: float) -> cq.Workplane:
    return (cq.Workplane("XY").workplane(offset=z_top - p.text_depth)
            .center(x, y).text(s, p.text_h, p.text_depth + 0.5, combine=False, halign="center",
                                valign="center", kind="bold"))


def _switch_seat(body: cq.Workplane, x: float, y: float, p: Params, z_bottom: float) -> cq.Workplane:
    """Ausschnitt durch die Platte, darunter Tasche bis auf ``seat_t``."""
    z_top = z_bottom + p.plate_t
    c, k = p.cut / 2, p.pocket / 2
    body = body.cut(_box(x - c, x + c, y - c, y + c, z_bottom - 1, z_top + 1))
    return body.cut(_box(x - k, x + k, y - k, y + k, z_bottom - 1, z_top - p.seat_t))


def _encoder_seat(body: cq.Workplane, x: float, y: float, p: Params, z_bottom: float) -> cq.Workplane:
    z_top = z_bottom + p.plate_t
    k = p.enc_pocket / 2
    body = body.cut(_cyl(x, y, p.enc_hole, z_bottom - 1, z_top + 1))
    return body.cut(_box(x - k, x + k, y - k, y + k, z_bottom - 1, z_top - p.seat_t))


def plate(p: Params) -> cq.Workplane:
    """Platte mit Füßen in Einbaulage (Füße auf Z = 0)."""
    w, d, zb, zt = p.width, p.depth, p.foot_h, p.top
    body = _box(0, w, 0, d, zb, zt)
    # umlaufender Rand unten
    s = p.skirt_w
    ring = _box(0, w, 0, d, zb - p.skirt_h, zb).cut(_box(s, w - s, s, d - s, zb - p.skirt_h - 1, zb + 1))
    body = body.union(ring)
    # Füße in den Ecken
    f = p.foot_w
    for fx in (0, w - f):
        for fy in (0, d - f):
            body = body.union(_box(fx, fx + f, fy, fy + f, 0, zb))
    # Schalter
    for n, x, y in p.switch_xy():
        body = _switch_seat(body, x, y, p, zb)
        body = body.cut(_text(str(n), x, y - p.pitch / 2, p, zt))
    # Kabelschlitze zwischen den Spalten und rechts neben der letzten Spalte
    for _, x, y in p.switch_xy():
        sx = x + p.pitch / 2
        body = body.cut(_box(sx - p.slot_w / 2, sx + p.slot_w / 2,
                             y - p.slot_l / 2, y + p.slot_l / 2, zb - 1, zt + 1))
    # LEDs
    for n, x, y in p.led_xy():
        body = body.cut(_cyl(x, y, p.led_hole, zb - 1, zt + 1))
        body = body.cut(_text(f"L{n}", x - 9, y, p, zt))
    # Drehgeber
    ex, ey = p.enc_xy
    body = _encoder_seat(body, ex, ey, p, zb)
    body = body.cut(_text("D", ex, ey - 15, p, zt))
    return body


def test_template(p: Params) -> cq.Workplane:
    """Prüfschablone: 1 Schalter, LED Ø5,2 und Ø3,2, Drehgeber – ohne Füße."""
    w, d = 70.0, 26.0
    body = _box(0, w, 0, d, 0, p.plate_t)
    body = _switch_seat(body, 13, 13, p, 0)
    body = _encoder_seat(body, 38, 13, p, 0)
    body = body.cut(_cyl(60, 19, p.led_hole, -1, p.plate_t + 1))
    body = body.cut(_cyl(60, 7, 3.2, -1, p.plate_t + 1))
    return body


# ---------------------------------------------------------------- Plättchen

LABEL_SIZE = 14.3          # wie beim Tastenfeld: etwas kleiner als die Kappenoberseite (14,5)
LABEL_T = 1.4
LABEL_INLAY = 0.8          # Ziffer eingelassen und bündig (4 Schichten à 0,2, deckt Schwarz ab), nicht fühlbar
LABEL_TEXT_H = 10.0       # Schriftgröße; Ziffern ca. 7 mm hoch


def number_label(n: int) -> tuple[cq.Workplane, cq.Workplane]:
    """Plättchen als (Grundplatte schwarz, Ziffer weiß), Oberseite eben.

    6 und 9 bekommen einen Strich darunter, damit man sie nicht verwechselt.
    """
    base = (cq.Workplane("XY").rect(LABEL_SIZE, LABEL_SIZE).extrude(LABEL_T)
            .edges("|Z").fillet(1.0))
    z0 = LABEL_T - LABEL_INLAY
    dy = 1.0 if n in (6, 9) else 0.0
    sign = (cq.Workplane("XY").workplane(offset=z0)
            .text(str(n), LABEL_TEXT_H, LABEL_INLAY, combine=False, halign="center",
                  valign="center", kind="bold"))
    bb = sign.val().BoundingBox()        # nach Umriss mittig setzen (Schrift hat Rand)
    sign = sign.translate((-(bb.xmin + bb.xmax) / 2, dy - (bb.ymin + bb.ymax) / 2, 0))
    if n in (6, 9):
        sign = sign.union(_box(-2.5, 2.5, -6.1, -5.1, z0, LABEL_T))
    return base.cut(sign), sign


def number_labels_sheet(pitch: float = 18.0, columns: int = 4) -> tuple[cq.Workplane, cq.Workplane]:
    """Alle 12 Plättchen in einem Druckauftrag, Nummer 1 oben links."""
    base_all = sign_all = None
    for i in range(12):
        dx, dy = (i % columns) * pitch, -(i // columns) * pitch
        base, sign = number_label(i + 1)
        base, sign = base.translate((dx, dy, 0)), sign.translate((dx, dy, 0))
        base_all = base if base_all is None else base_all.union(base)
        sign_all = sign if sign_all is None else sign_all.union(sign)
    return base_all, sign_all


def _write_3mf():
    """``write_3mf`` des Tastenfeld-Modells (ein Objekt, zwei Teile) wiederverwenden."""
    import importlib.util
    import sys

    path = Path(__file__).resolve().parents[2] / "keypad" / "cad" / "tastenfeld.py"
    spec = importlib.util.spec_from_file_location("_tastenfeld_cad", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module      # nötig für @dataclass
    spec.loader.exec_module(module)
    return module.write_3mf


def to_print(part: cq.Workplane) -> cq.Workplane:
    """Um die X-Achse auf den Kopf drehen (Oberseite aufs Druckbett)."""
    flipped = part.rotate((0, 0, 0), (1, 0, 0), 180)
    bb = flipped.val().BoundingBox()
    return flipped.translate((-bb.xmin, -bb.ymin, -bb.zmin))


def parts(p: Params) -> dict[str, cq.Workplane]:
    return {"laborplatte": plate(p), "laborplatte_pruefschablone": test_template(p)}


def export_all(out: Path, p: Params | None = None) -> list[Path]:
    p = p or Params()
    out = Path(out)
    written: list[Path] = []
    for sub in ("step", "stl"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for name, part in parts(p).items():
        step, stl = out / "step" / f"{name}.step", out / "stl" / f"{name}.stl"
        cq.exporters.export(part, str(step))
        cq.exporters.export(to_print(part), str(stl), tolerance=0.05, angularTolerance=0.2)
        written += [step, stl]
    # Plättchen: liegen schon flach, Oberseite oben
    base_all, sign_all = number_labels_sheet()
    for part, name in ((base_all, "basis"), (sign_all, "ziffer")):
        stl = out / "stl" / f"plaettchen_1_12_{name}.stl"
        cq.exporters.export(part, str(stl), tolerance=0.02, angularTolerance=0.1)
        written.append(stl)
    (out / "3mf").mkdir(parents=True, exist_ok=True)
    written.append(_write_3mf()(out / "3mf" / "plaettchen_1_12.3mf", "plaettchen_1_12",
                                [("basis", base_all, "#1A1A1A"), ("ziffer", sign_all, "#FFFFFF")]))
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    for path in export_all(Path(args.out)):
        print(path)


if __name__ == "__main__":
    main()
