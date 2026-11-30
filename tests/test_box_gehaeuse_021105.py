"""0.2.1.105: Box-Gehäuse für den Raspberry Pi 4B."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "box" / "cad"
PARTS = ("box_unterteil", "box_deckel", "box_kabelklemme")


def test_files_exported():
    for name in PARTS:
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file(), name
        assert (CAD / "out" / "step" / f"{name}.step").is_file(), name
    assert (CAD / "out" / "step" / "box_baugruppe.step").is_file()


def test_measured_values_in_source():
    source = (CAD / "box_gehaeuse.py").read_text(encoding="utf-8")
    for needle in ("pi_height: float = 23.0", "plug_w: float = 12.0", "plug_t: float = 6.0",
                   "cable_d: float = 4.0", "card_l: float = 80.0", "card_w: float = 26.6",
                   "card_h: float = 12.5", "(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)"):
        assert needle in source, needle


@pytest.fixture(scope="module")
def box():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("box_gehaeuse", CAD / "box_gehaeuse.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["box_gehaeuse"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(box):
    return box.parts(box.BoxParams())


def _volume(shape):
    return shape.val().Volume() if shape.vals() else 0.0


def test_parts_are_single_valid_solids(built):
    for name in PARTS:
        assert built[name].val().isValid(), name
        assert len(built[name].solids().vals()) == 1, name


def test_front_part_unchanged(box):
    b = box.BoxParams()
    p, ref = b.keypad(), box.tf.Params()
    for attr in ("width", "h_front", "angle", "plate_len", "plate_t", "h_pod"):
        assert getattr(p, attr) == getattr(ref, attr)
    assert p.pod_depth == pytest.approx(105.0)


def test_housing_fits_printer(built):
    bbox = built["box_unterteil"].val().BoundingBox()
    assert bbox.xlen == pytest.approx(145.0, abs=0.01)
    assert bbox.ylen < 256 and bbox.zlen == pytest.approx(52.0, abs=0.01)


def test_pi_has_room(box, built):
    b = box.BoxParams()
    p = b.keypad()
    x0, y_back, z0 = b.pi_origin(p)
    pi = box._box(x0, x0 + b.pi_w, y_back - b.pi_d, y_back, z0, z0 + b.pi_height)
    assert _volume(built["box_unterteil"].intersect(pi)) < 1e-6
    lid = built["box_deckel"].translate((0, 0, p.h_pod - p.lid_t))
    assert _volume(lid.intersect(pi)) < 1e-6
    assert (p.h_pod - p.lid_t) - (z0 + b.pi_height) >= 10.0       # Luft über dem Lüfter
    _, _, py0, py1 = p.pod_inner()
    assert y_back - b.pi_d - py0 >= b.gap_gpio - 0.01
    assert py1 - y_back >= 28.0                                   # gerader USB-C-Stecker


def test_usbc_plug_passes_back_wall(box, built):
    b = box.BoxParams()
    p = b.keypad()
    x, z = b.usbc_center(p)
    plug = box._box(x - b.plug_w / 2, x + b.plug_w / 2, p.depth - 20, p.depth + 5,
                    z - b.plug_t / 2, z + b.plug_t / 2)
    assert _volume(built["box_unterteil"].intersect(plug)) < 1e-6
    assert b.clamp_hole < b.cable_d < b.plug_t                    # Klemme hält das Kabel


def test_soundcard_clamped_below_key_plate(box, built):
    b = box.BoxParams()
    p = b.keypad()
    card = box._box(p.width / 2 - b.card_l / 2, p.width / 2 + b.card_l / 2,
                    b.card_y - b.card_w / 2, b.card_y + b.card_w / 2, p.base, p.base + b.card_h)
    assert _volume(built["box_unterteil"].intersect(card)) < 1e-6
    # Rastnasen liegen über der Karte
    lips = box._box(p.width / 2 - 10, p.width / 2 + 10, b.card_y - b.card_w / 2, b.card_y + b.card_w / 2,
                    p.base + b.card_h, p.base + b.card_h + 1.6)
    assert _volume(built["box_unterteil"].intersect(lips)) > 1.0
    # unter der Tastenplatte bleibt Platz für die Schalter (mind. 10 mm)
    y = b.card_y - b.card_w / 2 - b.cradle_wall
    assert p.top_z(y) - p.plate_t / p.cos - (p.base + b.card_h + 1.6) >= 10.0


def test_lid_has_gooseneck_and_six_screws(box, built):
    b = box.BoxParams()
    p = b.keypad()
    assert len(b.lid_screws(p)) == 6
    bbox = built["box_deckel"].val().BoundingBox()
    assert bbox.zlen == pytest.approx(p.lid_t + b.goose_boss_h, abs=0.01)
    gx, gy = b.goose_xy(p)
    probe = box._box(gx - 3.5, gx + 3.5, gy - 3.5, gy + 3.5, -10, 10)
    assert _volume(built["box_deckel"].intersect(probe)) < 1e-6   # Loch für M10


def test_key_plate_and_bezel_reused_from_keypad(box, built):
    assert "tastenplatte" not in built and "blende" not in built
    assert not (CAD / "out" / "stl" / "tastenplatte.stl").exists()
    b = box.BoxParams()
    p, ref = b.keypad(), box.tf.Params()
    assert p.plate_screws() == ref.plate_screws()
    assert p.plate_w == ref.plate_w and p.plate_len == ref.plate_len


def test_vents_go_through_the_wall(box, built):
    """0.2.1.106: Schlitze waren innen durch 2 mm Wand verschlossen."""
    b = box.BoxParams()
    p = b.keypad()
    _, _, py0, _ = p.pod_inner()
    z = p.base + 8 + b.vent_h / 2
    y = py0 + 30
    probe = box._box(-1, p.wall + p.rim + 2, y - 0.5, y + 0.5, z - 0.5, z + 0.5)
    hit = built["box_unterteil"].intersect(probe)
    assert not hit.vals() or hit.val().Volume() < 1e-6
    x = 60
    probe = box._box(x - 0.5, x + 0.5, p.depth - p.wall - p.rim - 2, p.depth + 1, z - 0.5, z + 0.5)
    hit = built["box_unterteil"].intersect(probe)
    assert not hit.vals() or hit.val().Volume() < 1e-6


def test_lid_closes_on_housing(box, built):
    """0.2.1.107: Die Schwanenhals-Verstärkung stieß an die Auflagekante."""
    b = box.BoxParams()
    p = b.keypad()
    lid = built["box_deckel"].translate((0, 0, p.h_pod - p.lid_t))
    hit = built["box_unterteil"].intersect(lid)
    assert not hit.vals() or hit.val().Volume() < 1e-6
    _, _, y0, _ = p.pod_inner()
    _, gy = b.goose_xy(p)
    assert gy - b.goose_boss_d / 2 >= y0 + p.rim + 1.0
