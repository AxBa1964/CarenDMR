"""0.2.1.367: CarenFM-Senden (Client-Seite) – Pegel je Durchgang und Verhaltensprüfungen.

Diese Tests sind die Client-Prüfungen für das Prüfprotokoll (docs/kern/FM_PRUEFPROTOKOLL.md):
PTT-Ende, Zeitlimit, Netzabbruch, kein Selbstauftasten, Pegel.
"""
from __future__ import annotations

import logging
import math
import threading
import time

import numpy as np
import pytest

from carendmr.svxreflector.transmit import DEFAULT_LEVEL, TX_LIMIT_SECONDS, FmTransmitter, TxReport


class _Encoder:
    def encode(self, frame):
        return b"x"


def _mic(level: float = 0.5, block: int = 320):
    """Mikrofon, das bis zum Stopp einen 1-kHz-Ton liefert (Echtzeit, 20 ms je Block)."""

    def microphone(stop, max_seconds, on_block):
        n = 0
        deadline = time.monotonic() + max_seconds
        while not stop.is_set() and time.monotonic() < deadline:
            t = (np.arange(block) + n) / 16000.0
            on_block((level * np.sin(2 * math.pi * 1000 * t)).astype("float32"))
            n += block
            stop.wait(0.02)
    return microphone


def _wait(predicate, seconds=3.0):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        time.sleep(0.01)
    return predicate()


def test_ptt_ende_beendet_senden_sofort_mit_flush():
    sent, flushed = [], []
    tx = FmTransmitter(send_audio=sent.append, flush_audio=lambda: flushed.append(1),
                       encoder=_Encoder(), microphone=_mic())
    tx.start()
    assert _wait(lambda: len(sent) >= 5)
    tx.stop()
    count = len(sent)
    time.sleep(0.1)
    assert len(sent) == count, "nach PTT-Ende darf nichts mehr gesendet werden"
    assert flushed == [1] and not tx.active
    assert tx.report.reason == "PTT losgelassen"


def test_zeitlimit_120_sekunden_ist_vorgabe_und_bricht_ab():
    assert TX_LIMIT_SECONDS == 120.0
    sent = []
    tx = FmTransmitter(send_audio=sent.append, flush_audio=lambda: None, encoder=_Encoder(),
                       microphone=_mic(), max_seconds=0.3)
    tx.start()
    assert _wait(lambda: tx.report is not None)
    assert tx.stopped_by_limit and tx.report.reason == "Zeitlimit 0.3 Sekunden"
    count = len(sent)
    time.sleep(0.1)
    assert len(sent) == count and not tx.active
    tx.stop()


def test_netzabbruch_beim_senden_hoert_sofort_auf():
    sent = []

    def send(data):
        if len(sent) >= 3:
            raise OSError("Netz weg")
        sent.append(data)

    tx = FmTransmitter(send_audio=send, flush_audio=lambda: pytest.fail("kein Flush ins tote Netz"),
                       encoder=_Encoder(), microphone=_mic())
    tx.start()
    assert _wait(lambda: tx.report is not None)
    assert tx.report.reason == "Verbindung unterbrochen: Netz weg"
    assert len(sent) == 3 and not tx.active


def test_kein_selbstauftasten_ohne_start():
    calls = []
    FmTransmitter(send_audio=calls.append, flush_audio=lambda: calls.append("flush"),
                  encoder=_Encoder(), microphone=lambda *a: calls.append("mic"))
    time.sleep(0.05)
    assert calls == []


def test_pegel_je_durchgang_in_dbfs():
    tx = FmTransmitter(send_audio=lambda d: None, flush_audio=lambda: None, encoder=_Encoder(),
                       microphone=_mic(level=0.5), gain=lambda: 1.0)
    tx.start()
    assert _wait(lambda: tx.frames_sent >= 10)
    tx.stop()
    report = tx.report
    # Ton 0,5 × Grundpegel 0,5 = 0,25 → Spitze ≈ −12,0 dBFS, Sinus-RMS 3 dB darunter.
    assert DEFAULT_LEVEL == 0.5
    assert report.peak_dbfs == pytest.approx(20 * math.log10(0.25), abs=0.1)
    assert report.rms_dbfs == pytest.approx(report.peak_dbfs - 3.01, abs=0.2)
    assert report.clipped_samples == 0 and report.frames == tx.frames_sent
    assert "Spitze -12,0 dBFS" in report.text() and "PTT losgelassen" in report.text()


def test_uebersteuerung_wird_gezaehlt_und_stille_benannt():
    loud = FmTransmitter(send_audio=lambda d: None, flush_audio=lambda: None, encoder=_Encoder(),
                         microphone=_mic(level=1.0), gain=lambda: 4.0)
    loud.start()
    assert _wait(lambda: loud.frames_sent >= 5)
    loud.stop()
    assert loud.report.clipped_samples > 0 and "begrenzt" in loud.report.text()
    silent = TxReport(1.0, 50, float("-inf"), float("-inf"), 0, "PTT losgelassen")
    assert "Spitze Stille, Mittel Stille" in silent.text()


def test_messwerte_landen_im_simulator_protokoll(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6.QtWidgets")
    from carendmr.box.simulator.window import TX_REPORT_LOGGER, _QtLogHandler

    seen = []
    handler = _QtLogHandler(seen.append)
    logging.getLogger(TX_REPORT_LOGGER).addHandler(handler)
    try:
        logging.getLogger(TX_REPORT_LOGGER).setLevel(logging.INFO)
        logging.getLogger(TX_REPORT_LOGGER).info("FM gesendet: 1,0 s")
        logging.getLogger("carendmr.box.fm").info("nur Info – nicht ins Protokoll")
    finally:
        logging.getLogger(TX_REPORT_LOGGER).removeHandler(handler)
    assert seen == ["📏 FM gesendet: 1,0 s"]


def test_box_fm_schreibt_messwerte_in_eigenen_logger():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "carendmr/box/fm_operation.py").read_text(encoding="utf-8")
    assert '_tx_log = logging.getLogger("carendmr.box.fm.tx")' in source
    assert "on_report=report" in source and "_tx_log.info(\"%s\", result.text())" in source


def test_fehlende_fm_test_tgs_auf_freie_plaetze(tmp_path):
    """Axels Datei vom ersten Start hatte nur TG 20 – 21 und 9990 kommen dazu, Belegtes bleibt."""
    from carendmr.box.favorites import BoxChannel, BoxFavoritesService
    from carendmr.box.simulator.testdata import seed_box_test_data

    service = BoxFavoritesService(tmp_path)
    service.add_favorite("dmr", BoxChannel(262, "Deutschland"))
    service.add_favorite("fm", BoxChannel(20, "Test"))
    service.assign_hotlist("fm", 1, 0)
    service.add_favorite("fm", BoxChannel(77, "Eigen"))
    service.assign_hotlist("fm", 2, 1)
    said = []
    assert seed_box_test_data(tmp_path, say=said.append) is True
    again = BoxFavoritesService(tmp_path)
    assert [c.talkgroup for c in again.favorites("fm")] == [20, 77, 21, 9990]
    assert [c.talkgroup if c else None for c in again.hotlist("fm")] == [20, 77, 21, 9990]
    assert [c.talkgroup for c in again.favorites("dmr")] == [262]
    assert "21, 9990" in said[0]
    assert seed_box_test_data(tmp_path, say=said.append) is False
