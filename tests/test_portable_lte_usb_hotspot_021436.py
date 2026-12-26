"""0.2.1.436: DigiFunkPortable – LTE über USB (usb0) und Hotspot, vorbereitet ohne Kabel."""
from pathlib import Path

from carendmr.portable import pages
from carendmr.portable.internet import path_of_device
from carendmr.portable.lte import (AUTO, CONFIRM_MODES, HOTSPOT, HOTSPOT_PROFILE, LTE_ONLY, MODES,
                                   USB_PROFILE, WLAN_ONLY, PortableLte, mode_from)
from carendmr.portable.pages import LTE, NET
from carendmr.portable.ui import PortableUi

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "packaging" / "install_portable_internet.sh"


class FakeSystem:
    def __init__(self, usb_ip="", hotspot_profile=True):
        self.enabled, self.radio = "enabled", "enabled"
        self.usb_ip, self.hotspot_profile = usb_ip, hotspot_profile
        self.active = set()
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        cmd = list(args[2:]) if args[:2] == ["sudo", "-n"] else list(args)
        if cmd[:2] == ["systemctl", "is-enabled"]:
            return 0, self.enabled
        if cmd[:2] == ["systemctl", "is-active"]:
            return 0, "inactive"
        if cmd[:1] == ["systemctl"]:
            self.enabled = "enabled" if cmd[1] == "enable" else "disabled"
            return 0, ""
        if cmd == ["nmcli", "radio", "wifi"]:
            return 0, self.radio
        if cmd[:3] == ["nmcli", "radio", "wifi"]:
            self.radio = "enabled" if cmd[3] == "on" else "disabled"
            return 0, ""
        if cmd[0] == "ip":
            if "usb0" in cmd:
                return (0, f"4: usb0    inet {self.usb_ip}/24 brd") if self.usb_ip else (1, "")
            return 1, ""
        if "--active" in cmd:
            return 0, "\n".join(sorted(self.active))
        if cmd[:3] == ["nmcli", "connection", "up"]:
            if cmd[3] == HOTSPOT_PROFILE and not self.hotspot_profile:
                return 10, "Error: unknown connection 'carendmr-hotspot'."
            if args[0] != "sudo":
                return 4, "Error: Not authorized"
            self.active.add(cmd[3])
            return 0, ""
        if cmd[:3] == ["nmcli", "connection", "down"]:
            self.active.discard(cmd[3])
            return 0, ""
        if "802-11-wireless.ssid" in cmd:
            return 0, "DigiFunk-Portable"
        if "802-11-wireless-security.psk" in cmd:
            return (0, "ab3k9mxq2z") if args[0] == "sudo" else (4, "")
        return 0, ""


def _now(job):
    job()


def _lte(tmp_path, system):
    chat = tmp_path / "chat"
    chat.write_text('OK AT+CGDCONT=1,"IP","internet.telekom"\n', encoding="utf-8")
    ppp, usb = tmp_path / "ppp", tmp_path / "usb"
    for folder, rx in ((ppp, "1"), (usb, "2000000")):
        folder.mkdir()
        (folder / "rx_bytes").write_text(rx)
        (folder / "tx_bytes").write_text(rx)
    return PortableLte(runner=system, run=_now, chatscript=chat, stats=ppp, usb_stats=usb)


def test_usb0_zaehlt_als_lte():
    assert path_of_device("usb0") == "LTE" and path_of_device("ppp0") == "LTE"
    assert path_of_device("wlan0") == "WLAN"


def test_vier_modi_hotspot_zweimal():
    assert [m for m, _ in MODES] == [AUTO, WLAN_ONLY, LTE_ONLY, HOTSPOT]
    assert set(CONFIRM_MODES) == {LTE_ONLY, HOTSPOT}
    assert mode_from(True, True, hotspot=True) == HOTSPOT and mode_from(True, True) == AUTO


def test_ohne_kabel_bleibt_ppp(tmp_path):
    lte = _lte(tmp_path, FakeSystem())
    lte.read()
    lines = dict(lte.lines())
    assert lines["Zustand"] == "wählt ein ..." or lines["Zustand"] == "aus"
    assert "Hotspot" not in lines


def test_usb_verbunden_zeigt_usb_und_daten(tmp_path):
    lte = _lte(tmp_path, FakeSystem(usb_ip="192.168.0.100"))
    lte.read()
    lines = dict(lte.lines())
    assert lines["Zustand"] == "über USB 192.168.0.100"
    assert lines["Daten"] == "empf. 2,0 MB / ges. 2,0 MB"


def test_hotspot_ein_und_wieder_aus(tmp_path):
    system = FakeSystem(usb_ip="192.168.0.100")
    lte = _lte(tmp_path, system)
    clock = [0.0]

    class Actions:
        operation = None

    ui = PortableUi(Actions(), lambda *a: None, clock=lambda: clock[0], run=_now, lte=lte)
    ui._open(NET)
    ui._do("open:lte")
    assert ui.page == LTE
    ui._do("do:mode:hotspot")
    assert HOTSPOT_PROFILE not in system.active                      # erst beim zweiten Tippen
    assert any(b[1] == "Nochmal = Hotspot" for b in ui.view().buttons)
    clock[0] = 1.0
    ui._do("do:mode:hotspot")
    assert HOTSPOT_PROFILE in system.active and lte.mode == HOTSPOT
    assert ["sudo", "-n", "nmcli", "connection", "up", HOTSPOT_PROFILE] in system.calls
    lines = dict(lte.lines())
    assert lines["Hotspot"] == "DigiFunk-Portable" and lines["Kennwort"] == "ab3k9mxq2z"
    view = ui.view()
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")
    ui._do("do:mode:auto")
    assert HOTSPOT_PROFILE not in system.active and lte.mode == AUTO


def test_nur_wlan_trennt_auch_usb(tmp_path):
    system = FakeSystem(usb_ip="192.168.0.100")
    lte = _lte(tmp_path, system)
    lte.set_mode(WLAN_ONLY)
    assert ["nmcli", "connection", "modify", USB_PROFILE, "connection.autoconnect", "no"] in system.calls
    assert ["nmcli", "connection", "down", USB_PROFILE] in system.calls
    lte.set_mode(AUTO)
    assert ["nmcli", "connection", "modify", USB_PROFILE, "connection.autoconnect", "yes"] in system.calls


def test_hotspot_nicht_eingerichtet(tmp_path):
    lte = _lte(tmp_path, FakeSystem(hotspot_profile=False))
    lte.set_mode(HOTSPOT)
    assert "Hotspot nicht eingerichtet" in lte.message


def test_skript_usb_und_hotspot():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "--usb)" in text and "--usb-aus)" in text
    assert "AT+DIALMODE=${dial}" in text and 'usbnetmode' in text
    assert f"con-name \"$USB_PROFILE\"" in text and "ipv4.route-metric 900" in text
    assert "802-11-wireless.mode ap" in text and "ipv4.method shared" in text
    assert "connection.autoconnect no" in text            # Hotspot startet nie von selbst
    assert "usb0:up)" in text and "usb0:down)" in text
    assert "ExecCondition=" in text                        # pppd nicht, solange usb0 verbunden ist
    assert "nmcli connection delete \"$HOTSPOT_PROFILE\"" in text


def test_anleitung_kabel():
    doc = (ROOT / "docs" / "portable" / "software" / "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "## 17. LTE über USB und Hotspot (0.2.1.436)" in doc
    assert "D+" in doc and "D-" in doc and "kein Plus" in doc
