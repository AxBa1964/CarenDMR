"""0.2.1.373: Gestaltete PDF-Anleitung für Prüfer des FM-Funknetzes (statt Anleitung.txt)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "docs" / "box" / "software" / "CarenFM-Simulator_Anleitung.pdf"
MAKER = (ROOT / "packaging" / "make_carenfm_anleitung.py").read_text(encoding="utf-8")
SHOTS = (ROOT / "packaging" / "make_carenfm_screenshots.py").read_text(encoding="utf-8")


def test_pdf_liegt_im_repo_und_ist_ein_pdf():
    data = PDF.read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 50_000


def test_bilder_fuer_die_anleitung_vorhanden():
    for name in ("box_foto.jpg", "simulator_fenster_windows.png", "web_erststart.png",
                 "web_fm_funknetz.png", "dashboard_durchgaenge.png"):
        assert (ROOT / "docs" / "bilder" / "carenfm" / name).is_file(), name
        assert f'"{name}"' in MAKER


def test_anleitung_nennt_die_regeln_und_die_sperre():
    for text in ("kein VOX, kein Selbstauftasten", "höchstens 120 Sekunden", "höchstens 30 Talkgroups",
                 "Diese Version empfängt im FM-Funknetz nur.", "http://localhost:8080",
                 "github.com/AxBa1964/CarenDMR"):
        assert text in MAKER, text


def test_screenshots_ohne_echte_zugangsdaten():
    assert '"RUFZEICHEN-APP"' in SHOTS
    assert "auth_key" not in SHOTS.split("def web_pages", 1)[1]


def test_fm_seite_nennt_kein_festes_box_rufzeichen():
    from carendmr.box.web import pages

    html = pages.fm_page({"callsign": ""}, csrf="")
    assert "Für die Box gilt das" not in html
    assert "Rufzeichen und Key vergibt der Betreiber" in html
