"""DigiFunk – Bluetooth-Headset koppeln, Headset-Taste als PTT (Idee 18, 0.2.1.268)."""
from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest

from carendmr.digifunk.bluetooth import (
    BluetoothError,
    BluetoothManager,
    BtDevice,
    HeadsetPtt,
    parse_devices,
    parse_info,
)
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

MAC = "00:1A:7D:DA:71:13"


class FakeCtl:
    """Spielt bluetoothctl nach: gekoppelt/verbunden je Adresse."""

    def __init__(self):
        self.calls = []
        self.state = {MAC: {"Name": "Headset X", "Paired": "no", "Connected": "no"}}
        self.fail_connect = False

    def __call__(self, args, capture_output, text, timeout):
        self.calls.append(args[1:])
        cmd = args[1:]
        out = ""
        if cmd[0] == "devices" and len(cmd) == 1:
            out = "".join(f"Device {m} {v['Name']}\n" for m, v in self.state.items()) + "Device 11:22:33:44:55:66 11-22-33-44-55-66\n"
        elif cmd[:2] == ["devices", "Paired"]:
            out = "".join(f"Device {m} {v['Name']}\n" for m, v in self.state.items() if v["Paired"] == "yes")
        elif cmd[0] == "info":
            v = self.state.get(cmd[1], {"Name": "", "Paired": "no", "Connected": "no"})
            out = f"Device {cmd[1]} (public)\n\tName: {v['Name']}\n\tPaired: {v['Paired']}\n\tConnected: {v['Connected']}\n"
        elif cmd[0] == "pair":
            self.state[cmd[1]]["Paired"] = "yes"
            out = "Pairing successful"
        elif cmd[0] == "connect":
            if not self.fail_connect:
                self.state[cmd[1]]["Connected"] = "yes"
            out = "Failed to connect: org.bluez.Error.Failed" if self.fail_connect else "Connection successful"
        elif cmd[0] == "disconnect":
            self.state[cmd[1]]["Connected"] = "no"
        elif cmd[0] == "remove":
            del self.state[cmd[1]]
        return subprocess.CompletedProcess(args, 0, out, "")


def manager(ctl=None):
    return BluetoothManager(run=ctl or FakeCtl(), which=lambda _name: "/usr/bin/bluetoothctl")


def test_parsing():
    assert parse_devices("[NEW] Device 00:1A:7D:DA:71:13 Headset X\nDevice 00:1a:7d:da:71:13 Headset X\n"
                         "Device AA:BB:CC:DD:EE:FF AA-BB-CC-DD-EE-FF\nfoo") == [
        (MAC, "Headset X"), ("AA:BB:CC:DD:EE:FF", "")]
    info = parse_info("Device X (public)\n\tName: Headset X\n\tConnected: yes\n\tUUID: Audio Sink (0000110b-…)")
    assert info["Name"] == "Headset X" and info["Connected"] == "yes"


def test_scan_connect_disconnect_remove():
    ctl = FakeCtl()
    bt = manager(ctl)
    found = bt.scan(seconds=1)
    assert [d.mac for d in found] == [MAC, "11:22:33:44:55:66"] and not found[0].paired
    assert ["--timeout", "1", "scan", "on"] in ctl.calls and ["power", "on"] in ctl.calls
    device = bt.connect(MAC)
    assert device == BtDevice(MAC, "Headset X", True, True)
    assert ["pair", MAC] in ctl.calls and ["trust", MAC] in ctl.calls
    assert bt.paired() == [device]
    assert not bt.disconnect(MAC).connected
    bt.remove(MAC)
    assert bt.paired() == []


def test_errors_are_plain_text():
    ctl = FakeCtl()
    ctl.fail_connect = True
    with pytest.raises(BluetoothError, match="Verbinden fehlgeschlagen"):
        manager(ctl).connect(MAC)
    with pytest.raises(BluetoothError, match="Ungültige"):
        manager().connect("kaputt")
    missing = BluetoothManager(run=FakeCtl(), which=lambda _name: None)
    assert not missing.available()
    with pytest.raises(BluetoothError, match="bluetoothctl fehlt"):
        missing.paired()

    def slow(*_a, **_k):
        raise subprocess.TimeoutExpired("bluetoothctl", 1)

    with pytest.raises(BluetoothError, match="antwortet nicht"):
        BluetoothManager(run=slow, which=lambda _n: "x").paired()


def test_headset_button_toggles_only_when_enabled():
    state = {"mode": "off", "tx": False}
    calls = []
    ptt = HeadsetPtt(lambda: state["mode"], lambda: state["tx"], lambda: calls.append("down"),
                     lambda: calls.append("up"))
    assert not ptt.press() and calls == []
    state["mode"] = "toggle"
    assert ptt.press() and calls == ["down"]
    state["tx"] = True
    assert ptt.press() and calls == ["down", "up"]


def test_setting_default_off(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.headset_ptt == "off"
    store.update(headset_ptt="toggle")
    assert SettingsStore(tmp_path).settings.headset_ptt == "toggle"


def test_page_and_media_key(qt, tmp_path):  # noqa: F811
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    from carendmr.digifunk.pages import BluetoothPage
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, radio = make_window(tmp_path)
    settings = window.build_page("settings")
    assert settings.bluetooth_button.text() == "Bluetooth-Headset …"
    jobs = []
    job = SimpleNamespace(running=False, start=lambda name, work: jobs.append((name, work())) or True,
                          take_result=lambda: (jobs.pop(0) + ("",)) if jobs else None)
    page = BluetoothPage(settings, "de", manager(), window.settings, job=job)
    page.poll()                                                  # gekoppelte: noch keine
    assert page.devices == [] and not page.connect_button.isEnabled()
    page.scan()
    page.poll()
    assert page.list_buttons[0].text() == "Headset X · neu" and page.state_label.text() == "2 Geräte gefunden."
    page._device_job("connect")
    page.poll()
    assert page.list_buttons[0].text() == "Headset X · verbunden" and page.disconnect_button.isEnabled()
    page.toggle_ptt()
    assert window.settings.settings.headset_ptt == "toggle"
    assert page.ptt_button.text() == "Headset-Taste: Senden ein/aus"
    page.done(0)
    pressed = []
    window.ptt_down = lambda: pressed.append("down")
    window.headset_ptt._down = window.ptt_down
    window.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_MediaTogglePlayPause,
                                   Qt.KeyboardModifier.NoModifier))
    assert pressed == ["down"]
    window.close()
