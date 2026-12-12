"""0.2.1.333: DigiFunk – Aufstell-Rampe unter den Gehäusefüßen (vorn 65 hoch, 2 × drucken)."""
from __future__ import annotations

import importlib.util
import math
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "digifunk" / "cad"
SCRIPT = CAD / "rampe.py"
OUT = CAD / "out_gehaeuse"
BED = (340.0, 320.0, 340.0)        # Bambu Lab H2S


def test_source_matches_housing_feet():
    housing = (CAD / "gehaeuse.py").read_text(encoding="utf-8")
    source = SCRIPT.read_text(encoding="utf-8")
    feet = re.search(r"^FEET = (.+)$", housing, re.M).group(1)
    assert "(22.0, 50.0)" in feet and "(22.0, 180.0)" in feet
    assert "FOOT_Y = (50.0, 180.0)" in source
    assert "FOOT_D, FOOT_H = 16.0, 10.0" in source
    assert 'Fuß Ø 16 × 10' in housing
    assert "FRONT_H = 65.0" in source
    assert ".mirror(" not in source


def test_exported_files_present():
    assert (OUT / "stl" / "rampe.stl").is_file()
    assert (OUT / "step" / "rampe.step").is_file()
    assert (CAD / "vorschau_rampe.png").is_file()


@pytest.fixture(scope="module")
def model():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("digifunk_rampe", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["digifunk_rampe"] = module
    spec.loader.exec_module(module)
    return module


def test_ramp_shape(model):
    part = model.rampe()
    assert len(part.solids().vals()) == 1
    bb = part.val().BoundingBox()
    assert bb.zmin == pytest.approx(0.0, abs=1e-6)
    assert bb.zmax == pytest.approx(65.0, abs=1e-3)           # vorn 65
    assert bb.xlen == pytest.approx(model.WIDTH)
    # hinten fast auf dem Tisch, Neigung sinnvoll
    assert model.profile()[2][1] < 6.0
    assert 15.0 < math.degrees(model.ALPHA) < 30.0
    # nicht vollflächig
    full = bb.xlen * 0.5 * (model.profile()[1][1] + model.profile()[2][1]) * bb.ylen
    assert part.val().Volume() < 0.8 * full


def test_feet_sit_in_pockets(model):
    part = model.rampe()
    for s in model.FOOT_Y:
        y, z = model.foot_contact(s)
        # Fußmitte knapp über dem Taschenboden: frei
        n_up = (-math.sin(model.ALPHA), math.cos(model.ALPHA))
        free = (0.0, y + 0.5 * n_up[0], z + 0.5 * n_up[1])
        assert not part.val().isInside(model.cq.Vector(*free))
        # unter dem Taschenboden: Material
        below = (0.0, y - 1.0 * n_up[0], z - 1.0 * n_up[1])
        assert part.val().isInside(model.cq.Vector(*below))
        # Fußrand (Ø 16) in der Tasche frei, Taschenwand seitlich vorhanden
        assert not part.val().isInside(model.cq.Vector(7.9, free[1], free[2]))
        assert part.val().isInside(model.cq.Vector(model.WIDTH / 2 - 1.0, free[1], free[2]))
    # hintere Tasche: mindestens REAR_MIN Material bis zum Tisch
    assert model.to_table(model.FOOT_Y[1] + model.POCKET / 2, 0.0)[1] == pytest.approx(model.REAR_MIN, abs=1e-6)


def test_print_orientation_fits_bed(model):
    bb = model.to_print(model.rampe()).val().BoundingBox()
    assert bb.zlen == pytest.approx(model.WIDTH)                # auf der Seite liegend
    assert bb.xlen <= BED[0] and bb.ylen <= BED[1]
    assert min(bb.xmin, bb.ymin, bb.zmin) == pytest.approx(0.0, abs=1e-6)
