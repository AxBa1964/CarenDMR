"""0.2.1.427: DigiFunkPortable Entwurf 4 – Unterteil mit Rückwand, Deckel, Pi 4, Vorderschale bleibt."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad" / "entwurf4"


def _g():
    pytest.importorskip("manifold3d")
    pytest.importorskip("trimesh")
    pytest.importorskip("matplotlib")
    sys.path.insert(0, str(CAD))
    import gehaeuse4
    return gehaeuse4


def test_files_and_readme():
    for n in ("unterteil", "deckel", "pi_traeger", "passprobe_usbc"):
        assert (CAD / "out" / "3mf" / f"{n}.3mf").stat().st_size > 1000, n
    for img in ("e4_plan", "e4_explosion", "e4_innen_schraeg", "e4_draufsicht", "e4_hinten_links"):
        assert (CAD / f"{img}.png").exists(), img
    text = (CAD / "README.md").read_text(encoding="utf-8")
    for needle in ("Vorderschale aus Entwurf 3 bleibt", "Pi 4", "Einbaureihenfolge", "KCD11", "USB-C", "Geschätzt"):
        assert needle in text, needle


def test_front_shell_reused_unchanged():
    src = (CAD / "gehaeuse4.py").read_text(encoding="utf-8")
    assert "G.front_shell()" in src and "G.groove(" in src and "G.SIDE_SCREW_Y" in src
    assert "def front_shell" not in src


def test_layout_decisions():
    g = _g()
    assert g.D == 122.0
    assert g.SWITCH[3] == g.IN_Y1 and g.SWITCH[0] < g.W / 2 and g.SWITCH[4] > g.H / 2      # Rückwand oben links
    assert g.IP[0] - g.WALL <= 1.0                                                      # USB-C an der linken Wand
    names = [p.name for p in g.parts()]
    assert "Pi 4 Platine" in names and not any("Zero" in n for n in names)


def test_printable_and_no_clash():
    g = _g()
    sol = g.solids()
    assert g.assembly(sol) == {}
    for name, r in g.check(g.print_parts(sol)).items():
        assert r["watertight"] and r["pieces"] == 1, name
        assert abs(r["zmin"]) < 1e-3, name
        assert r["overhang_mm2"] <= g.BRIDGES.get(name.split("/")[0], 0.0), (name, r["overhang_mm2"])
