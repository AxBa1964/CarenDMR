"""0.2.1.104: Blende über den Tasten des Tastenfelds."""
from __future__ import annotations

import importlib.util
import itertools
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "keypad" / "cad"


def test_bezel_files_exported():
    assert (CAD / "out" / "step" / "blende.step").is_file()
    assert (CAD / "out" / "stl" / "blende.stl").is_file()


def test_bezel_parameters_in_source():
    source = (CAD / "tastenfeld.py").read_text(encoding="utf-8")
    for needle in ("bezel_h: float = 6.0", "bezel_clear: float = 0.8", "def bezel(p: Params)"):
        assert needle in source


@pytest.fixture(scope="module")
def model():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("tastenfeld_blende", CAD / "tastenfeld.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["tastenfeld_blende"] = module
    spec.loader.exec_module(module)
    return module


def _caps(model, p, lift):
    caps = None
    for _, u, v, _ in p.keys():
        cap = model.keycap().translate((u, v, lift))
        caps = cap if caps is None else caps.union(cap)
    return caps.union(model.ptt_cap(p).translate((p.plate_w / 2, p.key_rows()[3], lift)))


def test_bezel_is_valid_and_sized_like_key_plate(model):
    p = model.Params()
    part = model.bezel(p)
    assert part.val().isValid()
    assert len(part.solids().vals()) == 1
    box = part.val().BoundingBox()
    assert box.xlen == pytest.approx(p.plate_w - 2 * p.fit, abs=0.01)
    assert box.ylen == pytest.approx(p.plate_len - 2 * p.fit, abs=0.01)
    assert box.zmin == pytest.approx(0.0, abs=0.01)
    assert box.zmax == pytest.approx(p.bezel_h + model.NUB_R, abs=0.01)   # mit Noppe


def test_bezel_groups_cover_all_keys(model):
    p = model.Params()
    openings = p.bezel_openings()
    assert len(openings) == 8
    centres = [(u, v) for _, u, v, _ in p.keys()] + [(p.plate_w / 2, p.key_rows()[3])]
    for u, v in centres:
        assert any(u0 < u < u1 and v0 < v < v1 for _, u0, u1, v0, v1 in openings)
    # Stege zwischen den Öffnungen mindestens 4 mm
    for a, b in itertools.combinations(openings, 2):
        gap = max(b[1] - a[2], a[1] - b[2], b[3] - a[4], a[3] - b[4])
        assert gap >= 4.0, (a[0], b[0])


def test_caps_do_not_touch_bezel_up_or_pressed(model):
    p = model.Params()
    part = model.bezel(p)
    cap_bottom = 5.0          # gemessen: 14 − Kappe 7 − Plättchen 2
    for lift in (cap_bottom, cap_bottom - 4.0):      # Ruhe und 4 mm Hub
        hit = part.intersect(_caps(model, p, lift))
        assert not hit.vals() or hit.val().Volume() < 1e-6
    assert p.bezel_h > cap_bottom


def test_screw_length_fits_insert(model):
    p = model.Params()
    need = model.bezel_screw_length(p)
    assert need <= 10.0
    assert 10.0 - (p.bezel_h - p.bezel_head_depth + p.plate_t) <= p.insert_depth
