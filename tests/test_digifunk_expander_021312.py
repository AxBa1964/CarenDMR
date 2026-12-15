"""DigiFunk – Gehäuse-Tasten an zwei MCP23017 (E1 0x20, E2 0x21), 0.2.1.312."""
from __future__ import annotations

import threading

import pytest

from carendmr.digifunk.actions import Action
from carendmr.digifunk.bindings import BUTTONS, CASE_BUTTONS, KeyBindings
from carendmr.digifunk.expander import (
    EXPANDER_KEYS,
    EXPANDERS,
    GPIOA,
    GPPUA,
    IODIRA,
    ExpanderKeySource,
    describe_key,
)
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.panel import (
    DESKTOP_CHORD_CASE,
    INT_PINS,
    PanelEvent,
    PanelLogic,
    describe,
    input_pins,
    run_gpio_test,
)


class FakeBus:
    """Zwei Expander; ``levels`` = Pegel GPIOA/GPIOB (1 = offen, 0 = gegen GND)."""

    def __init__(self, present=(0x20, 0x21)):
        self.present = set(present)
        self.levels = {address: [0xFF, 0xFF] for address in self.present}
        self.writes: list[tuple[int, bytes]] = []
        self.closed = False
        self.fail = False

    def _check(self, address):
        if address not in self.present or self.fail:
            raise OSError(121, "Remote I/O error")

    def write(self, address, data):
        self._check(address)
        self.writes.append((address, bytes(data)))

    def read(self, address, register, count):
        self._check(address)
        assert (register, count) == (GPIOA, 2)
        return bytes(self.levels[address])

    def press(self, name, down=True):
        chip, port, bit = EXPANDER_KEYS[name]
        levels = self.levels[EXPANDERS[chip]]
        index = 0 if port == "A" else 1
        if down:
            levels[index] &= ~(1 << bit) & 0xFF
        else:
            levels[index] |= 1 << bit

    def close(self):
        self.closed = True


def make_source(bus):
    events = []
    source = ExpanderKeySource(lambda name, pressed, now: events.append((name, pressed)),
                               bus_factory=lambda: bus, start=False)
    return source, events


# ------------------------------------------------------------ Belegung
def test_layout_matches_wiring_plan():
    assert EXPANDERS == {"E1": 0x20, "E2": 0x21}
    assert EXPANDER_KEYS["F1"] == ("E1", "A", 0)
    assert EXPANDER_KEYS["F8"] == ("E1", "B", 0)
    assert EXPANDER_KEYS["MUTE"] == ("E1", "B", 2) and EXPANDER_KEYS["REC"] == ("E1", "B", 3)
    assert EXPANDER_KEYS["TG_PREV"] == ("E2", "A", 0) and EXPANDER_KEYS["TG_NEXT"] == ("E2", "B", 0)
    assert EXPANDER_KEYS["FUNC"] == ("E2", "A", 5) and EXPANDER_KEYS["AGC"] == ("E2", "B", 4)
    assert len(EXPANDER_KEYS) == 22
    places = list(EXPANDER_KEYS.values())
    assert len(places) == len(set(places))                    # kein Eingang doppelt
    assert all(bit != 7 for _chip, _port, bit in places)      # GPA7/GPB7 frei
    assert sum(1 for chip, _p, _b in places if chip == "E1") == 11


def test_wiring_doc_lists_same_inputs():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "docs" / "digifunk" / "hardware" / "DIGIFUNK_VERDRAHTUNG.md").read_text(encoding="utf-8")
    assert "| GPA0 | F1 |" in text and "| GPB2 | Stumm (mute) |" in text
    assert "| GPA0 | TG zurück ◀ |" in text


def test_case_buttons_assignable_with_defaults(tmp_path):
    assert set(CASE_BUTTONS) == set(EXPANDER_KEYS)
    assert BUTTONS[:len(CASE_BUTTONS)] == CASE_BUTTONS
    bindings = KeyBindings(tmp_path)
    assert [bindings.action_for(f"F{n}") for n in range(1, 5)] == [
        Action.HOTLIST_1, Action.HOTLIST_2, Action.HOTLIST_3, Action.HOTLIST_4]
    assert bindings.action_for("MUTE") is Action.MUTE
    assert bindings.action_for("REC") is Action.RECORD
    assert bindings.action_for("TG_NEXT") is Action.NEXT_FAVORITE
    assert bindings.action_for("TG_PREV") is Action.PREVIOUS_FAVORITE
    assert bindings.action_for("VOL_UP") is Action.VOLUME_UP
    assert bindings.action_for("VOL_DOWN") is Action.VOLUME_DOWN
    assert bindings.action_for("FN") is Action.NONE          # DMR/YSF/AGC/Herz seit 0.2.1.314 belegt
    bindings.assign("BUDDY", "short", Action.WHO_WAS_THAT)
    assert KeyBindings(tmp_path).action_for("BUDDY") is Action.WHO_WAS_THAT


def test_names_for_test_tool_and_keys_page():
    assert describe_key("F1") == "E1 GPA0"
    assert describe("MUTE") == "Stumm · E1 GPB2"
    assert describe("F9") == "F9 · E1 GPB1"
    assert tr("keys.TG_NEXT", "de") == "TG vor ▶"
    assert INT_PINS == (17, 27)
    assert set(INT_PINS) <= set(input_pins().values())        # Tischaufbau nutzt sie als R1/R2


