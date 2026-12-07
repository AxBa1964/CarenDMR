"""0.2.1.296: YSF V/D-Modus 1 abspielen (wie MMDVMHost ``processVDMode1Audio``)."""
from __future__ import annotations

import pytest

from carendmr.ysf import protocol as p
from carendmr.ysf.client import DataReceived
from tests.test_ysf_021270 import _codewords, _receiver


def _vd1(fn: int, words, data20: bytes | None = None, *, source: str = "DL8BAG", eot: bool = False):
    frame = p.build_vd1_frame(p.Fich(fi=p.FI_COMMUNICATIONS, fn=fn, ft=6, dt=p.DT_VD_MODE1), words, data20)
    return DataReceived(p.parse_data(p.build_data("DB0DBN", source, "ALL", 0, eot, frame)))


def test_vd1_rahmen_aufbau_wie_mmdvmhost() -> None:
    words = _codewords(11)
    frame = p.build_vd1_frame(p.Fich(fi=p.FI_COMMUNICATIONS, dt=p.DT_VD_MODE1), words)
    assert len(frame) == p.FRAME_LENGTH
    # Sprache je Teilrahmen ab Byte 9 (nach Sync 5 + FICH 25): 39, 57, 75, 93, 111
    assert [frame[o:o + 9] for o in (39, 57, 75, 93, 111)] == list(words)
    assert p.extract_vd1_voice(frame) == words
    assert p.decode_fich(frame).dt == p.DT_VD_MODE1


def test_vd1_datenkanal_hin_und_zurueck() -> None:
    data = b"**********" + b"79/DL8BAG "
    frame = p.build_vd1_frame(p.Fich(fi=p.FI_COMMUNICATIONS, dt=p.DT_VD_MODE1), _codewords(2), data)
    assert p.read_vd1_data(frame) == data
    assert p.extract_vd1_voice(frame) == _codewords(2)          # Sprache unberührt
    assert p.read_vd1_data(p.build_vd1_frame(p.Fich(fi=p.FI_COMMUNICATIONS, dt=p.DT_VD_MODE1), _codewords(2))) is None
    with pytest.raises(p.YsfProtocolError):
        p.build_vd1_frame(p.Fich(fi=p.FI_COMMUNICATIONS), _codewords(2)[:4])


def test_kopfdaten_lesen_unveraendert() -> None:
    frame = bytearray(p.SYNC_BYTES + p.encode_fich(p.Fich(fi=p.FI_HEADER)) + bytes(90))
    p.write_header_data(frame, b"*" * 10 + b"DK7EE     ", b" " * 20)
    assert p.read_header_data(bytes(frame)) == (b"*" * 10 + b"DK7EE     ", b" " * 20)


def test_vd1_wird_abgespielt_statt_angesagt() -> None:
    receiver, decoder, output, said = _receiver()
    a, b = _codewords(3), _codewords(4)
    receiver.handle(_vd1(0, a, b"**********79/DL8BAG "))
    receiver.handle(_vd1(1, b, eot=True))
    assert decoder.words == list(a) + list(b)                  # direkt, ohne Umrechnung
    assert len(output.samples) == 2 * 5 * 160
    assert not any("nicht abspielen" in s for s in said)
    assert "DL8BAG: Funkdaten „79/DL8BAG“ – Raum 79." in said   # Raum aus FN 0
    stats = receiver.stats
    assert stats.voice_frames == 2 and stats.vd1_frames == 2 and stats.unsupported_frames == 0


def test_fich_fehler_im_vd1_durchgang_wird_verschleiert() -> None:
    receiver, _, output, _ = _receiver()
    receiver.handle(_vd1(0, _codewords(5)))
    broken = bytearray(p.build_vd1_frame(p.Fich(fi=p.FI_COMMUNICATIONS, dt=p.DT_VD_MODE1), _codewords(6)))
    broken[5:30] = bytes(25)                                     # FICH zerstört
    receiver.handle(DataReceived(p.parse_data(p.build_data("DB0DBN", "DL8BAG", "ALL", 0, False, bytes(broken)))))
    assert receiver.stats.fich_errors == 1 and receiver.stats.concealed_blocks == 5
    assert len(output.samples) == 2 * 5 * 160


def test_daten_und_vw_weiter_nur_angesagt() -> None:
    receiver, decoder, _, said = _receiver()
    frame = p.build_dn_frame(p.Fich(fi=p.FI_COMMUNICATIONS, dt=p.DT_DATA_FR_MODE), _codewords(1))
    receiver.handle(DataReceived(p.parse_data(p.build_data("DB0DBN", "DL8BAG", "ALL", 0, False, frame))))
    assert said[-1] == "DL8BAG sendet im Modus Daten – das kann CarenDMR noch nicht abspielen."
    assert decoder.words == []
