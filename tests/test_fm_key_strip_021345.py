"""0.2.1.345: Der FM-Key wird ohne Leerzeichen und Zeilenumbrüche eingelesen (sonst stimmt der HMAC nicht)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from carendmr.svxreflector import protocol as p
from carendmr.svxreflector.config import FmConfigError, load_fm_config, save_fm_config

KEY = "geheim-123"


def _write(root: Path, key: str) -> Path:
    (root / "config").mkdir(exist_ok=True)
    path = root / "config" / "fm_funknetz.local.json"
    path.write_text(json.dumps({"callsign": "DK7EE-APP", "auth_key": key}), encoding="utf-8")
    return path


@pytest.mark.parametrize("raw", [KEY + "\n", KEY + "\r\n", " " + KEY + " ", "\t" + KEY])
def test_key_is_stripped_on_load(tmp_path, raw):
    _write(tmp_path, raw)
    config = load_fm_config(tmp_path)
    assert config.auth_key == KEY
    challenge = b"\x01" * 20
    assert p.auth_digest(config.auth_key, challenge) == p.auth_digest(KEY, challenge)


def test_key_inside_is_kept(tmp_path):
    _write(tmp_path, " ab cd ")
    assert load_fm_config(tmp_path).auth_key == "ab cd"


def test_whitespace_only_key_is_missing(tmp_path):
    _write(tmp_path, "  \n")
    with pytest.raises(FmConfigError):
        load_fm_config(tmp_path)


def test_save_keeps_stored_key_stripped(tmp_path):
    path = _write(tmp_path, KEY + "\r\n")
    save_fm_config(tmp_path, callsign="dk7ee-app", auth_key="", host="fm-funknetz.de", port=5308, talkgroup=20)
    assert json.loads(path.read_text(encoding="utf-8"))["auth_key"] == KEY


def test_box_stored_key_is_stripped():
    source = (Path(__file__).resolve().parents[1] / "carendmr" / "box" / "web" / "app.py").read_text(encoding="utf-8")
    assert 'str(data.get("auth_key", "")).strip()' in source
