"""Fehlerschutz für YSF: Golay(23,12)/(24,12), CRC-CCITT, Faltungscode K=5.

In Python neu umgesetzt nach G4KLX YSFClients (``Golay24128.cpp``, ``CRC.cpp``,
``YSFConvolution.cpp``, GPLv2+). Die Golay-Tabellen werden hier berechnet statt
abgeschrieben; die Tests vergleichen Stichproben mit den Upstream-Werten.
"""
from __future__ import annotations

GOLAY_POLY = 0xC75  # Erzeugerpolynom Golay(23,12)


def golay23_encode(data: int) -> int:
    """12 Datenbits -> 23-Bit-Codewort (Daten oben, 11 Prüfbits unten)."""
    data &= 0xFFF
    return (data << 11) | _golay_syndrome(data << 11)


def golay24_encode(data: int) -> int:
    """12 Datenbits -> 24-Bit-Codewort (Golay(23,12) plus Paritätsbit)."""
    code = golay23_encode(data)
    return (code << 1) | (bin(code).count("1") & 1)


def _golay_syndrome(code23: int) -> int:
    rest = code23 & 0x7FFFFF
    for bit in range(22, 10, -1):
        if rest >> bit & 1:
            rest ^= GOLAY_POLY << (bit - 11)
    return rest & 0x7FF


def _build_decoding_table() -> dict[int, int]:
    """Syndrom -> Fehlermuster für alle Muster mit höchstens 3 Fehlern (perfekter Code)."""
    table = {0: 0}
    for a in range(23):
        table.setdefault(_golay_syndrome(1 << a), 1 << a)
        for b in range(a + 1, 23):
            pattern = (1 << a) | (1 << b)
            table.setdefault(_golay_syndrome(pattern), pattern)
            for c in range(b + 1, 23):
                pattern3 = pattern | (1 << c)
                table.setdefault(_golay_syndrome(pattern3), pattern3)
    return table


_DECODING_TABLE = _build_decoding_table()


def golay23_decode(code23: int) -> int:
    """23-Bit-Codewort -> 12 Datenbits (korrigiert bis zu 3 Bitfehler)."""
    code23 &= 0x7FFFFF
    return ((code23 ^ _DECODING_TABLE[_golay_syndrome(code23)]) >> 11) & 0xFFF


def golay24_decode(code24: int) -> int:
    """24-Bit-Codewort -> 12 Datenbits (Paritätsbit wird wie upstream übergangen)."""
    return golay23_decode(code24 >> 1)


def _build_crc_table() -> tuple[int, ...]:
    table = []
    for value in range(256):
        crc = value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
        table.append(crc & 0xFFFF)
    return tuple(table)


_CRC_TABLE = _build_crc_table()


def crc_ccitt16(data: bytes) -> int:
    """CRC-CCITT (0x1021, Start 0), am Ende invertiert – wie ``CCRC::addCCITT16``."""
    crc = 0
    for byte in data:
        crc = ((crc << 8) & 0xFFFF) ^ _CRC_TABLE[((crc >> 8) ^ byte) & 0xFF]
    return ~crc & 0xFFFF


def add_crc_ccitt16(data: bytes) -> bytes:
    """Hängt die CRC an (höherwertiges Byte zuerst)."""
    crc = crc_ccitt16(data)
    return bytes(data) + bytes(((crc >> 8) & 0xFF, crc & 0xFF))


def check_crc_ccitt16(data: bytes) -> bool:
    if len(data) < 3:
        return False
    return add_crc_ccitt16(data[:-2]) == bytes(data)


# --- Bits lesen/schreiben (höchstwertiges Bit eines Bytes zuerst) ----------

def read_bit(data: bytes | bytearray, index: int) -> int:
    return (data[index >> 3] >> (7 - (index & 7))) & 1


def write_bit(data: bytearray, index: int, value: int) -> None:
    mask = 0x80 >> (index & 7)
    if value:
        data[index >> 3] |= mask
    else:
        data[index >> 3] &= ~mask & 0xFF


# --- Faltungscode Rate 1/2, K=5 (YSF-FICH) ----------------------------------

_BRANCH_TABLE1 = (0, 0, 0, 0, 1, 1, 1, 1)
_BRANCH_TABLE2 = (0, 1, 1, 0, 0, 1, 1, 0)


def convolution_encode(bits: list[int]) -> list[int]:
    """Bitfolge -> doppelt so lange Codefolge (g1 = 1+D3+D4, g2 = 1+D+D2+D4)."""
    d1 = d2 = d3 = d4 = 0
    out: list[int] = []
    for d in bits:
        out.append((d + d3 + d4) & 1)
        out.append((d + d1 + d2 + d4) & 1)
        d4, d3, d2, d1 = d3, d2, d1, d
    return out


def viterbi_decode(pairs: list[tuple[int, int]], n_bits: int) -> list[int]:
    """Hartentscheidender Viterbi-Decoder wie ``CYSFConvolution`` (16 Zustände)."""
    old = [0] * 16
    decisions: list[int] = []
    for s0, s1 in pairs:
        new = [0] * 16
        word = 0
        for i in range(8):
            j = i * 2
            metric = (_BRANCH_TABLE1[i] ^ s0) + (_BRANCH_TABLE2[i] ^ s1)
            m0 = old[i] + metric
            m1 = old[i + 8] + (2 - metric)
            decision0 = 1 if m0 >= m1 else 0
            new[j] = m1 if decision0 else m0
            m0 = old[i] + (2 - metric)
            m1 = old[i + 8] + metric
            decision1 = 1 if m0 >= m1 else 0
            new[j + 1] = m1 if decision1 else m0
            word |= (decision1 << (j + 1)) | (decision0 << j)
        decisions.append(word)
        old = new
    out = [0] * n_bits
    state = 0
    position = len(decisions)
    for index in range(n_bits - 1, -1, -1):
        position -= 1
        bit = (decisions[position] >> (state >> 4)) & 1
        state = (bit << 7) | (state >> 1)
        out[index] = bit
    return out
