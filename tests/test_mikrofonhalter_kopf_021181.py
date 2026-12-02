"""0.2.1.181: Prüfschablone Mikrofonkopf – Modul mit gesteckten Dupont-Steckern passt."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "mikrofon" / "cad"


@pytest.fixture(scope="module")
def halter():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("mikrofonhalter", CAD / "mikrofonhalter.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["mikrofonhalter"] = module
    spec.loader.exec_module(module)
    return module


def _modul(cq, k, z_shift=0.0):
    """Platine Ø14 auf der Auflage + 2 × 3 Steckergehäuse darunter."""
    z_pcb = k.seat_z0() + z_shift
    teile = cq.Workplane("XY").workplane(offset=z_pcb).circle(k.pcb_d / 2).extrude(k.pcb_t)
    for x in (-k.row_pitch / 2, k.row_pitch / 2):
        for i in range(k.pins_per_row):
            y = (i - (k.pins_per_row - 1) / 2) * k.pin_pitch
            teile = teile.union(
                cq.Workplane("XY").workplane(offset=z_pcb - k.plug_depth)
                .center(x, y).rect(k.housing, k.housing).extrude(k.plug_depth))
    return teile


def test_modul_passt_ohne_ueberschneidung(halter) -> None:
    import cadquery as cq
    k = halter.KopfParams()
    teil = halter.kopf_pruefschablone(k)
    assert teil.val().isValid()
    schnitt = teil.intersect(_modul(cq, k))
    volumen = schnitt.val().Volume() if schnitt.solids().size() else 0.0
    assert volumen < 1e-3, volumen


def test_platine_liegt_auf(halter) -> None:
    import cadquery as cq
    k = halter.KopfParams()
    teil = halter.kopf_pruefschablone(k)
    tiefer = cq.Workplane("XY").workplane(offset=k.seat_z0() - 0.3).circle(k.pcb_d / 2).extrude(0.3)
    assert teil.intersect(tiefer).val().Volume() > 1.0   # Auflage vorhanden


def test_masse_passen_zur_messung(halter) -> None:
    k = halter.KopfParams()
    assert k.pcb_d == 14.0 and k.row_pitch == 8.0
    assert 17.0 <= k.plug_depth <= 18.5
    assert k.shaft_x() >= k.row_pitch + k.housing + 0.5
    assert k.shaft_y() >= k.pins_per_row * k.pin_pitch + 0.5
    # Schacht passt in den Platinensitz (Ecken), Wand bleibt stehen
    assert (k.shaft_x() ** 2 + k.shaft_y() ** 2) ** 0.5 < k.seat_d()
    assert k.wall >= 1.5
