"""0.2.1.291: YSF senden (DN) aus DigiFunk – Rahmen wie MMDVM_CM DMR2YSF."""
from __future__ import annotations

import random
import threading
import time
from pathlib import Path

import pytest

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.ysf_backend import YsfBackend
from carendmr.ysf import protocol as p
from carendmr.ysf.config import YsfConfig
from carendmr.ysf.hosts import YsfHost
from carendmr.ysf.transmit import FRAME_TOTAL, YsfFrameBuilder, home_dgid, pcm_blocks, transmit
from tests.test_digifunk_ysf_netz_021290 import FakeDmr, FakeHosts, FakeReceiver
from tests.test_ysf_021270 import FakeDecoder, FakeOutput, FakeReflector

ROOT = Path(__file__).resolve().parents[1]


def _word(seed: int) -> bytes:
    rng = random.Random(seed)
    return p.ambe49_to_dmr(rng.randrange(4096), rng.randrange(4096), rng.randrange(1 << 25))


# --- Bausteine -----------------------------------------------------------------------

def test_heimat_dgid_aus_den_optionen() -> None:
    assert home_dgid("63;37") == 63 and home_dgid(" 37 ") == 37
    assert home_dgid("") == 0 and home_dgid("abc") == 0 and home_dgid("150") == 0


def test_fich_traegt_die_dgid() -> None:
    fich = p.Fich(fi=p.FI_HEADER, ft=6, dgid=63)
    assert fich.to_bytes()[3] == 63
    assert p.decode_fich(p.SYNC_BYTES + p.encode_fich(fich)).dgid == 63


def test_datenkanaele_hin_und_zurueck() -> None:
    frame = bytearray(p.SYNC_BYTES + p.encode_fich(p.Fich(fi=p.FI_HEADER)) + bytes(90))
    p.write_header_data(frame, b"*" * 10 + b"DK7EE     ", b" " * 20)
    assert p.read_header_data(bytes(frame)) == (b"*" * 10 + b"DK7EE     ", b" " * 20)
    voice = bytearray(p.build_dn_frame(p.Fich(fi=p.FI_COMMUNICATIONS), tuple(_word(i) for i in range(5))))
    p.write_vd2_data(voice, b"DK7EE     ")
    assert p.read_vd2_data(bytes(voice)) == b"DK7EE     "
    assert p.extract_dn_voice(bytes(voice)) == tuple(_word(i) for i in range(5))  # Sprache unberührt
    with pytest.raises(p.YsfProtocolError):
        p.write_vd2_data(voice, b"zu kurz")


def test_rahmenfolge_wie_dmr2ysf() -> None:
    builder = YsfFrameBuilder("dk7ee", dgid=63)
    header = p.parse_data(builder.header())
    assert (header.gateway, header.source, header.destination) == ("DK7EE", "DK7EE", "ALL")
    assert header.counter == 0 and not header.end_of_transmission
    fich = p.decode_fich(header.frame)
    assert (fich.fi, fich.fn, fich.ft, fich.dt, fich.dgid) == (p.FI_HEADER, 0, FRAME_TOTAL, p.DT_VD_MODE2, 63)
    assert p.read_header_data(header.frame) == (b"*" * 10 + b"DK7EE     ", b" " * 20)
    words = tuple(_word(i) for i in range(5))
    packets = [p.parse_data(builder.voice(words)) for _ in range(9)]
    assert [pk.counter for pk in packets] == list(range(1, 10))
    assert [p.decode_fich(pk.frame).fn for pk in packets] == [0, 1, 2, 3, 4, 5, 6, 0, 1]
    assert all(p.decode_fich(pk.frame).fi == p.FI_COMMUNICATIONS for pk in packets)
    dch = [p.read_vd2_data(pk.frame) for pk in packets[:7]]
    assert dch == [b"**********", b"DK7EE     ", b"ALL       ", b" " * 10, b" " * 10,
                   b"     *****", bytes(10)]
    assert p.extract_dn_voice(packets[0].frame) == words
    end = p.parse_data(builder.terminator())
    assert end.end_of_transmission and end.counter == 10
    assert p.decode_fich(end.frame).fi == p.FI_TERMINATOR
    assert builder.voice_frames == 9


