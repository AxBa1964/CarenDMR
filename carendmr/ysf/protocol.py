"""YSF-Netzprotokoll (Reflektor, UDP) und Sprachrahmen im DN-Modus.

In Python neu umgesetzt nach G4KLX YSFClients (``YSFNetwork.cpp``,
``YSFFICH.cpp``, ``YSFDefines.h``) und MMDVM_CM ``YSF2DMR/ModeConv.cpp``
(Naylor G4KLX, Weyland HB9FRV, Uribe CA6JAU; alle GPLv2+).

Pakete (alle UDP, Vorgabe-Port 42000):

- ``YSFP`` + Rufzeichen (10 Zeichen) – Anmeldung/Abfrage alle 5 s; der Reflektor
  antwortet ebenfalls mit ``YSFP``.
- ``YSFU`` + Rufzeichen – Abmeldung.
- ``YSFD`` – 155 Byte: Gateway (10), Absender (10), Ziel (10), Zähler-Byte
  (Bit 0 = Ende der Sendung), YSF-Rahmen (120 Byte).

DN-Modus (V/D-Modus 2): jeder Sprachrahmen trägt 5 × 49 Bit AMBE+2 (2450 bit/s).
Sie werden hier in das 72-Bit-AMBE-Format von DMR umgesetzt, damit derselbe
MD380-Decoder wie bei BrandMeister verwendet werden kann.
"""
from __future__ import annotations

from dataclasses import dataclass

from .fec import (
    add_crc_ccitt16,
    check_crc_ccitt16,
    convolution_encode,
    golay23_encode,
    golay24_decode,
    golay24_encode,
    read_bit,
    viterbi_decode,
    write_bit,
)

DEFAULT_PORT = 42000
CALLSIGN_LENGTH = 10
POLL_PACKET_LENGTH = 14
DATA_PACKET_LENGTH = 155
FRAME_OFFSET = 35
FRAME_LENGTH = 120
SYNC_BYTES = bytes((0xD4, 0x71, 0xC9, 0x63, 0x4D))
SYNC_LENGTH = 5
FICH_LENGTH = 25
POLL_INTERVAL_SECONDS = 5.0  # wie YSFGateway (m_pollTimer 5 s)

FI_HEADER = 0
FI_COMMUNICATIONS = 1
FI_TERMINATOR = 2
FI_TEST = 3

DT_VD_MODE1 = 0
DT_DATA_FR_MODE = 1
DT_VD_MODE2 = 2
DT_VOICE_FR_MODE = 3

DATA_TYPE_NAMES = {
    DT_VD_MODE1: "V/D-Modus 1",
    DT_DATA_FR_MODE: "Daten",
    DT_VD_MODE2: "DN",
    DT_VOICE_FR_MODE: "VW",
}

VOICE_BLOCKS_PER_FRAME = 5
AMBE_DMR_BYTES = 9


class YsfProtocolError(ValueError):
    """Ein Paket ist kein gültiges YSF-Paket."""


def _callsign_field(callsign: str) -> bytes:
    text = callsign.strip().upper()
    if not text or len(text) > CALLSIGN_LENGTH:
        raise YsfProtocolError("Das Rufzeichen muss 1 bis 10 Zeichen haben.")
    raw = text.encode("ascii", errors="strict")
    return raw.ljust(CALLSIGN_LENGTH, b" ")


def build_poll(callsign: str) -> bytes:
    return b"YSFP" + _callsign_field(callsign)


def build_unlink(callsign: str) -> bytes:
    return b"YSFU" + _callsign_field(callsign)


OPTIONS_PACKET_LENGTH = 50
OPTIONS_LENGTH = OPTIONS_PACKET_LENGTH - 4 - CALLSIGN_LENGTH   # 36 Zeichen


