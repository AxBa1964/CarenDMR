"""0.2.1.197: MD380-Emulator nur einmal je Prozess initialisieren (Speicherleck).

Upstream ``md380_init()`` legt bei jedem Aufruf einen neuen dynarmic-Emulator an
und gibt den alten nie frei. Bisher hat jede Sendung und jeder empfangene
Durchgang neu initialisiert – auf dem Pi (1 GB) bis zum OOM-Kill.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from carendmr.application.codec_setup_service import CORE_FILE, FIRMWARE_FILE
from carendmr.encoder import md380_dynarmic as md

ROOT = Path(__file__).resolve().parents[1]


class _Fn:
    def __init__(self, result=0):
        self.result = result
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        return self.result


class _Lib:
    """Bridge-Attrappe ohne ``_handle`` (Merker am Objekt)."""

    def __init__(self, result=0):
        self.carendmr_md380_init = _Fn(0)
        self.carendmr_md380_init_files = _Fn(result)


class _HandleLib(_Lib):
    """Wie ctypes.CDLL: dieselbe Bibliothek hat denselben ``_handle``."""

    def __init__(self, handle, result=0):
        super().__init__(result)
        self._handle = handle


def _codec_files(root: Path) -> None:
    folder = root / "firmware"
    folder.mkdir(exist_ok=True)
    (folder / FIRMWARE_FILE).write_bytes(b"1")
    (folder / CORE_FILE).write_bytes(b"2")


def test_zweiter_aufruf_initialisiert_nicht_erneut(tmp_path):
    _codec_files(tmp_path)
    lib = _Lib()
    for _ in range(5):
        assert md.initialize_md380(lib, tmp_path) == 0
    assert len(lib.carendmr_md380_init_files.calls) == 1


def test_gleiche_bibliothek_ueber_neue_ladeobjekte_nur_einmal(tmp_path):
    # Jeder Decoder/Encoder lädt die Bridge mit einem eigenen CDLL-Objekt; der
    # Betriebssystem-Handle ist aber derselbe → nur die erste Init zählt.
    _codec_files(tmp_path)
    handle = 0x7E57_0197
    md._INITIALIZED_HANDLES.discard(handle)
    try:
        first = _HandleLib(handle)
        assert md.initialize_md380(first, tmp_path) == 0
        later = [_HandleLib(handle) for _ in range(3)]
        for lib in later:
            assert md.initialize_md380(lib, tmp_path) == 0
            assert lib.carendmr_md380_init_files.calls == []
        assert len(first.carendmr_md380_init_files.calls) == 1
    finally:
        md._INITIALIZED_HANDLES.discard(handle)


def test_fehlgeschlagene_init_wird_nicht_gemerkt(tmp_path):
    lib = _Lib()
    with pytest.raises(RuntimeError, match="nicht eingerichtet"):
        md.initialize_md380(lib, tmp_path)
    _codec_files(tmp_path)
    assert md.initialize_md380(lib, tmp_path) == 0
    assert len(lib.carendmr_md380_init_files.calls) == 1


def test_bridge_fehlercode_wird_nicht_gemerkt(tmp_path):
    _codec_files(tmp_path)
    lib = _Lib(result=14)
    with pytest.raises(RuntimeError, match="Code 14"):
        md.initialize_md380(lib, tmp_path)
    lib.carendmr_md380_init_files.result = 0
    assert md.initialize_md380(lib, tmp_path) == 0
    assert len(lib.carendmr_md380_init_files.calls) == 2


def test_kodieren_und_dekodieren_unter_gemeinsamer_sperre():
    enc = (ROOT / "carendmr" / "encoder" / "md380_dynarmic.py").read_text(encoding="utf-8")
    dec = (ROOT / "carendmr" / "vocoder" / "md380_dynarmic.py").read_text(encoding="utf-8")
    assert enc.count("with MD380_CODEC_LOCK:") == 2
    assert "with MD380_CODEC_LOCK:" in dec


def test_bridge_startet_emulator_nur_einmal():
    bridge = (ROOT / "native" / "md380_dynarmic_bridge.cpp").read_text(encoding="utf-8")
    assert "bool g_emulator_ready = false;" in bridge
    assert bridge.count("return start_emulator_once();") == 2
    # md380_init() wird nur noch an einer Stelle aufgerufen (im Einmal-Start).
    assert bridge.count("md380_init();") == 1
