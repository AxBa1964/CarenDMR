"""0.2.1.409: DigiFunkPortable Entwurf 3 – Gehäuse aus Klötzchenmodell und Passproben."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad" / "entwurf3"
OUT = CAD / "out" / "3mf"
FILES = ("schale_vorne", "schale_hinten", "trennwand", "ip_traeger", "tastentraeger", "niederhalter", "kappen_alle")
CAPS = ("f1", "f2", "f3", "f4", "plus", "minus", "left", "ok", "right")


def test_print_files_exist():
    for n in FILES:
        assert (OUT / f"{n}.3mf").stat().st_size > 1000, n
    for c in CAPS:
        assert (OUT / f"kappe_{c}.3mf").exists(), c
    for img in ("gehaeuse_front", "gehaeuse_explosion", "gehaeuse_vorne_innen", "gehaeuse_hinten_innen"):
        assert (CAD / f"{img}.png").exists()


def test_readme_lists_all_holders():
    text = (CAD / "README.md").read_text(encoding="utf-8")
    assert "## Gehäuse (0.2.1.409)" in text
    for needle in ("Display mit Zero", "Gateron", "RJ45-Platine", "Lautsprecher", "Verteiler", "IP5328P", "Akku",
                   "Sabrent", "LTE A7670X", "KCD11", "Klebeantenne", "Schalen", "Einbaureihenfolge"):
        assert needle in text, needle


def test_uses_klotz_model_and_probes():
    src = (CAD / "gehaeuse.py").read_text(encoding="utf-8")
    assert "import kloetzchen as K" in src and "import passproben as P" in src
    for needle in ("P.display_wedge_profile", "P.DISP_BOSS_OFF", "P.SPK_BOSS_D", "K.SPEAKER_LUG_PITCH", "P.IP_HOLE_INSET",
                   "K.LTE_HOLES", "P.LIP_GAP", "P.BUMP", "K.RJ_CUT"):
        assert needle in src, needle


def _g():
    pytest.importorskip("manifold3d")
    pytest.importorskip("trimesh")
    pytest.importorskip("matplotlib")
    sys.path.insert(0, str(CAD))
    import gehaeuse
    return gehaeuse


def test_printable_closed_flat():
    g = _g()
    res = g.check()
    for name, r in res.items():
        assert r["watertight"], name
        assert abs(r["zmin"]) < 1e-3, name
        if not name.endswith("/schrift"):
            assert r["pieces"] == 1, name
        limit = g.BRIDGES.get(name.split("/")[0], 0.0)
        assert r["overhang_mm2"] <= limit, (name, r["overhang_mm2"])
        assert max(r["size"][:2]) < 320, name


def test_assembly_without_clash():
    g = _g()
    assert g.assembly() == {}


def test_passprobe_display_no_longer_hits_display():
    g = _g()
    p = g.P
    b, _ = p.display_frame()
    ox = 3.5 + p.RIB_W + p.CLEAR
    oy = p.DISP_BOSS_OFF + p.BOSS_D / 2 + 2.0
    disp = p.box(ox, ox + 85.5, oy, oy + 56.0, p.FRONT_T, p.FRONT_T + 6.4)
    assert (b ^ disp).volume() < 1e-3


def test_speaker_cable_opening_0_2_1_410():
    """Axel 23.12.: Kabel tritt seitlich aus – Öffnung im Taschenrand (Probe und Gehäuse)."""
    g = _g()
    p, k = g.P, g.K
    spk = g.part("Lautsprecher")
    x = spk[0] - 0.5 - 0.6
    z = (spk[4] + spk[5]) / 2
    probe = g.box(x - 0.3, x + 0.3, k.FRONT + 0.5, k.FRONT + 3.0, z - 4, z + 4)
    assert (g.front_shell() ^ probe).volume() < 1e-3
    assert p.SPK_CABLE_NOTCH >= 10.0


def test_horizontal_thread_holes_round_2_0_mm_0_2_1_410():
    """Axel 23.12. (Probe 2): Tropfenlöcher zu groß – waagerechte Gewindelöcher jetzt rund Ø 2,0."""
    src = (CAD / "gehaeuse.py").read_text(encoding="utf-8") + (CAD / "passproben.py").read_text(encoding="utf-8")
    assert "SCREW_PILOT_H = 2.0" in src
    assert "P.SCREW_PILOT, up=(0, 1, 0)" not in src


def test_probe_feedback_values_0_2_1_410():
    """Axel 23.12.: IP5328P lange Seite 61,5 außen / Loch 3,0; Schalenspiel kleiner; Tastenöffnung gerundet."""
    g = _g()
    p = g.P
    assert abs((65.0 - 2 * p.IP_HOLE_INSET_LONG) - (61.5 - 3.0)) < 1e-6
    assert p.IP_PIN_D < p.IP_HOLE_D
    assert p.LIP_GAP == 0.1
    assert g.KEY_OPEN_R - 1.0 >= 0.4 - 1e-9            # Kappenecke r 1,0 → überall 0,4 Luft
    assert g.passproben_corner_ok() if hasattr(g, "passproben_corner_ok") else p.corner_overlap() < 0.01


def test_tastenausschnitt_16_2_0_2_1_416():
    """Axel 24.12.: je Seite 0,5 mm mehr; Stege und Kappenunterteil bleiben ausreichend."""
    g = _g()
    k = g.K
    assert k.SW_CUT == 16.2 and k.SW_OPENING == 15.2
    assert k.SW_PITCH - k.SW_CUT >= 3.0                 # Steg
    assert k.CAP_BODY > k.SW_CUT                        # Kappe kann vorn nicht durchrutschen
    assert "rounded_opening(cx, cz, K.SW_CUT" in (Path(g.__file__)).read_text(encoding="utf-8")
