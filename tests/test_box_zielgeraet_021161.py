"""0.2.1.161: Zielgerät der Box ist der Raspberry Pi 4B."""
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_konzept_nennt_pi4b_als_ziel() -> None:
    text = (DOCS / "CARENDMR_BOX_KONZEPT.md").read_text(encoding="utf-8")
    assert "**Zielgerät: Raspberry Pi 4 Model B**" in text
    assert "Zero 2 W: kein Ziel mehr" in text
    assert "Zielgerät später ggf. Raspberry Pi Zero 2 W" not in text


def test_offene_punkte_nennen_pi4b_als_ziel() -> None:
    text = (DOCS / "offene-punkte.md").read_text(encoding="utf-8")
    assert "Zielgerät der Box: Raspberry Pi 4B" in text
