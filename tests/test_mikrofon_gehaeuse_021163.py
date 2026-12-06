"""0.2.1.163: Mikrofongehäuse für das INMP441 am Schwanenhals (Stand ab 0.2.1.165:
Mutter von oben, Platinensitz im eigenen Ring)."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "mikrofon" / "cad"
PARTS = ("mic_sockel", "mic_ring", "mic_kappe", "mic_pruef_mutter")


def test_files_exported():
    for name in PARTS:
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file(), name
        assert (CAD / "out" / "step" / f"{name}.step").is_file(), name
    assert (CAD / "out" / "step" / "mic_baugruppe.step").is_file()
    assert (CAD / "vorschau_schnitt.png").is_file()
    assert (CAD / "README.md").is_file()


def test_measured_values_in_source():
    source = (CAD / "mikrofon_gehaeuse.py").read_text(encoding="utf-8")
    for needle in ("pcb_d: float = 14.0", "pcb_t: float = 1.0", "pcb_h: float = 2.0",
                   "seat_d: float = 14.4", "thread_len: float = 8.0", "nut_sw: float = 14.0",
                   "nut_t: float = 5.0", "cable_bore: float = 6.5"):
        assert needle in source, needle


def test_offene_punkte_nennen_druck_und_i2s():
    text = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8")
    # Das Gehäuse für den Schwanenhals ist überholt (0.2.1.231 aus der Liste genommen).
    assert "**Mikrofon: Schwanenhals entfällt (Wunsch 02.12.2026)**" in text


@pytest.fixture(scope="module")
def mic():
    cq = pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("mikrofon_gehaeuse", CAD / "mikrofon_gehaeuse.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["mikrofon_gehaeuse"] = module
    spec.loader.exec_module(module)
    module.cq = cq
    return module


@pytest.fixture(scope="module")
def built(mic):
    return mic.parts(mic.MicParams())


def _inside(part, x, y, z) -> bool:
    import cadquery as cq
    return part.val().isInside(cq.Vector(x, y, z), 1e-4)


def test_parts_are_single_valid_solids(built):
    for name in PARTS:
        assert built[name].val().isValid(), name
        assert len(built[name].solids().vals()) == 1, name


def _overlap(a, b) -> float:
    common = a.intersect(b)
    return common.val().Volume() if common.vals() else 0.0


def test_parts_do_not_overlap(mic, built):
    m = mic.MicParams()
    ring = built["mic_ring"].translate((0, 0, m.ring_z0()))
    assert _overlap(built["mic_sockel"], built["mic_kappe"]) == pytest.approx(0.0, abs=1e-3)
    assert _overlap(built["mic_sockel"], ring) == pytest.approx(0.0, abs=1e-3)
    assert _overlap(ring, built["mic_kappe"]) == pytest.approx(0.0, abs=1e-3)


def test_nut_pocket_holds_nut_and_floor_clamps(mic, built):
    m = mic.MicParams()
    sock = built["mic_sockel"]
    z = (m.nut_z0() + m.nut_z1()) / 2
    r_corner = m.nut_sw / math.sqrt(3)
    # Mutterecken frei, Schlüsselflächen gehalten (Mutter kann sich nicht drehen)
    for angle in range(0, 360, 60):
        a = math.radians(angle)
        assert not _inside(sock, 0.98 * r_corner * math.cos(a), 0.98 * r_corner * math.sin(a), z)
        b = math.radians(angle + 30)
        assert _inside(sock, (m.nut_pocket_sw() / 2 + 0.3) * math.cos(b),
                       (m.nut_pocket_sw() / 2 + 0.3) * math.sin(b), z)
    # Mutter passt von oben durch Ringbohrung und Kabelraum
    assert m.chamber_d > m.nut_pocket_sw() * 2 / math.sqrt(3)
    assert m.ring_bore > m.chamber_d
    # Boden trägt um das Gewindeloch, Gewinde geht durch
    assert _inside(sock, m.thread_hole / 2 + 0.5, 0, m.floor_t / 2)
    assert not _inside(sock, m.thread_d / 2, 0, m.floor_t / 2)
    # 5 mm Gewinde in der Mutter, Rest ragt in den Kabelraum, Abstand zur Platine
    assert m.thread_len - m.floor_t >= m.nut_t
    assert m.thread_len < m.seat_z0() - (m.pcb_h - m.pcb_t)
    # Wand an der Nut gegen Verdrehen (−Y) bleibt tragfähig
    assert _inside(sock, 0, -(m.ring_bore / 2 + 0.3), m.sock_h() - 0.5)


def test_pcb_seat_and_support_in_ring(mic, built):
    m = mic.MicParams()
    ring = built["mic_ring"]
    zc = m.ring_h - m.pcb_t / 2
    for angle in range(0, 360, 15):
        a = math.radians(angle)
        c, s = math.cos(a), math.sin(a)
        assert not _inside(ring, 7.05 * c, 7.05 * s, zc)                 # Platine Ø14 hat Luft
        assert _inside(ring, 6.8 * c, 6.8 * s, 0.5)                      # Auflage unter dem Rand
        assert not _inside(ring, m.pad_r_max * c, m.pad_r_max * s, 0.5)  # Lötaugen frei
    # Ring liegt auf der Stufe im Sockel, Platine oben bündig mit dem Sockel
    assert m.ring_z0() + m.ring_h == pytest.approx(m.sock_h())
    assert _inside(built["mic_sockel"], (m.chamber_d + m.ring_bore) / 4, 0, m.ring_z0() - 0.2)


def test_cap_holds_foam_and_has_grille(mic, built):
    m = mic.MicParams()
    cap = built["mic_kappe"]
    assert m.cap_d() == pytest.approx(24.7)
    top = m.cap_z1() - m.front_t / 2
    assert not _inside(cap, 0, 0, top)                 # Loch in der Mitte über dem Schallloch
    assert _inside(cap, 8.0, 0, top)                   # außerhalb des Lochgitters geschlossen
    assert not _inside(cap, 0, 0, m.sock_h() + m.foam_h / 2)  # Raum für Schaumstoff
