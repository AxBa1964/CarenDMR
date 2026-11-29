"""0.2.1.152: WLAN-Datei auf der Boot-Partition (PC-editierbar) – Lesen/Anwenden."""
from __future__ import annotations

from carendmr.box.wifi import (
    WifiError, WifiManager, apply_boot_wifi_file, parse_wifi_file,
)


# ------------------------------------------------------------ Parsen

def test_parse_key_value_any_order():
    assert parse_wifi_file("PASSWORT=geheim123\nSSID=MeinNetz\n") == ("MeinNetz", "geheim123")


def test_parse_colon_form():
    assert parse_wifi_file("SSID: MeinNetz\nPasswort: geheim123") == ("MeinNetz", "geheim123")


def test_parse_two_bare_lines():
    assert parse_wifi_file("MinnieMaus_24\nmein-passwort\n") == ("MinnieMaus_24", "mein-passwort")


def test_parse_open_network_ssid_only():
    assert parse_wifi_file("SSID=OffenesNetz\n") == ("OffenesNetz", "")


def test_parse_ignores_comments_and_blanks_and_quotes():
    text = '# Kommentar\n\nSSID="Mein Netz"\nPASSWORT="pw mit leer"\n'
    assert parse_wifi_file(text) == ("Mein Netz", "pw mit leer")


def test_parse_without_ssid_is_none():
    assert parse_wifi_file("# nur Kommentar\n\n") is None


# ----------------------------------------------- WifiManager.connect

class _Runner:
    def __init__(self, result=(0, "", "")):
        self.result = result
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        return self.result


def test_connect_with_password_builds_command():
    r = _Runner()
    WifiManager(runner=r).connect("MeinNetz", "geheim")
    assert r.calls[-1] == ["sudo", "nmcli", "device", "wifi", "connect", "MeinNetz",
                           "password", "geheim"]


def test_connect_open_network_without_password():
    r = _Runner()
    WifiManager(runner=r).connect("OffenesNetz", "")
    assert r.calls[-1] == ["sudo", "nmcli", "device", "wifi", "connect", "OffenesNetz"]


def test_connect_raises_on_error():
    r = _Runner((1, "", "Secrets were required, but not provided"))
    try:
        WifiManager(runner=r).connect("X", "falsch")
        assert False, "WifiError erwartet"
    except WifiError as error:
        assert "Secrets" in str(error)


# --------------------------------------------- apply_boot_wifi_file

class _FakeManager:
    def __init__(self, *, fail=False):
        self.fail = fail
        self.connected = None

    def connect(self, ssid, password=""):
        self.connected = (ssid, password)
        if self.fail:
            raise WifiError("falsches Passwort")


def test_apply_no_file_is_silent_noop(tmp_path):
    spoke = []
    mgr = _FakeManager()
    result = apply_boot_wifi_file(candidates=[str(tmp_path / "fehlt.txt")],
                                  manager=mgr, speak=spoke.append, out=lambda _m: None)
    assert result is False
    assert mgr.connected is None
    assert spoke == []


def test_apply_success_connects_and_deletes_file(tmp_path):
    f = tmp_path / "carendmr-wlan.txt"
    f.write_text("SSID=MinnieMaus_24\nPASSWORT=geheim123\n", encoding="utf-8")
    spoke = []
    mgr = _FakeManager()
    result = apply_boot_wifi_file(candidates=[str(f)], manager=mgr,
                                  speak=spoke.append, out=lambda _m: None)
    assert result is True
    assert mgr.connected == ("MinnieMaus_24", "geheim123")
    assert not f.exists()                       # Passwort nicht liegen lassen
    assert any("verbunden" in m for m in spoke)


def test_apply_failure_keeps_file(tmp_path):
    f = tmp_path / "carendmr-wlan.txt"
    f.write_text("SSID=MinnieMaus_24\nPASSWORT=falsch\n", encoding="utf-8")
    spoke = []
    mgr = _FakeManager(fail=True)
    result = apply_boot_wifi_file(candidates=[str(f)], manager=mgr,
                                  speak=spoke.append, out=lambda _m: None)
    assert result is False
    assert f.exists()                            # bleibt zum Korrigieren liegen
    assert any("konnte nicht verbunden" in m for m in spoke)


def test_apply_garbage_file_keeps_file_and_warns(tmp_path):
    f = tmp_path / "carendmr-wlan.txt"
    f.write_text("# nur Kommentar\n\n", encoding="utf-8")
    spoke = []
    mgr = _FakeManager()
    result = apply_boot_wifi_file(candidates=[str(f)], manager=mgr,
                                  speak=spoke.append, out=lambda _m: None)
    assert result is False
    assert f.exists()
    assert mgr.connected is None
    assert any("nicht gelesen" in m for m in spoke)


def test_apply_prefers_first_existing_candidate(tmp_path):
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    second.write_text("SSID=Zweit\n", encoding="utf-8")
    mgr = _FakeManager()
    # 'first' existiert nicht → 'second' wird genommen.
    result = apply_boot_wifi_file(candidates=[str(first), str(second)], manager=mgr,
                                  speak=lambda _m: None, out=lambda _m: None)
    assert result is True
    assert mgr.connected == ("Zweit", "")
