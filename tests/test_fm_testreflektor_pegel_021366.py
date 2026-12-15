"""0.2.1.366: Pegel und Verhalten je Durchgang am Test-SvxReflector."""
from __future__ import annotations

import importlib
import math
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from carendmr.svxreflector import protocol as p  # noqa: E402

wire = importlib.import_module("tools.fm_testreflektor_mitschnitt")

CLIENT = ("192.168.68.50", 52011)
UDP_CLIENT = ("192.168.68.50", 40000)
REFL = ("192.168.68.86", 5300)


class FakeDecoder:
    """Gibt den Inhalt des „Pakets“ als int16-Werte zurück."""

    def decode(self, packet):
        return struct.unpack(f">{len(packet) // 2}h", packet)

    def close(self):
        pass


def _frame(message: bytes) -> bytes:
    return struct.pack(">I", len(message)) + message


def _login(m, callsign="DK7EE-TEST", tg=20, client_id=9):
    m.tcp_segment(CLIENT, REFL, 1, _frame(p.encode_auth_response(callsign, "k", b"\0" * 20)), 1.0)
    m.tcp_segment(REFL, CLIENT, 1, _frame(struct.pack(">HHH", 100, 0, client_id) + struct.pack(">H", 0)), 1.0)
    data = _frame(p.encode_select_tg(tg))
    m.tcp_segment(CLIENT, REFL, 1 + len(_frame(p.encode_auth_response(callsign, "k", b"\0" * 20))), data, 1.1)


def test_dbfs():
    assert wire.dbfs(32768) == 0.0
    assert wire.dbfs(16384) == -6.0
    assert wire.dbfs(0) is None


def test_pass_levels_flush_and_tg():
    m = wire.Monitor(decoder_factory=FakeDecoder)
    _login(m)
    loud = struct.pack(">4h", 16384, -16384, 16384, -16384)  # Spitze −6 dBFS, RMS −6 dBFS
    for i in range(10):
        m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, i, loud), 2.0 + i * 0.02)
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, 10), 2.3)
    x = m.snapshot()["passes"][0]
    assert (x["station"], x["tg"], x["packets"], x["lost"]) == ("DK7EE-TEST", 20, 10, 0)
    assert x["peak_dbfs"] == -6.0 and x["mean_dbfs"] == -6.0
    assert x["end"] == "FlushSamples" and x["notes"] == []
    assert "Spitze -6,0 dBFS" in next(l for l in m.snapshot()["lines"] if l["name"] == "Audio")["text"]


def test_pass_without_flush_lost_packets_and_long():
    m = wire.Monitor(decoder_factory=FakeDecoder)
    _login(m)
    quiet = struct.pack(">2h", 30, -30)
    t = 10.0
    for seq in list(range(0, 5)) + list(range(8, 12)):  # 3 Pakete fehlen
        m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, seq, quiet), t)
        t += 0.02
    m.tick(t + 2.0)
    x = m.snapshot()["passes"][0]
    assert x["lost"] == 3 and x["end"] == "ohne FlushSamples"
    assert "3 Pakete verloren (seq 5, 6, 7)" in x["notes"] and "sehr leise" in x["notes"]
    assert "Ende ohne FlushSamples" in x["notes"]
    t += 5.0
    for seq in range(250):  # 125 s, alle 0,5 s ein Paket (Lücken egal)
        m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, seq, quiet), t + seq * 0.5)
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, 250), t + 125.0)
    assert "länger als 120 s" in m.snapshot()["passes"][0]["notes"]


def test_outbound_audio_is_not_a_pass_and_csv():
    m = wire.Monitor(decoder_factory=FakeDecoder)
    m.udp_datagram(REFL, UDP_CLIENT, p.encode_udp(p.UDP_AUDIO, 9, 1, b"\0\1"), 1.0)
    m.tick(5.0)
    assert m.snapshot()["passes"] == []
    _login(m)
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, 1, struct.pack(">h", 16384)), 6.0)
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, 2), 6.1)
    csv = m.passes_csv().splitlines()
    assert csv[0].startswith("Zeit;Station;TG;Dauer s")
    assert ";DK7EE-TEST;20;" in csv[1] and ";-6,0;-6,0;FlushSamples;" in csv[1]


def test_real_opus_levels_match_definition():
    opus = pytest.importorskip("carendmr.svxreflector.opus")
    try:
        encoder = opus.OpusEncoder(16000)
    except opus.OpusUnavailableError:
        pytest.skip("Opus fehlt")
    m = wire.Monitor()
    _login(m)
    amp = 6000
    for i in range(100):
        frame = [int(amp * math.sin(2 * math.pi * 800 * (i * 320 + n) / 16000)) for n in range(320)]
        m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, i, encoder.encode(frame)), 2.0 + i * 0.02)
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, 100), 4.1)
    x = m.snapshot()["passes"][0]
    assert abs(x["peak_dbfs"] - 20 * math.log10(amp / 32768)) < 2.0  # −14,7 dBFS
    assert abs(x["mean_dbfs"] - 20 * math.log10(amp / math.sqrt(2) / 32768)) < 2.0  # −17,7 dBFS


def test_docs_and_conf():
    assert "DK7EE-REF=CarenTest" in (ROOT / "packaging" / "fm_testreflektor.conf").read_text(encoding="utf-8")
    proto = (ROOT / "docs" / "kern" / "FM_PRUEFPROTOKOLL.md").read_text(encoding="utf-8")
    assert "P13" in proto and "durchgaenge.csv" in proto
    assert "FM_PRUEFPROTOKOLL.md" in (ROOT / "docs" / "DOKU_UEBERSICHT.md").read_text(encoding="utf-8")


def test_heartbeat_in_pass_is_not_counted_as_lost():
    """0.2.1.369: gemeinsamer UDP-Zähler (Audio, Heartbeat, Flush) – Befund Axel 14.12."""
    m = wire.Monitor(decoder_factory=FakeDecoder)
    _login(m)
    pcm = struct.pack(">2h", 1000, -1000)
    t, seq = 2.0, 1063
    for i in range(300):
        if i == 150:
            m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_HEARTBEAT, 9, seq), t)
            seq += 1
        m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, seq, pcm), t)
        seq += 1
        t += 0.02
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, seq), t)
    x = m.snapshot()["passes"][0]
    assert x["packets"] == 300 and x["lost"] == 0 and "Pakete verloren" not in ", ".join(x["notes"])
    assert "dazwischen: Heartbeat seq 1213" in x["notes"]


def test_missing_sequence_numbers_are_named():
    m = wire.Monitor(decoder_factory=FakeDecoder)
    _login(m)
    pcm = struct.pack(">h", 1000)
    for i, seq in enumerate([10, 11, 13, 14]):
        m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_AUDIO, 9, seq, pcm), 2.0 + i * 0.02)
    m.udp_datagram(UDP_CLIENT, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, 15), 2.2)
    x = m.snapshot()["passes"][0]
    assert x["lost"] == 1 and "1 Pakete verloren (seq 12)" in x["notes"]
