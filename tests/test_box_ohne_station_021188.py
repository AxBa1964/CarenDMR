"""0.2.1.188: Box ohne DMR-Station – Web-Verwaltung läuft, Box wartet auf die Station."""
from __future__ import annotations

from carendmr.box.keypad.runner import wait_for_station


class _Station:
    def __init__(self, ready_after: int) -> None:
        self.calls = 0
        self.ready_after = ready_after

    def load(self):
        self.calls += 1
        if self.calls <= self.ready_after:
            raise FileNotFoundError("keine Station")
        return object()


def test_station_vorhanden_startet_keine_web_verwaltung():
    started, said = [], []
    ok = wait_for_station(_Station(0).load, start_admin=lambda: started.append(1) or "",
                          announce=said.append, wait=lambda s: False)
    assert ok and started == [] and said == []


def test_ohne_station_web_verwaltung_ansage_und_weiter_nach_eintrag():
    started, said = [], []
    station = _Station(3)
    ok = wait_for_station(station.load, start_admin=lambda: started.append(1) or "Adresse X.",
                          announce=said.append, wait=lambda s: False)
    assert ok
    assert started == [1]
    assert "noch nicht eingerichtet" in said[0] and "Adresse X." in said[0]
    assert said[-1].startswith("Die DMR-Station ist eingerichtet")


def test_abbruch_beim_warten():
    ok = wait_for_station(_Station(99).load, start_admin=lambda: "", announce=lambda t: None,
                          wait=lambda s: True)
    assert ok is False


def test_erinnerung_wird_wiederholt():
    said = []
    ok = wait_for_station(_Station(10).load, start_admin=lambda: "", announce=said.append,
                          wait=lambda s: False, poll_seconds=5, reminder_seconds=20)
    assert ok
    reminders = [t for t in said if "noch nicht" in t]
    assert len(reminders) == 3   # 0 s, 20 s, 40 s


def test_web_start_fehler_haelt_warten_nicht_auf():
    def boom() -> str:
        raise OSError("Port belegt")
    ok = wait_for_station(_Station(1).load, start_admin=boom, announce=lambda t: None,
                          wait=lambda s: False)
    assert ok


def test_web_app_nimmt_empfang_nachtraeglich():
    from carendmr.box.web.app import BoxWebApp

    app = BoxWebApp(__import__("pathlib").Path("."))
    assert app._receive_service is None
    marker = object()
    app.attach_receive_service(marker)
    assert app._receive_service is marker


def test_runner_bricht_ohne_station_nicht_mehr_ab():
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "carendmr/box/keypad/runner.py").read_text(encoding="utf-8")
    assert "Bitte zuerst in der Web-Verwaltung (python main.py --box-web)" not in src
    assert "wait_for_station(station.load" in src
    assert "admin_attach(operation._core.receive_service)" in src