def test_pcm_wird_in_bloecke_zerlegt() -> None:
    blocks = list(pcm_blocks([(1,) * 100, (2,) * 300, (3,) * 50]))
    assert [len(b) for b in blocks] == [160, 160, 160]
    assert blocks[0][:100] == (1,) * 100 and blocks[2][-10:] == (0,) * 10


def test_sendung_mit_takt_und_auffuellen() -> None:
    now = [0.0]
    sleeps: list[float] = []
    sent: list[bytes] = []
    encoded: list[tuple[int, ...]] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    def encode(block):
        encoded.append(block)
        return _word(len(encoded))

    chunks = [(5,) * 160] * 12                       # 12 Blöcke = 2 volle Rahmen + 2 Blöcke
    frames = transmit(chunks, encode, sent.append, YsfFrameBuilder("DK7EE"),
                      clock=lambda: now[0], sleep=sleep)
    assert frames == 3 and len(sent) == 5            # Kopf, 3 Sprache, Ende
    assert encoded[-1] == (0,) * 160 and len(encoded) == 13   # Stille zum Auffüllen
    assert pytest.approx(sum(sleeps)) == 0.2         # 100-ms-Takt
    parsed = [p.parse_data(pk) for pk in sent]
    assert p.decode_fich(parsed[0].frame).fi == p.FI_HEADER
    assert parsed[-1].end_of_transmission


def test_abbruch_sendet_trotzdem_das_ende() -> None:
    sent: list[bytes] = []

    def broken():
        yield (1,) * 160
        raise RuntimeError("Mikrofon weg")

    with pytest.raises(RuntimeError):
        transmit(broken(), lambda block: _word(1), sent.append, YsfFrameBuilder("DK7EE"),
                 sleep=lambda s: None)
    assert p.parse_data(sent[-1]).end_of_transmission


# --- DigiFunk-Netz ---------------------------------------------------------------------

class FakeCapture:
    """Liefert 20-ms-Stücke, bis PTT losgelassen wird (wie ``LivePcmCapture.chunks``)."""

    def __init__(self, stop: threading.Event) -> None:
        self.stop = stop

    def chunks(self):
        while not self.stop.is_set():
            time.sleep(0.02)
            yield (100,) * 160


class FakeEncoder:
    def __init__(self) -> None:
        self.closed = False

    def encode_2450x1150(self, block):
        return _word(7)

    def close(self) -> None:
        self.closed = True


class SendingReceiver(FakeReceiver):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.sent: list[bytes] = []

    def send(self, packet: bytes) -> None:
        self.sent.append(packet)


def _backend(tmp_path: Path, *, local=None, encoder=None):
    FakeReceiver.instances.clear()
    from tests.test_digifunk_ysf_netz_021290 import HOSTS_TEXT
    from carendmr.ysf.hosts import parse_hosts

    encoders: list = []

    def make_encoder():
        enc = encoder() if encoder else FakeEncoder()
        encoders.append(enc)
        return enc

    backend = YsfBackend(tmp_path, callsign="DK7EE", hosts=FakeHosts(parse_hosts(HOSTS_TEXT)), dmr=FakeDmr(),
                         decoder_factory=FakeDecoder, output_factory=FakeOutput,
                         receiver_factory=SendingReceiver, local_config=local,
                         encoder_factory=make_encoder, capture_factory=FakeCapture,
                         start_thread=lambda job: None)
    return backend, encoders


