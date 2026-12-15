"""0.2.1.349: Box-Stückliste ohne Platzhalter, Platinen-Layout vorgemerkt."""
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_stueckliste_vollstaendig() -> None:
    text = (DOCS / "box" / "hardware" / "CARENDMR_BOX_STUECKLISTE.md").read_text(encoding="utf-8")
    assert "nachtragen" not in text
    assert "Amazon" in text
    assert "32 GB" in text and "5 A" in text


def test_platinen_layout_vorgemerkt() -> None:
    text = (DOCS / "offene-punkte.md").read_text(encoding="utf-8")
    assert "Platinen-Layout (KiCad)" in text
    assert "Kabelfarben wie gebaut nachtragen" not in text
