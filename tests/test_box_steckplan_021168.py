"""0.2.1.168: Steckplan der Box wie gebaut – ein Kabel pro Pin, Abzweige am Verstärker."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT / "hardware" / "box"
DOC = (BOX / "VERDRAHTUNG_PI4B.md").read_text(encoding="utf-8")

ERWARTET = {
    1: "Mikrofon **VDD**", 2: "Verstärker **Vin**", 12: "Verstärker **BCLK**",
    14: "Mikrofon **GND**", 20: "Verstärker **GND**", 30: "Vibrationsmodul **GND**",
    32: "Taste **− leiser**", 35: "Verstärker **LRC**", 36: "Vibrationsmodul **IN**",
    38: "Mikrofon **SD**", 39: "Mikrofon **L/R**", 40: "Verstärker **DIN**",
}


def _abhakliste() -> str:
    start = DOC.index("## 5. Steckplan zum Abhaken")
    return DOC[start:DOC.index("## 6.", start)]


def test_abhakliste_ein_kabel_pro_pin() -> None:
    liste = _abhakliste()
    pins = [int(p) for p in re.findall(r"^\| ☐ \| (\d+) \|", liste, re.M)]
    assert len(pins) == len(set(pins)), "Pin doppelt in der Abhakliste"
    for pin, text in ERWARTET.items():
        assert re.search(rf"^\| ☐ \| {pin} \| {re.escape(text)}", liste, re.M), (pin, text)


def test_abzweige_am_verstaerker() -> None:
    liste = _abhakliste()
    for loetpunkt, litze in (("BCLK", "Mikrofon **SCK**"), ("LRC", "Mikrofon **WS**"),
                             ("Vin", "Vibrationsmodul **VCC**")):
        assert f"| ☐ | **{loetpunkt}** | {litze} |" in liste, loetpunkt
    assert "Y-Abzweig" not in DOC
    assert "noch nicht dokumentiert" not in DOC


def test_keine_tasten_auf_belegten_pins() -> None:
    # Tasten-Pins laut Tabelle Abschnitt 7 kollidieren nicht mit dem Steckplan.
    tasten = {int(p) for p in re.findall(r"^\| [^|]+ \| \*\*(\d+)\*\* \| \d+ \| `", DOC, re.M)}
    assert len(tasten) == 12
    belegt = set(ERWARTET) - {32}
    assert not tasten & belegt, tasten & belegt


def test_selbsttest_warnung_steht_drin() -> None:
    assert "`--box-selftest` vorerst nicht benutzen" in DOC
    offen = (ROOT / "docs" / "offene-punkte.md").read_text(encoding="utf-8")
    assert "**Selbsttest reparieren**" in offen


def test_zeichnungen_passen(tmp_path) -> None:
    import subprocess
    subprocess.run([sys.executable, str(BOX / "verdrahtung_zeichnen.py"), str(tmp_path)],
                   check=True, capture_output=True)
    for name in ("verdrahtung_pinleiste.svg", "verdrahtung_uebersicht.svg"):
        assert (tmp_path / name).read_text(encoding="utf-8") == \
            (BOX / name).read_text(encoding="utf-8"), name
    pins = (BOX / "verdrahtung_pinleiste.svg").read_text(encoding="utf-8")
    for label in ("Mikrofon GND", "Mikrofon L/R", "Vibration GND", "Masse Tasten"):
        assert label in pins, label
