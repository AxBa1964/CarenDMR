"""Steckplan der Box wie gebaut (0.2.1.168 ff., Stand 0.2.1.172).

Ton und Mikrofon über I2S (Overlay googlevoicehat-soundcard), Verteiler aus
Stiftleiste statt Y-Kabel oder Wago-Klemmen, Vibration auf Pin 26.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT / "hardware" / "box"
DOC = (BOX / "VERDRAHTUNG_PI4B.md").read_text(encoding="utf-8")

AM_PI = {
    1: "Mikrofon **VDD**", 2: "**5-V-Verteiler**", 12: "**Takt-Verteiler BCLK**",
    14: "Mikrofon **GND**", 20: "**Masse-Verteiler**", 26: "Vibrationsmodul **IN**",
    30: "Vibrationsmodul **GND**", 32: "Taste **− leiser**", 34: "Leitung vom **Masse-Verteiler**",
    35: "**Takt-Verteiler LRC**", 38: "Mikrofon **SD**", 39: "Mikrofon **L/R**",
    40: "Verstärker **DIN**",
}


def _abschnitt(start: str, ende: str) -> str:
    a = DOC.index(start)
    return DOC[a:DOC.index(ende, a)]


def test_abhakliste_ein_kabel_pro_pin() -> None:
    liste = _abschnitt("**Am Pi**", "**Auf den Verteilern**")
    pins = [int(p) for p in re.findall(r"^\| ☐ \| (\d+) \|", liste, re.M)]
    assert sorted(pins) == sorted(AM_PI), pins
    for pin, text in AM_PI.items():
        assert re.search(rf"^\| ☐ \| {pin} \| {re.escape(text)}", liste, re.M), (pin, text)
    assert 36 not in pins


def test_verteiler() -> None:
    verteiler = _abschnitt("**Auf den Verteilern**", "## 6.")
    for zeile in ("| ☐ | 5 V (Pin 2) | Verstärker **Vin**, Vibrationsmodul **VCC** |",
                  "| ☐ | BCLK (Pin 12) | Verstärker **BCLK**, Mikrofon **SCK** |",
                  "| ☐ | LRC (Pin 35) | Verstärker **LRC**, Mikrofon **WS** |",
                  "| ☐ | Masse (Pin 20) | Verstärker **GND**, Leitung zu Pin 34 |"):
        assert zeile in verteiler, zeile
    assert "Keine Wago-Klemmen" in DOC
    assert "angelötet" not in DOC and "Lötpunkt" not in DOC


def test_keine_tasten_auf_belegten_pins() -> None:
    tasten = {int(p) for p in re.findall(r"^\| [^|]+ \| \*\*(\d+)\*\* \| \d+ \| `", DOC, re.M)}
    assert len(tasten) == 12
    assert not tasten & (set(AM_PI) - {32} | {36})


def test_offene_punkte() -> None:
    assert "`--box-selftest` vorerst nicht benutzen" in DOC
    offen = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8")
    assert "**Selbsttest reparieren**" in offen
    assert "**Mikrofon: Schwanenhals entfällt (Wunsch 02.12.2026)**" in offen
    assert "74HC125" in offen and "74HC125" in DOC


def test_zeichnungen_passen(tmp_path) -> None:
    subprocess.run([sys.executable, str(BOX / "verdrahtung_zeichnen.py"), str(tmp_path)],
                   check=True, capture_output=True)
    for name in ("verdrahtung_pinleiste.svg", "verdrahtung_uebersicht.svg"):
        assert (tmp_path / name).read_text(encoding="utf-8") == \
            (BOX / name).read_text(encoding="utf-8"), name
    pins = (BOX / "verdrahtung_pinleiste.svg").read_text(encoding="utf-8")
    for label in ("5-V-Verteiler", "Mikrofon SD", "Vibration IN", "frei lassen (Overlay SD_MODE)"):
        assert label in pins, label
