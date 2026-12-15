"""DigiFunk-Frontblende – Prüfschablonen (CadQuery).

Vor der großen Frontblende werden alle Sitze an kleinen, dünnen Teilen
geprüft (Maße vom Nutzer am 07.12.2026 gemessen, siehe
``docs/digifunk/DIGIFUNK_KONZEPT.md``, Abschnitt „Gehäuse-Entwurf 2“):

* ``schablone_display``  – Rahmen für das Elecrow 7" Display-C: Sichtausschnitt,
  Anschläge für das Glas, 4 Säulen für die Laschen.
* ``schablone_teile``    – Lautsprecher mit Lochgitter, RJ45-Buchse mit Auflage,
  2 Gateron-Öffnungen mit Domen, Drehgeber, LED, Klinke und Ein/Aus-Taster.
* ``tastentraeger``      – Platte für 2 Gateron-Schalter, wird an die Dome geschraubt.
* ``kappe_plus`` / ``kappe_m`` – bündige Kappen mit weißem Zeichen (zweifarbig).

    python frontblende_pruefschablone.py            → Dateien in ./out
    python frontblende_pruefschablone.py --out DIR

Alle Maße in mm. Koordinaten in **Einbaulage**: X = Breite (von vorn gesehen
links → rechts), Y = Tiefe (Y = 0 ist die Sichtseite der Blende, + nach hinten
ins Gehäuse), Z = Höhe (oben). Wer vor dem Gerät sitzt, schaut in +Y.

Die STL-Dateien liegen in **Drucklage**: Sichtseite auf dem Druckbett, alles
andere wächst nach oben. Gedreht wird um die X-Achse (echte Drehung, keine
Spiegelung). Von oben im Slicer sieht man also die Rückseite; die
eingeprägten Hinweise stehen dort lesbar.
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq


@dataclass(frozen=True)
class Params:
    front_t: float = 3.0              # Stärke der Blende

    # --- Display Elecrow 7" Display-C (gemessen 07.12.2026)
    glass_w: float = 165.0
    glass_h: float = 100.0
    glass_and_pcb_t: float = 9.0      # Glas + Platine
    pcb_t: float = 2.8
    border_left: float = 4.0          # schwarzer Rand auf dem Glas, von vorn gesehen
    border_right: float = 7.0
    border_top: float = 4.0
    border_bottom: float = 9.0
    window_clear: float = 1.0         # Ausschnitt je Seite größer als der Sichtbereich
    lug_pitch_x: float = 156.6        # Laschenlöcher Mitte–Mitte (153,8 innen + 2,8)
    lug_pitch_z: float = 115.0        # Laschenlöcher Mitte–Mitte (117,8 außen − 2,8)
    lug_hole: float = 2.8
    pillar_d: float = 6.0
    pillar_hole: float = 2.2          # M2,5 selbstschneidend in PETG
    glass_clear: float = 0.5          # Spiel je Seite um das Glas
    stop_t: float = 2.0               # Anschläge um das Glas
    stop_h: float = 4.0
    stop_len: float = 30.0
    frame: float = 8.0                # Rand der Display-Schablone außerhalb der Säulen

    # --- Lautsprecher (gemessen 07.12.2026)
    spk_w: float = 69.5
    spk_h: float = 31.0
    spk_flange_t: float = 2.5
    spk_hole_pitch_x: float = 58.5    # 62,3 außen − 3,8
    spk_hole_pitch_z: float = 24.0    # 27,8 außen − 3,8
    spk_oval_w: float = 39.0
    spk_oval_h: float = 27.0
    spk_pad_t: float = 7.5            # Blende am Lautsprecher gesamt (3 + Polster)
    spk_clear: float = 0.2
    spk_screw_hole: float = 2.6       # M3 selbstschneidend
    grille_hole: float = 2.0
    grille_pitch: float = 3.2

    # --- RJ45-Platine (gemessen 07.12.2026)
    rj_pcb_w: float = 34.2
    rj_pcb_d: float = 27.0
    rj_pcb_t: float = 1.5
    rj_jack_w: float = 16.0
    rj_jack_h: float = 13.0
    rj_hole_pitch_x: float = 28.0     # 31 außen − 3
    rj_hole_y: tuple = (5.0, 16.0)    # Lochmitten hinter der Platinen-Vorderkante
    rj_clear: float = 0.3
    rj_rail_h: float = 7.0
    rj_rail_len: float = 20.0         # endet vor der Stiftleiste hinten
    rj_screw_hole: float = 2.2        # M2,5

    # --- Gateron (Werte der Labor-Tastenplatte) und bündige Kappe
    sw_cut: float = 14.0
    sw_pocket: float = 15.5
    sw_seat_t: float = 1.5
    carrier_t: float = 3.0
    sw_pitch: float = 19.5
    cap_bottom_above_plate: float = 5.0   # gemessen am Tastenfeld (Kappe 7 hoch)
    cap_shell_h: float = 7.0
    cap_gap: float = 0.3              # Kappenschulter ↔ Blendenrückseite in Ruhe
    cap_top: float = 14.4             # Kappenkopf, der in der Öffnung steckt
    cap_clear: float = 0.4
    cap_corner: float = 1.0
    sym_depth: float = 0.8            # weißes Zeichen, bündig eingelassen
    boss_d: float = 6.0
    boss_hole: float = 2.2            # M2,5 × 8
    carrier_hole: float = 2.8

    # --- Drehgeber, LED, Klinke, Taster
    enc_hole: float = 7.5
    enc_pocket: float = 20.0
    enc_seat_t: float = 1.5
    led_hole: float = 5.2
    jack_hole: float = 7.0
    jack_cb: float = 14.0             # Senkung hinten für die Mutter (Variante 2 mm)
    btn_hole: float = 12.0
    btn_cb: float = 20.0
    thin_t: float = 2.0

    # --- Hinweise auf der Rückseite
    text_h: float = 5.0
    text_depth: float = 0.6

    # Lage der Teile auf ``schablone_teile`` (Mitte X, Mitte Z)
    teile_w: float = 270.0
    teile_h: float = 74.0
    spk_xz: tuple = (45.0, 40.0)
    rj_x: float = 105.0
    rj_pcb_top_z: float = 20.3        # Oberseite RJ45-Platine = Unterkante Buchse
    sw_xz: tuple = (150.0, 40.0)
    enc_xz: tuple = (195.0, 52.0)
    led_xz: tuple = (195.0, 24.0)
    jack_xz: tuple = ((222.0, 52.0), (222.0, 24.0))   # 3 mm, 2 mm
    btn_xz: tuple = ((250.0, 52.0), (250.0, 24.0))    # 3 mm, 2 mm

    # ---------------------------------------------------------- abgeleitet
    @property
    def lug_front_y(self) -> float:
        """Vorderseite der Laschen = Blendenrückseite + Glas/LCD vor der Platine."""
        return self.front_t + self.glass_and_pcb_t - self.pcb_t

    @property
    def window(self) -> tuple[float, float, float, float]:
        """Sichtausschnitt (x0, x1, z0, z1), Glasmitte = (0, 0)."""
        gw, gh, c = self.glass_w / 2, self.glass_h / 2, self.window_clear
        return (-gw + self.border_left - c, gw - self.border_right + c,
                -gh + self.border_bottom - c, gh - self.border_top + c)

    @property
    def sw_y_plate(self) -> float:
        """Vorderseite des Tastenträgers (dort sitzen die Schalter)."""
        return self.front_t + self.cap_gap + self.cap_shell_h + self.cap_bottom_above_plate

    @property
    def cap_prism_h(self) -> float:
        return self.front_t + self.cap_gap

    def sw_centres(self) -> list[tuple[float, float]]:
        x, z = self.sw_xz
        return [(x - self.sw_pitch / 2, z), (x + self.sw_pitch / 2, z)]

    def boss_xz(self) -> list[tuple[float, float]]:
        x, z = self.sw_xz
        return [(x + dx, z + dz) for dx in (-24.0, 24.0) for dz in (-12.0, 12.0)]


# ---------------------------------------------------------------- Grundkörper

def _box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def _ycyl(x: float, z: float, d: float, y0: float, y1: float) -> cq.Workplane:
    """Zylinder entlang Y (von vorn nach hinten)."""
    return cq.Workplane("XZ").circle(d / 2).extrude(-(y1 - y0)).translate((x, y0, z))


def _zcyl(x: float, y: float, d: float, z0: float, z1: float) -> cq.Workplane:
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


def _yrect(x: float, z: float, w: float, h: float, y0: float, y1: float, r: float = 0.0) -> cq.Workplane:
    wp = cq.Workplane("XZ").rect(w, h).extrude(-(y1 - y0))
    if r > 0:
        wp = wp.edges("|Y").fillet(r)
    return wp.translate((x, y0, z))


def _back_text(s: str, x: float, z: float, y_back: float, p: Params) -> cq.Workplane:
    """Eingeprägter Hinweis auf einer Rückseite (Fläche bei ``y_back``), von hinten lesbar."""
    plane = cq.Plane(origin=(x, y_back - p.text_depth, z), xDir=(-1, 0, 0), normal=(0, 1, 0))
    return cq.Workplane(plane).text(s, p.text_h, p.text_depth + 0.5, combine=False,
                                    halign="center", valign="center", kind="bold")


# ---------------------------------------------------------------- Display

def display_template(p: Params) -> cq.Workplane:
    """Rahmen mit Sichtausschnitt, Glas-Anschlägen und 4 Säulen; Glasmitte bei X = Z = 0."""
    hx = p.lug_pitch_x / 2 + p.pillar_d / 2 + p.frame
    hz = p.lug_pitch_z / 2 + p.pillar_d / 2 + p.frame
    body = _box(-hx, hx, 0, p.front_t, -hz, hz)
    x0, x1, z0, z1 = p.window
    body = body.cut(_box(x0, x1, -1, p.front_t + 1, z0, z1))
    # Anschläge: je Seite ein Stück in der Mitte (Ecken frei für Flachband und Toleranzen)
    gx, gz = p.glass_w / 2 + p.glass_clear, p.glass_h / 2 + p.glass_clear
    t, h, ln = p.stop_t, p.stop_h, p.stop_len
    y0, y1 = p.front_t, p.front_t + h
    for sx in (-1, 1):
        a, b = sorted((sx * gx, sx * (gx + t)))
        body = body.union(_box(a, b, y0, y1, -ln / 2, ln / 2))
    for sz in (-1, 1):
        a, b = sorted((sz * gz, sz * (gz + t)))
        body = body.union(_box(-ln / 2, ln / 2, y0, y1, a, b))
    # Säulen für die Laschen, Schraube von hinten durch die Lasche
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * p.lug_pitch_x / 2, sz * p.lug_pitch_z / 2
            body = body.union(_ycyl(x, z, p.pillar_d, p.front_t - 0.01, p.lug_front_y))
            body = body.cut(_ycyl(x, z, p.pillar_hole, p.lug_front_y - 5.5, p.lug_front_y + 1))
    # Hinweise hinten (von hinten gesehen ist rechts links!)
    body = body.cut(_back_text("OBEN", 0, hz - 4.5, p.front_t, p))
    body = body.cut(_back_text("HDMI", hx - 5, 35.0, p.front_t, p).rotate((hx - 5, 0, 35.0), (hx - 5, 1, 35.0), 90))
    return body


# ---------------------------------------------------------------- Teile

def _speaker(body: cq.Workplane, p: Params) -> cq.Workplane:
    x, z = p.spk_xz
    pw, ph = p.spk_w + 2 * p.spk_clear, p.spk_h + 2 * p.spk_clear
    body = body.union(_yrect(x, z, pw + 6, ph + 6, p.front_t - 0.01, p.spk_pad_t))
    flange_y = p.spk_pad_t - p.spk_flange_t
    body = body.cut(_yrect(x, z, pw, ph, flange_y, p.spk_pad_t + 1))
    # Schraublöcher M3 von hinten, vorne bleiben 0,6 stehen
    for dx in (-p.spk_hole_pitch_x / 2, p.spk_hole_pitch_x / 2):
        for dz in (-p.spk_hole_pitch_z / 2, p.spk_hole_pitch_z / 2):
            body = body.cut(_ycyl(x + dx, z + dz, p.spk_screw_hole, 0.6, flange_y + 0.1))
    # Lochgitter im Oval (Wabenraster)
    a, b = p.spk_oval_w / 2 - p.grille_hole / 2 - 0.5, p.spk_oval_h / 2 - p.grille_hole / 2 - 0.5
    row_h = p.grille_pitch * math.sqrt(3) / 2
    holes = None
    for j in range(-10, 11):
        dz = j * row_h
        off = p.grille_pitch / 2 if j % 2 else 0.0
        for i in range(-15, 16):
            dx = i * p.grille_pitch + off
            if (dx / a) ** 2 + (dz / b) ** 2 <= 1.0:
                c = _ycyl(x + dx, z + dz, p.grille_hole, -1, flange_y + 0.1)
                holes = c if holes is None else holes.union(c)
    return body.cut(holes)


def _rj45(body: cq.Workplane, p: Params) -> cq.Workplane:
    x, top = p.rj_x, p.rj_pcb_top_z
    c = p.rj_clear
    body = body.cut(_box(x - p.rj_jack_w / 2 - c, x + p.rj_jack_w / 2 + c, -1, p.front_t + 1,
                         top - c, top + p.rj_jack_h + c))
    # zwei Auflagen unter den Lochreihen, Platinen-Vorderkante liegt an der Blendenrückseite
    bottom = top - p.rj_pcb_t
    y0, y1 = p.front_t - 0.01, p.front_t + p.rj_rail_len
    for sx in (-1, 1):
        a, b = sorted((x + sx * 12.0, x + sx * (p.rj_pcb_w / 2 + 0.4)))
        body = body.union(_box(a, b, y0, y1, bottom - p.rj_rail_h, bottom))
        for hy in p.rj_hole_y:
            body = body.cut(_zcyl(x + sx * p.rj_hole_pitch_x / 2, p.front_t + hy, p.rj_screw_hole,
                                  bottom - 6.5, bottom + 1))
    return body


def _switch_openings(body: cq.Workplane, p: Params) -> cq.Workplane:
    w = p.cap_top + 2 * p.cap_clear
    for x, z in p.sw_centres():
        body = body.cut(_yrect(x, z, w, w, -1, p.front_t + 1, r=p.cap_corner + p.cap_clear))
    for x, z in p.boss_xz():
        body = body.union(_ycyl(x, z, p.boss_d, p.front_t - 0.01, p.sw_y_plate))
        body = body.cut(_ycyl(x, z, p.boss_hole, p.sw_y_plate - 8.5, p.sw_y_plate + 1))
    return body


def parts_template(p: Params) -> cq.Workplane:
    body = _box(0, p.teile_w, 0, p.front_t, 0, p.teile_h)
    body = _speaker(body, p)
    body = _rj45(body, p)
    body = _switch_openings(body, p)
    # Drehgeber: Loch, hinten Tasche bis 1,5
    ex, ez = p.enc_xz
    k = p.enc_pocket / 2
    body = body.cut(_ycyl(ex, ez, p.enc_hole, -1, p.front_t + 1))
    body = body.cut(_box(ex - k, ex + k, p.enc_seat_t, p.front_t + 1, ez - k, ez + k))
    # LED
    lx, lz = p.led_xz
    body = body.cut(_ycyl(lx, lz, p.led_hole, -1, p.front_t + 1))
    # Klinke und Taster: oben volle 3 mm, unten hinten auf 2 mm gesenkt
    for (hole, cb), positions in (((p.jack_hole, p.jack_cb), p.jack_xz), ((p.btn_hole, p.btn_cb), p.btn_xz)):
        (x3, z3), (x2, z2) = positions
        body = body.cut(_ycyl(x3, z3, hole, -1, p.front_t + 1))
        body = body.cut(_ycyl(x2, z2, hole, -1, p.front_t + 1))
        body = body.cut(_ycyl(x2, z2, cb, p.thin_t, p.front_t + 1))
    # Hinweise hinten
    yb = p.front_t
    for s, x, z in (("3", 236.0, 52.0), ("2", 236.0, 24.0), ("LED", 195.0, 13.0),
                    ("RJ45", p.rj_x, 66.0), ("OBEN", 150.0, 66.0)):
        body = body.cut(_back_text(s, x, z, yb, p))
    return body


def switch_carrier(p: Params) -> cq.Workplane:
    """Träger für 2 Gateron; Vorderseite (Y = sw_y_plate) zur Blende, Tasche hinten."""
    x, z = p.sw_xz
    y0, y1 = p.sw_y_plate, p.sw_y_plate + p.carrier_t
    body = _box(x - 28, x + 28, y0, y1, z - 16, z + 16)
    c, k = p.sw_cut / 2, p.sw_pocket / 2
    for sx, sz in p.sw_centres():
        body = body.cut(_box(sx - c, sx + c, y0 - 1, y1 + 1, sz - c, sz + c))
        body = body.cut(_box(sx - k, sx + k, y0 + p.sw_seat_t, y1 + 1, sz - k, sz + k))
    for bx, bz in p.boss_xz():
        body = body.cut(_ycyl(bx, bz, p.carrier_hole, y0 - 1, y1 + 1))
    return body


# ---------------------------------------------------------------- Kappen

def _tastenfeld():
    path = Path(__file__).resolve().parents[2] / "keypad" / "cad" / "tastenfeld.py"
    spec = importlib.util.spec_from_file_location("_tastenfeld_cad", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module      # nötig für @dataclass
    spec.loader.exec_module(module)
    return module


def _symbol(kind: str, z0: float, depth: float) -> cq.Workplane:
    if kind == "plus":
        a = _box(-4.5, 4.5, -0.9, 0.9, z0, z0 + depth)
        return a.union(_box(-0.9, 0.9, -4.5, 4.5, z0, z0 + depth))
    sign = (cq.Workplane("XY").workplane(offset=z0)
            .text(kind, 8.0, depth, combine=False, halign="center", valign="center", kind="bold"))
    bb = sign.val().BoundingBox()
    return sign.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, 0))


def keycap(p: Params, kind: str) -> tuple[cq.Workplane, cq.Workplane]:
    """Bündige Kappe als (Körper schwarz, Zeichen weiß); Unterkante Z = 0, Kopf oben.

    Unten die Kappe des Tastenfelds (18 → 14,5, 7 hoch, MX-Kreuz), darauf ein
    gerader Kopf 14,4 × 14,4, der in der Öffnung der Blende steckt und in
    Ruhe bündig mit der Sichtseite abschließt.
    """
    tf = _tastenfeld()
    shell = tf._shell(18.0, 18.0, tf.CAP_TOP, tf.CAP_TOP, p.cap_shell_h)
    stem, cross = tf._stem(0, 0, p.cap_shell_h - 1.4)
    head = (cq.Workplane("XY").rect(p.cap_top, p.cap_top).extrude(p.cap_prism_h)
            .edges("|Z").fillet(p.cap_corner).translate((0, 0, p.cap_shell_h - 0.01)))
    body = shell.union(stem).union(head).cut(cross)
    top = p.cap_shell_h - 0.01 + p.cap_prism_h
    sign = _symbol(kind, top - p.sym_depth, p.sym_depth)
    return body.cut(sign), sign


def cap_in_place(p: Params, part: cq.Workplane, xz: tuple[float, float]) -> cq.Workplane:
    """Kappe (Kopf +Z) in Einbaulage: Kopf zeigt nach vorn (−Y), Kopfoberfläche bei Y = 0."""
    top = p.cap_shell_h - 0.01 + p.cap_prism_h
    turned = part.rotate((0, 0, 0), (1, 0, 0), 90)          # +Z → −Y
    return turned.translate((xz[0], top, xz[1]))


# ---------------------------------------------------------------- Ausgabe

def to_print(part: cq.Workplane) -> cq.Workplane:
    """Sichtseite (Y = 0) aufs Druckbett: Drehung um X um +90° (Y → Z), keine Spiegelung."""
    turned = part.rotate((0, 0, 0), (1, 0, 0), 90)
    bb = turned.val().BoundingBox()
    return turned.translate((-bb.xmin, -bb.ymin, -bb.zmin))


def cap_to_print(part: cq.Workplane, top: float) -> cq.Workplane:
    """Kappe auf den Kopf (Zeichen aufs Druckbett), Drehung um X um 180°."""
    return part.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, top))


def parts(p: Params) -> dict[str, cq.Workplane]:
    return {"schablone_display": display_template(p), "schablone_teile": parts_template(p),
            "tastentraeger": switch_carrier(p)}


def export_all(out: Path, p: Params | None = None) -> list[Path]:
    p = p or Params()
    out = Path(out)
    written: list[Path] = []
    for sub in ("step", "stl", "3mf"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for name, part in parts(p).items():
        step, stl = out / "step" / f"{name}.step", out / "stl" / f"{name}.stl"
        cq.exporters.export(part, str(step))
        cq.exporters.export(to_print(part), str(stl), tolerance=0.05, angularTolerance=0.2)
        written += [step, stl]
    write_3mf = _tastenfeld().write_3mf
    top = p.cap_shell_h - 0.01 + p.cap_prism_h
    for kind, name in (("plus", "kappe_plus"), ("M", "kappe_m")):
        body, sign = (cap_to_print(x, top) for x in keycap(p, kind))
        for part, suffix in ((body, "koerper"), (sign, "zeichen")):
            stl = out / "stl" / f"{name}_{suffix}.stl"
            cq.exporters.export(part, str(stl), tolerance=0.02, angularTolerance=0.1)
            written.append(stl)
        written.append(write_3mf(out / "3mf" / f"{name}.3mf", name,
                                 [("koerper", body, "#1A1A1A"), ("zeichen", sign, "#FFFFFF")]))
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    for path in export_all(Path(args.out)):
        print(path)


if __name__ == "__main__":
    main()
