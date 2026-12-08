"""0.2.1.305: DigiFunk-Gehäuse – Druckmodelle (Frontblende, Chassis, Haube, Kappen, Drehknopf, Prüfteile)."""
from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "digifunk" / "cad"
SCRIPT = CAD / "gehaeuse.py"
OUT = CAD / "out_gehaeuse"
BED = (340.0, 320.0, 340.0)        # Bambu Lab H2S


def test_source_keeps_measured_values():
    source = SCRIPT.read_text(encoding="utf-8")
    ast.parse(source)
    for needle in ("P = ps.Params(jack_hole=8.0)", "D = 200.0",
                   "LUG_LEFT = GX - P.lug_pitch_x / 2 - 1.5", "LUG_RIGHT = GX + P.lug_pitch_x / 2",
                   "PI_HOLES_FROM_SD = (3.6, 61.5)", "PI_HOLE_PITCH_Y = 49.1",
                   "CAP_HEAD = P.cap_prism_h + 2.0", "SHAFT_TIP = 17.0", "NUT_RECESS = (13.0, 2.5)",
                   "D_DEPTH = 9.5", "MIC = (206.5, 24.0)"):
        assert needle in source, needle
    # Drucklage nur durch Drehung, nie gespiegelt
    assert ".mirror(" not in source


def test_script_font_with_licence():
    assert (CAD / "fonts" / "Pacifico-Regular.ttf").is_file()
    assert "SIL OPEN FONT LICENSE" in (CAD / "fonts" / "OFL.txt").read_text(encoding="utf-8").upper()


def test_exported_print_files_present():
    for name in ("frontblende", "drehknopf", "kappe_ptt", "kappe_f9", "kappe_ein_aus", "kappe_buddy"):
        assert (OUT / "3mf" / f"{name}.3mf").is_file(), name
    for name in ("chassis", "haube", "fuss", "zugentlastung", "traeger_rechts", "traeger_f",
                 "traeger_links", "pruef_knopf", "pruef_pi_sockel", "pruef_kabel"):
        assert (OUT / "stl" / f"{name}.stl").is_file(), name
        assert (OUT / "step" / f"{name}.step").is_file(), name
    assert len(list((OUT / "3mf").glob("kappe_*.3mf"))) == 24
    for png in ("vorschau_druckmodell_vorn.png", "vorschau_druckmodell_explosion.png",
                "vorschau_druckmodell_innen.png"):
        assert (CAD / png).is_file(), png


@pytest.fixture(scope="module")
def model():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(CAD))
    try:
        spec = importlib.util.spec_from_file_location("digifunk_gehaeuse", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        sys.modules["digifunk_gehaeuse"] = module
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(CAD))
    return module


def test_key_layout(model):
    keys = model.key_positions()
    assert len(keys) == 24
    x, z, name = max(keys, key=lambda k: (k[0], -k[1]))
    assert name.upper() == "PTT"
    assert z == min(k[1] for k in keys if k[0] == x)
    assert [k[2] for k in keys[-9:]] == [f"F{i}" for i in range(1, 10)]
    assert model.CAP_HEAD == pytest.approx(model.P.cap_prism_h + 2.0)
    # jede Taste sitzt auf genau einem Träger
    placed = sum(len(model.carrier_keys(n)) for n in model.CARRIERS)
    assert placed == 24


def test_pi_hole_pattern(model):
    holes = sorted(model._pi_holes())
    xs = sorted({round(h[0], 2) for h in holes})
    ys = sorted({round(h[1], 2) for h in holes})
    assert len(holes) == 4
    pitches = {round(xs[1] - xs[0], 1), round(ys[1] - ys[0], 1)}
    assert pitches == {57.9, 49.1}          # quer korrigiert 0.2.1.306


def test_small_parts_are_valid_solids(model):
    body, sign = model.keycap("ptt")
    assert body.val().isValid() and sign.val().isValid()
    assert body.val().BoundingBox().zmax == pytest.approx(model.cap_top_z(), abs=0.05)
    knob, line = model.drehknopf()
    bb = knob.val().BoundingBox()
    assert bb.xlen == pytest.approx(35.0, abs=0.1) and bb.zlen == pytest.approx(17.5, abs=0.1)
    for part in (model.pruef_knopf(), model.pruef_pi_sockel(), model.pruef_kabel(), model.fuss(), model.zugentlastung()):
        assert part.val().isValid()


def test_front_labels_inside_panel(model):
    bb = model.front_labels().val().BoundingBox()
    assert bb.xmin > 0 and bb.xmax < model.W
    assert bb.zmin >= 2.9 and bb.zmax < model.H
    assert bb.ymin > -0.1 and bb.ymax <= model.LABEL_DEPTH + 0.01


def test_print_rotation_is_not_mirrored(model):
    cq = model.cq
    marker = cq.Workplane("XY").box(10, 3, 5, centered=False).translate((20, 0, 100))   # vorn links oben
    ref = cq.Workplane("XY").box(model.W, 50, model.H, centered=False)
    bb = model.to_print_front(marker, ref=ref).val().BoundingBox()
    assert bb.xmin == pytest.approx(20.0)          # links bleibt links (keine Spiegelung)
    assert bb.zmin == pytest.approx(0.0)           # Sichtseite liegt auf dem Bett


def test_large_parts_fit_printer():
    import struct

    def size(path: Path):
        data = path.read_bytes()
        n = struct.unpack("<I", data[80:84])[0]
        if len(data) != 84 + 50 * n:
            pytest.skip("ASCII-STL")
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for i in range(n):
            off = 84 + i * 50 + 12
            for k in range(3):
                v = struct.unpack("<3f", data[off + 12 * k: off + 12 * k + 12])
                mins = [min(a, b) for a, b in zip(mins, v)]
                maxs = [max(a, b) for a, b in zip(maxs, v)]
        return mins, [b - a for a, b in zip(mins, maxs)]

    for name in ("chassis", "haube", "frontblende_koerper"):
        mins, dims = size(OUT / "stl" / f"{name}.stl")
        assert mins[2] > -0.05, name
        assert dims[0] <= BED[0] and dims[1] <= BED[1], name
        assert dims[2] <= BED[2], name