def build_options(callsign: str, options: str) -> bytes:
    """``YSFO`` + Rufzeichen + Optionen (36 Zeichen, Leerzeichen aufgefüllt).

    Wie ``CYSFNetwork::setOptions`` (YSFGateway): Multi-Stream-Reflektoren
    (pYSFReflector, z. B. YSF 26200) lesen daraus die DG-IDs – erste = Heimat-DG-ID,
    weitere = Mithör-Liste, z. B. ``"63;37"``. Wird nach jedem ``YSFP`` gesendet.
    """
    text = str(options or "").strip()
    if len(text) > OPTIONS_LENGTH:
        raise ValueError(f"Die Optionen dürfen höchstens {OPTIONS_LENGTH} Zeichen haben.")
    raw = text.encode("ascii").ljust(OPTIONS_LENGTH, b" ")
    return b"YSFO" + _callsign_field(callsign) + raw


def _text(raw: bytes) -> str:
    return raw.decode("ascii", errors="replace").strip(" \x00")


@dataclass(frozen=True)
class YsfDataPacket:
    gateway: str
    source: str
    destination: str
    counter: int
    end_of_transmission: bool
    frame: bytes  # 120 Byte

    @property
    def talker(self) -> str:
        """Rufzeichen des Sprechers (Absender, sonst Gateway)."""
        return self.source or self.gateway


def parse_data(packet: bytes) -> YsfDataPacket:
    if len(packet) < DATA_PACKET_LENGTH or packet[:4] != b"YSFD":
        raise YsfProtocolError("Kein YSF-Datenpaket (YSFD, 155 Byte).")
    flags = packet[34]
    return YsfDataPacket(
        gateway=_text(packet[4:14]),
        source=_text(packet[14:24]),
        destination=_text(packet[24:34]),
        counter=flags >> 1,
        end_of_transmission=bool(flags & 0x01),
        frame=bytes(packet[FRAME_OFFSET:FRAME_OFFSET + FRAME_LENGTH]),
    )


def build_data(gateway: str, source: str, destination: str, counter: int,
               end_of_transmission: bool, frame: bytes) -> bytes:
    """Baut ein YSFD-Paket (für Tests und den späteren Sendeweg)."""
    if len(frame) != FRAME_LENGTH:
        raise YsfProtocolError("Ein YSF-Rahmen hat 120 Byte.")
    flags = ((counter & 0x7F) << 1) | (1 if end_of_transmission else 0)
    return (b"YSFD" + _callsign_field(gateway) + _callsign_field(source)
            + _callsign_field(destination) + bytes((flags,)) + bytes(frame))


# --- FICH (Rahmenkopf) -------------------------------------------------------

_FICH_INTERLEAVE = tuple(row * 2 + col * 40 for row in range(20) for col in range(5))


@dataclass(frozen=True)
class Fich:
    fi: int  # Rahmenart: Kopf, Sprache, Ende, Test
    cm: int = 0
    bn: int = 0
    bt: int = 0
    fn: int = 0  # Rahmennummer
    ft: int = 0  # letzte Rahmennummer
    dt: int = DT_VD_MODE2  # Datentyp: V/D 1, Daten, DN (V/D 2), VW
    mr: int = 0
    dgid: int = 0  # DG-ID (``CYSFFICH::setDGId``: Byte 3, untere 7 Bit; 0.2.1.291)

    def to_bytes(self) -> bytes:
        raw = bytearray(4)
        raw[0] = ((self.fi & 3) << 6) | ((self.cm & 3) << 2) | (self.bn & 3)
        raw[1] = ((self.bt & 3) << 6) | ((self.fn & 7) << 3) | (self.ft & 7)
        raw[2] = ((self.mr & 7) << 3) | (self.dt & 3)
        raw[3] = self.dgid & 0x7F
        return bytes(raw)


