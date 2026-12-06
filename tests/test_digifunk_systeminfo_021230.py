"""DigiFunk – Systeminfo als eigene Seite (Konzept E12, 0.2.1.230)."""
from __future__ import annotations

from carendmr.digifunk.system_info import (
    SystemInfo,
    disk_text,
    format_duration,
    memory_text,
    wifi_status,
)
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def fake_proc(tmp_path):
    proc = tmp_path / "proc"
    (proc / "device-tree").mkdir(parents=True)
    (proc / "meminfo").write_text("MemTotal:  8241152 kB\nMemFree: 1 kB\nMemAvailable:  626688 kB\n")
    (proc / "uptime").write_text("183900.55 1000.0\n")
    (proc / "device-tree" / "model").write_text("Raspberry Pi 5 Model B Rev 1.0\0")
    (tmp_path / "os-release").write_text('NAME="Debian"\nPRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\n')
    (tmp_path / "temp").write_text("48312\n")
    return proc


def test_rows_show_everything(tmp_path):
    proc = fake_proc(tmp_path)
    info = SystemInfo("0.2.1.230", tmp_path, tmp_path / "logs" / "digifunk.log",
                      command=lambda args: "yes:Heim\\:Netz:78\nno:Nachbar:40" if args[0] == "nmcli" else "",
                      proc=proc, os_release=tmp_path / "os-release", thermal=tmp_path / "temp")
    rows = dict(info.rows("de"))
    assert rows["Version"] == "0.2.1.230"
    assert rows["WLAN"] == "Heim:Netz (78 %)"
    assert rows["Arbeitsspeicher"] == "612 MB frei von 8.048 MB"
    assert rows["CPU-Temperatur"] == "48,3 °C"
    assert rows["Gerät läuft seit"] == "2 Tg 3:05 h"
    assert rows["Gerät"] == "Raspberry Pi 5 Model B Rev 1.0"
    assert rows["Betriebssystem"] == "Debian GNU/Linux 12 (bookworm)"
    assert "GB frei von" in rows["Speicherkarte"]
    assert rows["Protokoll"].endswith("digifunk.log")
    assert rows["Oberfläche"].startswith("PySide6")
    english = dict(info.rows("en"))
    assert english["Memory"] == "612 MB free of 8,048 MB"
    assert english["CPU temperature"] == "48.3 °C"


def test_missing_values_are_unknown_not_errors(tmp_path):
    info = SystemInfo("x", tmp_path / "fehlt", command=lambda args: "",
                      proc=tmp_path / "keinproc", os_release=tmp_path / "nein", thermal=tmp_path / "nein")
    rows = dict(info.rows("de"))
    for key in ("WLAN", "Arbeitsspeicher", "Speicherkarte", "CPU-Temperatur", "Gerät läuft seit", "Gerät"):
        assert rows[key] == "unbekannt"
    assert rows["Betriebssystem"]          # Rückfall auf platform


def test_helpers(tmp_path):
    assert wifi_status(lambda args: "" if args[0] == "nmcli" else "Pi-Netz") == "Pi-Netz"
    assert memory_text(tmp_path / "nein") == ""
    assert disk_text(tmp_path).count("GB") == 2
    assert format_duration(None) == ""
    assert format_duration(59) == "0 min"
    assert format_duration(3 * 3600 + 5 * 60) == "3:05 h"
    assert format_duration(86400 + 60, "en") == "1 d 0:01 h"


def test_system_page_opens_info_and_back_returns(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("system")
    assert page.info_button.text() == "Systeminfo"
    assert not hasattr(page, "info_label")              # oben keine Zahlen mehr
    info_page = page.build_info_page()
    text = info_page.text()
    for name in ("Version", "Gerätename", "IP-Adresse", "WLAN", "Arbeitsspeicher", "CPU-Temperatur"):
        assert f"{name}:" in text
    opened = []

    class FakeInfo:
        def exec(self):
            opened.append(True)
            return 0                                     # Zurück

    monkeypatch.setattr(page, "build_info_page", lambda: FakeInfo())
    page.open_info()
    assert opened == [True]
    info_page.reject()
    page.reject()
    window.close()


def test_wifi_is_cached(tmp_path):
    calls = []
    info = SystemInfo("x", tmp_path, command=lambda args: calls.append(args) or "")
    info.rows()
    info.rows()
    assert sum(1 for c in calls if c[0] == "nmcli") == 1
