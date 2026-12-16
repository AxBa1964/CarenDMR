"""DigiFunk – jede Maske passt auf den Bildschirm 1024 × 600 (0.2.1.379, Festlegung Axel 16.12.2026).

Das Display (Elecrow 7" Display-C) hat 1024 × 600 Pixel (``style.SCREEN_WIDTH``/``SCREEN_HEIGHT``,
``docs/digifunk/hardware/HARDWARE_DIGIFUNK.md``). Keine Maske darf größer werden: Listen scrollen,
Knopfreihen bleiben fest sichtbar. Neue Seiten hier ergänzen.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from carendmr.digifunk.radio import Channel, Heard
from carendmr.digifunk.style import SCREEN_HEIGHT, SCREEN_WIDTH
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_rundenprotokoll_021377 import BEGIN


def fits(qt, page, name):  # noqa: F811
    page.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
    page.show()
    qt.processEvents()
    hint = page.minimumSizeHint()
    assert hint.width() <= SCREEN_WIDTH, f"{name}: {hint.width()} px breit"
    assert hint.height() <= SCREEN_HEIGHT, f"{name}: {hint.height()} px hoch"
    assert page.width() <= SCREEN_WIDTH and page.height() <= SCREEN_HEIGHT, name
    page.close()


def test_screen_size_matches_hardware_doc():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs" / "digifunk" / "hardware" / "HARDWARE_DIGIFUNK.md")
    text = doc.read_text(encoding="utf-8")
    assert f"{SCREEN_WIDTH} × {SCREEN_HEIGHT}" in text and (SCREEN_WIDTH, SCREEN_HEIGHT) == (1024, 600)


def test_menu_pages_fit(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.window import MENU_PAGES, MenuDialog

    window, _backend, _radio = make_window(tmp_path)
    fits(qt, MenuDialog(None, "de"), "Menü")
    for key in (*MENU_PAGES, "settings", "packages", "round_log"):
        page = window.build_page(key)
        if page is not None:
            fits(qt, page, key)
    for section in ("sound", "assist", "display", "setup", "operation"):
        fits(qt, window.settings_page(window, section), f"settings/{section}")
    window.close()


@pytest.mark.parametrize("stations", [0, 3, 12])
def test_round_view_fits_with_new_bar_and_long_list(qt, tmp_path, monkeypatch, stations):  # noqa: F811
    from carendmr.digifunk.round_view import RoundView

    window, _backend, radio = make_window(tmp_path)
    radio.select(Channel(2623, "Niedersachsen"))
    window.start_round_log_now()
    log = window.round_log
    now = [BEGIN]
    log._clock = lambda: now[0]
    log.started_at = BEGIN
    for index in range(stations):
        for second in range(6):
            log.update(Heard(f"DL{index}ABC", "Ein sehr langer Vorname", "Ein noch viel längerer Ortsname am Rand",
                             "Germany", 2623, float(second), source_id=index + 1), now=now[0])
            now[0] += timedelta(seconds=1)
        now[0] += timedelta(seconds=3)
        log.update(None, now=now[0])
    page = RoundView(window)
    assert page.new_bar.isVisibleTo(page) == (stations > 1)
    fits(qt, page, f"Rundenansicht mit {stations} Stationen")
    window.close()


def test_qso_page_fits(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk.qso_mode import QsoPage, QsoPartner

    window, _backend, _radio = make_window(tmp_path)
    fits(qt, QsoPage(window, QsoPartner("DL1ABC", 2621001, "Hans", "Augsburg", "Germany", 262)), "QSO-Modus")
    window.close()
