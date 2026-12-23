"""0.2.1.408: DigiFunkPortable Entwurf 3 – fünf Passproben als Druckdateien."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad" / "entwurf3"
OUT = CAD / "out"
NAMES = ("passprobe_1_display", "passprobe_2_tasten_mic", "passprobe_3_lautsprecher",
         "passprobe_4_schalenecke", "passprobe_5_akku_lade")


def test_print_files_and_preview_exist():
    for n in NAMES:
        assert (OUT / "3mf" / f"{n}.3mf").stat().st_size > 1000
        assert list((OUT / "stl").glob(f"{n}_*.stl"))
    assert (CAD / "passproben_vorschau.png").exists()


def test_readme_has_checklist_for_every_part():
    text = (CAD / "README.md").read_text(encoding="utf-8")
    assert "## Passproben" in text
    for n in NAMES:
        assert n in text
    assert "Zurückmelden" in text and "ohne Stützen" in text


def test_same_dimensions_as_housing():
    src = (CAD / "passproben.py").read_text(encoding="utf-8")
    assert "import kloetzchen as K" in src
    for needle in ("K.SW_PITCH", "K.SW_OPENING", "K.SPEAKER_LUG_PITCH", "K.RJ_CUT", "K.DISPLAY_MODULE",
                   "K.BATTERY", "K.IP5328P", "K.CARRIER_T", "K.SW_SEAT_T"):
        assert needle in src


def _p():
    pytest.importorskip("manifold3d")
    pytest.importorskip("trimesh")
    sys.path.insert(0, str(CAD))
    import passproben
    return passproben


def test_closed_one_piece_flat_and_without_supports():
    p = _p()
    res = p.check()
    assert len(res) == 9
    for name, r in res.items():
        assert r["watertight"], name
        assert r["pieces"] == 1, name
        assert abs(r["zmin"]) < 1e-6, name
        assert r["overhang_mm2"] == 0.0, name
        assert max(r["size"][:2]) < 340, name                 # H2S-Platte 340 × 320


def test_shell_corners_fit_together():
    p = _p()
    assert p.corner_overlap() < 0.01


def test_speaker_domes_outside_body_at_measured_pitch():
    p = _p()
    k = p.K
    assert k.SPEAKER_LUG_PITCH / 2 - p.SPK_BOSS_D / 2 > k.SPEAKER_BODY[1] / 2 + 0.5   # Dom-Innenkante > Tasche
