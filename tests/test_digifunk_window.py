"""DigiFunk – Qt-Hauptansicht (offscreen)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402

from carendmr.digifunk.actions import Action  # noqa: E402
from carendmr.digifunk.radio import Channel, DigiFunkRadio  # noqa: E402
from carendmr.digifunk.settings import SettingsStore  # noqa: E402
from carendmr.digifunk.window import DigiFunkWindow, NumberPad, remember_channel  # noqa: E402
from tests.test_digifunk_core import FakeBackend  # noqa: E402


@pytest.fixture()
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def make_window(tmp_path):
    settings = SettingsStore(tmp_path)
    backend = FakeBackend()
    radio = DigiFunkRadio({"dmr": backend}, run_async=lambda job: job(),
                          on_channel_changed=remember_channel(settings))
    window = DigiFunkWindow(radio, settings)
    return window, backend, settings


def key(window, key_code, kind=QEvent.Type.KeyPress, text="", repeat=False):
    event = QKeyEvent(kind, key_code, Qt.KeyboardModifier.NoModifier, text, repeat)
    if kind == QEvent.Type.KeyPress:
        window.keyPressEvent(event)
    else:
        window.keyReleaseEvent(event)


def test_main_view_shows_channel_call_and_hotlist(app, tmp_path):
    window, backend, settings = make_window(tmp_path)
    window.trigger(Action.HOTLIST_3)
    assert backend.connected[-1].talkgroup == 262
    assert "TG 262" in window.channel_label.text()
    assert "DL1ABC" in window.call_label.text()
    assert window.hot_buttons[1].text() == "9990 Papagei"          # ohne Nummer seit 0.2.1.272
    assert settings.settings.last_channel.talkgroup == 262
    assert "DK7EE" in window.recent_rows[0][0].text()
    window.close()
    assert backend.closed


def test_space_is_push_to_talk(app, tmp_path):
    window, backend, _ = make_window(tmp_path)
    key(window, Qt.Key.Key_Space, text=" ")
    assert backend.tx
    key(window, Qt.Key.Key_Space, text=" ", repeat=True)
    assert backend.tx
    key(window, Qt.Key.Key_Space, QEvent.Type.KeyRelease, text=" ")
    assert not backend.tx
    window.close()


def test_ptt_without_connection_shows_reason(app, tmp_path):
    window, backend, _ = make_window(tmp_path)
    backend.ready = False
    window.ptt_button.pressed.emit()
    assert window.message_label.text()
    window.ptt_button.released.emit()
    window.close()


def test_keyboard_shortcuts(app, tmp_path):
    window, backend, _ = make_window(tmp_path)
    key(window, Qt.Key.Key_F1)
    assert backend.connected[-1].talkgroup == 91
    key(window, Qt.Key.Key_Plus, text="+")
    assert backend.volume() == 110
    key(window, Qt.Key.Key_Down)
    assert backend.connected[-1].talkgroup == 9990
    window.close()


def test_language_switch(app, tmp_path):
    window, _, settings = make_window(tmp_path)
    settings.update(language="en")
    window.refresh()
    assert window.menu_button.text() == "Menu"
    assert "connected" in window.state_label.text()
    window.close()


def test_number_pad(app):
    pad = NumberPad(None, "de", "9")
    for digit in "931":
        pad.add_digit(digit)
    assert pad.talkgroup() == 9931
    pad.delete_digit()
    assert pad.talkgroup() == 993
    for _ in range(10):
        pad.add_digit("1")
    assert len(pad.value) == 8
    empty = NumberPad(None, "en")
    assert empty.talkgroup() is None


def test_unavailable_actions_show_message(app, tmp_path):
    window, _, _ = make_window(tmp_path)
    window.trigger(Action.NETWORK)
    assert "DMR" in window.message_label.text()
    window.trigger(Action.WHO_WAS_THAT)
    assert window.message_label.text()
    window.close()


def test_parser_knows_digifunk():
    from carendmr.app import _build_parser, run

    args = _build_parser().parse_args(["--digifunk", "--fenster"])
    assert args.digifunk and args.fenster
    assert run(["--fenster"]) == 2
    assert run(["--digifunk", "--gui"]) == 2


def test_ctrl_q_closes_window(app, tmp_path):
    window, backend, _ = make_window(tmp_path)
    window.show()
    event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier, "q")
    window.keyPressEvent(event)
    assert backend.closed


def test_sigint_quits_event_loop(app):
    import signal

    from carendmr.digifunk.window import install_quit_on_signals

    old = signal.getsignal(signal.SIGINT)
    try:
        install_quit_on_signals(app)
        handler = signal.getsignal(signal.SIGINT)
        assert callable(handler) and handler is not signal.default_int_handler
    finally:
        signal.signal(signal.SIGINT, old)


def test_ssh_start_attaches_to_pi_desktop(tmp_path):
    from carendmr.digifunk.window import attach_to_local_desktop

    (tmp_path / "wayland-0").touch()
    (tmp_path / "wayland-0.lock").touch()
    env = {"XDG_RUNTIME_DIR": str(tmp_path)}
    assert "wayland-0" in attach_to_local_desktop(env)
    assert env["WAYLAND_DISPLAY"] == "wayland-0" and env["QT_QPA_PLATFORM"] == "wayland"
    env = {"XDG_RUNTIME_DIR": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"}
    assert attach_to_local_desktop(env) and env["QT_QPA_PLATFORM"] == "wayland"


def test_desktop_start_is_left_alone(tmp_path):
    from carendmr.digifunk.window import attach_to_local_desktop

    (tmp_path / "wayland-0").touch()
    for env in ({"WAYLAND_DISPLAY": "wayland-1", "XDG_RUNTIME_DIR": str(tmp_path)},
                {"DISPLAY": ":0", "XDG_RUNTIME_DIR": str(tmp_path)},
                {"QT_QPA_PLATFORM": "eglfs", "XDG_RUNTIME_DIR": str(tmp_path)}):
        before = dict(env)
        assert attach_to_local_desktop(env) == ""
        assert env == before
    empty = tmp_path / "leer"
    empty.mkdir()
    assert attach_to_local_desktop({"XDG_RUNTIME_DIR": str(empty)}) == ""


def test_headless_warning():
    from carendmr.digifunk.window import headless_warning

    assert "offscreen" in headless_warning("offscreen")
    assert headless_warning("wayland") == ""
