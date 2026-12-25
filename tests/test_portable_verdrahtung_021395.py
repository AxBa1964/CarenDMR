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


def test_pinleiste_vorn_und_tasten_0_2_1_417():
    import importlib.util
    spec = importlib.util.spec_from_file_location("portable_verdrahtung_417", HW / "verdrahtung_zeichnen.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    keys = {29: "F1", 31: "F2", 32: "F3", 33: "F4", 35: "+", 36: "−", 37: "◀", 38: "OK", 40: "▶"}
    for pin, label in keys.items():
        assert m.PINS[pin][1] == f"Taste {label}" and m.PINS[pin][2] == "taste"
    for pin in (30, 34, 39):
        assert m.PINS[pin][0] == "GND" and m.PINS[pin][2] == "frei"
    vorn, unten = m.pinleiste("vorn"), m.pinleiste("unten")
    assert "Stiftseite" in vorn and "Display-Buchse" in vorn and "Lötseite" in unten
    assert (HW / "verdrahtung_pinleiste_vorn.png").is_file()
