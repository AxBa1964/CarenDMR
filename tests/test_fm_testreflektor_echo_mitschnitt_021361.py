"""0.2.1.361: Echo TG 9990 und Leitungs-Monitor für den Test-SvxReflector."""
from __future__ import annotations

import importlib
import json
import socket
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from carendmr.svxreflector import protocol as p  # noqa: E402
from carendmr.svxreflector.client import AudioFlushed, AudioPacket  # noqa: E402

echo = importlib.import_module("tools.fm_testecho")
wire = importlib.import_module("tools.fm_testreflektor_mitschnitt")


def _station():
    sent, flushes = [], []
    station = echo.EchoStation("DK7EE-ECHO", 9990, sent.append, lambda: flushes.append(1),
                               sleep=lambda s: None, say=lambda t: None)
    return station, sent, flushes


def test_echo_records_and_replays_same_packets():
    station, sent, flushes = _station()
    station.on_event(p.TalkerStart(9990, "DK7EE-TEST"))
    for i in range(5):
        assert station.on_event(AudioPacket(i, bytes([i]) * 10)) is None
    assert station.on_event(p.TalkerStop(9990, "DK7EE-TEST")) == "end"
    assert station.finish_and_replay() == 5
    assert sent == [bytes([i]) * 10 for i in range(5)] and flushes == [1]
    assert station.replays == 1


def test_echo_ignores_other_tg_and_itself_and_limits_length():
    station, sent, _ = _station()
    station.on_event(p.TalkerStart(20, "DK7EE-TEST"))
    station.on_event(AudioPacket(1, b"x"))
    assert station.finish_and_replay() == 0
    station.on_event(p.TalkerStart(9990, "DK7EE-ECHO"))
    station.on_event(AudioPacket(1, b"x"))
    assert station.finish_and_replay() == 0
    station.on_event(p.TalkerStart(9990, "DK7EE-TEST"))
    for i in range(echo.MAX_FRAMES + 50):
        station.on_event(AudioPacket(i, b"y"))
    assert station.on_event(AudioFlushed()) == "end"
    assert station.finish_and_replay() == echo.MAX_FRAMES


def test_echo_refuses_real_network(capsys, tmp_path):
    cfg = tmp_path / "x.local.json"
    cfg.write_text(json.dumps({"callsign": "DK7EE-ECHO", "auth_key": "k", "host": "fm-funknetz.de", "port": 5300}))
    assert echo.main(["--config", str(cfg)]) == 2
    assert "nie ins FM-Funknetz" in capsys.readouterr().out


def _frame(message: bytes) -> bytes:
    return struct.pack(">I", len(message)) + message


CLIENT = ("192.168.68.50", 52011)
REFL = ("192.168.68.86", 5300)


def test_monitor_tcp_login_masks_secrets_and_names_station():
    m = wire.Monitor()
    m.tcp_segment(CLIENT, REFL, 1000, b"", 1.0, syn=True)
    m.tcp_segment(REFL, CLIENT, 5000, b"", 1.0, syn=True)
    data = _frame(p.encode_proto_ver()) + _frame(p.encode_auth_response("DK7EE-TEST", "geheim", b"\x01" * 20))
    m.tcp_segment(CLIENT, REFL, 1001, data[:7], 1.1)  # Rahmen über zwei Segmente
    m.tcp_segment(CLIENT, REFL, 1008, data[7:], 1.2)
    m.tcp_segment(CLIENT, REFL, 1008, data[7:], 1.3)  # Wiederholung wird ignoriert
    server_info = struct.pack(">HHH", 100, 0, 7) + struct.pack(">H", 0)
    m.tcp_segment(REFL, CLIENT, 5001, _frame(server_info) + _frame(p.encode_select_tg(20)), 1.4)
    names = [(l["dir"], l["name"], l["station"]) for l in reversed(m.snapshot()["lines"])]
    assert ("rein", "ProtoVer", "192.168.68.50:52011") in names
    assert ("rein", "AuthResponse", "DK7EE-TEST") in names
    assert ("raus", "ServerInfo", "DK7EE-TEST") in names
    assert sum(1 for n in names if n[1] == "AuthResponse") == 1
    dump = json.dumps(m.snapshot())
    assert "geheim" not in dump and "nicht angezeigt" in dump
    assert m.snapshot()["counters"]["tcp_in"] == 2


def test_monitor_udp_audio_burst_summary_uses_client_id():
    m = wire.Monitor()
    m.tcp_segment(CLIENT, REFL, 1, _frame(p.encode_auth_response("DK7EE-SENDER", "k", b"\0" * 20)), 1.0)
    m.tcp_segment(REFL, CLIENT, 1, _frame(struct.pack(">HHH", 100, 0, 9) + struct.pack(">H", 0)), 1.0)
    udp_client = ("192.168.68.50", 40000)
    for i in range(50):
        m.udp_datagram(udp_client, REFL, p.encode_udp(p.UDP_AUDIO, 9, i, b"a" * 40), 2.0 + i * 0.02)
    m.udp_datagram(udp_client, REFL, p.encode_udp(p.UDP_FLUSH_SAMPLES, 9, 50), 3.0)
    lines = m.snapshot()["lines"]
    audio = next(l for l in lines if l["name"] == "Audio")
    assert audio["station"] == "DK7EE-SENDER"
    assert "50 Pakete, seq 0–49" in audio["text"] and "(läuft)" not in audio["text"]
    assert lines[0]["name"] == "FlushSamples"


def test_parse_frame_ipv4_udp():
    payload = p.encode_udp(p.UDP_HEARTBEAT, 1, 2)
    udp = struct.pack(">HHHH", 40000, 5300, 8 + len(payload), 0) + payload
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0,
                     socket.inet_aton("10.0.0.2"), socket.inet_aton("10.0.0.1"))
    frame = b"\0" * 12 + b"\x08\x00" + ip + udp
    proto, src, dst, _seq, _flags, data = wire.parse_frame(frame)
    assert (proto, src, dst, data) == ("UDP", ("10.0.0.2", 40000), ("10.0.0.1", 5300), payload)


def test_setup_has_echo_and_capability():
    text = (ROOT / "packaging" / "fm_testreflektor_einrichten.sh").read_text(encoding="utf-8")
    assert "carendmr-fm-echo" in text and "AmbientCapabilities=CAP_NET_RAW" in text
    assert "DK7EE-ECHO=CarenTest" in (ROOT / "packaging" / "fm_testreflektor.conf").read_text(encoding="utf-8")
    assert "carendmr-fm-echo" in (ROOT / "packaging" / "fm_testreflektor_entfernen.sh").read_text(encoding="utf-8")
