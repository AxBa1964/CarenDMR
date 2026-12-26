"""0.2.1.427–429: DigiFunkPortable Entwurf 4 – Pi liegend, IP5328P und Akku hochkant, Vorderschale bleibt;
0.2.1.429: ohne Zukauf (Laden über Micro-USB), alle Teile flach druckbar, Bügel mit Einschmelzmutter M5;
0.2.1.435: runder Lautsprecher Ø 56,7 im Deckel mit Klemmen, Antenne auf der Fase."""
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
    for n in ("unterteil", "deckel", "klemmen_lautsprecher"):
        assert (CAD / "out" / "3mf" / f"{n}.3mf").stat().st_size > 1000, n
    for old in ("pi_traeger", "passprobe_usbc", "passprobe_rueckwand"):
        assert not (CAD / "out" / "3mf" / f"{old}.3mf").exists(), old
    for img in ("e4_plan", "e4_explosion", "e4_innen_schraeg", "e4_draufsicht", "e4_hinten_links",
                "e4_hinten_rechts", "e4_deckel_lautsprecher"):
        assert (CAD / f"{img}.png").exists(), img
    text = (CAD / "README.md").read_text(encoding="utf-8")
    for needle in ("Vorderschale aus Entwurf 3 bleibt", "Pi 4", "Einbaureihenfolge", "KCD11", "Micro-USB",
                   "Geschätzt", "Gerätebügel", "hochkant", "Einschmelzmutter M5", "Ø 6,5", "schwebende Regionen",
                   "ohne Zukauf", "Fase", "Ø 56,7", "M2,5 × 5", "Klemmen"):
        assert needle in text, needle
    assert "Neu zu besorgen: USB-C-Einbaubuchse" not in text


def test_front_shell_reused_unchanged():
    src = (CAD / "gehaeuse4.py").read_text(encoding="utf-8")
    assert "G.front_shell()" in src and "G.groove(" in src and "G.SIDE_SCREW_Y" in src
    assert "def front_shell" not in src
    assert "USBC_PANEL" not in src and "NUT_AF" not in src


def test_layout_decisions():
    g = _g()
    assert g.D == 122.0 and g.H_REAR < g.H and g.SLOPE == 1.0                         # 45°-Fase hinten
    assert g.SWITCH[3] == g.IN_Y1 and g.SWITCH[5] < g.H_REAR                          # Ein/Aus in der Rückwand
    assert g.SWITCH[1] < g.IP[0] and g.SWITCH[0] > g.AKKU[1]                          # zwischen Akku und IP
    assert g.W - g.WALL - g.IP[1] <= 2.0                                              # Micro-USB-Kante an der Wand
    y0, y1, z0, z1 = g.MICRO_WIN
    assert y0 < g.IP[2] and y1 > g.IP[3] and z0 < g.IP[4] and z1 > g.IP[5]            # Fenster deckt die Kante
    assert g.PI_BOARD_Z < 10.0
    for b in (g.AKKU, g.IP):
        assert b[5] - b[4] > b[3] - b[2], b
        assert b[2] > g.PI_Y0 + 56.0, b
    d, length = g.INSERT_M5
    assert 6.4 <= d <= 6.6 and length == 9.5
    assert g.WALL + g.BUEGEL_PAD_T + g.BUEGEL_BOSS[1] >= length + 2.0                  # Bohrung durchgehend, Mutter ganz im Material
    assert (g.BUEGEL_BOSS[0] - 7.1) / 2 >= 2.6                                         # Mindestwand ruthex
    names = [p.name for p in g.parts()]
    assert "Pi 4 Platine" in names and not any("Zero" in n for n in names)


def test_speaker_in_lid():
    g = _g()
    cx, cy = g.SPK_C
    r = g.SPK_D / 2
    assert g.SPK_D == 56.7 and g.SPK_T == 14.0
    import math
    reach = (r + g.SPK_AIR + 2.0) * math.sin(math.radians(45 + 14))                  # Bögen auf den Diagonalen
    assert g.RIM + 4.0 < cy - reach and cy + reach < g.SLOPE_Y0                        # vor der Lippe, vor der Fase
    assert g.RIM + 4.0 < cy - g.SPK_BOSS_R * math.sin(math.radians(45)) - g.SPK_BOSS_D / 2
    assert g.SPK_HOLE_R + g.SPK_HOLE_D / 2 < r - 4.0                                   # Löcher nicht über der Sicke
    overlap = g.CLAMP_L - 4.5 - (g.SPK_BOSS_R - r)
    assert 1.5 <= overlap <= 3.0                                                       # greift nur außen am Rand
    spk = [p for p in g.parts() if p.name.startswith("Lautsprecher rund")][0]
    lte = g.LTE
    assert spk.box[4] - lte[5] > 10.0                                                  # Platz über der LTE-Platine
    assert spk.box[5] == g.H - g.LID_T - g.SPK_PAD


def test_floating_detector():
    g = _g()
    m = g.box(0, 10, 0, 10, 0, 5) + g.box(20, 30, 0, 10, 3, 6)
    assert g.floating(m)
    assert g.floating(g.box(0, 10, 0, 10, 0, 5)) == []


def test_printable_flat_and_no_clash():
    g = _g()
    sol = g.solids()
    assert g.assembly(sol) == {}
    res = g.check(g.print_parts(sol))
    for name, r in res.items():
        assert r["watertight"] and r["pieces"] == 1, name
        assert abs(r["zmin"]) < 1e-3, name
        assert r["floating"] == [], (name, r["floating"])
        assert r["overhang_mm2"] <= g.BRIDGES.get(name.split("/")[0], 0.0), (name, r["overhang_mm2"])
    lid = res["deckel/deckel"]["size"]
    assert lid[2] <= 8.5                                                              # Deckel liegt flach (Halter 6 hoch)
