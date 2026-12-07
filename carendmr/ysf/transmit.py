"""YSF senden im DN-Modus (Qt-frei, 0.2.1.291).

Ablauf wie MMDVM_CM ``DMR2YSF`` (CA6JAU, GPLv2+), dort für DMR-Sprache aus dem
Netz, hier für das eigene Mikrofon:

- **Kopfrahmen** (FI 0): CSD1 = Ziel „**********“ + eigenes Rufzeichen, CSD2 leer.
- **Sprachrahmen** (FI 1, DN): je 5 AMBE+2-Blöcke = 100 ms; Rahmennummer FN 0–6 (FT 6),
  im Datenkanal reihum Ziel/Absender/Rufzeichen-Daten wie DMR2YSF.
- **Enderahmen** (FI 2) wie der Kopf; im Paket ist das Ende-Bit gesetzt.
- Im Paketkopf stehen Gateway = Absender = eigenes Rufzeichen, Ziel „ALL“.
- DG-ID im FICH: die Heimat-DG-ID aus den Optionen (z. B. 63 bei YSF 26200), sonst 0.

Die Sprache kommt aus demselben MD380-Encoder wie bei DMR (9-Byte-AMBE mit FEC); sie
wird verlustfrei in das YSF-Format umgepackt (``dmr_to_ambe49`` → ``ambe49_to_vch``).
"""
from __future__ import annotations

import time
from typing import Callable, Iterable

from . import protocol as p

SAMPLES_PER_BLOCK = 160
FRAME_TOTAL = 6                       # FT wie DMR2YSF (FICHFrameTotal 6)
FRAME_SECONDS = 0.1                   # 5 × 20 ms
RADIO_ID = b"*****"                   # wie DMR2YSF-Vorgabe (RadioID „*****“)
DESTINATION = "ALL"


def home_dgid(options: str) -> int:
    """Erste DG-ID aus den Optionen (``"63;37"`` → 63), sonst 0."""
    first = str(options or "").replace(",", ";").split(";")[0].strip()
    if first.isdigit() and 0 <= int(first) <= 99:
        return int(first)
    return 0


def _field(text: str) -> bytes:
    return str(text).strip().upper().encode("ascii", errors="replace")[:p.CALLSIGN_LENGTH].ljust(
        p.CALLSIGN_LENGTH, b" ")


class YsfFrameBuilder:
    """Baut die YSFD-Pakete einer Sendung (Kopf, Sprache, Ende) mit fortlaufendem Zähler."""

    def __init__(self, callsign: str, *, dgid: int = 0) -> None:
        self.callsign = str(callsign).strip().upper()
        self.dgid = int(dgid) & 0x7F
        self._count = 0
        self.voice_frames = 0

    def _fich(self, fi: int, fn: int = 0) -> p.Fich:
        return p.Fich(fi=fi, fn=fn, ft=FRAME_TOTAL, dt=p.DT_VD_MODE2, dgid=self.dgid)

    def _csd(self) -> tuple[bytes, bytes]:
        return b"*" * 5 + RADIO_ID + _field(self.callsign), b" " * 20

    def _packet(self, frame: bytes, *, end: bool = False) -> bytes:
        return p.build_data(self.callsign, self.callsign, DESTINATION, self._count, end, frame)

    def header(self) -> bytes:
        self._count = 0
        self.voice_frames = 0
        frame = bytearray(p.SYNC_BYTES + p.encode_fich(self._fich(p.FI_HEADER)) + bytes(90))
        p.write_header_data(frame, *self._csd())
        packet = self._packet(bytes(frame))
        self._count = 1
        return packet

    def voice(self, codewords: tuple[bytes, ...]) -> bytes:
        fn = (self._count - 1) % (FRAME_TOTAL + 1)
        frame = bytearray(p.build_dn_frame(self._fich(p.FI_COMMUNICATIONS, fn), codewords))
        p.write_vd2_data(frame, self._dch(fn))
        packet = self._packet(bytes(frame))
        self._count = (self._count + 1) & 0x7F
        self.voice_frames += 1
        return packet

    def _dch(self, fn: int) -> bytes:
        if fn == 0:
            return b"*" * 5 + RADIO_ID
        if fn == 1:
            return _field(self.callsign)
        if fn == 2:
            return _field(DESTINATION)
        if fn == 5:
            return b" " * 5 + RADIO_ID
        if fn == 6:
            return bytes(10)
        return b" " * 10

    def terminator(self) -> bytes:
        frame = bytearray(p.SYNC_BYTES + p.encode_fich(self._fich(p.FI_TERMINATOR)) + bytes(90))
        p.write_header_data(frame, *self._csd())
        return self._packet(bytes(frame), end=True)


def pcm_blocks(chunks: Iterable[tuple[int, ...]]):
    """Beliebig lange 8-kHz-Stücke → Blöcke zu 160 Samples (Rest mit Stille aufgefüllt)."""
    pending: list[int] = []
    for chunk in chunks:
        pending.extend(int(v) for v in chunk)
        while len(pending) >= SAMPLES_PER_BLOCK:
            yield tuple(pending[:SAMPLES_PER_BLOCK])
            del pending[:SAMPLES_PER_BLOCK]
    if pending:
        yield tuple(pending + [0] * (SAMPLES_PER_BLOCK - len(pending)))


def transmit(chunks: Iterable[tuple[int, ...]], encode: Callable[[tuple[int, ...]], bytes],
             send: Callable[[bytes], None], builder: YsfFrameBuilder, *,
             clock: Callable[[], float] = time.monotonic,
             sleep: Callable[[float], None] = time.sleep) -> int:
    """Eine Sendung: Kopf, Sprachrahmen im 100-ms-Takt, Ende. Rückgabe: Sprachrahmen.

    Der Takt hält die Pakete gleichmäßig (wie ``YSF_FRAME_PER`` in DMR2YSF), auch wenn
    das Mikrofon Stücke gebündelt liefert. Kopf und Ende je einmal wie bei DMR2YSF.
    """
    send(builder.header())
    next_at = clock()
    words: list[bytes] = []

    def flush() -> None:
        nonlocal next_at
        wait = next_at - clock()
        if wait > 0:
            sleep(wait)
        send(builder.voice(tuple(words)))
        words.clear()
        next_at = max(next_at + FRAME_SECONDS, clock() - FRAME_SECONDS)

    try:
        for block in pcm_blocks(chunks):
            words.append(encode(block))
            if len(words) == p.VOICE_BLOCKS_PER_FRAME:
                flush()
        if words:
            silence = encode((0,) * SAMPLES_PER_BLOCK)
            while len(words) < p.VOICE_BLOCKS_PER_FRAME:
                words.append(silence)
            flush()
    finally:
        send(builder.terminator())
    return builder.voice_frames
