"""DigiFunk – Knopf „Spektrum-TGs …“ mit Balken-Symbol (Wunsch Pi 07.12.2026, 0.2.1.284)."""
from __future__ import annotations

from carendmr.digifunk.look import KEY_ICONS, UI_DIR
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_spectrum_button_has_icon(qt, tmp_path):  # noqa: F811
    assert KEY_ICONS["spec.list"] == "spectrum" and (UI_DIR / "spectrum.svg").is_file()
    window, _backend, _radio = make_window(tmp_path)
    page = window.activity_page(window)
    page.show()
    qt.processEvents()
    assert not page.spectrum_button.icon().isNull()
    page.reject()
    window.close()
