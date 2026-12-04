"""0.2.1.210: Spracherkennung lieferte am Pi nach 0.2.1.209 nur leeren Text.

Ursache (nachgestellt): Ein Knackser beim Öffnen des Mikrofons war das lauteste
Stück; das Kürzen des leisen Endes richtete sich danach und schnitt die leise
Sprache weg (von 4 s blieben 0,29 s). Jetzt: Knackser am Anfang stumm (nur wenn er
deutlich lauter ist als der Rest), Maßstab ist die typische Lautstärke.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from carendmr.box.voice.cli import LAST_RECORDING, save_wav_16k
from carendmr.box.voice.recognizer import (
    describe_audio, mute_start_click, resolve_model_path, to_pcm16, trim_tail,
)

SR = 16_000


def _speech(seconds=2.0, level=0.05):
    t = np.arange(int(seconds * SR)) / SR
    return (level * np.sin(2 * np.pi * 220 * t)).astype("float32")


def _with_click(speech, start=0.25, total=4.0):
    data = np.zeros(int(total * SR), dtype="float32")
    data[200:400] = 0.9                                   # Knackser beim Öffnen
    at = int(start * SR)
    data[at:at + speech.size] += speech
    return data


def test_knackser_schneidet_sprache_nicht_mehr_weg():
    data = _with_click(_speech())
    kept = trim_tail(mute_start_click(data)).size / SR
    assert kept >= 2.25                                   # Sprache bis 2,25 s bleibt drin


def test_knackser_mitten_drin_schneidet_nicht_ab():
    data = _with_click(_speech())
    data[30_000:30_200] += 0.9
    assert trim_tail(data).size / SR >= 2.25


def test_knackser_wird_stumm_sprache_am_anfang_nicht():
    data = _with_click(_speech())
    assert not mute_start_click(data)[:1600].any()
    # Sprache direkt am Anfang (kein Knackser) bleibt unangetastet
    direct = np.concatenate([_speech(1.0, 0.3), np.zeros(SR, dtype="float32")])
    assert np.array_equal(mute_start_click(direct), direct)


def test_pegel_nicht_vom_knackser_bestimmt():
    pcm = np.frombuffer(to_pcm16(_with_click(_speech())), dtype="<i2")
    assert int(np.abs(pcm).max()) > 15_000                # leise Sprache wird angehoben


def test_befund_fuer_voice_test():
    text = describe_audio(_with_click(_speech()))
    assert "Knackser am Anfang: ja" in text and "Aufnahme 4.0 s" in text
    assert "Sprachpegel 0.050" in text
    assert describe_audio(None) == "Aufnahme leer."


def test_letzte_aufnahme_als_wav(tmp_path):
    path = tmp_path / LAST_RECORDING
    save_wav_16k(path, _speech(0.5))
    with wave.open(str(path), "rb") as wf:
        assert (wf.getframerate(), wf.getnchannels(), wf.getnframes()) == (SR, 1, SR // 2)


def test_modellpfad_relativer_projektordner():
    assert resolve_model_path(Path("box")) == Path("box/voices/vosk-model-small-de-0.15")
    assert resolve_model_path(Path("/a"), "m") == Path("/a/m")
    assert resolve_model_path(Path("/a"), "/x/m") == Path("/x/m")
