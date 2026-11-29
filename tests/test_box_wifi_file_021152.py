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


def test_connect_with_password_sets_key_mgmt_explicitly():
    r = _Runner()
    WifiManager(runner=r).connect("MeinNetz", "geheim")
    # Erst eigenes Altprofil löschen, dann anlegen (mit Verschlüsselung), dann hoch.
    assert r.calls[0] == ["sudo", "nmcli", "connection", "delete", "carendmr-MeinNetz"]
    add = r.calls[1]
    assert add[:6] == ["sudo", "nmcli", "connection", "add", "type", "wifi"]
    assert "carendmr-MeinNetz" in add and "MeinNetz" in add
    assert "wifi-sec.key-mgmt" in add and "wpa-psk" in add
    assert "wifi-sec.psk" in add and "geheim" in add
    assert r.calls[-1] == ["sudo", "nmcli", "connection", "up", "carendmr-MeinNetz"]


def test_connect_open_network_without_security():
    r = _Runner()
    WifiManager(runner=r).connect("OffenesNetz", "")
    add = r.calls[1]
    assert "OffenesNetz" in add
    assert "wifi-sec.key-mgmt" not in add  # offenes Netz: keine Verschlüsselung


def test_connect_raises_on_error():
    r = _Runner((1, "", "Error: connection activation failed"))
    try:
        WifiManager(runner=r).connect("X", "falsch")
        assert False, "WifiError erwartet"
    except WifiError as error:
        assert "activation failed" in str(error)


# --------------------------------------------- apply_boot_wifi_file

class _FakeManager:
    def __init__(self, *, fail=False, current=""):
        self.fail = fail
        self.current = current
        self.connected = None

    def current_ssid(self):
        return self.current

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


def test_current_ssid_parses_active_line():
    r = _Runner((0, "no:Other\nyes:MinnieMaus_24\n", ""))
    assert WifiManager(runner=r).current_ssid() == "MinnieMaus_24"


def test_current_ssid_empty_when_none_active():
    r = _Runner((0, "no:Other\n", ""))
    assert WifiManager(runner=r).current_ssid() == ""


def test_apply_skips_reconnect_when_already_on_that_network(tmp_path):
    f = tmp_path / "carendmr-wlan.txt"
    f.write_text("SSID=MinnieMaus_24\nPASSWORT=egal\n", encoding="utf-8")
    spoke = []
    mgr = _FakeManager(current="MinnieMaus_24")
    result = apply_boot_wifi_file(candidates=[str(f)], manager=mgr,
                                  speak=spoke.append, out=lambda _m: None)
    assert result is True
    assert mgr.connected is None     # kein Neu-Verbinden → kein SSH-Abbruch
    assert not f.exists()            # Zweck erfüllt → Datei entfernt
    assert any("Schon mit WLAN" in m for m in spoke)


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
