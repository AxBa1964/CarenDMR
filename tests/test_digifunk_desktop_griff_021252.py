"""DigiFunk – Tastengriff „zum Desktop“: R1 + R6 zusammen 5 s halten (Konzept E11, 0.2.1.252)."""
from __future__ import annotations

from carendmr.digifunk import window as window_module
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.panel import CHORD_SECONDS, DESKTOP_CHORD, PanelEvent, PanelLogic
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


# ------------------------------------------------------------ Logik
def test_chord_keys_and_time():
    assert DESKTOP_CHORD == ("R1", "R6")
    assert CHORD_SECONDS == 5.0


def test_chord_fires_once_after_five_seconds():
    logic = PanelLogic()
    logic.on_input("R1", True, 10.0)
    logic.on_input("R6", True, 10.2)
    assert logic.poll(11.0) == []                     # kein „lang“ für R1/R6
    assert logic.poll(15.1) == []                     # 4,9 s seit beiden Tasten
    assert logic.poll(15.3) == [PanelEvent("chord", "desktop")]
    assert logic.poll(16.0) == []                     # nur einmal
    logic.on_input("R1", False, 16.5)
    logic.on_input("R6", False, 16.6)
    assert logic.poll(16.7) == []                     # Loslassen ohne Tasten-Ereignis


def test_chord_released_early_does_nothing():
    logic = PanelLogic()
    logic.on_input("R1", True, 1.0)
    logic.on_input("R6", True, 1.1)
    logic.on_input("R6", False, 3.0)
    assert logic.poll(3.1) == []
    assert logic.poll(9.0) == []                      # R1 noch gehalten: kein Griff, kein „lang“
    logic.on_input("R1", False, 9.5)
    assert logic.poll(9.6) == []


def test_chord_can_be_repeated():
    logic = PanelLogic()
    for start in (0.0, 20.0):
        logic.on_input("R1", True, start)
        logic.on_input("R6", True, start)
        assert logic.poll(start + 5.0) == [PanelEvent("chord", "desktop")]
        logic.on_input("R1", False, start + 6.0)
        logic.on_input("R6", False, start + 6.0)
        assert logic.poll(start + 6.1) == []


def test_single_keys_unchanged():
    logic = PanelLogic()
    logic.on_input("R1", True, 0.0)
    logic.on_input("R1", False, 0.2)
    logic.on_input("R6", True, 1.0)
    assert logic.poll(1.8) == [PanelEvent("button", "R1", "short"), PanelEvent("button", "R6", "long")]
    logic.on_input("R6", False, 2.0)
    assert logic.poll(2.1) == []


def test_other_pair_is_no_chord():
    logic = PanelLogic()
    logic.on_input("R1", True, 0.0)
    logic.on_input("R5", True, 0.0)
    events = logic.poll(6.0)
    assert PanelEvent("chord", "desktop") not in events
    assert {e.name for e in events} == {"R1", "R5"}   # beide normal „lang“


def test_ptt_still_works_during_chord():
    logic = PanelLogic()
    logic.on_input("R1", True, 0.0)
    logic.on_input("R6", True, 0.0)
    logic.on_input("PTT_TOP", True, 1.0)
    assert logic.poll(1.1) == [PanelEvent("ptt", "PTT_TOP", "down")]


def test_texts_exist():
    assert "Desktop" in tr("sys.confirm_desktop", "de")
    assert "desktop" in tr("sys.confirm_desktop", "en")


# ------------------------------------------------------------ Fenster
class Answer:
    value = False
    asked: list[str] = []

    @classmethod
    def ask(cls, _parent, _language, question):
        cls.asked.append(question)
        return cls.value


def test_chord_asks_and_keeps_running_on_no(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, panel, _hw = make_panel_window(tmp_path)
    Answer.value, Answer.asked = False, []
    monkeypatch.setattr(window_module, "ConfirmDialog", Answer)
    window.handle_panel_event(PanelEvent("chord", "desktop"))
    qt.processEvents()
    assert Answer.asked == [tr("sys.confirm_desktop", window.language)]
    assert not window._closed
    window.close()


def test_chord_closes_digifunk_on_yes(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    Answer.value, Answer.asked = True, []
    monkeypatch.setattr(window_module, "ConfirmDialog", Answer)
    window.handle_panel_event(PanelEvent("chord", "desktop"))
    qt.processEvents()
    assert len(Answer.asked) == 1
    assert window._closed


def test_ctrl_alt_d_asks_too(qt, tmp_path, monkeypatch):  # noqa: F811
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    Answer.value, Answer.asked = False, []
    monkeypatch.setattr(window_module, "ConfirmDialog", Answer)
    mods = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
    window.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_D, mods))
    qt.processEvents()
    assert len(Answer.asked) == 1
    window.close()


def test_panel_tick_delivers_chord(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, panel, _hw = make_panel_window(tmp_path)
    seen = []
    monkeypatch.setattr(window, "request_desktop", lambda: seen.append(True))
    panel.logic.chord_seconds = 0.0
    panel.logic.on_input("R1", True)
    panel.logic.on_input("R6", True)
    window.panel_tick()
    qt.processEvents()
    assert seen == [True]
    window.close()
