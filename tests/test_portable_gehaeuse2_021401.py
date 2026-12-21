"""0.2.1.401: DigiFunkPortable – Gehäuseentwurf 2 mit allen gemessenen Maßen und Haltern."""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad" / "entwurf2"
SCRIPT = CAD / "portable_gehaeuse2.py"


def test_source_keeps_measured_values():
    source = SCRIPT.read_text(encoding="utf-8")
    for needle in ("DISPLAY_TO_ZERO_CONTACTS = 29.0", "LTE_WITH_DUPONT = 22.0", "(12.0, 24.4, 60.0)",
                   "JACK_LEN, JACK_D = 35.0, 9.8", "DISTRIBUTOR = (22.0, 14.0, 22.0)", "(2.0, 15.0, 24.0)",
                   "SPEAKER_LUG_SPAN = 39.4", "SPEAKER_LUG_HOLE = 2.3", "SPEAKER_LUG_DEPTH = 6.4",
                   "(21.0, 0.3, 72.0)", "USB_A_OVERHANG = 3.0", "(32.5, 5.7, 65.0)", "(40.0, 12.0, 65.0)"):
        assert needle in source, needle


def test_files_pictures_and_docs():
    for name in ("schale_vorne", "schale_hinten", "ptt_taste"):
        assert (CAD / "out" / "3mf" / f"{name}.3mf").is_file(), name
    for name in ("schale_vorne", "schale_vorne_schrift", "schale_hinten", "ptt_taste"):
        assert (CAD / "out" / "stl" / f"{name}.stl").is_file(), name
        assert (CAD / "out" / "step" / f"{name}.step").is_file(), name
    for png in ("vorn", "schraeg", "hinten", "innen", "innen_gerade", "explosion"):
        assert (CAD / f"vorschau_{png}.png").is_file(), png
    readme = (CAD / "README.md").read_text(encoding="utf-8")
    assert "64 × 165 × 42" in readme and "H2S" in readme
    sheet = (ROOT / "docs" / "portable" / "hardware" / "HARDWARE_PORTABLE.md").read_text(encoding="utf-8")
    assert "entwurf2" in sheet and "39,4" in sheet and "72 × 21" in sheet


def test_wiring_plan_as_built():
    """Zero-Strom über Micro-USB PWR, Pin 4/6 nicht gelötet (Axel 20.12.)."""
    text = (ROOT / "docs" / "portable" / "hardware" / "VERDRAHTUNG_PORTABLE.md").read_text(encoding="utf-8")
    assert "Pin 4 und 6 sind **nicht** gelötet" in text
    assert "| 4 | Verteiler + |" not in text


@pytest.fixture(scope="module")
def g():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(CAD))
    import portable_gehaeuse2 as mod
    return mod


def _overlap(a, b):
    spans = ((a.x, a.x + a.w, b.x, b.x + b.w), (a.y, a.y + a.d, b.y, b.y + b.d),
             (a.z, a.z + a.h, b.z, b.z + b.h))
    return all(min(a1, b1) - max(a0, b0) > 0.01 for a0, a1, b0, b1 in spans)


def test_parts_do_not_collide(g):
    for a, b in itertools.combinations(g.PARTS, 2):
        assert not _overlap(a, b), (a.name, b.name)


def test_parts_inside_housing(g):
    for p in g.PARTS:
        if p.name == "ein_aus_kcd11":
            continue
        assert g.WALL - 0.01 <= p.x and p.x + p.w <= g.W - g.WALL + 0.01, p.name
        assert g.WALL - 0.01 <= p.y and p.y + p.d <= g.T - g.WALL + 0.01, p.name
        assert g.WALL - 0.01 <= p.z and p.z + p.h <= g.L - g.WALL + 0.01, p.name


