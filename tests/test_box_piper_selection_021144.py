"""0.2.1.144: Robuste Piper-Auswahl (venv-Binary + Selbsttest, nie stumm).

Der Box-Dienst startet mit ``.venv/bin/python`` ohne aktiviertes venv, daher ist
``piper`` nicht im PATH. ``build_voice`` muss das Kommando im venv finden, mit
einem Selbsttest prüfen und sonst sauber auf espeak zurückfallen – nicht stumm
scheitern.
"""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

from carendmr.box.keypad import runner
from carendmr.box.keypad.announce import EspeakVoice, PiperVoice, piper_selftest, resolve_piper_binary
from carendmr.box.keypad.config import TtsConfig


def _write_exec(path: Path, body: str) -> Path:
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXUSR)
    return path


def test_resolve_piper_binary_prefers_explicit():
    assert resolve_piper_binary("/opt/piper/piper") == "/opt/piper/piper"


def test_piper_selftest_ok_with_fake_binary(tmp_path):
    fake = _write_exec(tmp_path / "piper_ok.py", (
        "import sys\n"
        "a = sys.argv[1:]\n"
        "out = a[a.index('--output_file') + 1]\n"
        "sys.stdin.buffer.read()\n"
        "open(out, 'wb').write(b'RIFF' + b'\\x00' * 200)\n"
    ))
    ok, error = piper_selftest(str(fake), tmp_path / "model.onnx")
    assert ok is True
    assert error == ""


def test_piper_selftest_reports_failure_with_stderr(tmp_path):
    fake = _write_exec(tmp_path / "piper_bad.py", (
        "import sys\n"
        "sys.stderr.write('unbekannte Option --model\\n')\n"
        "sys.exit(2)\n"
    ))
    ok, error = piper_selftest(str(fake), tmp_path / "model.onnx")
    assert ok is False
    assert "unbekannte Option" in error


def test_piper_selftest_missing_binary(tmp_path):
    ok, error = piper_selftest(str(tmp_path / "gibtsnicht"), tmp_path / "model.onnx")
    assert ok is False
    assert error  # eine Fehlermeldung (FileNotFoundError o. ä.)


def test_build_voice_falls_back_when_model_missing(tmp_path):
    said: list[str] = []
    tts = TtsConfig(engine="piper", piper_model=str(tmp_path / "fehlt.onnx"))
    voice = runner.build_voice(tts, say=said.append)
    assert isinstance(voice, EspeakVoice)
    assert any("nicht gefunden" in m for m in said)


def test_build_voice_uses_piper_when_selftest_ok(tmp_path, monkeypatch):
    model = tmp_path / "de_DE-thorsten-medium.onnx"
    model.write_bytes(b"\x00")
    said: list[str] = []
    player = object()
    monkeypatch.setattr(runner, "resolve_piper_binary", lambda explicit=None: "/venv/bin/piper")
    monkeypatch.setattr(runner, "piper_selftest", lambda *a, **k: (True, ""))

    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(model)),
                               say=said.append, player=player)

    assert isinstance(voice, PiperVoice)
    assert voice._binary == "/venv/bin/piper"
    assert voice._player is player
    assert any("Piper" in m for m in said)


def test_build_voice_falls_back_when_selftest_fails(tmp_path, monkeypatch):
    model = tmp_path / "model.onnx"
    model.write_bytes(b"\x00")
    said: list[str] = []
    monkeypatch.setattr(runner, "resolve_piper_binary", lambda explicit=None: "/venv/bin/piper")
    monkeypatch.setattr(runner, "piper_selftest", lambda *a, **k: (False, "Rückgabecode 2"))

    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(model)), say=said.append)

    assert isinstance(voice, EspeakVoice)
    assert any("Selbsttest fehlgeschlagen" in m for m in said)


def test_build_voice_falls_back_when_binary_missing(tmp_path, monkeypatch):
    model = tmp_path / "model.onnx"
    model.write_bytes(b"\x00")
    said: list[str] = []
    monkeypatch.setattr(runner, "resolve_piper_binary", lambda explicit=None: None)

    voice = runner.build_voice(TtsConfig(engine="piper", piper_model=str(model)), say=said.append)

    assert isinstance(voice, EspeakVoice)
    assert any("Kommando nicht gefunden" in m for m in said)
