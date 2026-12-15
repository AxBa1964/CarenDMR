"""0.2.1.346: Box-Doku beschreibt den gebauten Stand (I2S, keine USB-Soundkarte)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_neue_dateien_vorhanden() -> None:
    for name in ("box/hardware/CARENDMR_BOX_STUECKLISTE.md", "box/CARENDMR_BOX_ABNAHME.md", "DOKU_UEBERSICHT.md"):
        assert (DOCS / name).is_file(), name


def test_einrichtung_nutzt_kartenname() -> None:
    text = _read(DOCS / "box" / "software" / "CARENDMR_BOX_PI_EINRICHTUNG.md")
    assert "## 6. Ton und Mikrofon prüfen (I2S)" in text
    assert "UGREEN-Soundkarte einstecken" not in text
    assert "hw:CARD=sndrpigooglevoi,DEV=0" in text
    # Die feste Kartennummer kommt nur noch als „alt → neu“ vor, nicht als Vorlage.
    assert "slave { pcm \"hw:1,0\"" not in text
    assert "## 13. Bekannte Stolpersteine" in text


def test_konzept_ohne_usb_soundkarte_im_gehaeuse() -> None:
    text = _read(DOCS / "box" / "CARENDMR_BOX_KONZEPT.md")
    assert "Alles in einem Gehäuse:** Pi, USB-Soundkarte" not in text
    assert "keine USB-Soundkarte" in text
    assert "CARENDMR_BOX_STUECKLISTE.md" in text


def test_gehaeuse_readme_kennzeichnet_altstand() -> None:
    text = _read(ROOT / "hardware" / "box" / "cad" / "README.md")
    assert "keine USB-Soundkarte" in text.split("## ", 1)[0]


def test_stueckliste_ohne_soundkarte_als_bauteil() -> None:
    text = _read(DOCS / "box" / "hardware" / "CARENDMR_BOX_STUECKLISTE.md")
    elektronik = text.split("## Elektronik", 1)[1].split("## Gedruckte", 1)[0]
    assert "MAX98357A" in elektronik and "INMP441" in elektronik
    assert "UGREEN" not in elektronik and "PAM8302" not in elektronik


def test_uebersicht_verweist_auf_vorhandene_dateien() -> None:
    import re

    text = _read(DOCS / "DOKU_UEBERSICHT.md")
    for path in re.findall(r"`((?:docs|hardware|packaging|tools)/[^`*]+?\.(?:md|pdf|py|sh|service))`", text):
        assert (ROOT / path).is_file(), path
    assert "CLAUDE.md" in text
    assert "docs/DOKU_UEBERSICHT.md" in _read(ROOT / "CLAUDE.md")
