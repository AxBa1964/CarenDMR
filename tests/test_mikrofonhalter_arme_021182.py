"""0.2.1.182: Mikrofonhalter – Kopf, Arme, Kappe: Freigang, Kabelweg, Modul, Drucklage."""
import importlib.util
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "mikrofon" / "cad"


@pytest.fixture(scope="module")
def m():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("mikrofonhalter_arme", CAD / "mikrofonhalter.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["mikrofonhalter_arme"] = module
    spec.loader.exec_module(module)
    return module


def _vol(wp) -> float:
    return wp.val().Volume() if wp.solids().size() else 0.0


def test_teile_gueltig(m) -> None:
    for f in (m.lower_arm, m.upper_arm, m.cap):
        part = f()
        assert part.solids().size() == 1 and part.val().isValid()


@pytest.mark.parametrize("tilt", [-15, 0, 20, 45, 60])
def test_gelenk_freigang(m, tilt) -> None:
    a = m.ArmParams()
    up = m.place_upper(m.upper_arm().union(m.cap()), a, tilt)
    assert _vol(m.lower_arm().intersect(up)) < 1e-3


def test_kabelweg_unterer_arm_frei(m) -> None:
    a = m.ArmParams()
    low = m.lower_arm()
    sonden = [
        m._ybox(-2, 2, -2, 2, 0.1, a.foot_t + 1),                       # durch den Fuß
        m._lower_local(a, 2, (a.exit_s0 + a.exit_s1) / 2, -2, 2, -2, 2),  # entlang der Achse
        m._lower_local(a, a.exit_s0 + 1, a.exit_s1 - 1, 0, a.lower_t / 2 + 1, -2, 2),  # vorne raus
    ]
    for s in sonden:
        assert _vol(low.intersect(s)) < 1e-3


def test_kabelweg_oberer_arm_und_modul(m) -> None:
    import cadquery as cq
    a, k = m.ArmParams(), m.KopfParams()
    up = m.upper_arm()
    xf = m.head_front_x()
    shaft_x0 = xf - k.pcb_t - k.shaft_h()
    sonden = [
        m._ybox(a.loop_slot_x0 + 1, a.loop_slot_x1 - 1, -2, 2, -a.upper_h / 2 - 1, 0),  # Eintritt unten
        m._ybox(a.loop_slot_x0 + 1, shaft_x0 + 1, -2, 2, -2, 2),                       # Kanal
    ]
    for s in sonden:
        assert _vol(up.intersect(s)) < 1e-3
    # Modul: Platine im Sitz, 2 Reihen (quer = y) × 3 Stecker (z) dahinter
    x_pcb = xf - k.pcb_t
    modul = cq.Workplane("YZ", origin=(x_pcb, 0, 0)).circle(k.pcb_d / 2).extrude(k.pcb_t)
    for y in (-k.row_pitch / 2, k.row_pitch / 2):
        for i in range(k.pins_per_row):
            z = (i - (k.pins_per_row - 1) / 2) * k.pin_pitch
            modul = modul.union(m._ybox(x_pcb - k.plug_depth, x_pcb, y - k.housing / 2,
                                        y + k.housing / 2, z - k.housing / 2, z + k.housing / 2))
    assert _vol(up.intersect(modul)) < 1e-3
    # Platine liegt auf (0,3 mm tiefer schneidet die Auflage)
    tiefer = cq.Workplane("YZ", origin=(x_pcb - 0.3, 0, 0)).circle(k.pcb_d / 2).extrude(0.3)
    assert _vol(up.intersect(tiefer)) > 1.0


def test_fussschrauben_frei(m) -> None:
    import cadquery as cq
    a = m.ArmParams()
    low = m.lower_arm()
    for y in (-a.foot_screw_y, a.foot_screw_y):
        kopf = (cq.Workplane("XY", origin=(0, 0, a.foot_t)).center(a.foot_screw_x, y)
                .circle(a.screw_head_d / 2).extrude(15))
        assert _vol(low.intersect(kopf)) < 1e-3


def test_drucklage_flach(m) -> None:
    for name, part in m.print_parts().items():
        bb = part.val().BoundingBox()
        assert abs(bb.zmin) < 1e-6, name
        boden = part.faces("<Z").val()
        assert boden.Area() > 150, (name, boden.Area())


def test_kopf_zeigt_nach_vorne_und_groesse(m) -> None:
    a = m.ArmParams()
    jx, _, jz = a.joint()
    assert jx < 0 < jz                               # Gelenk hinten oben
    assert 45 <= a.lower_len <= 55                    # ca. 5 cm
    assert 55 <= m.head_front_x() + a.tip_clear + a.foam_h + a.cap_front <= 65   # ca. 6 cm
    assert math.isclose(a.slot_half() * 2, a.knuckle_w + 2 * a.washer_gap)
