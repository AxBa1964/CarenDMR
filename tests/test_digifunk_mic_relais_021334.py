"""DigiFunk – Yaesu-Mikrofon an RJ45, Relais schaltet die Mikrofonquelle (0.2.1.334)."""
from __future__ import annotations

import threading
from pathlib import Path

from carendmr.digifunk.panel import (
    BUTTON_PINS,
    LED_PINS,
    MIC_RELAY_PIN,
    PTT_PINS,
    KNOB_PINS,
    Panel,
    PanelLogic,
    run_gpio_test,
)

ROOT = Path(__file__).resolve().parents[1]


class RelayHardware:
    def __init__(self, on_input=None, on_rotate=None):
        self.on_input = on_input
        self.on_rotate = on_rotate
        self.leds = []
        self.relay = []
        self.errors = []
        self.working = True
        self.closed = False

    def set_leds(self, green, red):
        self.leds.append((green, red))

    def set_mic_relay(self, on):
        self.relay.append(on)

    def close(self):
        self.closed = True


def _panel():
    hardware = RelayHardware()
    return Panel(PanelLogic(), hardware), hardware


def test_relay_pin_is_free_and_has_boot_pull_down():
    used = set(BUTTON_PINS.values()) | set(PTT_PINS.values()) | set(KNOB_PINS.values())
    used |= set(LED_PINS.values()) | {2, 3, 14, 15, 17, 27}   # I2C, UART, INTA
    assert MIC_RELAY_PIN == 26 and MIC_RELAY_PIN not in used
    assert MIC_RELAY_PIN >= 9           # GPIO0–8 haben beim Booten Pull-up → Relais zöge an


def test_mic_ptt_switches_relay_before_transmit_and_back_after():
    panel, hardware = _panel()
    panel.logic.on_input("PTT_MIC", True, now=0.0)
    events = panel.poll(now=0.0)
    assert [(e.kind, e.press) for e in events] == [("ptt", "down")]
    assert hardware.relay == [True] and panel.mic_relay_on      # schon vor dem Senden
    panel.update_leds("transmitting", True, False, now=0.1)
    panel.logic.on_input("PTT_MIC", False, now=1.0)
    panel.poll(now=1.0)
    assert panel.mic_relay_on                                    # sendet noch → bleibt
    panel.update_leds("connected", False, False, now=1.1)
    assert hardware.relay == [True, False] and not panel.mic_relay_on


def test_other_ptt_keeps_builtin_capsule():
    panel, hardware = _panel()
    panel.logic.on_input("PTT_TOP", True, now=0.0)
    panel.poll(now=0.0)
    panel.update_leds("transmitting", True, False, now=0.1)
    panel.logic.on_input("PTT_TOP", False, now=1.0)
    panel.poll(now=1.0)
    panel.update_leds("connected", False, False, now=1.1)
    assert hardware.relay == [] and not panel.mic_relay_on


def test_refused_transmit_releases_relay_on_release():
    panel, hardware = _panel()
    panel.logic.on_input("PTT_MIC", True, now=0.0)
    panel.poll(now=0.0)
    panel.update_leds("disconnected", False, False, now=0.1)    # nicht bereit
    assert panel.mic_relay_on
    panel.logic.on_input("PTT_MIC", False, now=0.5)
    panel.poll(now=0.5)
    assert hardware.relay == [True, False]


def test_close_drops_relay():
    panel, hardware = _panel()
    panel.logic.on_input("PTT_MIC", True, now=0.0)
    panel.poll(now=0.0)
    panel.close()
    assert hardware.relay == [True, False] and hardware.closed


def test_panel_without_relay_hardware_still_works():
    class Plain:
        def set_leds(self, *_):
            pass

    panel = Panel(PanelLogic(), Plain())
    panel.logic.on_input("PTT_MIC", True, now=0.0)
    assert panel.poll(now=0.0)[0].press == "down"
    assert panel.mic_relay_on


def test_gpio_test_clicks_relay_and_follows_mic_ptt():
    lines, made = [], []
    stop = threading.Event()

    def factory(on_input, on_rotate):
        made.append(RelayHardware(on_input, on_rotate))
        return made[0]

    def sleep(_seconds):
        hardware = made[0]
        if len(hardware.relay) >= 2 and not stop.is_set():
            hardware.on_input("PTT_MIC", True)
            hardware.on_input("PTT_MIC", False)
            stop.set()

    assert run_gpio_test(out=lines.append, sleep=sleep, stop=stop, hardware_factory=factory) == 0
    text = "\n".join(lines)
    assert "Mikrofon-Relais (GPIO26) an" in text
    assert made[0].relay == [True, False, True, False]


def test_docs_describe_yaesu_wiring():
    plan = (ROOT / "docs" / "digifunk" / "hardware" / "DIGIFUNK_VERDRAHTUNG.md").read_text(encoding="utf-8")
    assert "GPIO26" in plan and "Relais" in plan and "M-70" in plan
    concept = (ROOT / "docs" / "digifunk" / "DIGIFUNK_KONZEPT.md").read_text(encoding="utf-8")
    assert "| 6 | PTT |" in concept and "Stift 1–8 = Yaesu-Pin 1–8" in concept
