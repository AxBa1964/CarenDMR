"""0.2.1.168/0.2.1.169: Steckplan der Box wie gebaut.

Stand 0.2.1.169: Ton über I2S läuft, 5 V über einen Stiftleisten-Verteiler an
Pin 2, Mikrofon vorerst abgeklemmt (Stufe 2, keine Wago-Klemmen an I2S).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT / "hardware" / "box"
DOC = (BOX / "VERDRAHTUNG_PI4B.md").read_text(encoding="utf-8")

JETZT = {
    2: "**5-V-Verteiler**", 12: "Verstärker **BCLK**", 20: "Masse-Verteiler: Verstärker **GND**",
    30: "Vibrationsmodul **GND**", 32: "Taste **− leiser**", 35: "Verstärker **LRC**",
    36: "Vibrationsmodul **IN**", 40: "Verstärker **DIN**",
}
STUFE2 = {1: "Mikrofon **VDD**", 14: "Mikrofon **GND**", 38: "Mikrofon **SD**",
          39: "Mikrofon **L/R**"}


def _abschnitt(start: str, ende: str) -> str:
    a = DOC.index(start)
    return DOC[a:DOC.index(ende, a)]


def _pins(text: str) -> list[int]:
    return [int(p) for p in re.findall(r"^\| ☐ \| (\d+) \|", text, re.M)]


def test_abhakliste_jetzt_ein_kabel_pro_pin() -> None:
    jetzt = _abschnitt("**Am Pi (jetzt, Ton läuft)**", "**Am 5-V-Verteiler**")
    pins = _pins(jetzt)
    assert sorted(pins) == sorted(JETZT), pins
    for pin, text in JETZT.items():
        assert re.search(rf"^\| ☐ \| {pin} \| {re.escape(text)}", jetzt, re.M), (pin, text)


def test_verteiler_und_stufe2() -> None:
    verteiler = _abschnitt("**Am 5-V-Verteiler**", "**Stufe 2 – Mikrofon**")
    assert "Verstärker **Vin**" in verteiler and "Vibrationsmodul **VCC**" in verteiler
    stufe2 = _abschnitt("**Stufe 2 – Mikrofon**", "## 6.")
    for pin, text in STUFE2.items():
        assert re.search(rf"^\| ☐ \| {pin} \| {re.escape(text)}", stufe2, re.M), (pin, text)
    assert "Takt-Verteiler" in stufe2
    assert "Keine Wago-Klemmen" in DOC
    assert "angelötet" not in DOC and "Lötpunkt" not in DOC
    assert "noch nicht dokumentiert" not in DOC


def test_keine_tasten_auf_belegten_pins() -> None:
    tasten = {int(p) for p in re.findall(r"^\| [^|]+ \| \*\*(\d+)\*\* \| \d+ \| `", DOC, re.M)}
    assert len(tasten) == 12
    belegt = (set(JETZT) | set(STUFE2)) - {32}
    assert not tasten & belegt, tasten & belegt


def test_selbsttest_warnung_und_offene_punkte() -> None:
    assert "`--box-selftest` vorerst nicht benutzen" in DOC
    offen = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8")
    assert "**Selbsttest reparieren**" in offen
    assert "**SCK\n      (Grau) abgezogen**" in offen
    assert "74HC125" in offen and "74HC125" in DOC


def test_zeichnungen_passen(tmp_path) -> None:
    subprocess.run([sys.executable, str(BOX / "verdrahtung_zeichnen.py"), str(tmp_path)],
                   check=True, capture_output=True)
    for name in ("verdrahtung_pinleiste.svg", "verdrahtung_uebersicht.svg"):
        assert (tmp_path / name).read_text(encoding="utf-8") == \
            (BOX / name).read_text(encoding="utf-8"), name
    pins = (BOX / "verdrahtung_pinleiste.svg").read_text(encoding="utf-8")
    for label in ("5-V-Verteiler", "Stufe 2: Mikrofon SD", "Vibration GND", "Masse Tasten"):
        assert label in pins, label
