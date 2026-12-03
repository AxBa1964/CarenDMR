"""0.2.1.198: Kurzes Antippen der Sendetaste darf den Sendepfad nicht aufhängen.

Am Pi (03.12.2026, py-spy): „CarenDMR-PTT“ hing in ``execute_live_voice_once``
bei ``encoded_queue.get()``. Lieferte das Mikrofon keinen einzigen Block (Taste
nur angetippt), zerlegte der Feeder die 240 ms Vorlaufstille nicht – es entstand
nur 1 Frame + Ende. Das Vorsammeln verschluckte das Ende-Signal, die Hauptschleife
wartete ewig und hielt die Funksperre → jeder Talkgroup-Wechsel hing.
"""
from __future__ import annotations

import threading

import pytest

from carendmr.brandmeister.config import BrandMeisterConfig
from carendmr.brandmeister.live_voice_transmit import execute_live_voice_once
from carendmr.brandmeister.protocol import LoginState
from carendmr.network import NetworkReceiveTimeout
from carendmr.brandmeister.dmrd import DmrdCallType


class _Transport:
    def __init__(self):
        self.sent: list[bytes] = []

    def send(self, packet):
        self.sent.append(bytes(packet))
        return len(packet)

    def receive(self):
        raise NetworkReceiveTimeout("none")

    def set_receive_timeout(self, _seconds):
        pass


class _Client:
    def __init__(self, _config=None):
        self.transport = _Transport()
        self.state = LoginState.CONNECTED

    def login(self):
        self.state = LoginState.CONNECTED

    def close(self):
        self.state = LoginState.DISCONNECTED


class _Encoder:
    def __init__(self):
        self.frames = 0

    def encode_2450x1150(self, pcm):
        assert len(pcm) == 160
        self.frames += 1
        return bytes(9)


class _Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        # Jedes Ablesen kostet etwas Zeit (sonst dreht die Feinwarte-Schleife).
        self.now += 0.0005
        return self.now

    def sleep(self, seconds):
        self.now += max(0.0, float(seconds))


def _config():
    return BrandMeisterConfig(host="example.invalid", port=62031, dmr_id=0x010203,
                              password="non-sensitive-test", callsign="N0TEST")


def _padded(frames: int) -> int:
    """Der letzte 60-ms-Burst wird mit Stille auf 3 Frames aufgefüllt."""
    return -(-frames // 3) * 3


def _run(chunks, *, timeout=10.0):
    """Führt den Sendepfad in einem Thread aus; hängt er, schlägt der Test fehl."""
    client = _Client()
    encoder = _Encoder()
    clock = _Clock()
    outcome: dict = {}

    def target():
        try:
            outcome["result"] = execute_live_voice_once(
                _config(), destination_id=9990, timeslot=2, call_type=DmrdCallType.PRIVATE,
                pcm_chunks=iter(chunks), encoder=encoder,
                monotonic=clock, sleep=clock.sleep,
                existing_client=client, preserve_client=True,
            )
        except BaseException as error:  # pragma: no cover - nur zur Diagnose
            outcome["error"] = error

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        pytest.fail("Sendepfad hängt (Ende-Signal verschluckt) – wie am Pi.")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"], encoder, client


def test_antippen_ohne_mikrofonblock_haengt_nicht():
    result, encoder, _ = _run([])
    # Die vollen 240 ms Vorlaufstille = 12 Frames werden kodiert und gesendet.
    assert encoder.frames == 12
    assert result.voice_bursts_sent == 4


def test_ein_kurzer_block_haengt_nicht():
    result, encoder, _ = _run([(0,) * 40])
    # 1920 Samples Vorlauf + 40 = 1960 → 13 Frames (der letzte aufgefüllt).
    assert encoder.frames == _padded(13)


def test_rest_im_puffer_wird_vollstaendig_kodiert():
    # Ein Block, der nicht in 160er-Frames aufgeht: alle Samples müssen raus,
    # nicht nur der erste Rest-Frame.
    result, encoder, _ = _run([(0,) * 500])
    assert encoder.frames == _padded((1920 + 500 + 159) // 160)


def test_normale_sendung_unveraendert():
    chunks = [(100,) * 160 for _ in range(50)]  # 1 s Sprache
    result, encoder, _ = _run(chunks)
    assert encoder.frames == _padded(12 + 50)
