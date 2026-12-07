"""0.2.1.272: Hauptansicht – bleibt im Bildschirm, FAV ohne Nummer, Knopf „TG …“."""
from __future__ import annotations

from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401

LONG = ("DL1ABC spricht gerade auf TG 26232 Niedersachsen/Bremen Regional – "
        "bitte jetzt hinwechseln oder die Meldung einfach ignorieren")


def _window(qt, tmp_path):
    window, backend, panel, hardware = make_panel_window(tmp_path)
    window.resize(1024, 600)
    window.show()
    window.refresh()
    qt.processEvents()
    return window


def test_lange_meldung_verbreitert_das_fenster_nicht(qt, tmp_path):
    window = _window(qt, tmp_path)
    window.show_message(LONG)
    window.refresh()
    qt.processEvents()
    assert window.width() == 1024
    assert window.centralWidget().minimumSizeHint().width() <= 1024


def test_lange_texte_ueberall_passen_in_1024(qt, tmp_path):
    window = _window(qt, tmp_path)
    window.state_label.setText(LONG)
    window.mode_label.setText(LONG)
    window.channel_label.setText(LONG)
    for button in window.hot_buttons:
        button.setText(LONG)
    qt.processEvents()
    assert window.centralWidget().minimumSizeHint().width() <= 1024
    assert window.width() == 1024


def test_favoriten_knoepfe_ohne_nummer(qt, tmp_path):
    window = _window(qt, tmp_path)
    texts = [button.text() for button in window.hot_buttons]
    assert texts
    assert not any(text.startswith(("1: ", "2: ", "3: ", "4: ")) for text in texts)
    assert window.hot_buttons[0].accessibleName().startswith("FAV 1: ")


def test_tg_knopf_oeffnet_die_eingabe(qt, tmp_path, monkeypatch):
    window = _window(qt, tmp_path)
    opened = []
    monkeypatch.setattr(window, "enter_talkgroup", lambda first_digit="": opened.append(True))
    assert window.tg_button.text() == "TG …"
    assert window.tg_button.accessibleName() == "Talkgroup eingeben"
    window.tg_button.click()
    assert opened == [True]


def test_tg_knopf_liegt_vor_ptt(qt, tmp_path):
    window = _window(qt, tmp_path)
    assert window.tg_button.geometry().right() < window.ptt_button.geometry().left()
    assert window.ptt_button.geometry().right() <= window.width()
