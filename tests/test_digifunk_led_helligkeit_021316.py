"""0.2.1.316: LED-Helligkeit unter Einstellungen → Anzeige (PWM)."""
from __future__ import annotations

import json

from carendmr.digifunk.panel import LED_BRIGHTNESS_CHOICES, Panel, PanelLogic, led_value
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_stufen_und_wert():
    assert LED_BRIGHTNESS_CHOICES[0] == 100 and min(LED_BRIGHTNESS_CHOICES) == 5
    assert led_value(False, 0.3) == 0
    assert led_value(True, 0.3) == 0.3
    assert led_value(True, 0.3, pwm=False) == 1


def test_einstellung_gespeichert_und_geprueft(tmp_path):
    store = SettingsStore(tmp_path)
    path = store.path
    assert store.settings.led_brightness == 100
    store.update(led_brightness=30)
    assert SettingsStore(tmp_path).settings.led_brightness == 30
    data = json.loads(path.read_text(encoding="utf-8"))
    data["led_brightness"] = 42
    path.write_text(json.dumps(data), encoding="utf-8")
    assert SettingsStore(tmp_path).settings.led_brightness == 100


class FakeHardware:
    def __init__(self):
        self.calls = []

    def set_leds(self, green, red):
        self.calls.append(("leds", green, red))

    def set_brightness(self, percent):
        self.calls.append(("brightness", percent))


def test_panel_reicht_helligkeit_weiter():
    hw = FakeHardware()
    panel = Panel(PanelLogic(), hw)
    panel.set_brightness(15)
    assert ("brightness", 15) in hw.calls
    Panel(PanelLogic(), None).set_brightness(15)      # ohne Hardware: nichts passiert


def test_knopf_in_anzeige(qt, tmp_path):
    from carendmr.digifunk.pages import SettingsPage

    store = SettingsStore(tmp_path)
    page = SettingsPage(None, "de", store, section="display")
    assert page.led_button.text() == "LED-Helligkeit: 100 %"
    assert not page.led_button.isHidden()
    page.led_button.click()
    assert store.settings.led_brightness == 60 and page.led_button.text() == "LED-Helligkeit: 60 %"
    for _ in LED_BRIGHTNESS_CHOICES[1:]:
        page.led_button.click()
    assert store.settings.led_brightness == 100
