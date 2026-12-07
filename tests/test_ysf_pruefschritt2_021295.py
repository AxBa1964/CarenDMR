"""0.2.1.295: Prüfschritt 2 – Raum aus den Funkdaten („79/DC6LP“, pYSFReflector3 prefix=1)."""
from __future__ import annotations

from pathlib import Path

from carendmr.ysf import protocol as p
from carendmr.ysf.client import DataReceived
from carendmr.ysf.listen import room_prefix
from tests.test_ysf_021270 import _codewords, _receiver

ROOT = Path(__file__).resolve().parents[1]


def _data(frame: bytes, *, source: str = "DC6LP", gateway: str = "DB0OFL", eot: bool = False):
    return DataReceived(p.parse_data(p.build_data(gateway, source, "ALL", 0, eot, bytes(frame))))


def _header(src: str, fi: int = p.FI_HEADER) -> bytes:
    frame = bytearray(p.SYNC_BYTES + p.encode_fich(p.Fich(fi=fi, ft=6, dt=p.DT_VD_MODE2)) + bytes(90))
    p.write_header_data(frame, b"*" * 10 + src.encode().ljust(10), b" " * 20)
    return bytes(frame)


def _voice(fn: int, dch: bytes | None = None) -> bytes:
    frame = bytearray(p.build_dn_frame(p.Fich(fi=p.FI_COMMUNICATIONS, fn=fn, ft=6), _codewords(3)))
    if dch is not None:
        p.write_vd2_data(frame, dch.ljust(10))
    return bytes(frame)


def test_praefix_lesen() -> None:
    assert room_prefix("79/DC6LP") == (79, "DC6LP")
    assert room_prefix(" 9 / DK7EE ") == (9, "DK7EE")
    assert room_prefix("DC6LP") == (None, "DC6LP")
    assert room_prefix("999/DC6LP") == (None, "999/DC6LP")
    assert room_prefix("") == (None, "")


def test_raum_aus_dem_kopf() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_data(_header("79/DC6LP")))
    assert said[-1] == "DC6LP: Funkdaten „79/DC6LP“ – Raum 79."
    assert receiver.radio_room == 79
    receiver.handle(_data(_voice(1, b"79/DC6LP")))               # nur einmal je Durchgang
    assert sum("Funkdaten" in s for s in said) == 1
    receiver.handle(_data(_header("79/DC6LP", p.FI_TERMINATOR), eot=True))
    assert receiver.radio_room is None and receiver.stats.radio_rooms == {79: 1}


def test_raum_aus_sprachrahmen_fn1_wenn_der_kopf_fehlt() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_data(_voice(0)))                            # mitten hinein, kein Kopf
    receiver.handle(_data(_voice(1, b"76/DJ9FBA"), source="DJ9FBA"))
    assert "DJ9FBA: Funkdaten „76/DJ9FBA“ – Raum 76." in said
    assert receiver.radio_room == 76


def test_ohne_raum_und_unlesbar_werden_gezaehlt() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_data(_header("DC6LP")))
    assert said[-1] == "DC6LP: Funkdaten „DC6LP“ – ohne Raum."
    receiver.handle(_data(_voice(2), source="DK5BS"))              # anderer Sprecher, nichts lesbar
    receiver.handle(_data(_voice(3), source="DK5BS", eot=True))
    stats = receiver.stats
    assert stats.radio_without_room == 1 and stats.radio_unreadable == 1 and stats.radio_rooms == {}


def test_konsole_fasst_zusammen() -> None:
    source = (ROOT / "carendmr/ysf/listen.py").read_text(encoding="utf-8")
    for line in ("Raum aus Funkdaten", "Funkdaten ohne Raum", "Funkdaten unlesbar"):
        assert line in source
