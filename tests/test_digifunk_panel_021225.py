"""DigiFunk – Bedienfeld am GPIO: Tasten, Drehregler, PTT, LEDs (0.2.1.225)."""
from __future__ import annotations

import threading

from carendmr.digifunk.actions import Action
from carendmr.digifunk.bindings import BUTTONS, KeyBindings
from carendmr.digifunk.panel import (
    BUTTON_PINS,
    KNOB,
    LED_PINS,
    PTT_PINS,
    Panel,
    PanelEvent,
    PanelLogic,
    describe,
    input_pins,
    led_pattern,
    run_gpio_test,
    spi_enabled,
)
from carendmr.digifunk.settings import SettingsStore


# ------------------------------------------------------------ Belegung
def test_pins_match_concept_f2():
    assert [BUTTON_PINS[b] for b in ("R1", "R2", "R3", "R4", "R5", "R6")] == [17, 27, 22, 10, 9, 11]
    assert (BUTTON_PINS["L1"], BUTTON_PINS["L2"]) == (23, 24)
    assert (BUTTON_PINS["MU"], BUTTON_PINS["MD"]) == (8, 7)
    assert PTT_PINS == {"PTT_TOP": 4, "PTT_MIC": 25}
    assert input_pins()[KNOB] == 13
    assert LED_PINS == {"rx": 12, "tx": 16}
    pins = list(input_pins().values()) + [5, 6] + list(LED_PINS.values())
    assert len(pins) == len(set(pins))                 # kein Pin doppelt
    assert not set(pins) & {2, 3, 14, 15, 18, 19, 20, 21}   # I2C, UART, I2S frei


def test_every_panel_button_is_assignable():
    from carendmr.digifunk.expander import EXPANDER_KEYS

    assert set(BUTTON_PINS) | set(EXPANDER_KEYS) == set(BUTTONS)   # Expander seit 0.2.1.312


def test_describe_names_plate_and_adapter_label():
    assert describe("R4") == "Platz 4 · R4 · GPIO10 (Aufdruck SPIMOSI)"
    assert describe("PTT_MIC") == "Platz 10 · PTT Mikrofon · GPIO25"
    assert describe(KNOB).startswith("Platz D · Drehregler-Taste · GPIO13")


# ------------------------------------------------------------ Logik
def test_short_and_long_press():
    logic = PanelLogic()
    logic.on_input("R1", True, 10.0)
    logic.on_input("R1", False, 10.2)
    assert logic.poll(10.3) == [PanelEvent("button", "R1", "short")]
    logic.on_input("R1", True, 11.0)
    assert logic.poll(11.5) == []
    assert logic.poll(11.8) == [PanelEvent("button", "R1", "long")]   # schon beim Halten
    logic.on_input("R1", False, 13.0)
    assert logic.poll(13.1) == []                                     # nicht doppelt


def test_long_press_recognised_on_release_when_poll_was_late():
    logic = PanelLogic()
    logic.on_input("L2", True, 1.0)
    logic.on_input("L2", False, 2.0)
    assert logic.poll(2.1) == [PanelEvent("button", "L2", "long")]


def test_release_without_press_is_ignored():
    logic = PanelLogic()
    logic.on_input("R3", False, 1.0)
    assert logic.poll(1.1) == []


def test_knob_press_and_rotation():
    logic = PanelLogic()
    logic.on_rotate(1)
    logic.on_rotate(-1)
    logic.on_input(KNOB, True, 1.0)
    logic.on_input(KNOB, False, 1.1)
    assert logic.poll(1.2) == [PanelEvent("rotate", steps=1), PanelEvent("rotate", steps=-1)]
    assert logic.poll(1.5) == [PanelEvent("knob", KNOB, "short")]   # nach der Doppelklick-Zeit
    logic.reverse = True
    logic.on_rotate(1)
    assert logic.poll(2.0) == [PanelEvent("rotate", steps=-1)]


def test_knob_double_click_and_long():
    logic = PanelLogic()
    logic.on_input(KNOB, True, 1.0)
    logic.on_input(KNOB, False, 1.1)
    logic.on_input(KNOB, True, 1.25)
    assert logic.poll(1.26) == [PanelEvent("knob", KNOB, "double")]
    logic.on_input(KNOB, False, 1.35)
    assert logic.poll(2.0) == []                     # zweites Loslassen zählt nicht
    logic.on_input(KNOB, True, 3.0)                  # lang: sofort beim Halten, kein Warten
    assert logic.poll(3.8) == [PanelEvent("knob", KNOB, "long")]
    logic.on_input(KNOB, False, 4.0)
    assert logic.poll(4.5) == []
    # zwei langsame Klicks = zweimal kurz
    logic.on_input(KNOB, True, 5.0)
    logic.on_input(KNOB, False, 5.1)
    logic.on_input(KNOB, True, 5.6)
    logic.on_input(KNOB, False, 5.7)
    assert logic.poll(6.1) == [PanelEvent("knob", KNOB, "short")] * 2


