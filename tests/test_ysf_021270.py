"""0.2.1.270: YSF/C4FM – anmelden und empfangen (DN-Modus), nur Empfang."""
from __future__ import annotations

import json
import random
import socket
import threading
import time
from pathlib import Path

import pytest

from carendmr.vocoder.base import PcmFrame, VocoderDecodeError
from carendmr.ysf import fec
from carendmr.ysf import protocol as p
from carendmr.ysf.client import DataReceived, Disconnected, Linked, YsfReflectorClient
from carendmr.ysf.config import YsfConfig, YsfConfigError, load_ysf_config
from carendmr.ysf.listen import YsfReceiver

ROOT = Path(__file__).resolve().parents[1]

# Upstream-Werte aus MMDVM_CM YSF2DMR/ModeConv.cpp (Stille in beiden Formaten)
YSF_SILENCE = bytes((0x7B, 0xB2, 0x8E, 0x43, 0x36, 0xE4, 0xA2, 0x39, 0x78, 0x49, 0x33, 0x68, 0x33))
DMR_SILENCE = bytes((0xB9, 0xE8, 0x81, 0x52, 0x61, 0x73, 0x00, 0x2A, 0x6B))


# --- Fehlerschutz -------------------------------------------------------------

def test_golay_entspricht_upstream_tabellen() -> None:
    # ENCODING_TABLE_24128 / ENCODING_TABLE_23127 (dort um 1 Bit nach links) aus Golay24128.cpp
    assert fec.golay24_encode(0x001) == 0x0018EB
    assert fec.golay24_encode(0x800) == 0x800C75
    assert fec.golay23_encode(0x001) == 0x0018EA >> 1
    assert fec.golay23_encode(0x002) == 0x00293E >> 1


def test_golay_korrigiert_drei_bitfehler() -> None:
    rng = random.Random(7)
    for _ in range(200):
        data = rng.randrange(4096)
        code = fec.golay24_encode(data)
        for bit in rng.sample(range(1, 24), 3):
            code ^= 1 << bit
        assert fec.golay24_decode(code) == data


def test_prng_entspricht_upstream_tabelle() -> None:
    # PRNG_TABLE[0..1] aus ModeConv.cpp, dort >> 1 verwendet
    assert p.dmr_prng(0) == 0x42CC47 >> 1
    assert p.dmr_prng(1) == 0x19D6FE >> 1


def test_crc_ccitt_haengt_an_und_prueft() -> None:
    data = fec.add_crc_ccitt16(b"\x41\x22\x02\x00")
    assert fec.check_crc_ccitt16(data)
    assert not fec.check_crc_ccitt16(data[:-1] + bytes((data[-1] ^ 1,)))


# --- Sprache ------------------------------------------------------------------

def test_dn_stille_wird_zur_dmr_stille() -> None:
    assert p.ambe49_to_dmr(*p.vch_to_ambe49(YSF_SILENCE)) == DMR_SILENCE
    assert p.ambe49_to_vch(*p.dmr_to_ambe49(DMR_SILENCE)) == YSF_SILENCE


def test_mehrheitsentscheid_korrigiert_einzelne_bitfehler_im_vch() -> None:
    vch = bytearray(YSF_SILENCE)
    vch[0] ^= 0x80  # verschachteltes Bit 0 = erstes Bit des ersten Tripels
    assert p.ambe49_to_dmr(*p.vch_to_ambe49(bytes(vch))) == DMR_SILENCE


def _codewords(seed: int) -> tuple[bytes, ...]:
    rng = random.Random(seed)
    return tuple(p.ambe49_to_dmr(rng.randrange(4096), rng.randrange(4096), rng.randrange(1 << 25))
                 for _ in range(5))


def test_dn_rahmen_hin_und_zurueck() -> None:
    words = _codewords(1)
    frame = p.build_dn_frame(p.Fich(fi=p.FI_COMMUNICATIONS, fn=1, ft=6), words)
    assert len(frame) == p.FRAME_LENGTH and frame[:5] == p.SYNC_BYTES
    assert p.extract_dn_voice(frame) == words


# --- FICH ---------------------------------------------------------------------

