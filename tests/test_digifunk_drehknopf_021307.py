"""0.2.1.307: Drehknopf-Bohrung nach Passungsprobe 08.12.2026 – Nr. 3 sehr stramm, je 0,1 mehr Luft."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

CAD = Path(__file__).resolve().parents[1] / "hardware" / "digifunk" / "cad"
SCRIPT = CAD / "gehaeuse.py"


def test_knob_bore_value():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "D_KNOB = (6.3, 4.8)" in source
    assert "D_VARIANTS = ((6.0, 4.5), (6.1, 4.6), (6.2, 4.7))" in source   # Probe bleibt dokumentiert
    assert (CAD / "out_gehaeuse" / "3mf" / "drehknopf.3mf").is_file()


def test_knob_bore_geometry():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(CAD))
    try:
        spec = importlib.util.spec_from_file_location("digifunk_gehaeuse_knopf", SCRIPT)
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
    finally:
        sys.path.remove(str(CAD))
    knob, _ = g.drehknopf()
    tip = g.SHAFT_TIP - g.KNOB_GAP
    z = tip - g.D_DEPTH / 2                     # Mitte des D-Teils
    plane = g.cq.Workplane("XY").circle(5.0).extrude(0.2).translate((0, 0, z))   # Scheibe Ø 10 in der Mitte
    hole = plane.cut(knob).val().BoundingBox()  # Luft im Schnitt = Bohrung
    assert hole.xlen == pytest.approx(6.3, abs=0.05)
    assert hole.ylen == pytest.approx(4.8, abs=0.05)
