"""0.2.1.109: Box-Neuentwurf – Unterteil und Deckel (Pi hinten links)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "box" / "cad"


def test_files_and_views_exist():
    for name in ("box2_unterteil", "box2_deckel"):
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file()
        assert (CAD / "out" / "step" / f"{name}.step").is_file()
    assert (CAD / "out" / "step" / "box2_baugruppe.step").is_file()
    assert len(list((CAD / "ansichten").glob("*.png"))) >= 5


@pytest.fixture(scope="module")
def g():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("box2_gehaeuse", CAD / "box2_gehaeuse.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["box2_gehaeuse"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(g):
    L = g.Layout()
    return L, g.housing(L), g.lid(L), g.placeholders(L)


def _vol(shape):
    return shape.val().Volume() if shape.vals() else 0.0


def test_parts_valid_and_size(built):
    L, housing, lid, _ = built
    for part in (housing, lid):
        assert part.val().isValid()
        assert len(part.solids().vals()) == 1
    bbox = housing.val().BoundingBox()
    assert bbox.xlen == pytest.approx(145.0, abs=0.01)
    assert bbox.zlen == pytest.approx(45.0, abs=0.01)
    assert bbox.ylen < 215                                       # kleiner als der alte Entwurf (221)


def test_front_part_and_template_reused(g):
    L = g.Layout()
    ref = g.tf.Params()
    assert (L.kp.width, L.kp.h_front, L.kp.angle, L.kp.plate_len) == (ref.width, ref.h_front, ref.angle, ref.plate_len)
    t = g.box2.Box2Params()
    assert L.pi.pi_holes == t.pi_holes and L.pi.x0 == t.x0      # wie die geprüfte Schablone


def test_nothing_collides(built):
    L, housing, lid, ph = built
    lid_in_place = lid.translate((0, 0, L.lid_z))
    assert _vol(housing.intersect(lid_in_place)) < 1e-6
    for name, part in ph.items():
        assert _vol(housing.intersect(part)) < 1e-3, name
        assert _vol(lid_in_place.intersect(part)) < 1e-3, name


def test_pi_slides_in_from_front(g, built):
    """Pi (mit Lüfter 23 + Unterseite) auf dem Boden von vorne bis an die Endlage schieben."""
    L, housing, _, _ = built
    pi = L.pi
    path = g._box(15, 15 + pi.pi_w + pi.side_overhang, 8, L.pi_front, pi.floor_t + 0.1, pi.floor_t + 24.5)
    assert _vol(housing.intersect(path)) < 1e-6


def test_walls_3mm_and_vents_through(g, built):
    L, housing, _, _ = built
    h = L.h
    z = h.base + 6 + h.vent_h / 2
    y = L.pod_in_y0 + 18
    assert _vol(housing.intersect(g._box(L.width - h.wall - 0.5, L.width + 0.5, y - 0.5, y + 0.5, z - 0.5, z + 0.5))) < 1e-6
    # Seitenwand des Podests 3 mm (Prüfpunkt oberhalb der Schlitze, unterhalb der Leiste)
    probe = g._box(L.width - h.wall + 0.1, L.width - 0.1, y - 0.5, y + 0.5, 30, 31)
    assert _vol(housing.intersect(probe)) == pytest.approx(probe.val().Volume(), rel=1e-3)
    inside = g._box(L.width - h.wall - 1.0, L.width - h.wall - 0.1, y - 0.5, y + 0.5, 30, 31)
    assert _vol(housing.intersect(inside)) < 1e-6


def test_gooseneck_clear_of_ledge_and_pi(g, built):
    L, _, _, _ = built
    h = L.h
    _, gy = L.goose_xy()
    assert gy - h.goose_boss_d / 2 >= L.pod_in_y0 + h.ledge + 1.0
    assert gy + 9.8 + 3.0 <= L.pi_front                           # M10-Mutter unten vor der GPIO-Leiste


def _islands(cq, solid, step=0.4, z_from=2.0):
    """Schichtweise: Querschnittsflächen ohne Material in der Schicht darunter."""
    prev, z, found = None, 0.2, []
    while z < 45:
        faces = cq.Workplane("XY").add(solid).section(z).faces().vals()
        if prev is not None and z > z_from:
            for f in faces:
                if not any(f.intersect(p.translate(cq.Vector(0, 0, step))).Area() > 1e-3 for p in prev):
                    found.append(round(z, 1))
        prev, z = faces, z + step
    return found


def test_no_floating_regions(built):
    """0.2.1.110: Bambu Studio meldete schwebende Regionen (Spitzen der Deckelhalter)."""
    cq = pytest.importorskip("cadquery")
    _, housing, _, _ = built
    assert _islands(cq, housing.val()) == []


def test_gooseneck_nut_recessed(g, built):
    """0.2.1.111: Gewinde 20 mm, Anschlag oben – Mutter SW 14 × 5 in Tasche, 3 mm Deckel darüber."""
    import math
    cq = pytest.importorskip("cadquery")
    L, _, lid, _ = built
    h = L.h
    gx, gy = L.goose_xy()
    nut = (cq.Workplane("XY").polygon(6, h.nut_sw / math.cos(math.radians(30))).extrude(h.nut_h)
           .translate((gx, gy, -h.goose_boss_h)))
    assert _vol(lid.intersect(nut)) < 1e-6
    above = h.lid_t + h.goose_boss_h - h.nut_h - h.nut_depth_extra
    assert above == pytest.approx(3.0)
    assert above + h.nut_h <= 10.0          # nutzbares Gewinde unter dem Anschlag
    # Tasche verdreht sich nicht: 14 + Spiel < Eckmaß der Mutter
    assert h.nut_sw + h.nut_clear < h.nut_sw / math.cos(math.radians(30))
