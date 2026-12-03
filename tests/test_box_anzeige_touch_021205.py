"""0.2.1.205: Anzeige mit Ort, Hotlist-Plätzen 1–4 und Antippen per Touch."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.box.display import render
from carendmr.box.display.service import make_tap_handler
from carendmr.box.display.status import DisplayStatus, HotSlot, Speaker, collect_status
from carendmr.box.display.touch import (
    ABS_X, ABS_Y, BTN_TOUCH, EV_ABS, EV_KEY, EV_SYN, AxisRange, TapDecoder, find_touch_device,
)
from carendmr.box.favorites import BoxChannel
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.controller import KeypadController


class _Op:
    talkgroup, timeslot, call_type = 262, 2, "group"
    ready, transmitting, receive_muted, agc_enabled = True, False, False, True
    output_volume_percent = 200

    def __init__(self, call=None, recent=()):
        self._call, self._recent = call, recent
        self.connected = []

    def current_call(self):
        return self._call

    def recent_heard(self, count=5):
        return self._recent

    def connect(self, tg, ts=2, ct="group", **kw):
        self.connected.append(tg)
        self.talkgroup = tg
        return True


class _Fav:
    loads = 0

    def load(self):
        _Fav.loads += 1

    def favorites(self, network):
        return [BoxChannel(262, "Deutschland"), BoxChannel(9990, "Papagei", 2, "private")]

    def hotlist(self, network):
        return (BoxChannel(262, "Deutschland"), None, BoxChannel(9990, "Papagei", 2, "private"), None)


class _Say:
    def __init__(self):
        self.said = []

    def announce(self, text, interrupt=True):
        self.said.append(text)

    def busy(self):
        return False


def test_ort_bei_sprecher_und_letzten():
    contact = SimpleNamespace(callsign="DL1ABC", display_name="Peter", country="Germany",
                              city="Augsburg")
    call = SimpleNamespace(source_id=1, talkgroup=262, elapsed_seconds=3, contact=contact)
    entry = SimpleNamespace(callsign="DK7EE", name="Axel", city="Frankfurt", source_id=2,
                            talkgroup=262, ended_at="2026-12-03T10:00:00+00:00")
    actions = BoxKeypadActions(_Op(call, (entry,)), _Fav(), _Say())
    status = collect_status(actions)
    assert status.speaker.city == "Augsburg"
    assert status.recent[0].city == "Frankfurt"
    texts = [op.text for op in render.layout(status) if isinstance(op, render.Text)]
    assert "Augsburg · Germany · TG 262 · 3 s" in texts
    assert "Axel · Frankfurt" in texts


def test_hotlist_in_status_und_bild():
    _Fav.loads = 0
    actions = BoxKeypadActions(_Op(), _Fav(), _Say())
    status = collect_status(actions, reload_hotlist=True)
    assert _Fav.loads == 1
    assert status.hotlist == (HotSlot(1, 262, "Deutschland", True), HotSlot(2),
                              HotSlot(3, 9990, "Papagei", False), HotSlot(4))
    texts = [op.text for op in render.layout(status) if isinstance(op, render.Text)]
    assert {"262", "Deutschland", "9990", "Papagei", "frei"} <= set(texts)


def test_felder_treffen():
    zones = dict(render.hotlist_zones())
    for slot, zone in zones.items():
        assert render.zone_at(zone.x + zone.w / 2, zone.y + zone.h / 2) == slot
    assert render.zone_at(500, 20) is None
    # Felder liegen zwischen Talkgroup und Band und überlappen nichts.
    assert zones[1].y + zones[1].h < render.BAND_Y


DEVICES = """I: Bus=0019 Vendor=0001 Product=0001 Version=0100
N: Name="gpio-keys"
H: Handlers=kbd event0
B: EV=3

I: Bus=0003 Vendor=0eef Product=0005 Version=0111
N: Name="WaveShare WS170120"
H: Handlers=mouse0 event3
B: EV=1b
B: ABS=260800000000003
"""


def test_touch_geraet_finden():
    assert find_touch_device(DEVICES) == "event3"
    assert find_touch_device("N: Name=\"x\"\nH: Handlers=kbd event0\n") is None
    both = DEVICES + "\nN: Name=\"USB Touchscreen\"\nH: Handlers=event5\nB: ABS=3\n"
    assert find_touch_device(both) == "event5"


def test_tipp_dekodieren_und_skalieren():
    taps = []
    times = iter([1.0, 1.1, 2.0])
    decoder = TapDecoder(AxisRange(0, 4095), AxisRange(0, 4095), 1024, 600,
                         lambda x, y: taps.append((round(x), round(y))), clock=lambda: next(times))

    def touch(x, y):
        decoder.feed(EV_ABS, ABS_X, x)
        decoder.feed(EV_ABS, ABS_Y, y)
        decoder.feed(EV_KEY, BTN_TOUCH, 1)
        decoder.feed(EV_SYN, 0, 0)
        decoder.feed(EV_ABS, ABS_X, x + 10)       # Finger wandert: kein zweiter Tipp
        decoder.feed(EV_SYN, 0, 0)
        decoder.feed(EV_KEY, BTN_TOUCH, 0)
        decoder.feed(EV_SYN, 0, 0)

    touch(4095, 0)
    touch(0, 4095)          # zu schnell nach dem ersten (Entprellung)
    touch(2048, 2048)
    assert taps == [(1023, 0), (512, 300)]


def test_tipp_auf_platz_waehlt_wie_taste():
    op = _Op()
    say = _Say()
    actions = BoxKeypadActions(op, _Fav(), say, background=lambda f: f())
    controller = KeypadController(actions)
    zone = dict(render.hotlist_zones())[3]
    clock = iter([10.0])
    on_tap = make_tap_handler(controller.feed, clock=lambda: next(clock))
    on_tap(zone.x + 5, zone.y + 5)
    on_tap(5, 5)                       # daneben: nichts
    for step in range(100):
        controller.tick(10.0 + step * 0.02)
    assert op.connected == [9990]
    assert any(text.startswith("Platz 3") for text in say.said)
