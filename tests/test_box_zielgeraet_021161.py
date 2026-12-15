"""0.2.1.161: Zielgerät der Box ist der Raspberry Pi 4B."""
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_konzept_nennt_pi4b_als_ziel() -> None:
    text = (DOCS / "box" / "CARENDMR_BOX_KONZEPT.md").read_text(encoding="utf-8")
    assert "**Zielgerät: Raspberry Pi 4 Model B**" in text
    assert "Zero 2 W: kein Ziel mehr" in text
    assert "Zielgerät später ggf. Raspberry Pi Zero 2 W" not in text


def test_offene_punkte_nennen_pi4b_als_ziel() -> None:
    text = (DOCS / "offene-punkte.md").read_text(encoding="utf-8")
    assert "Zielgerät der Box: Raspberry Pi 4B" in text


def test_pi5_als_option_vermerkt() -> None:
    """0.2.1.162: Pi 5 nur als Option, Ziel bleibt Pi 4B.

    Seit 0.2.1.231 nicht mehr in den offenen Punkten: Der Pi 5 ist jetzt DigiFunk.
    """
    for name in ("box/CARENDMR_BOX_KONZEPT.md",):
        text = (DOCS / name).read_text(encoding="utf-8")
        assert "Option Raspberry Pi 5" in text, name
