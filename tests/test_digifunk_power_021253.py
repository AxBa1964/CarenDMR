"""DigiFunk – Neustart/Herunterfahren prüfen das Ergebnis (Pi-Befund 06.12.2026, 0.2.1.253)."""
from __future__ import annotations

import pytest

from carendmr.digifunk import power
from carendmr.digifunk.menu_services import MenuError, SystemPanel


class Runner:
    def __init__(self, *codes):
        self.codes = list(codes)
        self.commands = []

    def __call__(self, command):
        self.commands.append(command)
        return self.codes.pop(0)


def test_first_without_sudo():
    runner = Runner((0, ""))
    assert power.reboot(runner=runner, platform="linux") == "Neustart wird ausgeführt."
    assert runner.commands == [["systemctl", "reboot"]]


def test_falls_back_to_sudo_without_password_prompt():
    runner = Runner((1, "Access denied"), (0, ""))
    assert power.shutdown(runner=runner, platform="linux") == "Herunterfahren wird ausgeführt."
    assert runner.commands == [["systemctl", "poweroff"], ["sudo", "-n", "systemctl", "poweroff"]]


def test_both_fail_reports_reason():
    runner = Runner((1, "Interactive authentication required."), (1, "sudo: a password is required"))
    with pytest.raises(power.PowerError) as error:
        power.reboot(runner=runner, platform="linux")
    text = str(error.value)
    assert "a password is required" in text and "Interactive authentication" in text
    assert "Abschnitt 16" in text


def test_not_on_other_systems():
    runner = Runner()
    with pytest.raises(power.PowerError):
        power.reboot(runner=runner, platform="win32")
    assert runner.commands == []


def test_runner_reports_missing_program(monkeypatch):
    def missing(*_a, **_k):
        raise FileNotFoundError("sudo")

    monkeypatch.setattr(power.subprocess, "run", missing)
    assert power._run(["sudo", "-n", "true"])[0] == 127


def test_system_panel_uses_digifunk_power(tmp_path):
    panel = SystemPanel(tmp_path)
    assert panel._system is power


def test_system_panel_turns_failure_into_message(tmp_path, monkeypatch):
    panel = SystemPanel(tmp_path)
    monkeypatch.setattr(power, "_run", lambda command: (1, "nein"))
    monkeypatch.setattr(power.sys, "platform", "linux")
    with pytest.raises(MenuError):
        panel.reboot()
