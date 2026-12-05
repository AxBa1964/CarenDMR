"""0.2.1.219: Labor-Tastenplatte 4 × 3 mit Drehgeber und LEDs (CadQuery)."""
from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "labor" / "cad"


def test_source_parses_and_keeps_agreed_values():
    source = (CAD / "laborplatte.py").read_text(encoding="utf-8")
    ast.parse(source)
    for needle in ("cut: float = 14.0", "seat_t: float = 1.5", "pitch: float = 24.0",
                   "cols: int = 4", "rows: int = 3", "foot_h: float = 20.0",
                   "led_hole: float = 5.2", "enc_hole: float = 7.5"):
        assert needle in source


def test_exported_files_present():
    for name in ("laborplatte", "laborplatte_pruefschablone"):
        assert (CAD / "out" / "step" / f"{name}.step").is_file(), name
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file(), name
    assert (CAD / "vorschau.png").is_file()


def test_cadquery_not_required_by_carendmr():
    assert "cadquery" not in (ROOT / "requirements.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def model():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("laborplatte", CAD / "laborplatte.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["laborplatte"] = module
    spec.loader.exec_module(module)
    return module


def test_parts_are_single_valid_solids(model):
    for name, part in model.parts(model.Params()).items():
        assert part.val().isValid(), name
        assert len(part.solids().vals()) == 1, name


def test_plate_size_and_layout(model):
    p = model.Params()
    box = model.plate(p).val().BoundingBox()
    assert (box.xlen, box.ylen, box.zlen) == pytest.approx((154.0, 110.0, 23.0), abs=0.01)
    switches = p.switch_xy()
    assert [n for n, _, _ in switches] == list(range(1, 13))
    # Nummer 1 vorne links, 4 vorne rechts, 12 hinten rechts
    assert switches[0][1] < switches[3][1] and switches[0][2] == switches[3][2]
    assert switches[11][2] > switches[0][2]
    # LEDs hinter der letzten Schalterreihe, Drehgeber rechts daneben
    assert all(y > switches[-1][2] for _, _, y in p.led_xy())
    assert p.enc_xy[0] > switches[3][1] + p.pitch


def test_switch_seat_is_cut_and_thinned(model):
    p = model.Params()
    solid = model.plate(p).val()
    _, x, y = p.switch_xy()[0]
    top, bottom = p.top, p.foot_h
    # Ausschnitt frei
    assert not solid.isInside(cq_vec(model, x, y, top - 0.5))
    # neben dem Ausschnitt (in der Tasche): oben 1,5 Material, darunter frei
    edge = x + p.cut / 2 + 0.4
    assert solid.isInside(cq_vec(model, edge, y, top - 0.5))
    assert not solid.isInside(cq_vec(model, edge, y, bottom + 0.5))
    # zwischen den Schaltern volle Plattenstärke
    assert solid.isInside(cq_vec(model, x, y + p.pitch / 2, bottom + 0.5))


def test_print_orientation_is_rotation_not_mirror(model):
    p = model.Params()
    printed = model.to_print(model.plate(p)).val()
    box = printed.BoundingBox()
    assert box.zmin == pytest.approx(0, abs=0.01)
    # Oberseite liegt unten, die Füße stehen oben (Fuß vorne links)
    assert printed.isInside(cq_vec(model, 5, box.ymax - 5, box.zmax - 1))
    # Schalter 1 (vorne links) liegt nach der Drehung um X hinten links
    _, x, y = p.switch_xy()[0]
    assert not printed.isInside(cq_vec(model, x, box.ymax - y, 0.5))


def cq_vec(model, x, y, z):
    return model.cq.Vector(x, y, z)


def test_number_labels_exported():
    """0.2.1.222: Plättchen 1–12, weiße Ziffer eingelassen."""
    assert (CAD / "out" / "3mf" / "plaettchen_1_12.3mf").is_file()
    for name in ("basis", "ziffer"):
        assert (CAD / "out" / "stl" / f"plaettchen_1_12_{name}.stl").is_file()
    assert (CAD / "vorschau_plaettchen.png").is_file()


def test_number_label_is_flush_inlay(model):
    for n in (1, 6, 12):
        base, sign = model.number_label(n)
        bb, sb = base.val().BoundingBox(), sign.val().BoundingBox()
        assert base.val().isValid() and sign.val().isValid()
        assert (bb.xlen, bb.ylen, bb.zlen) == pytest.approx((14.3, 14.3, 1.4), abs=0.01)
        assert sb.zmax == pytest.approx(bb.zmax, abs=0.01)          # bündig, nicht erhaben
        assert sb.zmin == pytest.approx(1.4 - 0.8, abs=0.01)
        assert sb.xlen < 14.3 - 2 and sb.ylen < 14.3 - 2
        # Ziffer und Grundplatte überlappen nicht (zwei Teile, zwei Farben)
        assert base.intersect(sign).val().Volume() == pytest.approx(0, abs=1e-6)
