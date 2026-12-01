"""0.2.1.171: Overlay max98357a nur mit no-sdmode – sonst belegt es GPIO4 (PTT)."""
import re
from pathlib import Path

from carendmr.box.keypad.config import DEFAULT_GPIO

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "hardware" / "box" / "VERDRAHTUNG_PI4B.md").read_text(encoding="utf-8")


def test_ptt_liegt_auf_gpio4() -> None:
    # Wäre PTT nicht mehr auf GPIO4, müsste der Hinweis überarbeitet werden.
    assert DEFAULT_GPIO["ptt"] == 4


def test_overlay_immer_mit_no_sdmode() -> None:
    zeilen = re.findall(r"dtoverlay=max98357a[^`\s]*", DOC)
    assert zeilen, "Overlay-Zeile fehlt"
    assert all(z == "dtoverlay=max98357a,no-sdmode" for z in zeilen), zeilen
    assert "GPIO busy" in DOC


def test_overlay_fuer_ton_und_mikrofon() -> None:
    # 0.2.1.172: eine Karte für Wiedergabe und Aufnahme; sie belegt GPIO16.
    assert "**`dtoverlay=googlevoicehat-soundcard`**" in DOC
    assert "| 36 | GPIO16 | frei lassen (Overlay: SD_MODE) |" in DOC
    assert "| 26 | GPIO7 | **Vibration IN** |" in DOC