# ------------------------------------------------------------ Lesen
def test_setup_sets_inputs_and_pullups():
    bus = FakeBus()
    source, _events = make_source(bus)
    assert source.found == ["E1", "E2"] and source.working
    assert (0x20, bytes([IODIRA, 0xFF, 0xFF])) in bus.writes
    assert (0x21, bytes([GPPUA, 0x7F, 0x7F])) in bus.writes
    assert len(source.keys()) == 22
    source.close()
    assert bus.closed


def test_press_and_release_are_debounced():
    bus = FakeBus()
    source, events = make_source(bus)
    bus.press("F1")
    source.poll_once()
    assert events == []                      # erst nach zwei gleichen Lesungen
    source.poll_once()
    assert events == [("F1", True)]
    source.poll_once()
    assert events == [("F1", True)]          # gehalten: nichts Neues
    bus.press("F1", down=False)
    source.poll_once()
    source.poll_once()
    assert events == [("F1", True), ("F1", False)]


def test_bounce_is_ignored():
    bus = FakeBus()
    source, events = make_source(bus)
    bus.press("TG_NEXT")
    source.poll_once()
    bus.press("TG_NEXT", down=False)         # Prellen: nur eine Lesung gedrückt
    source.poll_once()
    source.poll_once()
    assert events == []


def test_each_key_reports_its_own_name():
    bus = FakeBus()
    source, events = make_source(bus)
    for name in EXPANDER_KEYS:
        bus.press(name)
        source.poll_once()
        source.poll_once()
        bus.press(name, down=False)
        source.poll_once()
        source.poll_once()
    assert [name for name, pressed in events if pressed] == list(EXPANDER_KEYS)


def test_unused_inputs_are_ignored():
    bus = FakeBus()
    source, events = make_source(bus)
    bus.levels[0x20][1] = 0x7F & ~(1 << 5)   # GPB5 (frei) und GPB7 gegen GND
    bus.levels[0x20][1] |= 0x00
    source.poll_once()
    source.poll_once()
    assert events == []


def test_key_held_at_start_is_not_reported():
    bus = FakeBus()
    bus.press("F2")
    source, events = make_source(bus)
    source.poll_once()
    source.poll_once()
    assert events == []


def test_missing_second_expander():
    bus = FakeBus(present=(0x20,))
    source, _events = make_source(bus)
    assert source.found == ["E1"]
    assert source.errors and source.errors[0][:2] == ("E2", 0x21)
    assert "TG_NEXT" not in source.keys() and "F1" in source.keys()


def test_no_i2c_device():
    def broken():
        raise OSError(2, "No such file or directory: '/dev/i2c-1'")

    source = ExpanderKeySource(lambda *_a: None, bus_factory=broken, start=False)
    assert not source.working
    assert source.errors[0][0] == "I2C"
    source.close()


def test_thread_reads_and_stops():
    bus = FakeBus()
    got = threading.Event()
    source = ExpanderKeySource(lambda name, pressed, now: got.set(), bus_factory=lambda: bus,
                               poll_seconds=0.001)
    bus.press("REC")
    assert got.wait(2.0)
    source.close()
    assert bus.closed


# ------------------------------------------------------------ Bedienfeld
def test_case_keys_give_button_events():
    logic = PanelLogic()
    logic.on_input("MUTE", True, 1.0)
    logic.on_input("MUTE", False, 1.1)
    assert logic.poll(1.2) == [PanelEvent("button", "MUTE", "short")]


def test_case_chord_goes_to_desktop():
    assert DESKTOP_CHORD_CASE == ("F1", "F9")
    logic = PanelLogic()
    logic.on_input("F1", True, 10.0)
    logic.on_input("F9", True, 10.1)
    assert logic.poll(12.0) == []                      # kein „lang“ für F1/F9
    assert logic.poll(15.2) == [PanelEvent("chord", "desktop")]
    logic.on_input("F1", False, 15.5)
    logic.on_input("F9", False, 15.6)
    assert logic.poll(15.7) == []


class FakeExpander:
    def __init__(self, found=("E1", "E2"), errors=()):
        self.found = list(found)
        self.errors = list(errors)
        self.closed = False

    @property
    def working(self):
        return bool(self.found)

    def keys(self):
        return [n for n, (chip, _p, _b) in EXPANDER_KEYS.items() if chip in self.found]

    def close(self):
        self.closed = True


class ToolHardware:
    def __init__(self, on_input, expander):
        self.on_input = on_input
        self.expander = expander
        self.errors = [(f"Expander {n} (0x{a:02x})", 2, e) for n, a, e in expander.errors] if expander else []
        self.working = True
        self.leds = []
        self.closed = False

    def set_leds(self, green, red):
        self.leds.append((green, red))

    def close(self):
        self.closed = True


@pytest.mark.parametrize("expander, expected", [
    (FakeExpander(), "Expander gefunden: E1 (0x20), E2 (0x21) – 22 Tasten"),
    (FakeExpander(found=("E1",), errors=[("E2", 0x21, "Remote I/O error")]),
     "FEHLER: Expander E2 (0x21) antwortet nicht"),
    (None, "Keine Expander gefunden"),
])
def test_gpio_test_reports_expanders(expander, expected):
    lines = []
    stop = threading.Event()
    made = []

    def factory(on_input, _on_rotate):
        made.append(ToolHardware(on_input, expander))
        return made[0]

    def sleep(_seconds):
        if made and len(made[0].leds) >= 3 and not stop.is_set():
            if expander is not None:
                made[0].on_input("MUTE", True)
            stop.set()

    assert run_gpio_test(out=lines.append, sleep=sleep, stop=stop, hardware_factory=factory) == 0
    text = "\n".join(lines)
    assert expected in text
    if expander is not None:
        assert "gedrückt     Stumm · E1 GPB2" in text