def test_ptt_sendet_kopf_sprache_ende(tmp_path: Path) -> None:
    local = YsfConfig(callsign="DK7EE", host="85.215.138.68", port=42000, options="63")
    backend, encoders = _backend(tmp_path, local=local)
    assert backend.connect(Channel(26200))
    assert backend.start_tx() and backend.transmitting
    assert backend.state()[0] == "transmitting"
    assert backend.start_tx()                       # zweites Drücken: läuft schon
    time.sleep(0.45)
    backend.stop_tx()
    deadline = time.monotonic() + 3
    while backend.transmitting and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not backend.transmitting and backend.state()[0] == "connected"
    sent = [p.parse_data(pk) for pk in FakeReceiver.instances[-1].sent]
    assert p.decode_fich(sent[0].frame).fi == p.FI_HEADER and p.decode_fich(sent[0].frame).dgid == 63
    assert sent[-1].end_of_transmission and len(sent) >= 4
    assert all(pk.source == "DK7EE" for pk in sent)
    assert encoders[0].closed and backend.last_tx_frames == len(sent) - 2 and not backend.last_tx_error


def test_ohne_verbindung_kein_senden(tmp_path: Path) -> None:
    backend, encoders = _backend(tmp_path)
    assert not backend.start_tx() and encoders == []
    assert not backend.connect(Channel(12345))       # unbekannt
    assert not backend.start_tx()


def test_encoder_fehlt_meldet_nicht_bereit(tmp_path: Path) -> None:
    def broken():
        raise RuntimeError("Weder MD380-Dynarmic-Bridge noch Plugin")

    backend, _ = _backend(tmp_path, encoder=broken)
    backend.connect(Channel(26200))
    assert not backend.start_tx() and "MD380" in backend.last_tx_error
    assert backend.state()[0] == "connected"


def test_trennen_beendet_die_sendung(tmp_path: Path) -> None:
    backend, encoders = _backend(tmp_path)
    backend.connect(Channel(26200))
    backend.start_tx()
    time.sleep(0.15)
    backend.disconnect()
    assert not backend.transmitting and encoders[0].closed
    assert p.parse_data(FakeReceiver.instances[-1].sent[-1]).end_of_transmission


def test_sendezeitlimit_wie_dmr(tmp_path: Path) -> None:
    backend, _ = _backend(tmp_path)
    backend._dmr.tx_limit_seconds = lambda: 180
    assert backend.tx_limit_seconds() == 180


def test_ende_zu_ende_senden_an_nachgebauten_reflektor(tmp_path: Path) -> None:
    reflector = FakeReflector()
    reflector.start()
    hosts = FakeHosts({30000: YsfHost(30000, "Testraum", "", "127.0.0.1", reflector.port)})
    backend = YsfBackend(tmp_path, callsign="DK7EE", hosts=hosts, dmr=FakeDmr(),
                         decoder_factory=FakeDecoder, output_factory=FakeOutput,
                         encoder_factory=FakeEncoder, capture_factory=FakeCapture)
    try:
        assert backend.connect(Channel(30000))
        assert backend.start_tx()
        time.sleep(0.35)
        backend.stop_tx()
        deadline = time.monotonic() + 3
        while backend.transmitting and time.monotonic() < deadline:
            time.sleep(0.02)
        time.sleep(0.1)
    finally:
        backend.close()
        time.sleep(0.2)
        reflector.close()
    data = [p.parse_data(r) for r in reflector.received if r[:4] == b"YSFD"]
    assert len(data) >= 3 and data[-1].end_of_transmission
    assert p.decode_fich(data[1].frame).fi == p.FI_COMMUNICATIONS


def test_client_nimmt_nur_ysfd() -> None:
    from carendmr.ysf.client import YsfReflectorClient

    client = YsfReflectorClient(YsfConfig(callsign="DK7EE", host="127.0.0.1"), lambda event: None)
    with pytest.raises(ValueError):
        client.send_data(b"YSFPDK7EE     ")


def test_fenster_meldet_bei_ysf_kein_nur_empfang_mehr() -> None:
    from carendmr.digifunk.i18n import TEXTS

    assert "ysf_no_tx" not in TEXTS
    assert "ysf_no_tx" not in (ROOT / "carendmr/digifunk/window.py").read_text(encoding="utf-8")
