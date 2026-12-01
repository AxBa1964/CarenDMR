"""0.2.1.164: Box-Ton über I2S (MAX98357A), Taste „leiser“ auf GPIO12."""
import json
from pathlib import Path

from carendmr.box.keypad.config import DEFAULT_GPIO, DEFAULT_VIBRATION_GPIO

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT / "hardware" / "box"
DOC = (BOX / "VERDRAHTUNG_PI4B.md").read_text(encoding="utf-8")
I2S_GPIOS = {18, 19, 20, 21}


def test_leiser_liegt_auf_gpio12() -> None:
    assert DEFAULT_GPIO["quieter"] == 12
    example = json.loads((ROOT / "config" / "keypad.example.json").read_text(encoding="utf-8"))
    assert example["gpio"]["quieter"] == 12


def test_keine_taste_auf_i2s_pins() -> None:
    example = json.loads((ROOT / "config" / "keypad.example.json").read_text(encoding="utf-8"))
    for gpio_map in (DEFAULT_GPIO, example["gpio"]):
        belegt = set(gpio_map.values())
        assert not belegt & I2S_GPIOS, belegt & I2S_GPIOS
        assert len(belegt) == len(gpio_map), "GPIO doppelt belegt"
    assert DEFAULT_VIBRATION_GPIO not in I2S_GPIOS


def test_plan_beschreibt_max98357a() -> None:
    for text in ("| **LRC** | **Pin 35** | GPIO19 |", "| **BCLK** | **Pin 12** | GPIO18 |",
                 "| **DIN** | **Pin 40** | GPIO21 |", "| **Vin** | **Pin 2** (5 V) |",
                 "| **GND** | **Pin 20** (GND) |", "dtoverlay=max98357a"):
        assert text in DOC, text


def test_plan_beschreibt_inmp441_stufe2() -> None:
    # Seit 0.2.1.169: Takt über Stiftleisten-Verteiler an Pin 12/35.
    for text in ("| **SD** | **Pin 38** | GPIO20 |", "| **VDD** | **Pin 1** (3,3 V) |",
                 "| **WS** | Takt-Verteiler an **Pin 35** | GPIO19 |",
                 "| **SCK** | Takt-Verteiler an **Pin 12** | GPIO18 |"):
        assert text in DOC, text


def test_zeichnungen_zeigen_i2s() -> None:
    pins = (BOX / "verdrahtung_pinleiste.svg").read_text(encoding="utf-8")
    for label in ("I2S BCLK", "I2S LRC", "I2S DIN", "− leiser (neu)", "Mikrofon SD"):
        assert label in pins, label
    over = (BOX / "verdrahtung_uebersicht.svg").read_text(encoding="utf-8")
    assert "MAX98357A" in over and "PAM8302" not in over
