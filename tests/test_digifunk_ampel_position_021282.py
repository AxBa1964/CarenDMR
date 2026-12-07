"""DigiFunk – Lämpchen direkt hinter „verbunden“ (Pi 07.12.2026, 0.2.1.282)."""
from __future__ import annotations

from carendmr.digifunk.window import LINK_MAX_WIDTH, STATE_MAX_WIDTH
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_link_lamp_follows_state_text(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    window.resize(1024, 600)
    window.show()
    window.refresh()
    window.link_label.setText("<span style='color:#3c3'>●</span> 18 ms")
    qt.processEvents()
    state, link = window.state_label.geometry(), window.link_label.geometry()
    assert 0 < link.left() - state.right() <= 30                  # direkt dahinter
    assert link.right() < window.record_button.geometry().left() - 100   # nicht mehr nach rechts gerückt
    window.state_label.setText("● DMR · Fehler: " + "sehr lange Meldung " * 20)
    qt.processEvents()
    assert window.width() == 1024                                  # wächst nie über den Bildschirm
    assert window.state_label.width() <= STATE_MAX_WIDTH and window.link_label.width() <= LINK_MAX_WIDTH
    window.close()
