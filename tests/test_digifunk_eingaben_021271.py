"""0.2.1.271: Rufzeichen nur groß, Uhrzeit mit Maske – am Gerät und in der Web-Verwaltung."""
from __future__ import annotations

import re
from pathlib import Path

from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_web_021269 import Pump, login, make_app

ROOT = Path(__file__).resolve().parents[1]
PAGES = (ROOT / "carendmr" / "digifunk" / "pages.py").read_text(encoding="utf-8")


def _dialog(**options):
    from carendmr.digifunk.dialogs import TextDialog

    return TextDialog(None, "de", "Test", options.pop("value", ""), **options)


def test_rufzeichen_wird_beim_tippen_gross(qt):
    dialog = _dialog(callsign=True)
    for char in "do4":
        dialog.keyboard.type_text(char)
    dialog.edit.insert("adk")           # wie eine USB-Tastatur
    assert dialog.edit.text() == "DO4ADK" and dialog.text == "DO4ADK"


def test_rufzeichen_tastatur_zeigt_grossbuchstaben_ohne_umschalttaste(qt):
    from carendmr.digifunk.keyboard import SHIFT

    dialog = _dialog(callsign=True)
    assert "Q" in dialog.keyboard.keys and "q" not in dialog.keyboard.keys
    assert not dialog.keyboard.keys[SHIFT].isEnabled()


def test_vorhandenes_rufzeichen_wird_gross_angezeigt(qt):
    assert _dialog(callsign=True, value="dl1abc").edit.text() == "DL1ABC"


def test_normale_eingabe_bleibt_wie_sie_ist(qt):
    dialog = _dialog()
    dialog.edit.insert("Klubstation")
    assert dialog.text == "Klubstation" and "q" in dialog.keyboard.keys


def test_uhrzeit_maske_nur_ziffern(qt):
    dialog = _dialog(clock=True)
    assert dialog.edit.displayText() == "__:__"
    assert set(dialog.keyboard.keys) <= set("0123456789⌫")
    for char in "1900":
        dialog.keyboard.type_text(char)
    assert dialog.edit.displayText() == "19:00" and dialog.text == "19:00"


def test_uhrzeit_buchstaben_werden_abgewiesen(qt):
    dialog = _dialog(clock=True)
    dialog.edit.insert("19ab")
    assert dialog.edit.displayText() == "19:__"


def test_uhrzeit_ersetzt_den_alten_wert_beim_tippen(qt):
    dialog = _dialog(clock=True, value="19:30")
    assert dialog.edit.displayText() == "19:30"
    for char in "2005":
        dialog.keyboard.type_text(char)
    assert dialog.text == "20:05"


def test_unvollstaendige_uhrzeit_wird_abgelehnt(qt):
    import pytest

    from carendmr.digifunk.rounds import RoundsError, parse_time

    dialog = _dialog(clock=True)
    dialog.keyboard.type_text("7")
    with pytest.raises(RoundsError):
        parse_time(dialog.text)


def test_eingabestellen_nutzen_die_masken():
    assert PAGES.count("callsign=True") >= 4    # Sperren, Beobachten/Suchen, Rückruf, QRZ-Benutzer
    assert 'hint=tr("blk.enter_hint", self.language), callsign=True' in PAGES
    assert 'hint=tr("cb.enter_hint", self.language), callsign=True' in PAGES
    assert 'hint=tr("rnd.time_hint", self.language), clock=True' in PAGES   # Funkrunden
    assert "clock=True)" in PAGES                                            # Nachtbetrieb


def test_hinweis_zur_uhrzeit():
    from carendmr.digifunk.i18n import tr

    assert tr("rnd.time_hint", "de") == "Nur Ziffern: 1930 für 19:30 Uhr"


# --- Web-Verwaltung -----------------------------------------------------------------

def _pattern(html: str) -> str:
    return re.search(r'pattern="([^"]+)"', html).group(1)


def test_web_rufzeichenfeld():
    from carendmr.digifunk.web import _masked_field

    html = _masked_field("station", "Rufzeichen oder DMR-ID", kind="callsign")
    assert 'autocapitalize="characters"' in html and "text-transform: uppercase" in html
    pattern = _pattern(html)
    # Browser prüfen mit dem v-Flag: „/“ und „-“ müssen in der Klasse maskiert sein.
    assert "\\/" in pattern and "\\-" in pattern
    for ok in ("DO4ADK", "dl1abc", "DL1ABC/P", "2621234"):
        assert re.fullmatch(pattern, ok), ok
    for bad in ("DO 4ADK", "D!", "AB"):
        assert not re.fullmatch(pattern, bad), bad


def test_web_tg_feld_nur_ziffern():
    from carendmr.digifunk.web import _masked_field

    html = _masked_field("talkgroup", "TG-Nummer", kind="talkgroup")
    assert 'inputmode="numeric"' in html
    assert re.fullmatch(_pattern(html), "262") and not re.fullmatch(_pattern(html), "26a")


def test_web_seiten_nutzen_die_felder(tmp_path):
    app, bridge, *_ = make_app(tmp_path)
    pump = Pump(bridge)
    try:
        from carendmr.digifunk.web import Request

        cookies, csrf = login(app)
        assert 'inputmode="numeric"' in app.handle(Request("GET", "/", cookies=cookies)).body
        assert 'inputmode="numeric"' in app.handle(Request("GET", "/favoriten", cookies=cookies)).body
        body = app.handle(Request("GET", "/listen", cookies=cookies)).body
        assert body.count('autocapitalize="characters"') == 2
        body = app.handle(Request("POST", "/listen", {"list": "beobachten", "action": "add",
                                                      "station": "do4adk", "csrf": csrf}, cookies)).body
        assert "DO4ADK eingetragen." in body
    finally:
        pump.stop()
