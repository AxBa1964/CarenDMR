"""0.2.1.355: Test-SvxReflector auf dem DigiFunk-Pi (docs/kern/FM_TESTREFLEKTOR.md)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from carendmr.app import run
from carendmr.svxreflector import protocol as p
from carendmr.svxreflector.config import FmConfigError, load_fm_config

ROOT = Path(__file__).resolve().parents[1]


def _sender():
    spec = importlib.util.spec_from_file_location("fm_testsender", ROOT / "tools" / "fm_testsender.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_load_fm_config_with_own_file(tmp_path):
    path = tmp_path / "test.local.json"
    path.write_text(json.dumps({
        "callsign": "dk7ee-test", "auth_key": "abc", "host": "digifunk.local", "port": 5300,
    }), encoding="utf-8")
    config = load_fm_config(tmp_path, Path("test.local.json"))
    assert (config.callsign, config.host, config.port, config.talkgroup) == ("DK7EE-TEST", "digifunk.local", 5300, 20)


def test_load_fm_config_own_file_missing(tmp_path):
    with pytest.raises(FmConfigError, match="FM_TESTREFLEKTOR"):
        load_fm_config(tmp_path, tmp_path / "fehlt.local.json")


def test_fm_config_only_with_fm_listen(capsys):
    assert run(["--fm-config", "config/x.local.json"]) == 2
    assert "--fm-config ist nur zusammen mit --fm-listen" in capsys.readouterr().err


def test_sender_refuses_real_network():
    sender = _sender()
    with pytest.raises(sender.TestSenderError):
        sender.ensure_home_network("fm-funknetz.de")
    with pytest.raises(sender.TestSenderError):
        sender.ensure_home_network("8.8.8.8")
    sender.ensure_home_network("127.0.0.1")
    sender.ensure_home_network("192.168.68.86")


def test_beep_frames_shape():
    frames = _sender().beep_frames(beeps=3, beep_seconds=0.5, gap_seconds=0.5)
    assert len(frames) == 3 * 25 + 2 * 25
    assert all(len(frame) == p.AUDIO_FRAME_SAMPLES for frame in frames)
    assert max(frames[0]) > 1000 and not any(frames[25])


def test_conf_template_ports_and_users():
    text = (ROOT / "packaging" / "fm_testreflektor.conf").read_text(encoding="utf-8")
    assert "LISTEN_PORT=5300" in text and "HTTP_SRV_PORT=8095" in text
    assert "DK7EE-TEST=CarenTest" in text and 'CarenTest="@PASSWORT@"' in text
    # 8080/8090 gehören DigiFunk
    assert "HTTP_SRV_PORT=8080" not in text and "HTTP_SRV_PORT=8090" not in text


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="nur Linux/macOS")
@pytest.mark.parametrize("name", ["fm_testreflektor_einrichten.sh", "fm_testreflektor_entfernen.sh"])
def test_scripts_parse(name):
    subprocess.run(["bash", "-n", str(ROOT / "packaging" / name)], check=True)


def test_doc_listed():
    assert "FM_TESTREFLEKTOR.md" in (ROOT / "docs" / "DOKU_UEBERSICHT.md").read_text(encoding="utf-8")
