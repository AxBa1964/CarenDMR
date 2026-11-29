"""0.2.1.155: WLAN-Onboarding Stufe 2a – Warten, Setup-Seite, Verbinden (ohne Socket)."""
from __future__ import annotations

import pytest

from carendmr.box.onboarding import (
    handle_setup_submission, parse_setup_form, run_box_onboarding,
    setup_page_html, should_start_hotspot, wait_for_connection,
)
from carendmr.box.wifi import WifiError


class FakeWifi:
    def __init__(self, *, connected=False, connect_on_call=None, fail=False):
        self._connected = connected
        self._connect_on_call = connect_on_call
        self._checks = 0
        self.started = 0
        self.connect_calls = []
        self.fail = fail

    def is_connected(self):
        self._checks += 1
        if self._connect_on_call is not None and self._checks >= self._connect_on_call:
            return True
        return self._connected

    def scan_ssids(self):
        return ["Home", "Guest"]

    def start_hotspot(self, *a, **k):
        self.started += 1

    def connect(self, ssid, password=""):
        self.connect_calls.append((ssid, password))
        if self.fail:
            raise WifiError("Secrets were required")


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _sleep_clock(clock):
    def sleep(seconds):
        clock.t += seconds
    return sleep


# ----------------------------------------------------- Warten

def test_wait_returns_immediately_when_connected():
    calls = []
    assert wait_for_connection(FakeWifi(connected=True),
                               sleep=lambda s: calls.append(s), now=lambda: 0.0) is True
    assert calls == []  # kein Warten nötig


def test_wait_succeeds_after_some_polls():
    clock = _Clock()
    wifi = FakeWifi(connect_on_call=3)
    assert wait_for_connection(wifi, timeout=100, interval=3,
                               sleep=_sleep_clock(clock), now=clock) is True


def test_wait_times_out():
    clock = _Clock()
    assert wait_for_connection(FakeWifi(connected=False), timeout=10, interval=3,
                               sleep=_sleep_clock(clock), now=clock) is False


# ----------------------------------------------------- Formular

def test_parse_setup_form_ok():
    assert parse_setup_form({"ssid": " Home ", "password": " pw "}) == ("Home", "pw")


def test_parse_setup_form_requires_ssid():
    with pytest.raises(ValueError, match="WLAN"):
        parse_setup_form({"ssid": "", "password": "pw"})


def test_parse_setup_form_allows_empty_password():
    assert parse_setup_form({"ssid": "Offen"}) == ("Offen", "")


# ----------------------------------------------------- Setup-Seite

def test_setup_page_has_fields_and_lists_networks():
    html = setup_page_html(["Home", "Guest"])
    assert 'name="ssid"' in html
    assert 'name="password"' in html
    assert "Home" in html and "Guest" in html


def test_setup_page_shows_error():
    html = setup_page_html([], error="Bitte Passwort prüfen")
    assert "Bitte Passwort prüfen" in html


# --------------------------------------------- Verbinden-Entscheidung

def test_submission_success_announces_and_does_not_reopen():
    wifi = FakeWifi()
    spoke = []
    ok = handle_setup_submission(wifi, "Home", "pw", announce=spoke.append,
                                 start_hotspot=wifi.start_hotspot)
    assert ok is True
    assert wifi.connect_calls == [("Home", "pw")]
    assert wifi.started == 0
    assert any("verbunden" in m for m in spoke)


def test_submission_failure_reopens_hotspot():
    wifi = FakeWifi(fail=True)
    spoke = []
    ok = handle_setup_submission(wifi, "Home", "falsch", announce=spoke.append,
                                 start_hotspot=wifi.start_hotspot)
    assert ok is False
    assert wifi.started == 1  # Hotspot wieder geöffnet
    assert any("konnte nicht verbunden" in m for m in spoke)


# --------------------------------------------- run_box_onboarding

def test_should_start_hotspot_logic():
    assert should_start_hotspot(FakeWifi(connected=True), wait=False) is False
    assert should_start_hotspot(FakeWifi(connected=False), wait=False) is True
    # force erzwingt den Hotspot auch bei bestehendem WLAN (nur zum Testen).
    assert should_start_hotspot(FakeWifi(connected=True), wait=False, force=True) is True


def test_run_onboarding_noop_when_connected(tmp_path):
    wifi = FakeWifi(connected=True)
    outs = []
    did = run_box_onboarding(tmp_path, wifi=wifi, wait=False,
                             announce=lambda _m: None, out=outs.append)
    assert did is False
    assert wifi.started == 0  # kein Hotspot
