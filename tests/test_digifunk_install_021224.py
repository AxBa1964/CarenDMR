"""DigiFunk – Installationsskript packaging/install_digifunk.sh (0.2.1.224)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "packaging" / "install_digifunk.sh"
TEXT = SCRIPT.read_text(encoding="utf-8")
CODE = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))

needs_bash = pytest.mark.skipif(not sys.platform.startswith("linux") or shutil.which("bash") is None,
                                reason="Skript läuft nur unter Linux mit bash")


def test_script_covers_all_steps_and_no_box_service():
    for part in ("apt-get install", "git clone", "pull --ff-only", "python3 -m venv",
                 "requirements-digifunk.txt", "build_md380_dynarmic_linux.sh", "Autostart().enable()",
                 "set -Eeuo pipefail", "trap"):
        assert part in TEXT, part
    for forbidden in ("carendmr-box.service", "install_box_service", "systemctl", "git push"):
        assert forbidden not in CODE, forbidden
    assert "sudo pip" not in CODE and "sudo python" not in CODE


def test_script_is_lf_only():
    assert b"\r\n" not in SCRIPT.read_bytes()   # sonst bricht bash am Pi ab


def test_requirements_digifunk_builds_on_box_without_changing_it():
    digifunk = (ROOT / "requirements-digifunk.txt").read_text(encoding="utf-8")
    assert "-r requirements-box.txt" in digifunk and "PySide6" in digifunk
    assert "PySide6" not in (ROOT / "requirements-box.txt").read_text(encoding="utf-8")


def run_script(tmp_path, *args, target=None):
    env = dict(os.environ, HOME=str(tmp_path), DIGIFUNK_DIR=str(target or tmp_path / "CarenDMR"))
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env,
                          timeout=60)


@needs_bash
def test_syntax_ok():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0


@needs_bash
def test_dry_run_shows_steps_and_changes_nothing(tmp_path):
    result = run_script(tmp_path, "--probelauf")
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "Probelauf" in out and "git clone --branch main" in out
    assert "liblgpio-dev" in out and "Codec-Bridge" in out and "Autostart" in out
    assert not (tmp_path / "CarenDMR").exists()
    assert not (tmp_path / ".config").exists()
    assert "übersprungen" in run_script(tmp_path, "--probelauf", "--ohne-autostart").stdout


@needs_bash
def test_refuses_foreign_folder_and_unknown_option(tmp_path):
    (tmp_path / "CarenDMR").mkdir()
    result = run_script(tmp_path, "--probelauf")
    assert result.returncode != 0 and "kein Git-Ordner" in result.stdout + result.stderr
    other = tmp_path / "anders"
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    subprocess.run(["git", "-C", str(other), "remote", "add", "origin", "https://example.org/x.git"],
                   check=True)
    result = run_script(tmp_path, "--probelauf", target=other)
    assert result.returncode != 0 and "anderes Git-Projekt" in result.stdout + result.stderr
    assert run_script(tmp_path, "--gibtsnicht").returncode == 2