def test_stacks_follow_measurements(g):
    assert g.ZERO.y + g.ZERO.d == pytest.approx(g.WALL + 29.0)              # Glas bis Lötkontakte
    assert g.IP5328P.y >= g.ZERO.y + g.ZERO.d + 2.0                          # Luft für die Drähte
    assert g.LTE.y + g.LTE.d - g.DUPONT.y == pytest.approx(22.0)             # LTE mit Dupont
    assert g.SPEAKER.y + g.SPEAKER.d <= g.BATTERY.y
    assert g.SPEAKER_POSTS[1] - g.SPEAKER_POSTS[0] == pytest.approx(39.4 - 2.3)
    assert g.FOIL.x == g.WALL and g.FOIL.z > g.BATTERY.z + g.BATTERY.h       # linke Wand oben (0.2.1.402)
    assert g.FOIL.x + g.FOIL.w < g.ZERO.x


def test_holders_do_not_hit_parts(g):
    h = g.holders()
    for p in g.PARTS:
        assert h.intersect(p.box()).val().Volume() < 0.01, p.name


def test_printable_without_supports(g):
    """0.2.1.402: keine nach unten zeigenden Flächen steiler als 45° in der Rückschale (Rückwand unten),
    außer der kurzen Brücke der Ladebuchse."""
    np = pytest.importorskip("numpy")
    verts, tris = g.halves()["schale_hinten"].val().tessellate(0.05, 0.3)
    v = np.array([(p.x, p.y, p.z) for p in verts])
    f = np.array(tris)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1) / 2
    n = n / np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    height = g.T - (a + b + c)[:, 1] / 3                                        # Druckhöhe über der Platte
    bad = (n[:, 1] > 0.75) & (height > 0.3) & (area > 1e-4)                     # zeigt zur Platte
    centre = ((a + b + c) / 3)[bad]
    usbc = np.abs(centre[:, 0] - (g.W - g.WALL / 2)) < g.WALL                   # Brücke Ladebuchse
    assert area[bad][~usbc].sum() < 2.0


def test_print_files_lie_flat(g):
    """0.2.1.403: STL/3MF druckfertig gedreht (Bambu Studio meldete schwebende Regionen, weil die Schale hochkant
    stand). Vorderschale mit der Front auf der Platte, Schrift darin, Rückschale mit der Rückwand, Taste flach."""
    h = g.halves()
    front, text = g.print_pose("schale_vorne", h["schale_vorne"], g.logo())
    (back,) = g.print_pose("schale_hinten", h["schale_hinten"])
    (key,) = g.print_pose("ptt_taste", g.ptt_key())
    fb, tb, bb, kb = (w.val().BoundingBox() for w in (front, text, back, key))
    assert fb.zlen == pytest.approx(g.SPLIT, abs=0.05) and fb.ylen == pytest.approx(g.L, abs=0.2)
    assert bb.zlen == pytest.approx(g.T - g.SPLIT, abs=0.05)
    assert tb.zmin == pytest.approx(min(fb.zmin, tb.zmin)) and tb.zmax < 1.0          # Schrift unten in der Front
    assert kb.zlen < 6.0
    assert "BOSS_TOP_Y" in SCRIPT.read_text(encoding="utf-8") and "makeCone(\n                0.0" not in SCRIPT.read_text(encoding="utf-8")


def test_print_meshes_are_closed(g):
    """0.2.1.404: Bambu Studio meldete offene/nicht-mannigfaltige Kanten – Ursache war ein Hilfskörper (0,01 mm)
    und ein abgetrenntes Stück der Schrift. Jedes Druckteil ist jetzt ein geschlossenes Netz."""
    trimesh = pytest.importorskip("trimesh")
    import tastenfeld as tf
    h = g.halves()
    for name, body in (("schale_vorne", h["schale_vorne"]), ("schale_hinten", h["schale_hinten"]),
                       ("ptt_taste", g.ptt_key()), ("schrift", g.logo())):
        if name != "schrift":
            assert len(body.solids().vals()) == 1, name
        v, t = tf._mesh(body)
        mesh = trimesh.Trimesh(v, t, process=False)
        assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0, name
