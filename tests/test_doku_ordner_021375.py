"""0.2.1.375: Doku nach Bausteinen geordnet (Software/Hardware), Hardware-Blätter, Gerätevergleich."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def test_ordner_je_baustein() -> None:
    for sub in ("box/software", "box/hardware", "digifunk/software", "digifunk/hardware",
                "pc-client/software", "pc-client/hardware", "kern", "archiv"):
        assert (DOCS / sub).is_dir(), sub


def test_docs_wurzel_nur_einstiegsdateien() -> None:
    files = sorted(p.name for p in DOCS.iterdir() if p.is_file())
    assert files == ["DOKU_UEBERSICHT.md", "GERAETE_VERGLEICH.md", "offene-punkte-digifunk.md", "offene-punkte.md"]
    assert not (ROOT / "ROADMAP.md").exists()
    assert (DOCS / "archiv" / "ROADMAP.md").is_file()


def test_hardware_blaetter_mit_weg_zur_platine() -> None:
    for rel in ("box/hardware/HARDWARE_BOX.md", "digifunk/hardware/HARDWARE_DIGIFUNK.md",
                "pc-client/hardware/HARDWARE_PC_CLIENT.md"):
        text = (DOCS / rel).read_text(encoding="utf-8")
        assert "## Weg zur Platine" in text, rel
        assert "offen" in text, rel


def test_box_blatt_ohne_usb_soundkarte() -> None:
    text = (DOCS / "box" / "hardware" / "HARDWARE_BOX.md").read_text(encoding="utf-8")
    assert "**keine USB-Soundkarte**" in text
    assert "googlevoicehat-soundcard" in text
    assert "Raspberry Pi 4 Model B" in text
    assert "Pi 5" not in text


def test_vergleich_trennt_box_und_digifunk() -> None:
    text = (DOCS / "GERAETE_VERGLEICH.md").read_text(encoding="utf-8")
    assert "| USB-Soundkarte | **nein** | ja |" in text
    for path in re.findall(r"`((?:docs|hardware)/[^`*]+?\.md)`", text):
        assert (ROOT / path).is_file(), path


def test_keine_alten_doku_pfade_im_code() -> None:
    alt = re.compile(r"docs/(CARENDMR_BOX_|DIGIFUNK_|FM_|TASTENFELD|RELEASE_BUILD|ARCHITECTURE|DECISIONS|UPSTREAM|ENTWICKLUNG|YSF\.md)")
    for folder in ("carendmr", "packaging", "tools", "hardware"):
        for p in (ROOT / folder).rglob("*"):
            # box/favorites.py nutzt DigiFunk mit – dort bewusst nichts geändert (alter Pfad im Kommentar).
            if p.name == "favorites.py" and p.parent.name == "box":
                continue
            if p.suffix in (".py", ".sh", ".ps1", ".spec", ".md", ".conf") and p.is_file():
                assert not alt.search(p.read_text(encoding="utf-8", errors="ignore")), p
