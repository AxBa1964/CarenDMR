"""0.2.1.190: WLAN-Datei sicher löschen (direkt, sonst eng begrenztes sudo rm)."""
from __future__ import annotations

from pathlib import Path

from carendmr.box import wifi
from carendmr.box.wifi import (
    BOOT_WIFI_CANDIDATES, RM_PATH, WIFI_FILE_NOT_DELETED, apply_boot_wifi_file,
    remove_boot_wifi_file,
)

ROOT = Path(__file__).resolve().parents[1]


def test_direkt_loeschbar(tmp_path):
    f = tmp_path / "carendmr-wlan.txt"
    f.write_text("x")
    calls = []
    assert remove_boot_wifi_file(f, runner=lambda a: calls.append(a) or (0, "", ""))
    assert not f.exists() and calls == []


def test_fehlende_datei_gilt_als_geloescht(tmp_path):
    assert remove_boot_wifi_file(tmp_path / "weg.txt", runner=lambda a: (1, "", ""))


def test_sudo_nur_fuer_feste_pfade(monkeypatch):
    calls = []
    state = {"gone": False}

    def fake_unlink(self, missing_ok=False):
        raise PermissionError("nur root")

    def fake_exists(self):
        return not state["gone"]

    monkeypatch.setattr(Path, "unlink", fake_unlink)
    monkeypatch.setattr(Path, "exists", fake_exists)

    def runner(args):
        calls.append(list(args))
        state["gone"] = True
        return 0, "", ""

    # Fester Pfad → sudo -n rm -f -- <pfad>
    assert remove_boot_wifi_file(Path(BOOT_WIFI_CANDIDATES[0]), runner=runner)
    assert calls == [["sudo", "-n", RM_PATH, "-f", "--", BOOT_WIFI_CANDIDATES[0]]]
    # Fremder Pfad → nie sudo
    calls.clear()
    state["gone"] = False
    assert not remove_boot_wifi_file(Path("/etc/passwd"), runner=runner)
    assert calls == []


def test_sudo_scheitert(monkeypatch):
    monkeypatch.setattr(Path, "unlink", lambda self, missing_ok=False: (_ for _ in ()).throw(PermissionError()))
    monkeypatch.setattr(Path, "exists", lambda self: True)
    assert not remove_boot_wifi_file(Path(BOOT_WIFI_CANDIDATES[0]), runner=lambda a: (1, "", "pw nötig"))


class _Mgr:
    def __init__(self, current=""):
        self.current = current

    def current_ssid(self):
        return self.current

    def connect(self, ssid, password=""):
        pass


def test_nicht_geloescht_wird_angesagt(tmp_path, monkeypatch):
    f = tmp_path / "carendmr-wlan.txt"
    f.write_text("Heim\ngeheim\n")
    monkeypatch.setattr(wifi, "remove_boot_wifi_file", lambda p, runner=None: False)
    said = []
    assert apply_boot_wifi_file(candidates=[str(f)], manager=_Mgr(), speak=said.append, out=lambda m: None)
    assert WIFI_FILE_NOT_DELETED in said[-1]


def test_sudoers_regel_im_installscript():
    src = (ROOT / "packaging/install_box_service.sh").read_text(encoding="utf-8")
    for p in BOOT_WIFI_CANDIDATES:
        assert f"${{RM}} -f -- {p}" in src
    assert 'RM="/usr/bin/rm"' in src and RM_PATH == "/usr/bin/rm"
    # kein allgemeines rm erlaubt
    assert "NOPASSWD: ${RM}," not in src and "NOPASSWD: ${RM}\n" not in src