def decode_fich(frame: bytes) -> Fich | None:
    """Dekodiert den FICH eines 120-Byte-Rahmens; ``None`` bei CRC-Fehler."""
    if len(frame) < SYNC_LENGTH + FICH_LENGTH:
        return None
    body = frame[SYNC_LENGTH:SYNC_LENGTH + FICH_LENGTH]
    pairs = [(read_bit(body, n), read_bit(body, n + 1)) for n in _FICH_INTERLEAVE]
    bits = viterbi_decode(pairs, 96)
    words = []
    for block in range(4):
        value = 0
        for bit in bits[block * 24:(block + 1) * 24]:
            value = (value << 1) | bit
        words.append(golay24_decode(value))
    b0, b1, b2, b3 = words
    raw = bytes((
        (b0 >> 4) & 0xFF, ((b0 << 4) & 0xF0) | ((b1 >> 8) & 0x0F), b1 & 0xFF,
        (b2 >> 4) & 0xFF, ((b2 << 4) & 0xF0) | ((b3 >> 8) & 0x0F), b3 & 0xFF,
    ))
    if not check_crc_ccitt16(raw):
        return None
    return Fich(
        fi=(raw[0] >> 6) & 3, cm=(raw[0] >> 2) & 3, bn=raw[0] & 3,
        bt=(raw[1] >> 6) & 3, fn=(raw[1] >> 3) & 7, ft=raw[1] & 7,
        dt=raw[2] & 3, mr=(raw[2] >> 3) & 7, dgid=raw[3] & 0x7F,
    )


def encode_fich(fich: Fich) -> bytes:
    """FICH -> 25 Byte (für Tests und den späteren Sendeweg)."""
    raw = add_crc_ccitt16(fich.to_bytes())
    words = (
        ((raw[0] << 4) & 0xFF0) | (raw[1] >> 4),
        ((raw[1] << 8) & 0xF00) | raw[2],
        ((raw[3] << 4) & 0xFF0) | (raw[4] >> 4),
        ((raw[4] << 8) & 0xF00) | raw[5],
    )
    bits: list[int] = []
    for word in words:
        code = golay24_encode(word)
        bits.extend((code >> (23 - i)) & 1 for i in range(24))
    bits.extend((0, 0, 0, 0))
    coded = convolution_encode(bits)
    out = bytearray(FICH_LENGTH)
    for i, n in enumerate(_FICH_INTERLEAVE):
        write_bit(out, n, coded[2 * i])
        write_bit(out, n + 1, coded[2 * i + 1])
    return bytes(out)


# --- Sprache: DN (V/D-Modus 2) <-> DMR-AMBE ----------------------------------

