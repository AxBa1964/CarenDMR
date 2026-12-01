"""0.2.1.108: Box-Neuentwurf – Prüfschablone, Pi 4B hinten links."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "box" / "cad"


def test_template_files_exported():
    assert (CAD / "out" / "stl" / "box2_pruefschablone.stl").is_file()
    assert (CAD / "out" / "step" / "box2_pruefschablone.step").is_file()


def test_official_and_measured_values_in_source():
    source = (CAD / "box2.py").read_text(encoding="utf-8")
    for needle in ("(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)", "side_overhang: float = 3.0",
                   "usbc_lx: float = 11.2", "eth_ly: float = 45.75", "usb_ly: tuple = (9.0, 27.0)"):
        assert needle in source, needle


@pytest.fixture(scope="module")
def box2():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("box2", CAD / "box2.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["box2"] = module
    spec.loader.exec_module(module)
    return module


def test_pi_is_rotated_not_mirrored(box2):
    """Fehler aus 0.2.1.105: Lochbild war gespiegelt. Jetzt echte Drehung (Determinante +1)."""
    b = box2.Box2Params()
    o = b.to_world(0, 0)
    ex = b.to_world(1, 0)
    ey = b.to_world(0, 1)
    ax = (ex[0] - o[0], ex[1] - o[1])
    ay = (ey[0] - o[0], ey[1] - o[1])
    assert ax[0] * ay[1] - ax[1] * ay[0] == pytest.approx(1.0)


def test_edges_point_where_wanted(box2):
    b = box2.Box2Params()
    usb_x, _ = b.to_world(b.pi_w, 28)          # USB/Ethernet-Kante
    sd_x, _ = b.to_world(0, 28)                # SD-Kante
    _, usbc_y = b.to_world(40, 0)              # USB-C/HDMI-Kante
    _, gpio_y = b.to_world(40, b.pi_d)         # GPIO-Kante
    assert usb_x < sd_x                        # USB links, SD rechts
    assert usbc_y > gpio_y                     # USB-C hinten, GPIO vorne
    assert usb_x == pytest.approx(b.side_overhang)            # Buchsen bündig mit der Außenwand
    assert b.outer_d - usbc_y == pytest.approx(b.wall_thin + b.back_gap)


def test_template_valid_and_small(box2):
    part = box2.template(box2.Box2Params())
    assert part.val().isValid()
    assert len(part.solids().vals()) == 1
    bbox = part.val().BoundingBox()
    assert bbox.xlen < 100 and bbox.ylen < 70 and bbox.zlen <= 30.01


def test_connectors_and_board_pass_freely(box2):
    b = box2.Box2Params()
    part = box2.template(b)
    bodies = dict(box2.connectors(b))
    bodies["platine"] = box2._box(b.x0, b.x0 + b.pi_w, b.y_front, b.y_front + b.pi_d, b.board_z, b.top_z)
    for name, body in bodies.items():
        hit = part.intersect(body)
        assert not hit.vals() or hit.val().Volume() < 1e-6, name
