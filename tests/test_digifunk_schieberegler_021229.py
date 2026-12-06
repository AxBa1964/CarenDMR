"""DigiFunk – Schieberegler für Lautstärke und Mikrofon-Pegel (0.2.1.229)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from carendmr.digifunk.dialogs import LevelSlider
from carendmr.digifunk.panel import KNOB, PanelEvent
from tests.test_digifunk_menu_021221 import make_audio, make_window
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


def make_slider(values):
    def on_change(value):
        values.append(value)
        return value
    slider = LevelSlider(0, 200, 10, on_change, lambda v: f"Lautstärke {v} %")
    slider.resize(400, 48)
    slider.set_level(100)
    return slider


def key(slider, code):
    QApplication.sendEvent(slider, QKeyEvent(QEvent.Type.KeyPress, code, Qt.KeyboardModifier.NoModifier))


def test_touch_sets_value_from_position(qt):  # noqa: F811
    values = []
    slider = make_slider(values)
    assert slider.value_at(0) == 0 and slider.value_at(400) == 200
    assert slider.value_at(203) == 100                   # auf 10er-Schritte gerundet
    press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(300, 20), QPointF(300, 20),
                        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    slider.mousePressEvent(press)
    move = QMouseEvent(QEvent.Type.MouseMove, QPointF(100, 20), QPointF(100, 20),
                       Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    slider.mouseMoveEvent(move)
    assert values == [150, 50]
    assert slider.value() == 50 and slider.text().startswith("Lautstärke 50")


def test_keys_and_editing_mode(qt):  # noqa: F811
    values = []
    slider = make_slider(values)
    key(slider, Qt.Key.Key_Right)
    assert slider.value() == 110
    key(slider, Qt.Key.Key_Down)                         # ohne Ändern-Modus: nichts
    assert slider.value() == 110
    key(slider, Qt.Key.Key_Return)
    assert slider.editing and "◀ ▶" in slider.text()
    key(slider, Qt.Key.Key_Down)
    key(slider, Qt.Key.Key_Down)
    key(slider, Qt.Key.Key_Up)
    assert slider.value() == 120
    key(slider, Qt.Key.Key_Return)
    assert not slider.editing
    slider.change_to(500)
    assert slider.value() == 200                          # Grenze


def test_audio_page_sliders(qt, tmp_path):  # noqa: F811
    audio, _core, op = make_audio()
    window, backend, _radio = make_window(tmp_path, audio=audio)
    page = window.build_page("audio")
    page.volume_bar.change_to(60)
    assert backend.volume() == 60
    page.gain_slider.change_to(10)
    assert audio.mic_gain_db() == 10
    assert "+10 dB" in page.gain_slider.text()
    page.gain_slider.change_to(-40)
    assert audio.mic_gain_db() == -20                      # Grenze des Sendedienstes
    page.reject()
    window.close()


def test_knob_edits_focused_slider(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("audio")
    page.setModal(True)
    page.show()
    qt.processEvents()
    if qt.activeModalWidget() is not page:
        pytest.skip("Qt-Plattform meldet kein modales Fenster")
    page.volume_bar.setFocus()
    start = backend.volume()
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))      # Ändern ein
    assert page.volume_bar.editing
    window.handle_panel_event(PanelEvent("rotate", steps=2))
    assert backend.volume() == start + 2 * page.volume_bar.step
    assert page.focusWidget() is page.volume_bar                     # Fokus bleibt
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))      # fertig
    assert not page.volume_bar.editing
    window.handle_panel_event(PanelEvent("rotate", steps=1))         # wandert wieder
    assert page.focusWidget() is not page.volume_bar
    page.volume_bar.setFocus()
    page.volume_bar.knob_press()
    window.handle_panel_event(PanelEvent("knob", KNOB, "double"))     # erst Regler verlassen
    assert page.isVisible() and not page.volume_bar.editing
    window.handle_panel_event(PanelEvent("knob", KNOB, "double"))     # dann zurück
    assert not page.isVisible()
    window.close()


def test_main_view_volume_bar_is_touch_slider(qt, tmp_path):  # noqa: F811
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    assert isinstance(window.volume_bar, LevelSlider)
    window.volume_bar.change_to(40)
    assert backend.volume() == 40
    assert "40" in window.volume_bar.text()
    window.close()
