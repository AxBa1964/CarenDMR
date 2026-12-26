"""0.2.1.437: DigiFunkPortable Entwurf 4 – Montagebügel mit Füßen (PETG); 0.2.1.438: an der Fußnut verstärkt."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad" / "entwurf4"


def _b():
    pytest.importorskip("manifold3d")
    pytest.importorskip("trimesh")
    pytest.importorskip("matplotlib")
    sys.path.insert(0, str(CAD))
    import buegel4
    return buegel4


def test_files_and_readme():
    for n in ("buegel", "buegel_fuesse", "buegel_kleinteile"):
        assert (CAD / "out" / "3mf" / f"{n}.3mf").stat().st_size > 1000, n
    for img in ("e4_buegel_gerade", "e4_buegel_45grad", "e4_buegel_haengend"):
        assert (CAD / f"{img}.png").stat().st_size > 10000, img
    text = (CAD / "README.md").read_text(encoding="utf-8")
    for needle in ("Montagebügel (0.2.1.437)", "PETG", "M5 × 20", "−30° bis +45°", "Schwalbenschwanz"):
        assert needle in text, needle


def test_fits_case_and_screw():
    b = _b()
    g = b.g
    assert b.ARM_X[0][1] < b.PAD_X0 and b.ARM_X[1][0] > b.PAD_X1                  # Arme außen an den Verstärkungen
    assert b.BASE_D == b.ARM_W                                                      # liegt im Druck ganz auf
    r = b.screw_reach()
    assert 5.0 <= r["engaged"] <= g.INSERT_M5[1] and r["rest_to_inner_end"] > 1.0
    assert all(abs(x - xc) > b.DOVE_W1 / 2 + b.MOUNT_HOLE for x in b.MOUNT_X for xc in b.DOVE_X)


def test_groove_walls_0438():
    w = _b().groove_walls()
    assert w["ueber_nut"] >= 6.0 and w["rastmulde"] >= 5.0 and w["aussen"] >= 5.0
    assert w["innen_unter_versteifung"]


def test_tilt_range_free():
    b = _b()
    assert b.TILT_STAND[1] >= 45 and b.TILT_HANG[0] <= -45
    assert all(v == 0.0 for v in b.clearance(step=15).values())


def test_no_tipping():
    b = _b()
    for a, m in b.tip_margin().items():
        assert m["vorn"] > 30 and m["hinten"] > 30, (a, m)


def test_printable_flat():
    b = _b()
    res = b.g.check(b.print_parts())
    for name, r in res.items():
        assert r["watertight"] and r["pieces"] == 1, name
        assert abs(r["zmin"]) < 1e-3, name
        assert r["floating"] == [], (name, r["floating"])
        assert r["overhang_mm2"] <= b.BRIDGES.get(name.split("/")[0], 0.0), (name, r["overhang_mm2"])
