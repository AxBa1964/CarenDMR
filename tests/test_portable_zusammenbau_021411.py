"""0.2.1.411: Zusammenbau-Anleitung DigiFunkPortable Entwurf 3."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "portable" / "hardware" / "ZUSAMMENBAU_ENTWURF3.md"


def test_doc_exists_and_listed():
    assert DOC.is_file()
    assert "ZUSAMMENBAU_ENTWURF3.md" in (ROOT / "docs" / "DOKU_UEBERSICHT.md").read_text(encoding="utf-8")


def test_key_pins_free_of_display_and_uart():
    from carendmr.portable.config import DISPLAY_GPIOS, DEFAULT_PTT_GPIO
    keys = {5, 6, 12, 13, 19, 16, 26, 20, 21}
    assert not keys & set(DISPLAY_GPIOS)
    assert DEFAULT_PTT_GPIO not in keys and not keys & {14, 15}
    text = DOC.read_text(encoding="utf-8")
    for pin, gpio in ((29, 5), (31, 6), (32, 12), (33, 13), (35, 19), (36, 16), (37, 26), (38, 20), (40, 21)):
        assert f"| {pin} | {gpio} |" in text


def test_images_exist():
    text = DOC.read_text(encoding="utf-8")
    for name in ("gehaeuse_front.png", "gehaeuse_explosion.png", "gehaeuse_vorne_innen.png", "gehaeuse_hinten_innen.png"):
        assert name in text
        assert (ROOT / "hardware" / "portable" / "cad" / "entwurf3" / name).is_file()


def test_front_soldering_0_2_1_412():
    text = DOC.read_text(encoding="utf-8")
    assert "vorn an die Stifte" in text and "Fuß" in text
