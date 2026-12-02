"""0.2.1.183: Deckel mit Mikrofonhalter statt Schwanenhals – sonst identisch zum Deckel."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "box" / "cad"
MIC = ROOT / "hardware" / "mikrofon" / "cad"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def g():
    pytest.importorskip("cadquery")
    return _load("box2_gehaeuse_mic", CAD / "box2_gehaeuse.py")


@pytest.fixture(scope="module")
def built(g):
    L = g.Layout()
    return L, g.lid(L), g.lid(L, "mikrofonhalter")


def _vol(w):
    return w.val().Volume() if w.solids().size() else 0.0


def test_datei_vorhanden():
    for sub, ext in (("stl", "stl"), ("step", "step")):
        assert (CAD / "out" / sub / f"box2_deckel_mikrofonhalter.{ext}").is_file()


def test_gueltig_und_sonst_identisch(g, built):
    L, old, new = built
    assert new.val().isValid() and new.solids().size() == 1
    mx, my = g.mic_foot_xy(L)
    region = g._box(mx - 20, mx + 20, L.pod_in_y0, my + 25, -20, 20)
    a, b = old.cut(region), new.cut(region)
    assert _vol(a.cut(b)) < 1e-6 and _vol(b.cut(a)) < 1e-6      # Schrauben, Gitter, Rippen gleich


def test_keine_kollision(g, built):
    L, _, new = built
    lz = new.translate((0, 0, L.lid_z))
    assert _vol(g.housing(L).intersect(lz)) < 1e-6
    for name, part in g.placeholders(L).items():
        assert _vol(lz.intersect(part)) < 1e-3, name


def test_passt_zum_halterfuss(g, built):
    L, _, new = built
    m = _load("mikrofonhalter_deckel", MIC / "mikrofonhalter.py")
    a = m.ArmParams()
    h = L.h
    assert (h.mic_screw_fwd, h.mic_screw_side) == (a.foot_screw_x, a.foot_screw_y)
    assert (2 * h.mic_foot_fwd, 2 * h.mic_foot_side) == (a.foot_x, a.lower_w)
    assert h.mic_open_x >= a.channel + 6 and h.mic_open_y >= a.channel + 4   # Stecker passen durch
    mx, my = g.mic_foot_xy(L)
    # Fuß liegt ganz auf dem Deckel und deckt kein Lochgitter ab
    assert L.pod_x0 < mx - h.mic_foot_side and mx + h.mic_foot_side < L.pod_x1
    assert L.pod_in_y0 < my - h.mic_foot_fwd
    sx0, sx1, sy0, sy1, _, _ = L.speaker_box()
    assert mx + h.mic_foot_side < sx0 - 2
    fx, fy = L.fan_xy()
    fan_y0 = fy - h.fan_ny * h.fan_pitch / 2
    fan_x1 = fx + h.fan_nx * h.fan_pitch / 2
    assert my + h.mic_foot_fwd < fan_y0 or mx - h.mic_foot_side > fan_x1


def test_einschmelzmuttern(g, built):
    import cadquery as cq
    L, _, new = built
    h = L.h
    for x, y in g.mic_screws(L):
        # Bohrung Ø4,0 von unten 5 tief, Wand ringsum mindestens 2 mm
        probe = cq.Workplane("XY").circle(h.mic_insert_d / 2 - 0.05).extrude(h.mic_insert_len - 0.1) \
            .translate((x, y, -h.mic_pad_h + 0.05))
        assert _vol(new.intersect(probe)) < 1e-3
        ring = cq.Workplane("XY").circle(h.mic_insert_d / 2 + 2).circle(h.mic_insert_d / 2 + 0.05) \
            .extrude(h.mic_insert_len - 1).translate((x, y, -h.mic_pad_h + 0.5))
        assert _vol(new.intersect(ring)) > 0.98 * _vol(ring)
