"""DigiFunk – Menüseiten Favoriten, Audio, Tasten belegen, System (0.2.1.221)."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass

import pytest

from carendmr.box.favorites import BoxFavoritesService
from carendmr.digifunk.actions import Action
from carendmr.digifunk.bindings import KeyBindings
from carendmr.digifunk.menu_services import (
    AudioControls,
    BackgroundJob,
    FavoritesEditor,
    MenuError,
    SystemPanel,
)
from carendmr.digifunk.radio import Channel

SYNC = staticmethod(lambda job: job())


# ------------------------------------------------------------ Favoriten
def make_editor(tmp_path):
    service = BoxFavoritesService(tmp_path)
    return service, FavoritesEditor(service, "dmr", {262: "Deutschland", 9990: ""}.get)


def test_seed_defaults_fills_favorites_and_hotlist_once(tmp_path):
    service, editor = make_editor(tmp_path)
    assert editor.seed_defaults()
    assert [c.talkgroup for c in editor.favorites()] == [91, 9990, 262, 2623]
    assert [c.talkgroup for c in editor.hotlist()] == [91, 9990, 262, 2623]
    assert editor.favorites()[1].call_type == "private"
    assert not editor.seed_defaults()
    # Die Datei ist geschrieben: ein neuer Dienst sieht dieselbe Liste.
    assert len(BoxFavoritesService(tmp_path).favorites("dmr")) == 4


def test_add_looks_up_name_and_forces_parrot_private(tmp_path):
    _service, editor = make_editor(tmp_path)
    added = editor.add(262)
    assert added == Channel(262, "Deutschland", 2, "group")
    parrot = editor.add(9990, call_type="group")
    assert parrot.call_type == "private"
    with pytest.raises(MenuError):
        editor.add(262)


def test_toggle_timeslot_updates_hotlist_copy(tmp_path):
    _service, editor = make_editor(tmp_path)
    editor.seed_defaults()
    changed = editor.toggle_timeslot(2)          # 262 auf TS1
    assert changed.timeslot == 1
    assert editor.hotlist()[2].timeslot == 1
    with pytest.raises(MenuError):
        editor.toggle_call_type(1)                # Papagei bleibt privat
    assert editor.toggle_call_type(0).call_type == "private"


def test_move_remove_and_hotlist(tmp_path):
    _service, editor = make_editor(tmp_path)
    editor.seed_defaults()
    assert editor.move(0, 1) == 1
    assert [c.talkgroup for c in editor.favorites()][:2] == [9990, 91]
    editor.put_on_hotlist(1, 3)
    assert editor.hotlist()[0].talkgroup == 2623
    editor.clear_hotlist(1)
    assert editor.hotlist()[0] is None
    editor.remove(0)
    assert [c.talkgroup for c in editor.favorites()] == [91, 262, 2623]
    with pytest.raises(MenuError):
        editor.put_on_hotlist(5, 0)


# --------------------------------------------------------- Hintergrund
def test_background_job_reports_result_and_error_once():
    job = BackgroundJob(lambda work: work())
    assert job.start("a", lambda: 42)
    assert job.take_result() == ("a", 42, "")
    assert job.take_result() is None

    def boom():
        raise RuntimeError("kaputt")

    job.start("b", boom)
    assert job.take_result() == ("b", None, "kaputt")


# ------------------------------------------------------------------ Audio
@dataclass(frozen=True)
class Dev:
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    host_api: str = "ALSA"
    default_sample_rate: float = 48000.0

    @property
    def stable_key(self):
        return f"{self.host_api.casefold()}|{self.name.casefold()}"

    def supports(self, direction):
        return (self.max_input_channels if direction.value == "input" else self.max_output_channels) > 0


USB = Dev(1, "USB Audio Device", 1, 2)
HDMI = Dev(0, "vc4-hdmi-0", 0, 2)


class FakeManager:
    def __init__(self):
        self.devices = (HDMI, USB)
        self.saved = None

    def scan(self):
        return self.devices

    def list_devices(self, direction):
        return tuple(d for d in self.devices if d.supports(direction))

    def resolve(self, direction):
        class R:
            device = USB
        return R()

    def save_selection(self, inp, out):
        self.saved = (inp, out)


class FakeAudio:
    def __init__(self):
        self.manager = FakeManager()
        self.selected_input = None
        self.tx_input_gain_db = 0.0
        self.saved = 0

    def microphones(self):
        self.selected_input = self.selected_input or USB
        return self.manager.list_devices(type("D", (), {"value": "input"}))

    def select_microphone(self, key):
        if key != USB.stable_key:
            raise ValueError("Das ausgewählte Mikrofon ist nicht mehr verfügbar.")
        self.selected_input = USB

    def set_tx_input_gain_db(self, value):
        self.tx_input_gain_db = max(-20.0, min(24.0, float(value)))
        return self.tx_input_gain_db

    def save_settings(self):
        self.saved += 1

    def monitor_microphone_until(self, stop, *, max_duration_seconds, level_callback):
        level_callback(55.0)
        level_callback(30.0)


class FakeReceive:
    output_level_percent = 42.0


class FakeCore:
    def __init__(self):
        self.audio_send_service = FakeAudio()
        self.receive_service = FakeReceive()


class FakeOp:
    def __init__(self):
        self.agc_enabled = False
        self.transmitting = False
        self.persisted = None

    def set_agc_enabled(self, enabled, *, persist=False):
        self.agc_enabled = enabled
        self.persisted = persist


def make_audio():
    core, op = FakeCore(), FakeOp()
    return AudioControls(core, op, run_async=lambda work: work()), core, op


def test_audio_devices_mark_hdmi_and_save_speaker():
    audio, core, _op = make_audio()
    speakers = audio.speakers()
    assert [(d.name, d.unsuitable) for d in speakers] == [("vc4-hdmi-0", True), ("USB Audio Device", False)]
    assert [d.name for d in audio.microphones()] == ["USB Audio Device"]
    audio.select_speaker(USB.stable_key)
    assert core.audio_send_service.manager.saved == (USB, USB)
    with pytest.raises(MenuError):
        audio.select_speaker("alsa|weg")
    with pytest.raises(MenuError):
        audio.select_microphone("alsa|weg")


def test_audio_agc_gain_and_receive_level():
    audio, core, op = make_audio()
    audio.set_agc_enabled(True)
    assert op.agc_enabled and op.persisted
    assert audio.change_mic_gain_db(30) == 24.0
    assert core.audio_send_service.saved == 1
    assert audio.receive_level() == 42.0


def test_microphone_test_measures_peak_and_not_while_transmitting():
    audio, _core, op = make_audio()
    assert audio.start_mic_test()
    assert audio.mic_peak == 55.0
    assert audio.mic_level == 0.0
    assert audio.take_mic_result() == ("Mikrofon-Test", None, "")
    op.transmitting = True
    with pytest.raises(MenuError):
        audio.start_mic_test()


# ----------------------------------------------------------------- System
@dataclass(frozen=True)
class Info:
    installed: str
    available: str
    behind: int
    note: str = ""

    @property
    def update_available(self):
        return self.behind > 0


class FakeUpdater:
    def check(self):
        return Info("0.2.1.221", "0.2.1.222", 1)

    def install(self):
        return "Update von 0.2.1.221 auf 0.2.1.222 installiert."


class FakeSystem:
    def __init__(self):
        self.calls = []

    def reboot(self):
        self.calls.append("reboot")
        return "Neustart wird ausgeführt."

    def shutdown(self):
        raise RuntimeError("nur auf dem Pi")


def test_system_panel_update_and_power(tmp_path):
    system = FakeSystem()
    panel = SystemPanel(tmp_path, updater=FakeUpdater(), system=system, run_async=lambda w: w())
    assert panel.check_update()
    name, info, error = panel.take_result()
    assert (name, error) == ("check", "") and panel.update_info.update_available
    panel.install_update()
    assert panel.take_result()[0] == "install" and panel.update_info is None
    assert panel.reboot() == "Neustart wird ausgeführt."
    with pytest.raises(MenuError):
        panel.shutdown()


def test_default_updater_follows_main(tmp_path):
    panel = SystemPanel(tmp_path)
    assert panel._updater.branch == "main"


# ---------------------------------------------------------------- Qt-Seiten
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def qt():
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def make_window(tmp_path, *, audio=None):
    from carendmr.digifunk.radio import DigiFunkRadio
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.window import DigiFunkWindow, remember_channel
    from tests.test_digifunk_core import FakeBackend

    settings = SettingsStore(tmp_path)
    backend = FakeBackend()
    backend.audio = audio
    radio = DigiFunkRadio({"dmr": backend}, favorites=BoxFavoritesService(tmp_path),
                          run_async=lambda job: job(), on_channel_changed=remember_channel(settings))
    panel = SystemPanel(tmp_path, updater=FakeUpdater(), system=FakeSystem(), run_async=lambda w: w())
    window = DigiFunkWindow(radio, settings, bindings=KeyBindings(tmp_path), system=panel,
                            restart=lambda: None)
    return window, backend, radio


def test_menu_offers_all_pages(qt, tmp_path):
    from PySide6.QtWidgets import QPushButton

    from carendmr.digifunk.window import MenuDialog

    from PySide6.QtWidgets import QAbstractButton

    from carendmr.digifunk.window import SETTINGS_TILES

    menu = MenuDialog(None, "de")
    texts = [b.text() for b in menu.findChildren(QAbstractButton)]
    for text in ("Meine Gruppen", "Logbuch", "Einstellungen", "Zurück"):
        assert text in texts
    assert "Programm beenden" not in texts                              # Wunsch 07.12. (0.2.1.277)
    sub = MenuDialog(None, "de", tiles=SETTINGS_TILES, title_key="tile.settings")
    assert sub.buttons["keys"].accessibleName() == "Tasten: Tasten des Bedienfelds belegen"   # für Ansage
    english = [b.text() for b in MenuDialog(None, "en", tiles=SETTINGS_TILES).findChildren(QAbstractButton)]
    assert "Buttons" in english


def test_favorites_page_add_hotlist_and_select(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import pages

    window, backend, radio = make_window(tmp_path)
    page = window.build_page("favorites")
    assert len(page.list_buttons) == 4                    # Vorbelegung gespeichert
    page.mark(2)
    page.put_on_hotlist(1)
    assert radio.hotlist()[0].talkgroup == 262
    assert "262" in page.hotlist_label.text()

    class Pad:
        DialogCode = pages.NumberPad.DialogCode

        def __init__(self, *_a, **_k):
            pass

        def setStyleSheet(self, _s):
            pass

        def exec(self):
            return self.DialogCode.Accepted

        def talkgroup(self):
            return 26232

    monkeypatch.setattr(pages, "NumberPad", Pad)
    page.add_new()
    assert radio.favorites()[-1].talkgroup == 26232
    assert page.selected == 4
    page.select_current()
    assert backend.connected[-1].talkgroup == 26232
    window.close()


def test_favorites_page_remove_asks_first(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import pages

    window, _backend, radio = make_window(tmp_path)
    page = window.build_page("favorites")
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: False))
    page.remove_current()
    assert len(radio.favorites()) == 4
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.remove_current()
    assert [c.talkgroup for c in radio.favorites()] == [9990, 262, 2623]
    window.close()


def test_audio_page_shows_levels_and_devices(qt, tmp_path):
    audio, _core, op = make_audio()
    window, backend, _radio = make_window(tmp_path, audio=audio)
    page = window.build_page("audio")
    assert page.rx_bar.value() == 42
    assert "USB Audio Device" in page.mic_button.text()
    assert "aus" in page.agc_button.text()
    page.toggle_agc()
    assert op.agc_enabled and "ein" in page.agc_button.text()
    page.volume_up.click()
    assert backend.volume() == 110
    page.change_gain(2.0)
    assert "+2 dB" in page.gain_label.text()
    page.toggle_mic_test()
    page.refresh()
    assert "55" in page.message_label.text()
    page.reject()
    window.close()


def test_audio_page_without_core(qt, tmp_path):
    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("audio")
    assert page.mic_button is None
    page.refresh()
    page.reject()
    window.close()


def test_keys_page_assigns_and_resets(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import pages

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("keys")
    assert page.slot_buttons[("L1", "short")].text() == "kurz: Menü"

    class Choice:
        def __init__(self, _parent, _lang, _title, options, current, hint=""):
            assert ("ptt", "Senden") not in options       # PTT nicht belegbar
            assert current == "hotlist_1"
            self.choice = "mute"

        def exec(self):
            return 1

    monkeypatch.setattr(pages, "ChoiceDialog", Choice)
    page.choose("R1", "short")
    assert window.bindings.action_for("R1") is Action.MUTE
    assert KeyBindings(tmp_path).action_for("R1") is Action.MUTE   # gespeichert
    assert "stumm" in page.slot_buttons[("R1", "short")].text()
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.reset()
    assert window.bindings.action_for("R1") is Action.HOTLIST_1
    window.close()


def test_press_button_uses_bindings(qt, tmp_path):
    window, backend, _radio = make_window(tmp_path)
    window.bindings.assign("R2", "long", Action.VOLUME_UP)
    window.press_button("R2", "long")
    assert backend.volume() == 110
    window.press_button("R3")                               # FAV 3 → 262
    assert backend.connected[-1].talkgroup == 262
    window.close()


def test_system_page_update_flow_and_restart(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import pages

    restarted = []
    window, _backend, _radio = make_window(tmp_path)
    window._restart = lambda: restarted.append(True)
    page = window.build_page("system")
    assert "Version" in page.build_info_page().text()
    assert not page.install_button.isEnabled()
    page.check_update()
    page.poll()
    assert "0.2.1.222" in page.message_label.text()
    assert page.install_button.isEnabled()
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: False))   # 0.2.1.285: Nein
    page.install_update()
    page.poll()
    assert "neu starten" in page.message_label.text()
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.shutdown()
    assert "Nicht möglich" in page.message_label.text()
    page.restart_app()
    assert restarted == [True]


def test_new_threads_not_left_running():
    names = [t.name for t in threading.enumerate()]
    assert "digifunk-job" not in names
