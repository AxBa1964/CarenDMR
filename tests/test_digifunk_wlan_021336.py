"""0.2.1.336: WLAN-Profile in DigiFunk – mehrere Netze, Rangfolge, wechseln (Wunsch 12.12.)."""
from __future__ import annotations

import pytest

from carendmr.digifunk.wifi_profiles import (
    KIND_PRIORITY,
    WifiError,
    WifiNetwork,
    WifiProfile,
    WifiProfiles,
    move,
    security_kind,
    signal_bars,
    split_terse,
    suggested_name,
)
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class FakeNmcli:
    """Kleines nmcli-Abbild: Profile, Scan, aktives Netz; merkt sich jeden Aufruf."""

    def __init__(self, *, deny_without_sudo: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.deny = deny_without_sudo
        self.profiles = {
            "u-home": {"name": "Zuhause", "ssid": "FritzBox: DK7EE", "prio": 40, "mode": "infrastructure",
                       "psk": "x"},
            "u-phone": {"name": "Handy", "ssid": "Axels iPhone", "prio": 10, "mode": "infrastructure",
                        "psk": "y"},
            "u-ap": {"name": "Hotspot", "ssid": "CarenDMR-Setup", "prio": 0, "mode": "ap", "psk": "z"},
        }
        self.active = "u-home"
        self.scan = [("*", "FritzBox\\: DK7EE", "72", "WPA2"), ("", "OV-Gast", "55", "WPA2 WPA3"),
                     ("", "OV-Gast", "40", "WPA2"), ("", "Cafe", "30", "--"), ("", "", "20", "WPA2"),
                     ("", "Firma", "50", "WPA2 802.1X")]
        self.fail_up = False
        self.counter = 0

    @staticmethod
    def _esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace(":", "\\:")

    def __call__(self, args):
        args = list(args)
        self.calls.append(args)
        sudo = args[:2] == ["sudo", "-n"]
        if sudo:
            args = args[2:]
        assert args[0] == "nmcli"
        rest = args[1:]
        if self.deny and not sudo and "modify" in rest:
            return 1, "", "Error: Failed to modify connection: Insufficient privileges."
        if rest[:4] == ["-t", "-f", "STATE", "general"]:
            return 0, "connected\n" if self.active else "disconnected\n", ""
        if rest[:4] == ["-t", "-f", "ACTIVE,SSID,SIGNAL", "device"]:
            lines = [f"{'yes' if p == self.active else 'no'}:{self._esc(d['ssid'])}:72"
                     for p, d in self.profiles.items() if d["mode"] != "ap"]
            return 0, "\n".join(lines) + "\n", ""
        if rest[:2] == ["-t", "-f"] and rest[2].startswith("NAME,UUID"):
            lines = [f"{self._esc(d['name'])}:{u}:802-11-wireless:{d['prio']}:{'yes' if u == self.active else 'no'}"
                     for u, d in self.profiles.items()]
            lines.append("Wired connection 1:u-lan:802-3-ethernet:-999:no")
            return 0, "\n".join(lines) + "\n", ""
        if rest[:3] == ["-t", "-f", "802-11-wireless"]:
            data = self.profiles[rest[-1]]
            return 0, (f"802-11-wireless.ssid:{self._esc(data['ssid'])}\n"
                       f"802-11-wireless.mode:{data['mode']}\n"), ""
        if rest[:3] == ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"]:
            return 0, "\n".join(":".join(row) for row in self.scan) + "\n", ""
        if rest[:2] == ["connection", "add"]:
            name = rest[rest.index("con-name") + 1]
            self.counter += 1
            uuid = f"0000000{self.counter}-aaaa-bbbb-cccc-dddddddddddd"
            self.profiles[uuid] = {"name": name, "ssid": rest[rest.index("ssid") + 1],
                                   "prio": int(rest[rest.index("connection.autoconnect-priority") + 1]),
                                   "mode": "infrastructure",
                                   "psk": rest[rest.index("wifi-sec.psk") + 1] if "wifi-sec.psk" in rest else ""}
            return 0, f"Connection '{name}' ({uuid}) successfully added.\n", ""
        if "up" in rest:
            if self.fail_up:
                return 4, "", "Error: Connection activation failed: Secrets were required, but not provided.\n"
            self.active = rest[-1]
            return 0, "Connection successfully activated\n", ""
        if rest[:2] == ["connection", "delete"]:
            self.profiles.pop(rest[-1], None)
            if self.active == rest[-1]:
                self.active = ""
            return 0, "", ""
        if rest[:2] == ["connection", "modify"]:
            data = self.profiles[rest[3]]
            key, value = rest[4], rest[5]
            if key == "connection.id":
                data["name"] = value
            elif key == "connection.autoconnect-priority":
                data["prio"] = int(value)
            elif key == "wifi-sec.psk":
                data["psk"] = value
            return 0, "", ""
        raise AssertionError(f"unerwarteter Aufruf: {args}")


def _manager(fake=None):
    fake = fake or FakeNmcli()
    return WifiProfiles(runner=fake, which=lambda name: "/usr/bin/nmcli"), fake


def test_hilfsfunktionen():
    assert split_terse("yes:Fritz\\:Box:72") == ["yes", "Fritz:Box", "72"]
    assert [signal_bars(s) for s in (None, 10, 50, 70, 90)] == ["", "▂", "▂▄", "▂▄▆", "▂▄▆█"]
    assert security_kind("--") == "open" and security_kind("WPA2") == "psk"
    assert security_kind("WPA3") == "sae" and security_kind("WPA2 802.1X") == "enterprise"
    assert security_kind("WPA2 WPA3") == "psk"
    assert suggested_name("phone", "iPhone", "de", ["Handy"]) == "Handy 2"
    assert suggested_name("other", "Cafe", "de") == "Cafe"
    assert KIND_PRIORITY["home"] > KIND_PRIORITY["club"] > KIND_PRIORITY["other"] > KIND_PRIORITY["phone"]
    assert move(["a", "b", "c"], "c", -1) == ["a", "c", "b"]
    assert move(["a", "b", "c"], "a", -1) == ["a", "b", "c"]


def test_profile_ohne_hotspot_und_kabel_nach_rang():
    manager, _fake = _manager()
    profiles = manager.profiles()
    assert [p.name for p in profiles] == ["Zuhause", "Handy"]
    assert profiles[0].ssid == "FritzBox: DK7EE" and profiles[0].active and profiles[0].in_range


def test_scan_ohne_doppelte_und_versteckte():
    manager, _fake = _manager()
    networks = manager.scan()
    assert [n.ssid for n in networks] == ["FritzBox: DK7EE", "OV-Gast", "Firma", "Cafe"]
    first = networks[0]
    assert first.active and first.known and first.signal == 72
    gast = networks[1]
    assert gast.signal == 55 and not gast.known
    assert next(n for n in networks if n.ssid == "Cafe").security == "open"


def test_zustand_fuer_die_statuszeile():
    manager, fake = _manager()
    state = manager.state()
    assert state.connected and state.ssid == "FritzBox: DK7EE" and state.signal == 72
    assert state.profile == "Zuhause"
    fake.active = ""
    assert not manager.state().connected and manager.state().ssid == ""


def test_neues_netz_wird_getestet_und_gespeichert():
    manager, fake = _manager()
    profile = manager.add("OV-Gast", "ovkennwort", "OV C08", KIND_PRIORITY["club"])
    assert profile.active and fake.active == profile.uuid
    add = next(c for c in fake.calls if "add" in c)
    assert add[add.index("wifi-sec.key-mgmt") + 1] == "wpa-psk"
    assert add[add.index("connection.autoconnect-priority") + 1] == "30"
    assert [p.name for p in manager.profiles()] == ["Zuhause", "OV C08", "Handy"]
    manager.add("Cafe", "", "Cafe", 20, security="open")
    assert "wifi-sec.psk" not in next(c for c in fake.calls if "add" in c and "Cafe" in c)


def test_falsches_kennwort_hinterlaesst_kein_profil():
    manager, fake = _manager()
    fake.fail_up = True
    with pytest.raises(WifiError, match="Kennwort prüfen"):
        manager.add("OV-Gast", "falsch123", "OV", 30)
    assert [p.name for p in manager.profiles()] == ["Zuhause", "Handy"]


def test_eingaben_werden_geprueft():
    manager, _fake = _manager()
    with pytest.raises(WifiError):
        manager.add("OV-Gast", "kurz", "OV", 30)
    with pytest.raises(WifiError):
        manager.add("OV-Gast", "langgenug", "Zuhause", 30)          # Name doppelt
    with pytest.raises(WifiError):
        manager.add("Firma", "langgenug", "Firma", 20, security="enterprise")
    with pytest.raises(WifiError):
        manager.rename("u-phone", "Zuhause")


def test_rangfolge_umbenennen_kennwort_entfernen():
    manager, fake = _manager()
    manager.set_order(["u-phone", "u-home"])
    assert [p.name for p in manager.profiles()] == ["Handy", "Zuhause"]
    assert fake.profiles["u-phone"]["prio"] == 20 and fake.profiles["u-home"]["prio"] == 10
    manager.rename("u-phone", "iPhone")
    manager.set_password("u-phone", "neueskennwort")
    assert fake.profiles["u-phone"]["psk"] == "neueskennwort"
    manager.connect("u-phone")
    assert fake.active == "u-phone"
    manager.remove("u-home")
    assert [p.name for p in manager.profiles()] == ["iPhone"]


def test_abgelehnt_dann_mit_sudo():
    manager, fake = _manager(FakeNmcli(deny_without_sudo=True))
    manager.rename("u-phone", "iPhone")
    assert fake.calls[-1][:3] == ["sudo", "-n", "nmcli"]
    manager.rename("u-phone", "iPhone 2")                         # danach gleich mit sudo
    assert fake.calls[-1][:3] == ["sudo", "-n", "nmcli"]
    assert fake.profiles["u-phone"]["name"] == "iPhone 2"


def test_ohne_nmcli():
    manager = WifiProfiles(runner=lambda args: (_ for _ in ()).throw(FileNotFoundError()),
                           which=lambda name: None)
    assert not manager.available()
    assert not manager.state().connected
    with pytest.raises(WifiError):
        manager.remove("x")


class SyncJob:
    """BackgroundJob ohne Thread – Ergebnis sofort abholbar."""

    def __init__(self) -> None:
        from carendmr.digifunk.menu_services import BackgroundJob

        self.inner = BackgroundJob(run_async=lambda job: job())

    @property
    def running(self) -> bool:
        return self.inner.running

    def start(self, name, work):
        return self.inner.start(name, work)

    def take_result(self):
        return self.inner.take_result()


def test_seite_zeigt_netze_und_wechselt(qt):
    from carendmr.digifunk.pages import WifiPage, wifi_profile_text

    manager, fake = _manager()
    guarded = []
    page = WifiPage(None, "de", manager, guard=lambda: guarded.append(1) or True, job=SyncJob())
    page.poll()
    assert [b.text() for b in page.list_buttons] == ["1. Zuhause · FritzBox: DK7EE · ✓ verbunden ▂▄▆",
                                                     "2. Handy · Axels iPhone · –"]
    assert page.current_label.text() == "Verbunden mit „Zuhause“ (FritzBox: DK7EE)"
    assert not page.connect_button.isEnabled() and not page.up_button.isEnabled()
    page.mark(1)
    assert page.connect_button.isEnabled() and page.up_button.isEnabled() and not page.down_button.isEnabled()
    page.up_button.click()
    page.poll()
    assert [p.name for p in page.profiles] == ["Handy", "Zuhause"] and page.selected == 0
    assert guarded == []                                   # Rangfolge trennt nichts
    page.connect_button.click()
    page.poll()
    assert fake.active == "u-phone" and guarded == [1]
    assert page.message_label.text() == "WLAN gewechselt."
    text = wifi_profile_text(WifiProfile("u", "OV", "OV", 30, in_range=True), 2, "de")
    assert text == "3. OV · in Reichweite"


def test_seite_wechsel_abgelehnt(qt):
    from carendmr.digifunk.pages import WifiPage

    manager, fake = _manager()
    page = WifiPage(None, "de", manager, guard=lambda: False, job=SyncJob())
    page.poll()
    page.mark(1)
    page.connect_current()
    assert fake.active == "u-home"                         # beim Senden / „Nein“: bleibt


def test_neues_netz_ueber_die_seite(qt, monkeypatch):
    from carendmr.digifunk import pages

    manager, fake = _manager()
    page = pages.WifiPage(None, "de", manager, job=SyncJob())
    page.poll()
    answers = iter(["club"])
    texts = iter(["OV C08", "ovkennwort"])
    monkeypatch.setattr(page, "_choose", lambda title, options, hint="": next(answers))
    monkeypatch.setattr(page, "_ask", lambda key, value="", **kw: next(texts))
    page.networks = [WifiNetwork("OV-Gast", 55, "psk")]
    page.ask_details("OV-Gast", "psk")
    page.poll()
    assert [p.name for p in page.profiles] == ["Zuhause", "OV C08", "Handy"]
    assert page.profiles[page.selected].name == "OV C08" and fake.active == page.profiles[1].uuid


def test_knopf_unter_einrichtung(qt, tmp_path):
    from carendmr.digifunk.pages import SettingsPage
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.wifi_profiles import WifiState

    manager, _fake = _manager()
    page = SettingsPage(None, "de", SettingsStore(tmp_path), section="setup", wifi=manager,
                        wifi_state=lambda: WifiState(True, "FritzBox", 70, "Zuhause"))
    assert not page.wifi_button.isHidden()
    assert page.wifi_button.text() == "WLAN: Zuhause …"
    assert page._first_visible() is page.wifi_button
    other = SettingsPage(None, "de", SettingsStore(tmp_path), section="setup")
    assert other.wifi_button.isHidden()


def test_texte_deutsch_und_englisch():
    from carendmr.digifunk.i18n import TEXTS

    keys = [k for k in TEXTS if k.startswith("wifi.") or k in ("set.wifi", "set.wifi_none", "page.wifi",
                                                                   "setup.wifi_button")]
    assert len(keys) > 40
    for key in keys:
        assert TEXTS[key].get("de") and TEXTS[key].get("en"), key