_VCH_INTERLEAVE = tuple((i % 26) * 4 + i // 26 for i in range(104))
_WHITENING = bytes((0x93, 0xD7, 0x51, 0x21, 0x9C, 0x2F, 0x6C, 0xD0, 0xEF, 0x0F, 0xF8, 0x3D, 0xF1))
_DMR_A_TABLE = (0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44,
                48, 52, 56, 60, 64, 68, 1, 5, 9, 13, 17, 21)
_DMR_B_TABLE = (25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69,
                2, 6, 10, 14, 18, 22, 26, 30, 34, 38, 42)
_DMR_C_TABLE = (46, 50, 54, 58, 62, 66, 70, 3, 7, 11, 15, 19, 23,
                27, 31, 35, 39, 43, 47, 51, 55, 59, 63, 67, 71)
_PAYLOAD_OFFSET_BITS = (SYNC_LENGTH + FICH_LENGTH) * 8
_VCH_START_BITS = 40   # DCH(0) zuerst
_SUBFRAME_BITS = 144   # 40 Bit DCH + 104 Bit VCH


def dmr_prng(a_data: int) -> int:
    """23-Bit-Verwürfelung des B-Worts (AMBE+2, aus den 12 A-Datenbits)."""
    value = 16 * (a_data & 0xFFF)
    result = 0
    for _ in range(23):
        value = (173 * value + 13849) % 65536
        result = (result << 1) | (value >> 15)
    return result


def ambe49_to_dmr(a: int, b: int, c: int) -> bytes:
    """49 AMBE+2-Bits (12/12/25) -> 9 Byte DMR-AMBE mit FEC (``putAMBE2DMR``)."""
    code_a = golay24_encode(a)
    code_b = golay23_encode(b) ^ dmr_prng(a)
    out = bytearray(AMBE_DMR_BYTES)
    for i, pos in enumerate(_DMR_A_TABLE):
        write_bit(out, pos, (code_a >> (23 - i)) & 1)
    for i, pos in enumerate(_DMR_B_TABLE):
        write_bit(out, pos, (code_b >> (22 - i)) & 1)
    for i, pos in enumerate(_DMR_C_TABLE):
        write_bit(out, pos, (c >> (24 - i)) & 1)
    return bytes(out)


def dmr_to_ambe49(codeword: bytes) -> tuple[int, int, int]:
    """9 Byte DMR-AMBE -> 49 Bits (12/12/25), mit Golay-Korrektur."""
    if len(codeword) != AMBE_DMR_BYTES:
        raise YsfProtocolError("Ein DMR-AMBE-Codewort hat 9 Byte.")
    code_a = 0
    for pos in _DMR_A_TABLE:
        code_a = (code_a << 1) | read_bit(codeword, pos)
    code_b = 0
    for pos in _DMR_B_TABLE:
        code_b = (code_b << 1) | read_bit(codeword, pos)
    c = 0
    for pos in _DMR_C_TABLE:
        c = (c << 1) | read_bit(codeword, pos)
    from .fec import golay23_decode
    a = golay24_decode(code_a)
    b = golay23_decode(code_b ^ dmr_prng(a))
    return a, b, c


def vch_to_ambe49(vch_interleaved: bytes) -> tuple[int, int, int]:
    """13 Byte VCH (verschachtelt, verwürfelt) -> 49 Bits; Mehrheitsentscheid je 3 Bits."""
    vch = bytearray(13)
    for i, n in enumerate(_VCH_INTERLEAVE):
        write_bit(vch, i, read_bit(vch_interleaved, n))
    for i in range(13):
        vch[i] ^= _WHITENING[i]

    def triple(index: int) -> int:
        return 1 if (read_bit(vch, 3 * index) + read_bit(vch, 3 * index + 1)
                     + read_bit(vch, 3 * index + 2)) >= 2 else 0

    a = b = c = 0
    for i in range(12):
        a = (a << 1) | triple(i)
    for i in range(12):
        b = (b << 1) | triple(i + 12)
    for i in range(3):
        c = (c << 1) | triple(i + 24)
    for i in range(22):
        c = (c << 1) | read_bit(vch, 81 + i)
    return a, b, c


def ambe49_to_vch(a: int, b: int, c: int) -> bytes:
    """49 Bits -> 13 Byte VCH (``putAMBE2YSF``)."""
    vch = bytearray(13)
    for i in range(12):
        for k in range(3):
            write_bit(vch, 3 * i + k, (a >> (11 - i)) & 1)
            write_bit(vch, 3 * (i + 12) + k, (b >> (11 - i)) & 1)
    for i in range(3):
        for k in range(3):
            write_bit(vch, 3 * (i + 24) + k, (c >> (24 - i)) & 1)
    for i in range(22):
        write_bit(vch, 81 + i, (c >> (21 - i)) & 1)
    for i in range(13):
        vch[i] ^= _WHITENING[i]
    out = bytearray(13)
    for i, n in enumerate(_VCH_INTERLEAVE):
        write_bit(out, n, read_bit(vch, i))
    return bytes(out)


def _vch_offset(block: int) -> int:
    return _PAYLOAD_OFFSET_BITS + _VCH_START_BITS + block * _SUBFRAME_BITS


def extract_dn_voice(frame: bytes) -> tuple[bytes, ...]:
    """Ein DN-Sprachrahmen -> 5 DMR-AMBE-Codewörter (je 9 Byte, je 20 ms)."""
    if len(frame) != FRAME_LENGTH:
        raise YsfProtocolError("Ein YSF-Rahmen hat 120 Byte.")
    words = []
    for block in range(VOICE_BLOCKS_PER_FRAME):
        offset = _vch_offset(block)
        vch = bytearray(13)
        for i in range(104):
            write_bit(vch, i, read_bit(frame, offset + i))
        words.append(ambe49_to_dmr(*vch_to_ambe49(bytes(vch))))
    return tuple(words)


def build_dn_frame(fich: Fich, ambe_dmr: tuple[bytes, ...]) -> bytes:
    """Baut einen DN-Rahmen aus 5 DMR-Codewörtern (Tests, späterer Sendeweg).

    Die Datenkanäle (DCH) bleiben leer.
    """
    if len(ambe_dmr) != VOICE_BLOCKS_PER_FRAME:
        raise YsfProtocolError("Ein DN-Rahmen trägt genau 5 Sprachblöcke.")
    frame = bytearray(SYNC_BYTES + encode_fich(fich) + bytes(90))
    for block, codeword in enumerate(ambe_dmr):
        vch = ambe49_to_vch(*dmr_to_ambe49(codeword))
        offset = _vch_offset(block)
        for i in range(104):
            write_bit(frame, offset + i, read_bit(vch, i))
    return bytes(frame)


# --- Datenkanäle zum Senden (``CYSFPayload``, MMDVM_CM DMR2YSF) -----------------

_DATA_WHITENING = bytes((0x93, 0xD7, 0x51, 0x21, 0x9C, 0x2F, 0x6C, 0xD0, 0xEF, 0x0F,
                         0xF8, 0x3D, 0xF1, 0x73, 0x20, 0x94, 0xED, 0x1E, 0x7C, 0xD8))
_INTERLEAVE_5_20 = tuple(row * 2 + col * 40 for row in range(20) for col in range(5))
_INTERLEAVE_9_20 = tuple(row * 2 + col * 40 for row in range(20) for col in range(9))
_PAYLOAD_START = SYNC_LENGTH + FICH_LENGTH   # 30 Byte


def _coded_block(data: bytes, n_bits: int, interleave: tuple[int, ...], out_len: int) -> bytes:
    bits = [read_bit(data, i) for i in range(n_bits)]
    coded = convolution_encode(bits)
    out = bytearray(out_len)
    for i, n in enumerate(interleave):
        write_bit(out, n, coded[2 * i])
        write_bit(out, n + 1, coded[2 * i + 1])
    return bytes(out)


def write_vd2_data(frame: bytearray, data10: bytes) -> None:
    """10 Byte DCH-Daten in einen DN-Rahmen (``writeVDMode2Data``): je Teilrahmen 5 Byte."""
    if len(data10) != 10:
        raise YsfProtocolError("DN-Datenkanal: genau 10 Byte.")
    raw = bytes(b ^ w for b, w in zip(data10, _DATA_WHITENING[:10]))
    raw = add_crc_ccitt16(raw) + b"\x00"
    block = _coded_block(raw, 100, _INTERLEAVE_5_20, 25)
    for i in range(5):
        start = _PAYLOAD_START + i * 18
        frame[start:start + 5] = block[i * 5:(i + 1) * 5]


def write_header_data(frame: bytearray, csd1: bytes, csd2: bytes) -> None:
    """CSD1/CSD2 (je 20 Byte) in Kopf- und Ende-Rahmen (``writeHeader``)."""
    for half, csd in ((0, csd1), (9, csd2)):
        if len(csd) != 20:
            raise YsfProtocolError("CSD: genau 20 Byte.")
        raw = bytes(b ^ w for b, w in zip(csd, _DATA_WHITENING))
        raw = add_crc_ccitt16(raw) + b"\x00"
        block = _coded_block(raw, 180, _INTERLEAVE_9_20, 45)
        for i in range(5):
            start = _PAYLOAD_START + i * 18 + half
            frame[start:start + 9] = block[i * 9:(i + 1) * 9]


def _read_csd(frame: bytes, half: int) -> bytes | None:
    """20 Byte Daten aus den 9-Byte-Hälften der Teilrahmen (Kopf: 0 und 9; V/D 1: 0)."""
    block = bytearray(45)
    for i in range(5):
        start = _PAYLOAD_START + i * 18 + half
        block[i * 9:(i + 1) * 9] = frame[start:start + 9]
    pairs = [(read_bit(block, n), read_bit(block, n + 1)) for n in _INTERLEAVE_9_20]
    bits = viterbi_decode(pairs, 176)
    raw = bytearray(23)
    for i, bit in enumerate(bits[:176]):
        write_bit(raw, i, bit)
    if not check_crc_ccitt16(bytes(raw[:22])):
        return None
    return bytes(b ^ w for b, w in zip(raw[:20], _DATA_WHITENING))


def read_header_data(frame: bytes) -> tuple[bytes, bytes] | None:
    """Gegenstück zu ``write_header_data`` (Tests, Anzeige); None bei CRC-Fehler."""
    csd1, csd2 = _read_csd(frame, 0), _read_csd(frame, 9)
    if csd1 is None or csd2 is None:
        return None
    return csd1, csd2


# --- V/D-Modus 1 (0.2.1.296, wie MMDVMHost ``processVDMode1Data/Audio``) --------------
# Je Teilrahmen (18 Byte): 9 Byte Datenkanal, dann 9 Byte Sprache im DMR-AMBE-Format
# (MMDVMHost prüft sie mit ``regenerateYSFDN`` = DMR-Tabellen A/B/C) – ohne Umrechnung
# in den Decoder. Datenkanal codiert wie CSD1 im Kopf (20 Byte, CRC, Faltung 9×20).

def extract_vd1_voice(frame: bytes) -> tuple[bytes, ...]:
    """Ein Sprachrahmen im V/D-Modus 1 → 5 DMR-AMBE-Codewörter (je 9 Byte, je 20 ms)."""
    if len(frame) != FRAME_LENGTH:
        raise YsfProtocolError("Ein YSF-Rahmen hat 120 Byte.")
    return tuple(bytes(frame[_PAYLOAD_START + i * 18 + 9:_PAYLOAD_START + i * 18 + 18])
                 for i in range(VOICE_BLOCKS_PER_FRAME))


def read_vd1_data(frame: bytes) -> bytes | None:
    """20 Byte Datenkanal eines V/D-1-Rahmens (FN 0: Ziel + Absender); None bei CRC-Fehler."""
    return _read_csd(frame, 0)


def build_vd1_frame(fich: Fich, ambe_dmr: tuple[bytes, ...], data20: bytes | None = None) -> bytes:
    """V/D-1-Rahmen aus 5 DMR-Codewörtern (Tests); ``data20`` optional in den Datenkanal."""
    if len(ambe_dmr) != VOICE_BLOCKS_PER_FRAME or any(len(w) != 9 for w in ambe_dmr):
        raise YsfProtocolError("Ein V/D-1-Rahmen trägt genau 5 Sprachblöcke zu 9 Byte.")
    frame = bytearray(SYNC_BYTES + encode_fich(fich) + bytes(90))
    if data20 is not None:
        if len(data20) != 20:
            raise YsfProtocolError("V/D-1-Datenkanal: genau 20 Byte.")
        raw = add_crc_ccitt16(bytes(b ^ w for b, w in zip(data20, _DATA_WHITENING))) + b"\x00"
        block = _coded_block(raw, 180, _INTERLEAVE_9_20, 45)
        for i in range(5):
            start = _PAYLOAD_START + i * 18
            frame[start:start + 9] = block[i * 9:(i + 1) * 9]
    for i, word in enumerate(ambe_dmr):
        start = _PAYLOAD_START + i * 18 + 9
        frame[start:start + 9] = word
    return bytes(frame)


def read_vd2_data(frame: bytes) -> bytes | None:
    """Gegenstück zu ``write_vd2_data``; None bei CRC-Fehler."""
    block = bytearray(25)
    for i in range(5):
        start = _PAYLOAD_START + i * 18
        block[i * 5:(i + 1) * 5] = frame[start:start + 5]
    pairs = [(read_bit(block, n), read_bit(block, n + 1)) for n in _INTERLEAVE_5_20]
    bits = viterbi_decode(pairs, 96)
    raw = bytearray(13)
    for i, bit in enumerate(bits[:96]):
        write_bit(raw, i, bit)
    if not check_crc_ccitt16(bytes(raw[:12])):
        return None
    return bytes(b ^ w for b, w in zip(raw[:10], _DATA_WHITENING))
