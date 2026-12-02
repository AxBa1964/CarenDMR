"""0.2.1.189: Info + großer Kreis zusammen öffnet den WLAN-Einrichtungs-Hotspot."""
from __future__ import annotations

import threading

from carendmr.box.keypad.controller import INFO, INFO_POWER, POWER, KeypadController
from carendmr.box.keypad.gestures import Gesture
from carendmr.box.keypad.hotspot import CANCEL_TEXT, FAILED_TEXT, START_TEXT, KeypadHotspot


class _Actions:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append(name)


def test_info_und_kreis_zusammen_loest_nur_hotspot_aus():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(INFO, True, 0.0)
    ctl.feed(POWER, True, 0.05)
    ctl.feed(INFO, False, 0.2)
    ctl.feed(POWER, False, 0.25)
    for t in (0.5, 1.0, 4.0):
        ctl.tick(t)
    assert [c for c in actions.calls if c != "clear_receive_mute"] == ["wifi_setup"]


def test_kreis_lang_bleibt_herunterfahren():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(POWER, True, 0.0)
    ctl.tick(3.2)
    ctl.feed(POWER, False, 3.3)
    assert "shutdown" in actions.calls and "wifi_setup" not in actions.calls


def test_combo_name():
    assert INFO_POWER == "info+power"


class _Wifi:
    def __init__(self) -> None:
        self.stopped = 0

    def stop_hotspot(self) -> None:
        self.stopped += 1


def _hotspot(run, said, order):
    return KeypadHotspot(
        ".", announce=said.append, wifi=_Wifi(), run_onboarding=run,
        before=lambda: order.append("before"), after=lambda: order.append("after"),
        background=lambda f: threading.Thread(target=f, daemon=True).start())


def test_erfolgreiche_einrichtung():
    said, order, kwargs = [], [], {}

    def run(root, **kw):
        kwargs.update(kw)
        order.append("run")
        return True

    hs = _hotspot(run, said, order)
    hs.toggle()
    for _ in range(100):
        if not hs.active:
            break
        threading.Event().wait(0.01)
    assert said[0] == START_TEXT
    assert order == ["before", "run", "after"]
    assert kwargs["force"] is True and kwargs["wait"] is False
    assert not hs.active


def test_zweiter_griff_bricht_ab_und_schliesst_hotspot():
    said, order = [], []
    started = threading.Event()

    def run(root, *, done, **kw):
        started.set()
        done.wait(2)
        return True

    hs = _hotspot(run, said, order)
    hs.toggle()
    assert started.wait(1)
    assert hs.active
    hs.toggle()
    for _ in range(100):
        if not hs.active:
            break
        threading.Event().wait(0.01)
    assert CANCEL_TEXT in said
    assert hs._wifi.stopped == 1
    assert order[-1] == "after"
    assert any("Hotspot beendet" in t for t in said)


def test_hotspot_startet_nicht():
    said, order = [], []
    hs = _hotspot(lambda root, **kw: False, said, order)
    hs.toggle()
    for _ in range(100):
        if not hs.active:
            break
        threading.Event().wait(0.01)
    assert FAILED_TEXT in said and order == ["before", "after"]


def test_onboarding_endet_bei_aeusserem_done():
    from carendmr.box import onboarding

    class W:
        def is_connected(self): return True
        def start_hotspot(self): pass
        def scan_ssids(self): return []

    done = threading.Event()
    done.set()
    orig = onboarding._make_setup_server

    class S:
        def serve_forever(self): pass
        def shutdown(self): pass
        def server_close(self): pass

    onboarding._make_setup_server = lambda *a, **k: S()
    try:
        assert onboarding.run_box_onboarding(".", wifi=W(), announce=lambda t: None,
                                             out=lambda m: None, force=True, wait=False, done=done)
    finally:
        onboarding._make_setup_server = orig


def test_runner_verdrahtet_hotspot():
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "carendmr/box/keypad/runner.py").read_text(encoding="utf-8")
    assert "wifi_setup_action=hotspot.toggle" in src
    assert "before=admin_close" in src
