"""0.2.1.292: Prüfschritt DG-ID – Konsole nennt je Durchgang die DG-ID aus dem FICH."""
from __future__ import annotations

from pathlib import Path

from carendmr.ysf import protocol as p
from carendmr.ysf.client import DataReceived
from carendmr.ysf.listen import format_dgids
from tests.test_ysf_021270 import _codewords, _receiver

ROOT = Path(__file__).resolve().parents[1]


def _packet(fi: int, dgid: int, *, source: str = "DG5NFY", gateway: str = "DB0ND", eot: bool = False):
    frame = p.build_dn_frame(p.Fich(fi=fi, dgid=dgid), _codewords(3))
    return DataReceived(p.parse_data(p.build_data(gateway, source, "ALL", 0, eot, frame)))


def test_durchgang_nennt_dgid_und_gateway() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_packet(p.FI_HEADER, 76))
    assert said[-1] == "DG5NFY spricht (DG-ID 76, über DB0ND)."
    assert receiver.dgid == 76
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 76))
    receiver.handle(_packet(p.FI_TERMINATOR, 76, eot=True))
    assert receiver.dgid is None and receiver.stats.dgids == {76: 1}


def test_ohne_gateway_kein_ueber() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 63, gateway="DO6DN", source="DO6DN"))
    assert said[-1] == "DO6DN spricht (DG-ID 63)."


def test_dgid_wechsel_im_durchgang_wird_gemeldet() -> None:
    receiver, _, _, said = _receiver()
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 76))
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 79))
    assert said[-1] == "DG5NFY: DG-ID wechselt auf 79." and receiver.stats.dgid_changes == 1
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 79))
    assert receiver.stats.dgid_changes == 1


def test_zwei_raeume_nacheinander_werden_gezaehlt() -> None:
    receiver, _, _, _ = _receiver()
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 76))
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 79, source="DO6DN"))   # anderer Sprecher
    receiver.handle(_packet(p.FI_COMMUNICATIONS, 76, source="DC6LP"))
    assert receiver.stats.dgids == {76: 2, 79: 1}
    assert format_dgids(receiver.stats.dgids) == "76×2, 79×1" and format_dgids({}) == "–"


def test_konsole_mit_uhrzeit_und_zusammenfassung() -> None:
    source = (ROOT / "carendmr/ysf/listen.py").read_text(encoding="utf-8")
    assert "say=_say_with_time" in source and "time.strftime('%H:%M:%S')" in source
    assert "DG-IDs (Durchgänge)" in source and "DG-ID-Wechsel" in source
    assert ", ohne DG-IDs" in source
