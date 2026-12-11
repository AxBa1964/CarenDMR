"""DigiFunk – „Tasten belegen“ neu (L1/R1 …) und „FAV“ statt „Hotlist“ (0.2.1.228)."""
from __future__ import annotations

from PySide6.QtWidgets import QPushButton

from carendmr.digifunk.actions import LABELS, Action, label
from carendmr.digifunk.bindings import BUTTONS
from carendmr.digifunk.i18n import TEXTS
from carendmr.digifunk.panel import describe
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


def test_no_hotlist_word_in_texts():
    for texts in (*TEXTS.values(), *LABELS.values()):
        for text in texts.values():
            assert "hotlist" not in text.lower()
    assert label(Action.HOTLIST_1) == "FAV 1"
    assert label(Action.HOTLIST_4, "en") == "FAV 4"


def test_button_names_short_everywhere():
    assert describe("R1").startswith("Platz 1 · R1 · GPIO17")
    assert " L2 " in describe("L2")
    assert "Mikrofon UP" in describe("MU")


def test_keys_page_one_row_per_button_full_width(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("keys")
    # Seit 0.2.1.312 stehen die Gehäuse-Tasten (Expander) zuerst, dann der Tischaufbau.
    assert [page.name_labels[b].text() for b in BUTTONS[:3]] == ["F1", "F2", "F3"]
    assert [page.name_labels[b].text() for b in ("L1", "L2", "R1")] == ["L1", "L2", "R1"]
    assert page.name_labels["MU"].text() == "Mikrofon UP"
    assert page.slot_buttons[("R1", "short")].text() == "kurz: FAV 1"
    assert page.slot_buttons[("R1", "long")].text() == "lang: –"
    # Drehrichtung und Werkseinstellung unten neben „Zurück“, nicht im Inhalt.
    footer = [page.footer.itemAt(i).widget() for i in range(page.footer.count())]
    assert footer[0] is page.back_button
    assert page.reverse_button in footer and page.reset_button in footer
    assert page.reverse_button.text() == "Drehrichtung: normal"
    page.toggle_reverse()
    assert page.reverse_button.text() == "Drehrichtung: umgekehrt"
    # Der Inhalt hat keine Knöpfe außer den Tastenplätzen.
    body_buttons = [b for b in page.findChildren(QPushButton) if b not in footer]
    assert set(body_buttons) == set(page.slot_buttons.values())
    page.learn("R2", "long")
    assert page.message_label.text().startswith("R2 · lang")
    window.close()


def test_favorites_page_says_fav(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("favorites")
    assert [b.text() for b in page.hotlist_buttons] == ["FAV 1", "FAV 2", "FAV 3", "FAV 4"]
    assert page.hotlist_label.text().startswith("FAV – ")
    page.mark(2)
    page.put_on_hotlist(1)
    assert "liegt auf FAV 1" in page.message_label.text()
    window.close()
