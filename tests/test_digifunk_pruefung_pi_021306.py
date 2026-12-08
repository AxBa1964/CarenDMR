"""0.2.1.306: Prüfung Pi-Sockel 08.12.2026 – Lochbild quer 49,1, Kabelöffnung 14 × 8, Prüfteile schlank."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "hardware" / "digifunk" / "cad" / "gehaeuse.py"
OUT = ROOT / "hardware" / "digifunk" / "cad" / "out_gehaeuse"


def test_corrected_values():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "PI_HOLE_PITCH_Y = 49.1" in source
    assert "CABLE_OPENING = (14.0, 8.0)" in source
    assert "CABLE_OPENING_R = 2.0" in source


def test_test_parts_are_slim():
    source = SCRIPT.read_text(encoding="utf-8")
    block = source[source.index("def pruef_pi_sockel"):source.index("def pruef_kabel")]
    assert "_box(0, 100" not in block            # keine volle Platte mehr
    assert (OUT / "stl" / "pruef_kabel.stl").is_file()
    # schlanker Druck: deutlich kleiner als die alte Platte (100 × 72 × 2)
    assert (OUT / "stl" / "pruef_pi_sockel.stl").stat().st_size < 400_000
