"""0.2.1.160/0.2.1.231: offene Punkte aktuell und gegliedert (CarenDMR und DigiFunk getrennt)."""
from pathlib import Path

from carendmr.version import __version__

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8")
DIGI = (ROOT / "docs" / "offene-punkte-digifunk.md").read_text(encoding="utf-8")


def test_offene_punkte_nennt_aktuelle_version() -> None:
    assert f"Version {__version__}." in TEXT.splitlines()[2]
    assert f"Version {__version__}." in DIGI


def test_offene_punkte_hat_die_bloecke() -> None:
    for heading in (
        "## Stand in Kürze",
        "## 1. Box: Fehler und Wünsche",
        "## 2. Box-Hardware",
        "## 3. FM-Funknetz",
        "## 4. Desktop-Client und Release (Nutzer)",
        "## Offene Entscheidungen",
        "## Ideen / später",
    ):
        assert heading in TEXT, heading


def test_offene_punkte_enthaelt_notizen_der_parallelzweige() -> None:
    assert "YSF/C4FM" in TEXT


def test_digifunk_hat_eigene_liste_und_box_liste_nur_box() -> None:
    for heading in ("## 1. Pi-Tests (Nutzer)", "## 2. Fehler", "## 3. Wünsche",
                    "## 4. Tischaufbau und Hardware", "## Ideen / später"):
        assert heading in DIGI, heading
    assert "offene-punkte-digifunk.md" in TEXT
    assert "0.2.1.22" not in TEXT          # keine DigiFunk-Tests in der Box-Liste
    assert "Option Raspberry Pi 5" not in TEXT
    assert "[x]" not in TEXT and "[x]" not in DIGI   # Erledigtes gehört in den CHANGELOG
