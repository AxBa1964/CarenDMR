"""0.2.1.163: Mikrofongehäuse für das INMP441 am Schwanenhals."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "mikrofon" / "cad"
PARTS = ("mic_sockel", "mic_kappe", "mic_pruef_mutter", "mic_pruef_platine")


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
    assert "**Mikrofongehäuse INMP441** (0.2.1.163" in text
    assert "**INMP441 per I2S am Pi** (entschieden 01.12.2026" in text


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


def test_cap_and_socket_do_not_overlap(built):
    common = built["mic_sockel"].intersect(built["mic_kappe"])
    volume = common.val().Volume() if common.vals() else 0.0
    assert volume == pytest.approx(0.0, abs=1e-3)


def test_nut_pocket_holds_nut_and_floor_clamps(mic, built):
    m = mic.MicParams()
    sock = built["mic_sockel"]
    z = (m.nut_z0() + m.nut_z1()) / 2
    # Mutterecken (Ø über Ecken 16,17) liegen frei, Schlüsselfläche bei −Y wird gehalten
    r_corner = m.nut_sw / math.sqrt(3)
    for angle in range(0, 360, 60):
        a = math.radians(angle)
        assert not _inside(sock, 0.98 * r_corner * math.cos(a), 0.98 * r_corner * math.sin(a), z)
    assert _inside(sock, 0, -(m.nut_pocket_sw() / 2 + 0.3), z)
    # Mutter-Einschub nach +X offen
    assert not _inside(sock, m.sock_d / 2 - 0.2, 0, z)
    # Wand hinter der Mutterecke bei −X bleibt voll (Nut gegen Verdrehen liegt bei −Y)
    assert _inside(sock, -(m.sock_d / 2 - 0.3), 0, z)
    assert not _inside(sock, 0, -(m.sock_d / 2 - 0.3), z)
    assert _inside(built["mic_kappe"], 0, -(m.sock_d / 2 - 0.3), z)
    # Boden trägt um das Gewindeloch, Gewinde geht durch
    assert _inside(sock, m.thread_hole / 2 + 0.5, 0, m.floor_t / 2)
    assert not _inside(sock, m.thread_d / 2, 0, m.floor_t / 2)
    # 5 mm Gewinde in der Mutter, Rest ragt in den Kabelraum
    assert m.thread_len - m.floor_t >= m.nut_t
    assert m.thread_len < m.seat_z0() - (m.pcb_h - m.pcb_t)


def test_pcb_seat_and_support(mic, built):
    m = mic.MicParams()
    sock = built["mic_sockel"]
    zc = m.seat_z0() + m.pcb_t / 2
    # Platine Ø14 hat im Sitz rundum Luft, auch um 90° gedreht
    for angle in range(0, 360, 15):
        a = math.radians(angle)
        assert not _inside(sock, 7.05 * math.cos(a), 7.05 * math.sin(a), zc)
    # Auflage direkt unter dem Platinenrand, Lötaugen (bis 6 mm) frei
    for angle in range(0, 360, 15):
        a = math.radians(angle)
        assert _inside(sock, 6.8 * math.cos(a), 6.8 * math.sin(a), m.seat_z0() - 0.2)
        assert not _inside(sock, m.pad_r_max * math.cos(a), m.pad_r_max * math.sin(a), m.seat_z0() - 0.2)
    # Bauteile der Rückseite (bis 1 mm unter der Platine) haben Platz
    assert m.seat_z0() - (m.pcb_h - m.pcb_t) > m.nut_z1()


def test_cap_holds_foam_and_has_grille(mic, built):
    m = mic.MicParams()
    cap = built["mic_kappe"]
    assert m.cap_d() == pytest.approx(23.1)
    top = m.cap_z1() - m.front_t / 2
    assert not _inside(cap, 0, 0, top)                 # Loch in der Mitte über dem Schallloch
    assert _inside(cap, 8.0, 0, top)                   # außerhalb des Lochgitters geschlossen
    assert not _inside(cap, 0, 0, m.sock_h() + m.foam_h / 2)  # Raum für Schaumstoff