def test_fich_hin_und_zurueck_auch_mit_bitfehlern() -> None:
    rng = random.Random(3)
    for _ in range(40):
        fich = p.Fich(fi=rng.randrange(4), cm=rng.randrange(4), bn=rng.randrange(4),
                      bt=rng.randrange(4), fn=rng.randrange(8), ft=rng.randrange(8),
                      dt=rng.randrange(4), mr=rng.randrange(4))
        body = bytearray(p.encode_fich(fich))
        for bit in rng.sample(range(200), 3):
            body[bit >> 3] ^= 0x80 >> (bit & 7)
        assert p.decode_fich(p.SYNC_BYTES + bytes(body) + bytes(90)) == fich


def test_fich_unlesbar_ergibt_none() -> None:
    assert p.decode_fich(p.SYNC_BYTES + bytes(115)) is None  # Nullen: CRC passt nicht
    assert p.decode_fich(b"\x00" * 10) is None


# --- Pakete -------------------------------------------------------------------

def test_poll_und_unlink_wie_ysfgateway() -> None:
    assert p.build_poll("dk7ee") == b"YSFPDK7EE     "
    assert p.build_unlink("DK7EE") == b"YSFUDK7EE     "
    assert len(p.build_poll("DK7EE")) == 14
    with pytest.raises(p.YsfProtocolError):
        p.build_poll("VIEL-ZU-LANG1")


def test_datenpaket_hin_und_zurueck() -> None:
    frame = p.build_dn_frame(p.Fich(fi=p.FI_HEADER), _codewords(2))
    raw = p.build_data("DB0ABC", "DL1XYZ", "ALL", 5, True, frame)
    assert len(raw) == p.DATA_PACKET_LENGTH
    packet = p.parse_data(raw)
    assert (packet.gateway, packet.source, packet.destination) == ("DB0ABC", "DL1XYZ", "ALL")
    assert packet.counter == 5 and packet.end_of_transmission and packet.frame == frame
    with pytest.raises(p.YsfProtocolError):
        p.parse_data(b"YSFP" + bytes(10))


# --- Konfiguration --------------------------------------------------------------

def test_vorlage_ist_vorhanden_und_unvollstaendig(tmp_path: Path) -> None:
    example = json.loads((ROOT / "config" / "ysf.example.json").read_text(encoding="utf-8"))
    assert example["port"] == 42000
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "ysf.local.json").write_text(json.dumps(example), encoding="utf-8")
    with pytest.raises(YsfConfigError, match="Rufzeichen"):
        load_ysf_config(tmp_path)


def test_konfiguration_fehlt_und_wird_geladen(tmp_path: Path) -> None:
    with pytest.raises(YsfConfigError, match="ysf.local.json fehlt"):
        load_ysf_config(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "ysf.local.json").write_text(
        json.dumps({"callsign": "dk7ee", "host": "ysf.example.org", "reflector_name": "Test"}),
        encoding="utf-8")
    config = load_ysf_config(tmp_path)
    assert config.callsign == "DK7EE" and config.port == 42000 and config.display_name == "Test"


def test_konfiguration_lehnt_platzhalter_ab() -> None:
    with pytest.raises(YsfConfigError, match="Reflektors"):
        YsfConfig(callsign="DK7EE", host="REFLEKTOR-ADRESSE").validate()


def test_ysf_local_ist_gitignored() -> None:
    assert "*.local.json" in (ROOT / ".gitignore").read_text(encoding="utf-8")


# --- Empfang (ohne Netz) ----------------------------------------------------------

class FakeDecoder:
    def __init__(self, fail_every: int = 0) -> None:
        self.words: list[bytes] = []
        self.fail_every = fail_every
        self.closed = False

    def decode(self, codeword: bytes) -> PcmFrame:
        self.words.append(codeword)
        if self.fail_every and len(self.words) % self.fail_every == 0:
            raise VocoderDecodeError("x")
        return PcmFrame((7,) * 160, 0)

    def close(self) -> None:
        self.closed = True


