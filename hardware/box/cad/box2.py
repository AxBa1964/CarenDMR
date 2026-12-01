"""CarenDMR-Box, Neuentwurf (ab 0.2.1.108) – Pi 4B in der hinteren linken Ecke.

Alle Anschlüsse des Pi sind von außen erreichbar:
Rückwand USB-C, 2 × Micro-HDMI, A/V; linke Wand 4 × USB und Ethernet.

Dieser Schritt erzeugt nur die **Prüfschablone**: Bodenstück mit den vier
Pi-Säulen und einem Stück linker Wand und Rückwand mit den Anschlussöffnungen.
Damit wird vor dem großen Druck geprüft, ob Pi, Öffnungen und Stecker passen.

    python box2.py            → out/stl/box2_pruefschablone.stl (+ STEP)

Koordinaten der Schablone: X nach rechts (0 = Außenfläche linke Wand),
Y nach hinten (0 = Vorderkante der Schablone), Z nach oben (0 = Unterseite).

Pi-Maße aus der offiziellen Maßzeichnung (raspberry-pi-4-mechanical-drawing.pdf):
Platine 85 × 56, Löcher 3,5 vom Rand, 58 × 49, Ø2,7; USB-C bei 3,5 + 7,7,
HDMI0 + 14,8, HDMI1 + 13,5; USB bei 9 und 27, Ethernet bei 45,75 (von der
USB-C-Kante); Bauhöhen USB 16,0, Ethernet 13,5, USB-C 3,2, HDMI 3,0, A/V 6,0.
Gemessen (Nutzer): USB/Ethernet stehen 3 mm über die Platinenkante,
USB-C-Steckerhülle 12 × 6.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq


def _box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


@dataclass(frozen=True)
class Box2Params:
    # Pi 4B, Zeichnungskoordinaten: lx 0 = SD-Kante … 85 = USB-Kante,
    # ly 0 = USB-C/HDMI-Kante … 56 = GPIO-Kante
    pi_w: float = 85.0
    pi_d: float = 56.0
    pi_t: float = 1.4
    pi_holes: tuple = ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5))
    usbc_lx: float = 11.2
    hdmi_lx: tuple = (26.0, 39.5)
    av_lx: float = 54.0              # aus der Zeichnung abgegriffen (ca.), Schablone prüft es
    usb_ly: tuple = (9.0, 27.0)
    eth_ly: float = 45.75
    usb_h: float = 16.0
    eth_h: float = 13.5
    usbc_h: float = 3.2
    hdmi_h: float = 3.0
    av_h: float = 6.0
    side_overhang: float = 3.0       # gemessen: USB/Ethernet über die Platinenkante
    # Wände an den Anschlüssen
    wall_thin: float = 2.0
    back_gap: float = 0.5            # Platinenkante ↔ Innenfläche Rückwand
    # Säulen
    floor_t: float = 2.0
    standoff_h: float = 5.0
    standoff_d: float = 7.0
    m25_insert_d: float = 3.6
    m25_insert_depth: float = 5.0
    # Öffnungen (Spiel für Buchsen bzw. Steckerhüllen)
    usb_open_w: float = 17.0         # je USB-Doppelbuchse; beide in einer Öffnung
    eth_open_w: float = 17.0
    side_open_extra_top: float = 1.5  # Luft oben zum schrägen Einsetzen
    usbc_open: tuple = (13.2, 7.2)   # Steckerhülle 12 × 6 + 0,6 je Seite
    hdmi_open: tuple = (12.5, 8.0)   # je Buchse, beide in einer Öffnung
    av_open_d: float = 10.0
    # Schablone
    front_margin: float = 6.0
    right_margin: float = 6.0
    wall_h: float = 30.0

    # ---- Lage: Pi um 180° gedreht (echte Drehung, keine Spiegelung)
    @property
    def x0(self) -> float:
        """Platinenkante an der USB-Seite (links)."""
        return self.side_overhang       # Buchsen schließen bündig mit der Außenfläche ab

    @property
    def y_front(self) -> float:
        """Platinenkante an der GPIO-Seite (vorne)."""
        return self.front_margin

    @property
    def outer_w(self) -> float:
        return self.x0 + self.pi_w + self.right_margin

    @property
    def outer_d(self) -> float:
        return self.y_front + self.pi_d + self.back_gap + self.wall_thin

    @property
    def board_z(self) -> float:
        """Unterseite der Platine."""
        return self.floor_t + self.standoff_h

    @property
    def top_z(self) -> float:
        """Oberseite der Platine (dort sitzen die Buchsen)."""
        return self.board_z + self.pi_t

    def to_world(self, lx: float, ly: float) -> tuple[float, float]:
        """Zeichnung → Schablone, Drehung um 180°: beide Achsen umgekehrt."""
        return self.x0 + (self.pi_w - lx), self.y_front + (self.pi_d - ly)


def connectors(b: Box2Params) -> dict[str, cq.Workplane]:
    """Vereinfachte Buchsenkörper (für die Kollisionsprüfung im Test).

    Breiten sind übliche Werte, nicht aus der Zeichnung – genau das prüft die Schablone.
    """
    t = b.top_z
    out = {}
    for i, ly in enumerate(b.usb_ly):
        _, y = b.to_world(b.pi_w, ly)
        out[f"usb{i}"] = _box(b.x0 - b.side_overhang, b.x0 + 17.0, y - 7.3, y + 7.3, t, t + b.usb_h)
    _, y = b.to_world(b.pi_w, b.eth_ly)
    out["eth"] = _box(b.x0 - b.side_overhang, b.x0 + 21.0, y - 8.0, y + 8.0, t, t + b.eth_h)
    yb = b.y_front + b.pi_d
    for name, lx, w, h in (("usbc", b.usbc_lx, 9.0, b.usbc_h), ("hdmi0", b.hdmi_lx[0], 7.5, b.hdmi_h),
                           ("hdmi1", b.hdmi_lx[1], 7.5, b.hdmi_h), ("av", b.av_lx, 7.0, b.av_h)):
        x, _ = b.to_world(lx, 0)
        out[name] = _box(x - w / 2, x + w / 2, yb - 8.0, yb, t, t + h)
    return out


def pi_mount(body: cq.Workplane, b: Box2Params, dy: float = 0.0) -> cq.Workplane:
    """Säulen und Anschlussöffnungen für den Pi in ``body`` einarbeiten.

    ``dy`` verschiebt alles in Y (Schablone: 0; Gehäuse: Außenfläche Rückwand −
    ``outer_d``). Die Wände selbst muss ``body`` schon enthalten.
    """
    d = b.outer_d + dy

    def tw(lx: float, ly: float) -> tuple[float, float]:
        x, y = b.to_world(lx, ly)
        return x, y + dy

    for lx, ly in b.pi_holes:
        x, y = tw(lx, ly)
        body = body.union(cq.Workplane("XY").circle(b.standoff_d / 2).extrude(b.standoff_h)
                          .translate((x, y, b.floor_t)))
        body = body.cut(cq.Workplane("XY").circle(b.m25_insert_d / 2).extrude(b.m25_insert_depth + 1)
                        .translate((x, y, b.board_z - b.m25_insert_depth)))
    t = b.top_z
    # linke Wand: Ethernet einzeln, beide USB-Doppelbuchsen zusammen
    _, ye = tw(b.pi_w, b.eth_ly)
    body = body.cut(_box(-1, b.wall_thin + 1, ye - b.eth_open_w / 2, ye + b.eth_open_w / 2,
                         t - 0.5, t + b.eth_h + b.side_open_extra_top))
    _, ya = tw(b.pi_w, b.usb_ly[1])
    _, yb_ = tw(b.pi_w, b.usb_ly[0])
    body = body.cut(_box(-1, b.wall_thin + 1, ya - b.usb_open_w / 2, yb_ + b.usb_open_w / 2,
                         t - 0.5, t + b.usb_h + b.side_open_extra_top))

    # Rückwand: USB-C, beide HDMI zusammen, A/V rund
    def back_cut(x0, x1, z0, z1):
        return _box(x0, x1, d - b.wall_thin - 1, d + 1, z0, z1)
    x, _ = tw(b.usbc_lx, 0)
    ow, oh = b.usbc_open
    zc = t + b.usbc_h / 2
    body = body.cut(back_cut(x - ow / 2, x + ow / 2, zc - oh / 2, zc + oh / 2))
    xa, _ = tw(b.hdmi_lx[1], 0)
    xb, _ = tw(b.hdmi_lx[0], 0)
    hw, hh = b.hdmi_open
    zc = t + b.hdmi_h / 2
    body = body.cut(back_cut(xa - hw / 2, xb + hw / 2, zc - hh / 2, zc + hh / 2))
    x, _ = tw(b.av_lx, 0)
    body = body.cut(cq.Workplane("XZ", origin=(x, d + 1, t + b.av_h / 2)).circle(b.av_open_d / 2)
                    .extrude(b.wall_thin + 2))
    return body


def template(b: Box2Params) -> cq.Workplane:
    w, d = b.outer_w, b.outer_d
    body = _box(0, w, 0, d, 0, b.floor_t)
    body = body.union(_box(0, b.wall_thin, 0, d, 0, b.wall_h))                # linke Wand
    body = body.union(_box(0, w, d - b.wall_thin, d, 0, b.wall_h))            # Rückwand
    body = pi_mount(body, b)
    # Beschriftungshilfe: Kerbe vorne rechts = „vorne“
    body = body.cut(_box(w - 6, w - 2, -1, 1.5, -1, b.floor_t + 1))
    return body


def export(out: Path, b: Box2Params | None = None) -> list[Path]:
    b = b or Box2Params()
    out = Path(out)
    (out / "stl").mkdir(parents=True, exist_ok=True)
    (out / "step").mkdir(parents=True, exist_ok=True)
    part = template(b)
    stl = out / "stl" / "box2_pruefschablone.stl"
    step = out / "step" / "box2_pruefschablone.step"
    cq.exporters.export(part, str(stl), tolerance=0.05, angularTolerance=0.2)
    cq.exporters.export(part, str(step))
    return [stl, step]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    args = parser.parse_args()
    for path in export(Path(args.out)):
        print(path)


if __name__ == "__main__":
    main()
