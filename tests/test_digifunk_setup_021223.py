"""DigiFunk – Ersteinrichtung, Bildschirmtastatur, Autostart (0.2.1.223)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

from carendmr.digifunk.autostart import MARKER, Autostart, AutostartError, autostart_path, desktop_entry
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.setup_flow import (
    MicLevelMeter,
    StationDraft,
    initial_audio_keys,
    needs_first_run,
    recommended_choice,
)


# --------------------------------------------------------------- Autostart
def make_autostart(tmp_path, platform="linux"):
    root = tmp_path / "CarenDMR"
    root.mkdir()
    (root / "main.py").write_text("", encoding="utf-8")
    env = {"HOME": str(tmp_path / "home")}
    return Autostart(environ=env, python="/home/pi/Car en/.venv/bin/python", root=root,
                     platform=platform), env


def test_autostart_writes_and_removes_desktop_file(tmp_path):
    autostart, env = make_autostart(tmp_path)
    assert not autostart.enabled()
    path = autostart.enable()
    assert path == tmp_path / "home" / ".config" / "autostart" / "digifunk.desktop"
    text = path.read_text(encoding="utf-8")
    assert '"/home/pi/Car en/.venv/bin/python"' in text and "--digifunk" in text
    assert MARKER in text and autostart.enabled()
    assert autostart.set_enabled(False) is False
    assert not path.exists()
    autostart.disable()                              # zweimal aus schadet nicht


def test_autostart_respects_xdg_and_foreign_files(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path / "cfg"), "HOME": "/nirgends"}
    assert autostart_path(env) == tmp_path / "cfg" / "autostart" / "digifunk.desktop"
    autostart, _ = make_autostart(tmp_path)
    autostart.path.parent.mkdir(parents=True)
    autostart.path.write_text("[Desktop Entry]\nName=fremd\n", encoding="utf-8")
    with pytest.raises(AutostartError):
        autostart.disable()
    assert autostart.path.exists()


def test_autostart_only_on_linux(tmp_path):
    autostart, _ = make_autostart(tmp_path, platform="win32")
    assert not autostart.supported
    with pytest.raises(AutostartError):
        autostart.enable()


def test_desktop_entry_escapes_special_characters():
    text = desktop_entry('/x/"py"', Path("/a/$b/main.py"), Path("/a"))
    assert 'Exec="/x/\\"py\\"" "/a/\\$b/main.py" --digifunk' in text


# ----------------------------------------------------------- Einrichtung
class FakeStation:
    def __init__(self, missing=False):
        self.missing = missing
        self.saved = None
        self.tested = None

    def needs_setup(self):
        return self.missing

    def draft(self):
        return {"callsign": "DK7EE", "dmr_id": 263219802, "password": "geheim",
                "location": "JO52FI", "latitude": 52.2, "longitude": 10.5,
                "host": "master2.bm262.de", "port": 62031}

    @staticmethod
    def known_masters():
        return (SimpleNamespace(label="BM 2621 Deutschland", host="master2.bm262.de", port=62031),
                SimpleNamespace(label="BM 2622", host="master3.bm262.de", port=62031))

    def find_master(self, host, port=62031):
        return next((m for m in self.known_masters() if m.host == host and m.port == port), None)

    def build_config(self, **values):
        return values

    def test_login(self, config):
        self.tested = config
        return f"Verbindungstest erfolgreich: {config['callsign']}"

    def save_station(self, **values):
        self.saved = values


class FakeCodec:
    def __init__(self, ready=True):
        self.ready = ready

    def status(self):
        return SimpleNamespace(ready=self.ready, message="bereit" if self.ready else "fehlt")

    def download_and_install(self, progress):
        progress("Firmware wird geladen.")
        self.ready = True
        return self.status()


def test_needs_first_run(tmp_path):
    settings = SettingsStore(tmp_path).settings
    assert not needs_first_run(FakeStation(), FakeCodec(), settings)
    assert needs_first_run(FakeStation(missing=True), FakeCodec(), settings)
    assert needs_first_run(FakeStation(), FakeCodec(ready=False), settings)
    store = SettingsStore(tmp_path)
    store.update(setup_requested=True)
    assert SettingsStore(tmp_path).settings.setup_requested
    assert needs_first_run(FakeStation(), FakeCodec(), store.settings)


def test_station_draft_keeps_location_and_validates():
    draft = StationDraft.from_service(FakeStation())
    values = draft.values()
    assert values["dmr_id"] == 263219802 and values["location"] == "JO52FI"
    assert draft.changed(callsign="dl1abc").values()["callsign"] == "DL1ABC"
    with pytest.raises(ValueError):
        draft.changed(dmr_id="26a").values()
    with pytest.raises(ValueError):
        draft.changed(password="").values()
    tested = StationDraft(**{**draft.__dict__, "tested": True})
    assert not tested.changed(password="x").tested


@dataclass(frozen=True)
class Choice:
    key: str
    label: str


def test_recommended_audio_prefers_usb_never_hdmi():
    choices = [Choice("alsa|vc4-hdmi-0", "vc4-hdmi-0"), Choice("alsa|bcm", "bcm2835 Headphones"),
               Choice("alsa|usb audio", "USB Audio Device")]
    assert recommended_choice(choices) == "alsa|usb audio"
    assert recommended_choice(choices[:2]) == "alsa|bcm"
    assert recommended_choice(choices[:1]) is None


class FakeAudioSetup:
    def __init__(self, saved=None):
        self._saved = saved
        self.saved = None
        self.tones = []
        device = SimpleNamespace(index=3, stable_key="alsa|usb audio", name="USB Audio Device",
                                 supports=lambda d: True)

        class Backend:
            def stream_input_blocks_until(self, *, input_index, stop_event, max_duration_seconds,
                                          sample_rate, channels, block_callback, level_callback):
                assert input_index == 3 and sample_rate == 16000
                level_callback(61.0)

        self.manager = SimpleNamespace(list_devices=lambda direction: (device,), backend=Backend())

    def scan(self):
        return ([Choice("alsa|usb audio", "USB Audio Device")],
                [Choice("alsa|vc4-hdmi-0", "vc4-hdmi-0"), Choice("alsa|usb audio", "USB Audio Device")])

    def needs_setup(self):
        return self._saved is None

    def saved_keys(self):
        return self._saved

    def save(self, inp, out):
        self.saved = (inp, out)

    def play_test_tone(self, key):
        self.tones.append(key)


def test_initial_audio_keys_keep_saved_choice():
    assert initial_audio_keys(FakeAudioSetup()) == ("alsa|usb audio", "alsa|usb audio")
    saved = FakeAudioSetup(saved=("alsa|usb audio", "alsa|vc4-hdmi-0"))
    assert initial_audio_keys(saved) == ("alsa|usb audio", "alsa|vc4-hdmi-0")


def test_mic_level_meter_measures_peak():
    meter = MicLevelMeter(FakeAudioSetup(), run_async=lambda work: work())
    assert meter.start("alsa|usb audio")
    assert meter.peak == 61.0 and meter.level == 0.0
    assert meter.job.take_result() == ("Mikrofon-Test", None, "")


# ---------------------------------------------------------------- Qt
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def qt():
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def test_screen_keyboard_types_shift_symbols_and_digits(qt):
    from PySide6.QtWidgets import QLineEdit

    from carendmr.digifunk.keyboard import BACKSPACE, SHIFT, ScreenKeyboard, TextEntryDialog

    edit = QLineEdit()
    keyboard = ScreenKeyboard(edit, "de")
    keyboard.keys[SHIFT].click()
    keyboard.keys["D"].click()
    keyboard.keys["k"].click()                       # Umschalten gilt für einen Buchstaben
    keyboard.keys["?123"].click()
    keyboard.keys["!"].click()
    keyboard.keys[BACKSPACE].click()
    keyboard.keys["7"].click()
    assert edit.text() == "Dk7"
    assert "z" in ScreenKeyboard(QLineEdit(), "de").keys
    assert "y" in ScreenKeyboard(QLineEdit(), "en").keys and "ü" not in ScreenKeyboard(QLineEdit(), "en").keys
    digits = ScreenKeyboard(QLineEdit(), "de", digits_only=True)
    assert set(digits.keys) == set("0123456789") | {BACKSPACE}

    dialog = TextEntryDialog(None, "de", "Rufzeichen", uppercase=True, max_length=8)
    dialog.keyboard.keys["d"].click()
    dialog.keyboard.keys["l"].click()
    assert dialog.value() == "DL"
    secret = TextEntryDialog(None, "de", "Kennwort", " ab ", password=True)
    assert secret.edit.echoMode() == QLineEdit.EchoMode.Password
    secret.show_button.click()
    assert secret.value() == " ab "                  # Kennwort nie kürzen
    number = TextEntryDialog(None, "de", "DMR-ID", digits_only=True)
    number.edit.setText("26x3")
    assert number.value() == "263"


def make_wizard(tmp_path, *, codec_ready=False):
    from carendmr.digifunk.first_run import FirstRunWizard

    settings = SettingsStore(tmp_path)
    services = SimpleNamespace(station_settings=FakeStation(missing=True),
                               codec_setup=FakeCodec(ready=codec_ready), audio_setup=FakeAudioSetup())
    autostart, _env = make_autostart(tmp_path)
    wizard = FirstRunWizard(None, settings, services, autostart, run_async=lambda work: work())
    return wizard, services, settings, autostart


def test_wizard_runs_through_all_steps(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import first_run

    monkeypatch.setattr(first_run.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    wizard, services, settings, autostart = make_wizard(tmp_path)
    wizard.choose_language("en")
    assert settings.settings.language == "en" and wizard.next_button.text() == "Next"
    wizard.go_next()
    assert "DK7EE" in wizard.callsign_button.text() and "geheim" not in wizard.password_button.text()
    assert "BM 2621" in wizard.server_button.text()
    wizard.test_station()
    wizard.poll()
    assert wizard.draft.tested and "DK7EE" in wizard.message_label.text()
    wizard.go_next()
    assert services.station_settings.saved["location"] == "JO52FI"
    assert wizard.codec_button.isVisible() or not wizard.isVisible()
    wizard.download_codec()
    wizard.poll()
    assert services.codec_setup.ready
    wizard.go_next()
    assert "USB Audio Device" in wizard.mic_button.text()
    assert "USB Audio Device" in wizard.speaker_button.text()   # HDMI nicht vorgewählt
    wizard.play_tone()
    assert services.audio_setup.tones == ["alsa|usb audio"]
    wizard.toggle_mic_test()
    wizard.poll()
    assert "61" in wizard.message_label.text()
    wizard.go_next()
    assert services.audio_setup.saved == ("alsa|usb audio", "alsa|usb audio")
    assert wizard.autostart_button.isChecked()
    wizard.go_next()                                  # Fertig
    assert autostart.enabled()
    assert wizard.result() == 1


def test_wizard_untested_station_asks_and_can_stay(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import first_run

    wizard, services, _settings, _autostart = make_wizard(tmp_path)
    wizard.go_next()
    monkeypatch.setattr(first_run.ConfirmDialog, "ask", classmethod(lambda cls, *a: False))
    wizard.go_next()
    assert first_run.STEPS[wizard.step] == "station" and services.station_settings.saved is None
    wizard.draft = wizard.draft.changed(dmr_id="")
    monkeypatch.setattr(first_run.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    wizard.go_next()
    assert "DMR-ID" in wizard.message_label.text()
    wizard.reject()


def test_wizard_autostart_can_be_switched_off(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import first_run

    monkeypatch.setattr(first_run.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    wizard, _services, settings, autostart = make_wizard(tmp_path, codec_ready=True)
    settings.update(setup_requested=True)
    wizard.show_step(len(first_run.STEPS) - 1)
    wizard.toggle_autostart()
    assert "aus" in wizard.autostart_button.text()
    wizard.go_next()
    assert not autostart.enabled()
    assert not settings.settings.setup_requested


def test_run_first_run_only_when_needed(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import first_run

    shown = []
    monkeypatch.setattr(first_run.FirstRunWizard, "exec", lambda self: shown.append(True) or 0)
    settings = SettingsStore(tmp_path)
    ready = SimpleNamespace(station_settings=FakeStation(), codec_setup=FakeCodec(),
                            audio_setup=FakeAudioSetup())
    assert not first_run.run_first_run_if_needed(tmp_path, settings, fullscreen=False, services=ready)
    missing = SimpleNamespace(station_settings=FakeStation(missing=True), codec_setup=FakeCodec(),
                              audio_setup=FakeAudioSetup())
    autostart, _ = make_autostart(tmp_path)
    assert first_run.run_first_run_if_needed(tmp_path, settings, fullscreen=False, services=missing,
                                             autostart=autostart)
    assert shown == [True]


def test_system_page_setup_and_autostart(qt, tmp_path, monkeypatch):
    from carendmr.digifunk import pages
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    restarted = []
    window._restart = lambda: restarted.append(True)
    window.autostart, _ = make_autostart(tmp_path)
    page = window.build_page("system")
    assert "aus" in page.autostart_button.text()
    page.toggle_autostart()
    assert window.autostart.enabled() and "ein" in page.autostart_button.text()
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.start_setup()
    assert window.settings.settings.setup_requested and restarted == [True]
