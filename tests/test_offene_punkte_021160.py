"""0.2.1.160: docs/offene-punkte.md ist aktuell und gegliedert."""
from pathlib import Path

from carendmr.version import __version__

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8")


def test_offene_punkte_nennt_aktuelle_version() -> None:
    assert f"Version {__version__}." in TEXT.splitlines()[2]


def test_offene_punkte_hat_die_bloecke() -> None:
    for heading in (
        "## Stand in Kürze",
        "## 1. Tests am Pi (Nutzer)",
        "## 2. Box-Software",
        "## 3. Hardware",
        "## 4. FM-Funknetz",
        "## 5. Desktop-Client und Release (Nutzer)",
        "## Offene Entscheidungen",
        "## Ideen / später",
    ):
        assert heading in TEXT, heading


def test_offene_punkte_enthaelt_notizen_der_parallelzweige() -> None:
    assert "CJMCU-2317" in TEXT
    assert "YSF/C4FM" in TEXT
