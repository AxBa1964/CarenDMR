"""0.2.1.395: DigiFunkPortable – Verdrahtungsplan Tisch-Prototyp mit Zeichnungen."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / "hardware" / "portable"
DOC = ROOT / "docs" / "portable" / "hardware" / "VERDRAHTUNG_PORTABLE.md"


def _pins():
    spec = importlib.util.spec_from_file_location("portable_verdrahtung", HW / "verdrahtung_zeichnen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.PINS


def test_drawings_present():
    for name in ("verdrahtung_pinleiste", "verdrahtung_uebersicht"):
        assert (HW / f"{name}.svg").is_file(), name
        assert (HW / f"{name}.png").is_file(), name


def test_ptt_matches_software_and_display_pins_untouched():
    from carendmr.portable.config import DISPLAY_GPIOS, PortableConfig

    pins = _pins()
    assert pins[7][0] == f"GPIO{PortableConfig().ptt_gpio}"
    soldered = {p for p, (_, _, kind) in pins.items() if kind in ("ptt", "uart", "5v", "gnd")}
    assert soldered == {7, 8, 9, 10}      # 0.2.1.401: Zero-Strom über Micro-USB PWR, Pin 4/6 frei
    for pin, (name, _, kind) in pins.items():
        if name.startswith("GPIO"):
            gpio = int(name[4:].split()[0])
            if gpio in DISPLAY_GPIOS:
                assert kind == "display", pin


def test_doc_has_four_stages_and_links():
    text = DOC.read_text(encoding="utf-8")
    for needle in ("## Stufe 1", "## Stufe 2", "## Stufe 3", "## Stufe 4", "verdrahtung_uebersicht.png",
                   "verdrahtung_pinleiste.png", "dtoverlay=disable-bt", "Netzteil vom Zero abziehen"):
        assert needle in text, needle
    assert "VERDRAHTUNG_PORTABLE.md" in (ROOT / "docs" / "DOKU_UEBERSICHT.md").read_text(encoding="utf-8")
