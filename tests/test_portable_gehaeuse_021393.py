"""0.2.1.393: DigiFunkPortable – erster Gehäuseentwurf."""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad"
SCRIPT = CAD / "portable_gehaeuse.py"


def test_source_keeps_measured_values():
    source = SCRIPT.read_text(encoding="utf-8")
    for needle in ("56.0, 6.4, 85.5", "25.5 - 6.4", "32.5, 5.7, 65.0", "40.0, 12.0, 65.0",
                   "28.0, 15.0, 31.0", "30.5, 8.0, 65.0", "5.8, 6.5, 12.8", "14.8, 10.3, 14.0",
                   "DISPLAY.z + 85.5 - 8.0"):
        assert needle in source, needle


def test_files_and_pictures_present():
    for name in ("schale_vorne", "schale_hinten", "ptt_taste"):
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file(), name
        assert (CAD / "out" / "step" / f"{name}.step").is_file(), name
    for png in ("vorn", "schraeg", "hinten", "innen", "explosion"):
        assert (CAD / f"vorschau_{png}.png").is_file(), png
    assert "HARDWARE_PORTABLE.md" in (CAD / "README.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def g():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(CAD))
    import portable_gehaeuse as mod
    return mod


def _overlap(a, b):
    spans = ((a.x, a.x + a.w, b.x, b.x + b.w), (a.y, a.y + a.d, b.y, b.y + b.d),
             (a.z, a.z + a.h, b.z, b.z + b.h))
    return all(min(a1, b1) - max(a0, b0) > 0.01 for a0, a1, b0, b1 in spans)


def test_parts_do_not_collide(g):
    for a, b in itertools.combinations(g.PARTS, 2):
        assert not _overlap(a, b), (a.name, b.name)


def test_parts_inside_housing(g):
    for p in g.PARTS:
        if p.name == "ein_aus_kcd11":       # ragt durch den Ausschnitt oben
            continue
        assert g.WALL - 0.01 <= p.x and p.x + p.w <= g.W - g.WALL + 0.01, p.name
        assert g.WALL - 0.01 <= p.y and p.y + p.d <= g.T - g.WALL + 0.01, p.name
        assert g.WALL - 0.01 <= p.z and p.z + p.h <= g.L - g.WALL + 0.01, p.name


def test_housing_size(g):
    assert (g.W, g.T, g.L) == (64.0, 36.0, 158.0)
    bb = g.halves()["schale_vorne"].val().BoundingBox()
    assert bb.xlen == pytest.approx(g.W, abs=0.2) and bb.zlen == pytest.approx(g.L, abs=0.2)