class FakeOutput:
    def __init__(self) -> None:
        self.samples: list[int] = []
        self.started = self.closed = False

    def start(self) -> None:
        self.started = True

    def write(self, samples) -> None:
        self.samples.extend(samples)

    def close(self) -> None:
        self.closed = True


class FakeClient:
    def __init__(self, config, on_event) -> None:
        self.on_event = on_event
        self.closed = False

    def connect(self) -> Linked:
        return Linked("h", 42000)

    def close(self) -> None:
        self.closed = True


def _packet(fi: int, *, dt: int = p.DT_VD_MODE2, source: str = "DL1XYZ", eot: bool = False,
            words: tuple[bytes, ...] | None = None) -> DataReceived:
    frame = p.build_dn_frame(p.Fich(fi=fi, dt=dt), words or _codewords(9))
    return DataReceived(p.parse_data(p.build_data("DB0ABC", source, "ALL", 0, eot, frame)))


def _receiver(decoder=None, clock=None):
    said: list[str] = []
    decoder = decoder or FakeDecoder()
    output = FakeOutput()
    receiver = YsfReceiver(YsfConfig(callsign="DK7EE", host="h", reflector_name="Test"),
                           decoder=decoder, output=output, say=said.append,
                           client_factory=FakeClient, clock=clock or time.monotonic)
    return receiver, decoder, output, said


def test_durchgang_wird_angesagt_und_abgespielt() -> None:
    receiver, decoder, output, said = _receiver()
    words = _codewords(4)
    receiver.handle(_packet(p.FI_HEADER))
    receiver.handle(_packet(p.FI_COMMUNICATIONS, words=words))
    receiver.handle(_packet(p.FI_COMMUNICATIONS, words=words))
    receiver.handle(_packet(p.FI_TERMINATOR, eot=True))
    assert said[0] == "DL1XYZ spricht (DG-ID 0, über DB0ABC)."
    assert said[-1].startswith("DL1XYZ fertig nach ")
    assert decoder.words == list(words) * 2
    assert len(output.samples) == 2 * 5 * 160
    assert receiver.stats.talker_starts == 1 and receiver.stats.voice_frames == 2
    assert receiver.talker is None


def test_vw_wird_einmal_angesagt_und_nicht_dekodiert() -> None:
    receiver, decoder, output, said = _receiver()
    for _ in range(3):
        receiver.handle(_packet(p.FI_COMMUNICATIONS, dt=p.DT_VOICE_FR_MODE))
    assert said == ["DL1XYZ spricht (DG-ID 0, über DB0ABC).",
                    "DL1XYZ sendet im Modus VW – das kann CarenDMR noch nicht abspielen."]
    assert decoder.words == [] and output.samples == []
    assert receiver.stats.unsupported_frames == 3


def test_neuer_sprecher_beendet_den_alten() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_packet(p.FI_COMMUNICATIONS, source="DL1AAA"))
    receiver.handle(_packet(p.FI_COMMUNICATIONS, source="DL2BBB"))
    assert said[0] == "DL1AAA spricht (DG-ID 0, über DB0ABC)."
    assert said[1].startswith("DL1AAA fertig nach ")
    assert said[2] == "DL2BBB spricht (DG-ID 0, über DB0ABC)."


def test_ohne_endekennung_endet_der_durchgang_nach_zeit() -> None:
    now = [100.0]
    receiver, _, _, said = _receiver(clock=lambda: now[0])
    receiver.handle(_packet(p.FI_COMMUNICATIONS))
    now[0] += 2.0
    receiver.process(0.0)
    assert said[-1] == "DL1XYZ fertig nach 0,0 Sekunden."


def test_dekodierfehler_wird_mit_stille_ueberbrueckt() -> None:
    receiver, _, output, _ = _receiver(decoder=FakeDecoder(fail_every=5))
    receiver.handle(_packet(p.FI_COMMUNICATIONS))
    assert receiver.stats.decode_errors == 1 and receiver.stats.concealed_blocks == 1
    assert len(output.samples) == 5 * 160


