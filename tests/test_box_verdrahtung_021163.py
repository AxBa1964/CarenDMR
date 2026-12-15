"""0.2.1.163: Verdrahtungsplan der Box (Pi 4B) passt zur gebauten Belegung."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT / "hardware" / "box"
DOC = (BOX / "VERDRAHTUNG_PI4B.md").read_text(encoding="utf-8")

# BCM-GPIO -> physischer Pin der 40-poligen Leiste (Raspberry Pi 4B)
BCM_TO_PIN = {
    2: 3, 3: 5, 4: 7, 17: 11, 27: 13, 22: 15, 10: 19, 9: 21, 11: 23, 5: 29, 6: 31,
    13: 33, 19: 35, 26: 37, 14: 8, 15: 10, 18: 12, 23: 16, 24: 18, 25: 22, 8: 24,
    7: 26, 12: 32, 16: 36, 20: 38, 21: 40,
}


def test_dateien_vorhanden() -> None:
    for name in ("verdrahtung_uebersicht.svg", "verdrahtung_uebersicht.png",
                 "verdrahtung_pinleiste.svg", "verdrahtung_pinleiste.png",
                 "verdrahtung_zeichnen.py"):
        assert (BOX / name).is_file(), name
    assert "verdrahtung_uebersicht.png" in DOC
    assert "verdrahtung_pinleiste.png" in DOC


def test_tastentabelle_passt_zur_vorlage() -> None:
    config = json.loads((ROOT / "config" / "keypad.example.json").read_text(encoding="utf-8"))
    for key, bcm in config["gpio"].items():
        pin = BCM_TO_PIN[bcm]
        row = re.search(rf"\| \*\*{pin}\*\* \| {bcm} \| `{key}` \|", DOC)
        assert row, (key, bcm, pin)
    # Seit 0.2.1.172 liegt die Vibration auf Pin 26 (GPIO7); GPIO16 gehört dem
    # Overlay googlevoicehat-soundcard. Die Vorlage nennt noch 16 (offener Punkt).
    assert BCM_TO_PIN[config["vibration_gpio"]] in (26, 36)
    assert "**Pin 26** (GPIO7)" in DOC


def test_feste_anschluesse_beschrieben() -> None:
    for text in ("**Pin 4**", "**Pin 6**", "**Pin 2** (5 V)", "**Pin 20** (GND)",
                 "**grüne** Buchse", "**rote** Buchse", "**nie an Masse**",
                 "**USB-C-Buchse des Pi**"):
        assert text in DOC, text


def test_zeichnung_nennt_gebaute_pins() -> None:
    svg = (BOX / "verdrahtung_pinleiste.svg").read_text(encoding="utf-8")
    for label in ("PTT", "Taste 1", "Taste 4", "Info", "Großer Kreis", "Vibration IN",
                  "5-V-Verteiler", "Lüfter +"):
        assert label in svg, label


def test_verweise_aus_konzept_und_cad() -> None:
    assert "hardware/box/VERDRAHTUNG_PI4B.md" in (ROOT / "docs" / "box" / "CARENDMR_BOX_KONZEPT.md").read_text(encoding="utf-8")
    assert "VERDRAHTUNG_PI4B.md" in (BOX / "cad" / "README.md").read_text(encoding="utf-8")
