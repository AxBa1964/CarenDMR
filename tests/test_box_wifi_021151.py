"""0.2.1.151: WLAN-Onboarding Stufe 1 – Erkennung, Hotspot, Ansage (nmcli gefaket)."""
from __future__ import annotations

import pytest

from carendmr.box.wifi import (
    HOTSPOT_PASSWORD, HOTSPOT_SSID, WifiError, WifiManager,
    hotspot_announcement, run_start_hotspot, run_stop_hotspot, run_wifi_status,
)


class FakeRunner:
    def __init__(self, responses=None, *, missing=False):
        self.responses = {tuple(k): v for k, v in (responses or {}).items()}
        self.missing = missing
        self.calls: list[list[str]] = []

    def __call__(self, args):
        args = list(args)
        self.calls.append(args)
        if self.missing:
            raise FileNotFoundError("nmcli")
        return self.responses.get(tuple(args), (0, "", ""))

    def ran(self, *prefix) -> bool:
        return any(call[: len(prefix)] == list(prefix) for call in self.calls)


STATE = ("nmcli", "-t", "-f", "STATE", "general")
CONNECTIVITY = ("nmcli", "networking", "connectivity")
WIFI_LIST = ("nmcli", "-t", "-f", "SSID", "device", "wifi", "list")
ACTIVE = ("nmcli", "-t", "-f", "NAME", "connection", "show", "--active")
HOTSPOT_CMD = ("sudo", "nmcli", "device", "wifi", "hotspot", "ifname", "wlan0",
               "ssid", HOTSPOT_SSID, "password", HOTSPOT_PASSWORD)


# -------------------------------------------------------------- Lesen

def test_is_connected_true_and_false():
    assert WifiManager(runner=FakeRunner({STATE: (0, "connected\n", "")})).is_connected() is True
    assert WifiManager(runner=FakeRunner({STATE: (0, "disconnected\n", "")})).is_connected() is False


def test_is_connected_false_when_nmcli_missing():
    assert WifiManager(runner=FakeRunner(missing=True)).is_connected() is False


def test_connectivity():
    assert WifiManager(runner=FakeRunner({CONNECTIVITY: (0, "full\n", "")})).connectivity() == "full"
    assert WifiManager(runner=FakeRunner(missing=True)).connectivity() == "unknown"


def test_scan_ssids_dedupes_and_drops_empty():
    r = FakeRunner({WIFI_LIST: (0, "Home\nHome\n\nGuest\n", "")})
    assert WifiManager(runner=r).scan_ssids() == ["Home", "Guest"]


def test_hotspot_active():
    r = FakeRunner({ACTIVE: (0, "Wired connection 1\nHotspot\n", "")})
    assert WifiManager(runner=r).hotspot_active() is True
    r2 = FakeRunner({ACTIVE: (0, "Wired connection 1\n", "")})
    assert WifiManager(runner=r2).hotspot_active() is False


# -------------------------------------------------------------- Ändern

def test_start_hotspot_runs_nmcli():
    r = FakeRunner()
    WifiManager(runner=r).start_hotspot()
    assert r.ran(*HOTSPOT_CMD)


def test_start_hotspot_raises_with_stderr():
    r = FakeRunner({HOTSPOT_CMD: (1, "", "Device wlan0 not available")})
    with pytest.raises(WifiError, match="not available"):
        WifiManager(runner=r).start_hotspot()


def test_stop_hotspot_runs_nmcli():
    r = FakeRunner()
    WifiManager(runner=r).stop_hotspot()
    assert r.ran("sudo", "nmcli", "connection", "down", "Hotspot")


# -------------------------------------------------------------- Ansage

def test_hotspot_announcement_mentions_ssid_password_address():
    text = hotspot_announcement()
    assert HOTSPOT_SSID in text
    assert HOTSPOT_PASSWORD in text
    assert "10 Punkt 42 Punkt 0 Punkt 1" in text


# -------------------------------------------------------- Kommandos

def test_run_start_hotspot_refuses_when_connected(tmp_path):
    r = FakeRunner({STATE: (0, "connected\n", "")})
    spoke, outs = [], []
    code = run_start_hotspot(tmp_path, manager=WifiManager(runner=r),
                             speak=spoke.append, out=outs.append)
    assert code == 0
    assert not r.ran(*HOTSPOT_CMD)      # bestehende Verbindung bleibt unberührt
    assert spoke == []
    assert any("bereits" in o for o in outs)


def test_run_start_hotspot_starts_and_speaks_when_disconnected(tmp_path):
    r = FakeRunner({STATE: (0, "disconnected\n", "")})
    spoke, outs = [], []
    code = run_start_hotspot(tmp_path, manager=WifiManager(runner=r),
                             speak=spoke.append, out=outs.append)
    assert code == 0
    assert r.ran(*HOTSPOT_CMD)
    assert spoke and HOTSPOT_SSID in spoke[0]
    assert any(HOTSPOT_SSID in o for o in outs)


def test_run_wifi_status_is_read_only(tmp_path):
    r = FakeRunner({
        STATE: (0, "disconnected\n", ""), CONNECTIVITY: (0, "none\n", ""),
        WIFI_LIST: (0, "Home\n", ""), ACTIVE: (0, "", ""),
    })
    outs = []
    code = run_wifi_status(tmp_path, manager=WifiManager(runner=r), out=outs.append)
    assert code == 0
    assert any("nein" in o for o in outs)
    # Nichts verändert: keine sudo-/Hotspot-Aufrufe.
    assert not any("sudo" in call for call in r.calls)


def test_run_stop_hotspot_reports_error(tmp_path):
    r = FakeRunner({("sudo", "nmcli", "connection", "down", "Hotspot"): (1, "", "kaputt")})
    outs = []
    code = run_stop_hotspot(tmp_path, manager=WifiManager(runner=r), out=outs.append)
    assert code == 2
    assert any("kaputt" in o for o in outs)