def test_kaputter_fich_waehrend_dn_wird_ueberbrueckt() -> None:
    receiver, _, output, _ = _receiver()
    receiver.handle(_packet(p.FI_COMMUNICATIONS))
    broken = DataReceived(p.parse_data(p.build_data("DB0ABC", "DL1XYZ", "ALL", 1, False,
                                                    p.SYNC_BYTES + bytes(115))))
    receiver.handle(broken)
    assert receiver.stats.fich_errors == 1
    assert receiver.stats.concealed_blocks == 5
    assert len(output.samples) == 10 * 160


def test_verbindungsende_wird_gemeldet_und_close_raeumt_auf() -> None:
    receiver, decoder, output, said = _receiver()
    receiver.handle(Disconnected("weg"))
    assert receiver.disconnected.is_set() and said[-1] == "Verbindung beendet: weg"
    receiver.close()
    assert decoder.closed and output.closed


# --- Client gegen einen nachgebauten Reflektor auf 127.0.0.1 -------------------

class FakeReflector(threading.Thread):
    def __init__(self, *, answer: bool = True) -> None:
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.answer = answer
        self.received: list[bytes] = []
        self.client: tuple | None = None
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.is_set():
            try:
                data, address = self.sock.recvfrom(200)
            except OSError:
                continue
            self.received.append(data)
            self.client = address
            if self.answer and data[:4] == b"YSFP":
                self.sock.sendto(b"YSFPREFLECTOR ", address)

    def send(self, data: bytes) -> None:
        assert self.client is not None
        self.sock.sendto(data, self.client)

    def close(self) -> None:
        self.stop.set()
        self.join(timeout=2)
        self.sock.close()


def test_client_meldet_an_empfaengt_und_meldet_ab() -> None:
    reflector = FakeReflector()
    reflector.start()
    events: list[object] = []
    client = YsfReflectorClient(
        YsfConfig(callsign="DK7EE", host="127.0.0.1", port=reflector.port, timeout_seconds=3.0),
        events.append)
    try:
        linked = client.connect()
        assert isinstance(linked, Linked)
        frame = p.build_dn_frame(p.Fich(fi=p.FI_COMMUNICATIONS), _codewords(5))
        reflector.send(p.build_data("DB0ABC", "DL1XYZ", "ALL", 1, False, frame))
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not any(isinstance(e, DataReceived) for e in events):
            time.sleep(0.02)
        data = [e for e in events if isinstance(e, DataReceived)]
        assert data and data[0].packet.source == "DL1XYZ"
    finally:
        client.close()
        time.sleep(0.2)
        reflector.close()
    assert reflector.received[0] == b"YSFPDK7EE     "
    assert reflector.received[-3:] == [b"YSFUDK7EE     "] * 3
    assert not any(r[:4] == b"YSFD" for r in reflector.received)  # sendet keine Sprache


def test_client_ohne_antwort_meldet_fehler() -> None:
    from carendmr.ysf.client import YsfConnectionError

    reflector = FakeReflector(answer=False)
    reflector.start()
    client = YsfReflectorClient(
        YsfConfig(callsign="DK7EE", host="127.0.0.1", port=reflector.port, timeout_seconds=1.0),
        lambda event: None)
    try:
        with pytest.raises(YsfConnectionError, match="nicht geantwortet"):
            client.connect()
    finally:
        reflector.close()


# --- Start über main.py -----------------------------------------------------------

def test_ysf_listen_ist_im_hauptprogramm_und_nicht_kombinierbar(capsys) -> None:
    from carendmr.app import run

    source = (ROOT / "carendmr" / "app.py").read_text(encoding="utf-8")
    assert '"--ysf-listen"' in source and "run_ysf_listen" in source
    assert run(["--ysf-listen", "--tg", "5"]) == 2
    assert "--ysf-listen kann nicht" in capsys.readouterr().err


def test_ysf_listen_ohne_konfiguration(tmp_path: Path, capsys) -> None:
    from carendmr.ysf.listen import run_ysf_listen

    assert run_ysf_listen(tmp_path) == 2
    assert "ysf.local.json fehlt" in capsys.readouterr().out


def test_ysf_ist_qt_frei() -> None:
    for path in (ROOT / "carendmr" / "ysf").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "PySide" not in text and "PyQt" not in text, path.name