def test_ptt_sends_while_any_source_is_held():
    logic = PanelLogic()
    logic.on_input("PTT_MIC", True, 1.0)
    logic.on_input("PTT_TOP", True, 1.1)
    logic.on_input("PTT_MIC", False, 1.2)
    assert logic.poll(1.3) == [PanelEvent("ptt", "PTT_MIC", "down")]
    assert logic.ptt_held
    logic.on_input("PTT_TOP", False, 5.0)
    assert logic.poll(5.1) == [PanelEvent("ptt", "PTT_TOP", "up")]   # nie „lang“ bei PTT


def test_inputs_from_other_threads():
    logic = PanelLogic()
    threads = [threading.Thread(target=logic.on_rotate, args=(1,)) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(logic.poll(1.0)) == 20


# ------------------------------------------------------------ LEDs
def test_led_codes():
    assert led_pattern("transmitting", True, False, 0.0) == (False, True)
    assert led_pattern("connected", False, True, 0.0) == (True, False)
    assert led_pattern("connected", False, False, 0.0) == (False, False)
    assert led_pattern("connecting", False, False, 0.1) == (True, False)
    assert led_pattern("connecting", False, False, 0.6) == (False, False)
    assert led_pattern("disconnected", False, False, 0.1) == (True, False)
    assert led_pattern("disconnected", False, False, 0.6) == (False, True)
    assert led_pattern("error", False, False, 0.6) == (False, True)
    # Senden abgelehnt: rot schnell, auch wenn gerade Empfang läuft
    assert led_pattern("connected", False, True, 0.0, alert_until=3.0) == (False, True)
    assert led_pattern("connected", False, True, 0.2, alert_until=3.0) == (False, False)


class FakeHardware:
    def __init__(self, on_input=None, on_rotate=None):
        self.on_input = on_input
        self.on_rotate = on_rotate
        self.leds = []
        self.errors = [("R6", 11, "belegt")]
        self.working = True
        self.closed = False

    def set_leds(self, green, red):
        self.leds.append((green, red))

    def close(self):
        self.closed = True


def test_panel_sets_leds_only_on_change_and_alert():
    hardware = FakeHardware()
    panel = Panel(PanelLogic(), hardware)
    panel.update_leds("connected", False, True, now=1.0)
    panel.update_leds("connected", False, True, now=1.1)
    assert hardware.leds == [(True, False)]
    panel.alert(now=2.0)
    assert panel.update_leds("connected", False, True, now=2.0) == (False, True)
    assert panel.update_leds("connected", False, True, now=5.1) == (True, False)
    panel.close()
    assert hardware.closed


# ------------------------------------------------------------ SPI
def test_spi_detection(tmp_path):
    config = tmp_path / "config.txt"
    dev = tmp_path / "dev"
    dev.mkdir()
    config.write_text("#dtparam=spi=on\ndtparam=audio=on\n", encoding="utf-8")
    assert not spi_enabled((config,), dev)
    config.write_text("dtparam=spi=on  # an\n", encoding="utf-8")
    assert spi_enabled((config,), dev)
    config.write_text("", encoding="utf-8")
    (dev / "spidev0.0").write_text("")
    assert spi_enabled((tmp_path / "fehlt.txt",), dev)


# ------------------------------------------------------------ Prüfwerkzeug
def test_gpio_test_reports_inputs_and_drives_leds():
    lines = []
    stop = threading.Event()
    made = []

    def factory(on_input, on_rotate):
        hardware = FakeHardware(on_input, on_rotate)
        made.append(hardware)
        return hardware

    def sleep(_seconds):
        if made and len(made[0].leds) >= 3 and not stop.is_set():
            made[0].on_input("R4", True)
            made[0].on_rotate(1)
            made[0].on_input("R4", False)
            stop.set()

    assert run_gpio_test(out=lines.append, sleep=sleep, stop=stop, hardware_factory=factory) == 0
    text = "\n".join(lines)
    assert "FEHLER: R6 (GPIO11)" in text
    assert "LED grün (Empfang, GPIO12) an" in text
    assert "gedrückt     Platz 4 · R4 · GPIO10 (Aufdruck SPIMOSI)" in text
    assert "Drehregler rechts herum (+1)" in text
    hardware = made[0]
    assert hardware.leds[:3] == [(True, False), (False, True), (False, False)]
    assert (True, False) in hardware.leds[3:]          # grün, solange gedrückt
    assert hardware.closed


def test_gpio_test_without_gpio():
    lines = []

    def factory(*_args):
        raise ImportError("gpiozero")

    assert run_gpio_test(out=lines.append, hardware_factory=factory) == 1
    assert "gpiozero fehlt" in lines[-1]


def test_main_accepts_gpio_test(monkeypatch):
    from carendmr import app
    from carendmr.digifunk import panel

    monkeypatch.setattr(panel, "run_gpio_test", lambda: 7)
    assert app.run(["--digifunk-gpio-test"]) == 7


# ------------------------------------------------------------ Belegung/Einstellung
def test_mic_up_down_are_assignable_with_defaults(tmp_path):
    bindings = KeyBindings(tmp_path)
    assert bindings.action_for("MU") is Action.NEXT_FAVORITE
    assert bindings.action_for("MD") is Action.PREVIOUS_FAVORITE
    bindings.assign("MU", "long", Action.VOLUME_UP)
    assert KeyBindings(tmp_path).action_for("MU", "long") is Action.VOLUME_UP


def test_knob_reverse_setting_persists(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.knob_reverse is False
    store.update(knob_reverse=True)
    assert SettingsStore(tmp_path).settings.knob_reverse is True


# ------------------------------------------------------------ Fenster (Qt)
import os  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture()
def qt():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def make_panel_window(tmp_path):
    from carendmr.digifunk.radio import DigiFunkRadio
    from carendmr.digifunk.window import DigiFunkWindow
    from tests.test_digifunk_core import FakeBackend

    settings = SettingsStore(tmp_path)
    backend = FakeBackend()
    radio = DigiFunkRadio({"dmr": backend}, run_async=lambda job: job())
    hardware = FakeHardware()
    panel = Panel(PanelLogic(), hardware)
    window = DigiFunkWindow(radio, settings, bindings=KeyBindings(tmp_path), panel=panel)
    return window, backend, panel, hardware


def test_window_panel_main_view(qt, tmp_path, monkeypatch):
    window, backend, panel, hardware = make_panel_window(tmp_path)
    window.trigger(Action.HOTLIST_1)
    first = backend.connected[-1].talkgroup
    count = len(backend.connected)
    panel.logic.on_rotate(1)
    panel.logic.on_rotate(1)
    window.panel_tick()
    qt.processEvents()
    assert len(backend.connected) == count                   # Drehen markiert nur
    marked = window._browse
    assert marked is not None and marked.talkgroup != first
    assert "Drehregler drücken verbindet" in window.message_label.text()
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))
    assert backend.connected[-1].talkgroup == marked.talkgroup   # Drücken verbindet
    opened = []
    monkeypatch.setattr(window, "open_menu", lambda: opened.append(True))
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))     # nichts markiert → Menü
    window.handle_panel_event(PanelEvent("knob", KNOB, "long"))
    window.handle_panel_event(PanelEvent("button", "L1", "short"))   # Vorgabe: Menü
    assert len(opened) == 3
    window.browse(-1)
    window._browse_until = 0.0                                       # Markierung abgelaufen
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))
    assert len(opened) == 4
    window.handle_panel_event(PanelEvent("button", "R5", "short"))   # Vorgabe: lauter
    window.close()
    assert hardware.closed


