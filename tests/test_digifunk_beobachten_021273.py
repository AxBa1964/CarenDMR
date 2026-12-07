"""0.2.1.273: Beobachten – „Hinwechseln“, Eintrag ändern, Hinweistext passt auf die Seite."""
from __future__ import annotations

import pytest

from carendmr.digifunk.blocklist import BlocklistError
from carendmr.digifunk.callwatch import CallWatch, Sighting, Watchlist
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


# --- Liste ändern -------------------------------------------------------------------

def test_eintrag_aendern_behaelt_die_stelle(tmp_path):
    watch = Watchlist(tmp_path)
    for text in ("DO4ADX", "DL1ABC", "2621234"):
        watch.add_text(text)
    entry = watch.replace_text(0, "do4adk")
    assert entry.callsign == "DO4ADK"
    assert [e.label() for e in Watchlist(tmp_path).entries()][0] == "DO4ADK"   # gespeichert
    assert len(watch) == 3 and watch.matches(callsign="DO4ADK") and not watch.matches(callsign="DO4ADX")
    assert watch.replace_text(2, "2625555").dmr_id == 2625555


def test_aendern_prueft_eingabe_und_doppelte(tmp_path):
    watch = Watchlist(tmp_path)
    watch.add_text("DO4ADK")
    watch.add_text("DL1ABC")
    with pytest.raises(BlocklistError, match="schon in der Liste"):
        watch.replace_text(0, "DL1ABC")
    with pytest.raises(BlocklistError):
        watch.replace_text(0, "!!")
    with pytest.raises(BlocklistError, match="nicht gefunden"):
        watch.replace_text(5, "DL2XYZ")
    assert watch.replace_text(0, "do4adk").callsign == "DO4ADK"      # sich selbst ersetzen geht


# --- Seite -----------------------------------------------------------------------------

def _page(qt, tmp_path):
    from carendmr.digifunk.pages import WatchPage
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.style import STYLE

    watch = Watchlist(tmp_path)
    watch.add_text("DO4ADX")
    page = WatchPage(None, "de", CallWatch(watch), SettingsStore(tmp_path))
    page.setStyleSheet(STYLE)
    page.resize(1024, 600)
    page.show()
    qt.processEvents()
    return page, watch


def test_seite_aendern_knopf(qt, tmp_path, monkeypatch):
    page, watch = _page(qt, tmp_path)
    asked = []

    def ask(title_key, value=""):
        asked.append((title_key, value))
        return "DO4ADK"

    monkeypatch.setattr(page, "_ask_text", ask)
    assert page.edit_button.text() == "Ändern …" and page.edit_button.isEnabled()
    page.edit_button.click()
    assert asked == [("watch.edit_title", "DO4ADX")]          # alter Wert steht schon im Feld
    assert watch.entries()[0].callsign == "DO4ADK"
    assert page.list_buttons[0].text() == "DO4ADK"


def test_hinweis_ist_ganz_sichtbar(qt, tmp_path):
    from PySide6.QtWidgets import QLabel

    page, _watch = _page(qt, tmp_path)
    hints = [label for label in page.findChildren(QLabel) if label.objectName() == "hint"]
    assert hints
    hint = hints[0]
    assert hint.height() >= hint.heightForWidth(hint.width())        # nichts abgeschnitten
    bottom = hint.mapTo(page, hint.rect().bottomLeft()).y()
    assert bottom <= page.height()


# --- Hauptansicht: Hinwechseln -------------------------------------------------------

def _hit(talkgroup: int) -> Sighting:
    return Sighting("DO4ADK", 2621234, "Axel", talkgroup, "Deutschland", 0.0)


def _window(qt, tmp_path, hits):
    window, backend, panel, hardware = make_panel_window(tmp_path)
    window.resize(1024, 600)
    window.show()
    window.radio.select_talkgroup(91)
    pending = list(hits)

    def take_hits():                     # wie CallWatch: jede Meldung nur einmal
        taken = list(pending)
        pending.clear()
        return taken

    window.callwatch.take_hits = take_hits
    return window, backend


def test_meldung_bietet_hinwechseln_an(qt, tmp_path):
    window, backend = _window(qt, tmp_path, [_hit(262)])               # vorher auf TG 91
    window.report_watch()
    assert "DO4ADK Axel spricht gerade auf TG 262 Deutschland." in window.message_label.text()
    assert window.go_button.isVisibleTo(window) and window.go_button.text() == "Hinwechseln: TG 262"
    window.go_button.click()
    assert backend.connected[-1].talkgroup == 262
    assert window.radio.return_channel is not None                     # „zurück“ führt zurück
    assert not window.go_button.isVisibleTo(window)
    assert "Taste „zurück“" in window.message_label.text()


def test_kein_angebot_wenn_schon_dort(qt, tmp_path):
    window, backend = _window(qt, tmp_path, [])
    window.radio.select_talkgroup(262)
    window.callwatch.take_hits = lambda: [_hit(262)]
    window.report_watch()
    assert not window.go_button.isVisibleTo(window)


def test_angebot_verschwindet_mit_der_meldung(qt, tmp_path):
    window, _backend = _window(qt, tmp_path, [_hit(9990)])
    window.report_watch()
    assert window.go_button.isVisibleTo(window)
    window.show_message("Andere Meldung")
    assert not window.go_button.isVisibleTo(window)
    window.offer_talkgroup(9990)
    window._message_until = 1.0                                         # abgelaufen
    window.refresh()
    assert not window.go_button.isVisibleTo(window)


def test_angebot_verbreitert_das_fenster_nicht(qt, tmp_path):
    window, _backend = _window(qt, tmp_path, [_hit(26232)])
    window.report_watch()
    qt.processEvents()
    assert window.width() == 1024 and window.height() == 600          # auch nicht höher
    hint = window.centralWidget().minimumSizeHint()
    assert hint.width() <= 1024 and hint.height() <= 600
