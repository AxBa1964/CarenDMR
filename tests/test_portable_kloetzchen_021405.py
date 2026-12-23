"""0.2.1.405: DigiFunkPortable Entwurf 3 – Klötzchenmodell der portablen Box quer."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "hardware" / "portable" / "cad" / "entwurf3"
sys.path.insert(0, str(CAD))

import kloetzchen as k  # noqa: E402


def test_measured_values_from_axel_and_digifunk():
    assert (k.W, k.H, k.D) == (192.0, 72.0, 87.0)      # 0.2.1.407: 15 mm tiefer
    assert k.SW_PITCH == 19.5 and k.SW_OPENING == 15.2 and k.CAP_HEAD == 14.4 and k.FRONT == 3.0
    assert k.SPEAKER_LUG_PITCH == 37.0 and k.SPEAKER_LUG_HOLE == 2.2
    assert k.LTE == (65.0, 30.5, 28.0) and k.LTE_HOLES == (58.0, 23.0)
    assert k.RJ_PCB == (34.2, 27.0, 1.5) and k.RJ_CUT == (16.6, 13.6)
    assert k.GLASS_TO_ZERO_CONTACTS == 29.0


def test_no_part_outside_and_no_overlap():
    r = k.check()
    assert r["outside"] == [] and r["overlaps"] == []
    assert r["blocked"] == [] and r["otg_fits"]
    assert r["tight"] == []                              # 0.2.1.407: nichts unter 2 mm


def test_nine_keys_with_labels_and_no_relay():
    caps = [p for p in k.PARTS if p.name.startswith("Kappe")]
    assert [c.name.split(" ", 1)[1] for c in caps] == ["F1", "F2", "F3", "F4", "+", "−", "◀", "OK", "▶"]
    names = " ".join(p.name for p in k.PARTS)
    assert "Relais" not in names and "PTT" not in names and "RJ45-Buchse (MIC)" in names


def test_plugs_cables_and_straight_usb_a():
    """0.2.1.406: Micro-USB am Zero, SD-Karte, gerader USB-A, Durchbrüche."""
    names = [p.name for p in k.PARTS]
    for needle in ("Micro-USB USB + Knick", "Micro-USB PWR + Knick", "SD-Karte (Zugang nur offen)",
                   "USB-A LED-Seite, Litzen +/−"):
        assert needle in names, needle
    assert not any("Winkel" in n or "USB-A gerade" in n for n in names)   # 0.2.1.407: Litzen direkt angelötet
    assert set(k.PASSAGES) == {"D1 OTG-Kabel", "D2 LTE/Ton/Strom rechts", "D3 Akku/Schalter → Verteiler"}
    over = next(p for p in k.PARTS if p.name == "IP5328P Buchsen-Überstand").box
    assert over[0] - k.IN_X[0] <= 1.0        # 0.2.1.407: USB-C-Ladebuchse direkt hinter der linken Wand


def test_speaker_domes_outside_body():
    spk = next(p for p in k.PARTS if p.name == "Lautsprecher").box
    for p in k.PARTS:
        if p.name.startswith("Schraubdom LS"):
            assert p.box[5] <= spk[4] or p.box[4] >= spk[5], p.name


def test_lte_header_not_against_battery():
    lte = next(p for p in k.PARTS if p.name.startswith("LTE A7670X")).box
    bat = next(p for p in k.PARTS if p.name.startswith("Akku")).box
    assert k._gap(lte, bat) >= 10.0


def test_pictures_and_docs():
    for name in ("front", "oben", "seite", "hinten", "explosion"):
        assert (CAD / f"kloetzchen_{name}.png").is_file(), name
    assert not list(CAD.glob("*.stl")) and not list(CAD.glob("*.3mf"))
    readme = (CAD / "README.md").read_text(encoding="utf-8")
    assert "192 × 72 × 87" in readme and "keine Druckdateien" in readme and "Einbaureihenfolge" in readme
    sheet = (ROOT / "docs" / "portable" / "hardware" / "HARDWARE_PORTABLE.md").read_text(encoding="utf-8")
    assert "entwurf3" in sheet and "39,2" in sheet and "58 × 23" in sheet
    assert "entwurf3" in (ROOT / "docs" / "DOKU_UEBERSICHT.md").read_text(encoding="utf-8")


def test_logo_under_display_with_full_height_seven():
    """0.2.1.407: „DigiFunk Portable“ (Pacifico wie DigiFunk) + „by DK7EE“ fett, die 7 in Versalhöhe."""
    assert k.LOGO_FONT.is_file()
    lay = k.logo_layout()
    disp = k.PARTS[0].box
    assert lay["seven_ratio"] >= 0.95
    assert disp[0] <= lay["x0"] and lay["x1"] <= disp[1]
    assert lay["z0"] >= 2.5 and lay["z1"] < disp[4]
    caps = [p.box for p in k.PARTS if p.name.startswith("Kappe")]
    assert min(c[4] for c in caps) >= lay["z1"] - 1.0