def test_window_panel_ptt_and_leds(qt, tmp_path):
    window, backend, panel, hardware = make_panel_window(tmp_path)
    window.trigger(Action.HOTLIST_1)
    panel.logic.on_input("PTT_MIC", True)
    window.panel_tick()
    qt.processEvents()
    assert backend.tx
    window.refresh()
    window.panel_tick()
    assert hardware.leds[-1] == (False, True)                # rot beim Senden
    panel.logic.on_input("PTT_MIC", False)
    window.panel_tick()
    qt.processEvents()
    assert not backend.tx
    backend.ready = False                                    # Senden abgelehnt
    window.handle_panel_event(PanelEvent("ptt", "PTT_TOP", "down"))
    assert window.message_label.text()
    assert panel._alert_until > 0
    window.handle_panel_event(PanelEvent("ptt", "PTT_TOP", "up"))
    window.close()


def test_window_panel_in_keys_page_learns_rotates_and_goes_back(qt, tmp_path):
    window, _backend, _panel, _hardware = make_panel_window(tmp_path)
    page = window.build_page("keys")
    page.setModal(True)
    page.show()
    qt.processEvents()
    if qt.activeModalWidget() is not page:
        pytest.skip("Qt-Plattform meldet kein modales Fenster")
    window.handle_panel_event(PanelEvent("button", "MU", "long"))
    assert page.focusWidget() is page.slot_buttons[("MU", "long")]
    assert "Mikrofon UP · lang" in page.message_label.text()
    window.handle_panel_event(PanelEvent("rotate", steps=1))
    assert page.focusWidget() is not page.slot_buttons[("MU", "long")]
    assert page.reverse_button is not None and "normal" in page.reverse_button.text()
    page.toggle_reverse()
    assert window.settings.settings.knob_reverse
    window.panel_tick()
    assert window.panel.logic.reverse
    window.handle_panel_event(PanelEvent("knob", KNOB, "long"))   # lang = zurück
    assert not page.isVisible()
    window.close()


