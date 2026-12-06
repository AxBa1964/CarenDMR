"""DigiFunk – Oberfläche aus einem Guss: Symbole, Rollen, Kopfzeilen (0.2.1.255)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication, QFrame, QPushButton  # noqa: E402

from carendmr.digifunk import look, pages  # noqa: E402
from carendmr.digifunk.dialogs import ConfirmDialog, NumberPad, Page, fit_text  # noqa: E402
from carendmr.digifunk.i18n import TEXTS, tr  # noqa: E402
from carendmr.digifunk.style import STYLE, TILE_COLORS  # noqa: E402


@pytest.fixture()
def qt():
    return QApplication.instance() or QApplication([])


def test_every_mapped_key_and_icon_exists():
    for key, icon in look.KEY_ICONS.items():
        assert key in TEXTS, key
        assert (look.UI_DIR / f"{icon}.svg").is_file(), icon
    for name in ("switch_on", "switch_off", "ptt", "plus", "minus", "star", "backspace", "question"):
        assert (look.UI_DIR / f"{name}.svg").is_file(), name
    assert look.DANGER <= set(look.KEY_ICONS) and look.TOGGLES <= set(look.KEY_ICONS)


@pytest.mark.parametrize("language", ["de", "en"])
def test_key_for_matches_fixed_and_open_texts(language):
    assert look.key_for(tr("sys.shutdown", language), language) == "sys.shutdown"
    assert look.key_for(tr("set.voice_on", language), language) == "set.voice_on"
    assert look.key_for(tr("audio.mic_test", language), language) == "audio.mic_test"   # längster Anfang
    assert look.key_for(tr("audio.microphone", language, name="USB"), language) == "audio.microphone"
    assert look.key_for("91 World · TS2 · Gruppe", language) is None


def test_roles_and_switch(qt):
    root = QtWidgets.QWidget()
    danger = QPushButton(tr("sys.shutdown"), root)
    primary = QPushButton(tr("fav.select"), root)
    toggle = QPushButton(tr("set.voice_off"), root)
    toggle.setCheckable(True)
    item = QPushButton("91 World · TS2 · Gruppe", root)
    item.setCheckable(True)
    look.apply_look(root, "de")
    assert danger.property("role") == "danger" and not danger.icon().isNull()
    assert primary.property("role") == "primary"
    assert toggle.property("role") == "toggle"
    assert not toggle.icon().isNull()             # Symbol der Funktion links (0.2.1.256)
    switch = look.switch_label(toggle)            # Schalter rechts im Knopf
    assert switch.property("state") == "switch_off"
    toggle.setChecked(True)
    assert switch.property("state") == "switch_on"
    assert item.property("role") is None and item.icon().isNull()
    look.apply_look(root, "de")                   # zweimal schadet nicht
    assert danger.property("role") == "danger"


def test_numberpad_delete_is_no_danger(qt):
    pad = NumberPad(None, "de")
    pad.show()
    delete = [b for b in pad.findChildren(QPushButton) if b.text() == tr("delete")][0]
    assert delete.property("role") != "danger"
    pad.close()


def test_every_page_has_tile_header():
    classes = [c for c in vars(pages).values() if isinstance(c, type) and issubclass(c, Page) and c is not Page]
    assert len(classes) >= 10
    for cls in classes:
        assert cls.TILE in TILE_COLORS, cls.__name__
        assert look.header_icon_path(cls.TILE) is not None, cls.__name__
        assert f'QFrame#pagehead[tile="{cls.TILE}"]' in STYLE


def test_page_header_shows_title_and_message(qt):
    class Demo(Page):
        TILE = "audio"

    page = Demo(None, "de", "Audio")
    assert page.header.objectName() == "pagehead" and page.header.property("tile") == "audio"
    assert page.title_label.parent() is page.header
    page.show_message("Hallo")
    assert page.message_label.text() == "Hallo"
    page.show()
    assert page.back_button.property("looked") and not page.back_button.icon().isNull()
    page.close()


def test_confirm_dialog_keeps_no_focus_and_icons(qt):
    dialog = ConfirmDialog(None, "de", "Wirklich?")
    dialog.show()
    assert dialog.yes_button.property("role") == "primary"
    assert not dialog.no_button.icon().isNull()
    dialog.close()


def test_fit_text_keeps_the_value():
    measure = len
    assert fit_text("Lautstärke 100 %", 40, measure) == "Lautstärke 100 %"
    assert fit_text("Lautstärke 100 %", 6, measure) == "100 %"   # vorher „tärke 100 %“
    assert fit_text("Lautstärke 100 %", 1, measure) == "%"


def test_main_window_has_topbar_and_styled_buttons(qt, tmp_path):
    from tests.test_digifunk_window import make_window

    window, _backend, _settings = make_window(tmp_path)
    window.show()
    assert window.findChild(QFrame, "topbar") is not None
    assert window.menu_button.property("role") == "menu"
    assert all(b.objectName() == "hot" for b in window.hot_buttons)
    assert window.mute_button.property("role") == "mute"
    assert not window.ptt_button.icon().isNull()
    assert window.volume_up.accessibleName() and window.volume_down.accessibleName()
    window.close()
