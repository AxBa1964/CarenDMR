"""0.2.1.271: Rufzeichen nur groß, Uhrzeit mit Maske – am Gerät (die klassische Web-Verwaltung ist seit
0.2.1.343 ausgebaut, das Studio prüft Eingaben selbst)."""
from __future__ import annotations

from pathlib import Path

from tests.test_digifunk_panel_021225 import qt  # noqa: F401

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