def test_window_panel_knob_short_clicks_focused_button(qt, tmp_path):
    window, _backend, _panel, _hardware = make_panel_window(tmp_path)
    page = window.build_page("keys")
    clicked = []
    page.choose = lambda button, press: clicked.append((button, press))
    for (button, press), widget in page.slot_buttons.items():
        widget.clicked.disconnect()
        widget.clicked.connect(lambda _=False, b=button, p=press: page.choose(b, p))
    page.setModal(True)
    page.show()
    qt.processEvents()
    if qt.activeModalWidget() is not page:
        pytest.skip("Qt-Plattform meldet kein modales Fenster")
    page.learn("R2", "short")
    window.handle_panel_event(PanelEvent("knob", KNOB, "short"))
    assert clicked == [("R2", "short")]
    page.reject()
    window.close()


def test_window_panel_works_inside_open_menu(qt, tmp_path):
    """Fehler 06.12.: Menü per Drehregler geöffnet → Drehregler danach taub."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    window, _backend, panel, _hardware = make_panel_window(tmp_path)
    seen = {}

    def inside_menu():
        menu = QApplication.activeModalWidget()
        seen["menu"] = menu
        if menu is None:
            return
        seen["before"] = menu.focusWidget()
        panel.logic.on_rotate(1)                              # über den echten Zeitgeber
        QTimer.singleShot(300, check_and_leave)

    def check_and_leave():
        menu = seen["menu"]
        seen["after"] = menu.focusWidget()
        panel.logic.on_input(KNOB, True, 10.0)                # Doppelklick = zurück
        panel.logic.on_input(KNOB, False, 10.05)
        panel.logic.on_input(KNOB, True, 10.15)
        QTimer.singleShot(1500, lambda: menu.isVisible() and menu.reject())   # Notbremse

    panel.logic.on_input(KNOB, True)
    panel.logic.on_input(KNOB, False)
    QTimer.singleShot(800, inside_menu)
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.start(4000)
    while deadline.isActive() and "after" not in seen:
        qt.processEvents()
    while deadline.isActive() and seen.get("menu") is not None and seen["menu"].isVisible():
        qt.processEvents()
    assert seen.get("menu") is not None, "Menü hat sich nicht geöffnet"
    assert seen["after"] is not seen["before"]                # Drehen wirkt im Menü
    assert not seen["menu"].isVisible()                       # Doppelklick ging zurück
    window.close()


# ------------------------------------------------------------ nur einmal starten
def test_instance_lock_blocks_second_start(tmp_path):
    import os as _os

    from carendmr.digifunk.instance import InstanceLock, already_running_message, lock_path

    first = InstanceLock(lock_path(tmp_path))
    second = InstanceLock(lock_path(tmp_path))
    assert first.acquire()
    assert not second.acquire()
    assert second.other_pid() == _os.getpid()
    assert "läuft schon (Prozess" in already_running_message(second.other_pid())
    first.release()
    assert second.acquire()                                   # nach dem Ende wieder frei
    second.release()


def test_run_digifunk_refuses_second_start(tmp_path, capsys):
    from carendmr.digifunk.instance import InstanceLock, lock_path
    from carendmr.digifunk.window import run_digifunk

    holder = InstanceLock(lock_path(tmp_path))
    assert holder.acquire()
    assert run_digifunk(tmp_path, windowed=True) == 1
    assert "DigiFunk läuft schon" in capsys.readouterr().out
    holder.release()


def test_gpio_test_refuses_while_digifunk_runs(monkeypatch, capsys):
    from carendmr import app
    from carendmr.digifunk import instance, panel as panel_module

    monkeypatch.setattr(panel_module, "run_gpio_test", lambda: 0)
    monkeypatch.setattr(instance.InstanceLock, "acquire", lambda self: False)
    assert app.run(["--digifunk-gpio-test"]) == 1
    assert "DigiFunk läuft gerade" in capsys.readouterr().out
