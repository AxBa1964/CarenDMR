"""DigiFunk – Spektrum-TGs: Hauskanal und „melden“ auf einen Blick (Wunsch Pi 07.12.2026, 0.2.1.288)."""
from __future__ import annotations

from carendmr.digifunk.look import KEY_ICONS, UI_DIR
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_home_row_has_house_and_green_frame(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk import pages

    assert (UI_DIR / "home.svg").is_file() and KEY_ICONS["guard.home_on"] == "home"
    window, _backend, radio = make_window(tmp_path)
    page = pages.SpectrumListPage(None, "de", window.settings, radio.favorites)
    tgs = page.talkgroups()
    assert all(b.icon().isNull() and not b.property("home") for b in page.list_buttons)
    page.mark(2)
    page.home_button.click()
    page.mark(1)
    page.alert_button.click()
    home, alert = page.list_buttons[2], page.list_buttons[1]
    assert home.property("home") is True and not home.icon().isNull()
    assert home.text().startswith(f"TG {tgs[2]}") and home.text().endswith("· Hauskanal")
    assert not alert.property("home") and not alert.icon().isNull() and alert.text().endswith("· melden")
    assert page.alert_button.text() == "TG melden: ein"
    page.mark(0)
    page.home_button.click()                                     # Hauskanal wandert
    assert page.list_buttons[0].property("home") is True and not page.list_buttons[2].property("home")
    assert page.list_buttons[2].icon().isNull()
    page.reject()
    window.close()
