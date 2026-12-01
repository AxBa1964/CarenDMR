"""0.2.1.164: Mikrofongehäuse druckt ohne Stützen (keine flachen Überhänge)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

CAD = Path(__file__).resolve().parents[1] / "hardware" / "mikrofon" / "cad"


@pytest.fixture(scope="module")
def mic():
    pytest.importorskip("cadquery")
    spec = importlib.util.spec_from_file_location("mikrofon_gehaeuse", CAD / "mikrofon_gehaeuse.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["mikrofon_gehaeuse"] = module
    spec.loader.exec_module(module)
    return module


def _downward_faces(mic, name):
    """Flächen über dem Druckbett, die steiler als 45° nach unten zeigen."""
    m = mic.MicParams()
    part = mic.print_orientation(name, mic.parts(m)[name], m)
    zmin = part.val().BoundingBox().zmin
    found = []
    for face in part.faces().vals():
        try:
            nz, center = face.normalAt().z, face.Center()
        except Exception:  # noqa: BLE001 – Fläche ohne eindeutige Normale
            continue
        if nz < -0.72 and center.z > zmin + 0.01:
            found.append((center, face.Area()))
    return found


@pytest.mark.parametrize("name", ["mic_pruef_mutter", "mic_pruef_platine", "mic_kappe"])
def test_no_overhangs(mic, name):
    assert _downward_faces(mic, name) == []


def test_socket_only_bridge_over_nut_channel(mic):
    m = mic.MicParams()
    faces = _downward_faces(mic, "mic_sockel")
    # einzig erlaubt: die Brücke über dem seitlichen Mutter-Einschub (beidseitig aufgelegt)
    assert len(faces) == 1
    center, _area = faces[0]
    assert center.z == pytest.approx(m.nut_z1(), abs=0.05)
    assert center.x > 0


def test_pruef_mutter_is_open_on_top(mic):
    m = mic.MicParams()
    part = mic.parts(m)["mic_pruef_mutter"]
    assert part.val().BoundingBox().zmax == pytest.approx(m.nut_z1(), abs=0.01)
