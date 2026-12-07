"""0.2.1.304: DigiFunk-Frontblende – Prüfschablonen nach den Maßen vom 07.12.2026 (CadQuery)."""
from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "digifunk" / "cad"
SCRIPT = CAD / "frontblende_pruefschablone.py"


def test_source_keeps_measured_values():
    source = SCRIPT.read_text(encoding="utf-8")
    ast.parse(source)
    for needle in ("glass_w: float = 165.0", "glass_h: float = 100.0", "border_left: float = 4.0",
                   "border_right: float = 7.0", "border_top: float = 4.0", "border_bottom: float = 9.0",
                   "lug_pitch_x: float = 156.6", "lug_pitch_z: float = 115.0",
                   "spk_hole_pitch_x: float = 58.5", "spk_hole_pitch_z: float = 24.0",
                   "spk_oval_w: float = 39.0", "spk_oval_h: float = 27.0", "spk_flange_t: float = 2.5",
                   "rj_hole_pitch_x: float = 28.0", "rj_hole_y: tuple = (5.0, 16.0)",
                   "sw_cut: float = 14.0", "enc_hole: float = 7.5", "led_hole: float = 5.2",
                   "jack_hole: float = 7.0", "btn_hole: float = 12.0"):
        assert needle in source, needle


def test_exported_files_and_photos_present():
    for name in ("schablone_display", "schablone_teile", "tastentraeger"):
        assert (CAD / "out" / "step" / f"{name}.step").is_file(), name
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file(), name
    for name in ("kappe_plus", "kappe_m"):
        assert (CAD / "out" / "3mf" / f"{name}.3mf").is_file(), name
    for png in ("vorschau.png", "vorschau_kappen.png"):
        assert (CAD / png).is_file()
    # Skizzen und Fotos des Nutzers liegen als Datei im Projekt
    for photo in ("frontblende_skizze_2026-12-06.jpg", "display_masse_skizze_2026-12-07.jpg",
                  "display_anschluesse_2026-12-07.jpg", "lautsprecher_masse_skizze_2026-12-07.jpg",
                  "rj45_masse_skizze_2026-12-07.jpg"):
        assert (ROOT / "hardware" / "digifunk" / photo).is_file(), photo


def test_cadquery_not_required_by_carendmr():
    assert "cadquery" not in (ROOT / "requirements.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def model():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("frontblende_pruefschablone", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["frontblende_pruefschablone"] = module
    spec.loader.exec_module(module)
    return module


def V(model, x, y, z):
    return model.cq.Vector(x, y, z)


def test_parts_are_single_valid_solids(model):
    for name, part in model.parts(model.Params()).items():
        assert part.val().isValid(), name
        assert len(part.solids().vals()) == 1, name


def test_display_window_is_offset_like_the_black_border(model):
    p = model.Params()
    assert p.window == pytest.approx((-79.5, 76.5, -42.0, 47.0))
    solid = model.display_template(p).val()
    assert not solid.isInside(V(model, -78.0, 1.5, 0))     # links: Ausschnitt reicht bis 79,5
    assert solid.isInside(V(model, 78.0, 1.5, 0))          # rechts: breiterer Rand, Blende
    assert not solid.isInside(V(model, 0, 1.5, 46.0))
    assert solid.isInside(V(model, 0, 1.5, -43.0))          # unten breiterer Rand


def test_display_pillars_reach_the_lugs(model):
    p = model.Params()
    assert p.lug_front_y == pytest.approx(3.0 + 9.0 - 2.8)
    solid = model.display_template(p).val()
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 78.3, sz * 57.5
            assert solid.isInside(V(model, x + 2.4, p.lug_front_y - 0.2, z))
            assert not solid.isInside(V(model, x, p.lug_front_y - 1, z))     # Schraubloch
            assert solid.isInside(V(model, x, 1.0, z))                     # vorne geschlossen
            # Säule außerhalb des Glases (Glas 100 hoch + Spiel)
            assert abs(z) - p.pillar_d / 2 > p.glass_h / 2 + p.glass_clear


def test_speaker_screws_do_not_break_through(model):
    p = model.Params()
    solid = model.parts_template(p).val()
    x, z = p.spk_xz
    assert not solid.isInside(V(model, x, 1.0, z))                          # Gitterloch in der Mitte
    hx, hz = x + 29.25, z + 12.0
    assert not solid.isInside(V(model, hx, 3.0, hz))
    assert solid.isInside(V(model, hx, 0.3, hz))                            # Sichtseite bleibt zu
    # Tasche für die Lautsprecherplatte 2,5 tief
    assert not solid.isInside(V(model, hx + 3.5, p.spk_pad_t - 1.0, hz))
    assert solid.isInside(V(model, hx + 3.5, p.spk_pad_t - p.spk_flange_t - 0.3, hz))


def test_switch_cap_is_flush_at_rest(model):
    p = model.Params()
    body, sign = model.keycap(p, "plus")
    assert body.val().isValid() and sign.val().isValid()
    assert body.intersect(sign).val().Volume() == pytest.approx(0, abs=1e-6)
    bb, sb = body.val().BoundingBox(), sign.val().BoundingBox()
    assert sb.zmax == pytest.approx(bb.zmax, abs=0.01)                      # Zeichen bündig
    placed = model.cap_in_place(p, body, p.sw_centres()[0]).val().BoundingBox()
    assert placed.ymin == pytest.approx(0, abs=0.02)                         # bündig mit der Sichtseite
    assert p.sw_y_plate - placed.ymax == pytest.approx(p.cap_bottom_above_plate, abs=0.02)
    assert p.cap_top + 2 * p.cap_clear < p.sw_pitch                           # Steg zwischen den Öffnungen


def test_print_orientation_is_rotation_not_mirror(model):
    p = model.Params()
    printed = model.to_print(model.display_template(p)).val()
    box = printed.BoundingBox()
    assert box.zmin == pytest.approx(0, abs=0.01)
    assert box.zmax == pytest.approx(p.lug_front_y, abs=0.01)               # Säulen zeigen nach oben
    cx = box.xlen / 2
    # Drehung um X lässt links/rechts wie von vorn: schmaler Rand links, breiter rechts
    assert not printed.isInside(V(model, cx - 78.0, box.ylen / 2, 1.0))
    assert printed.isInside(V(model, cx + 78.0, box.ylen / 2, 1.0))
