"""0.2.1.300: YSF – Raum beim Sprecher anzeigen („DC6PZ spricht – Raum 76“), Spektrum sofort grün."""
from __future__ import annotations

from pathlib import Path

from carendmr.digifunk.radio import Channel, Heard
from carendmr.digifunk.ysf_spectrum import ysf_spectrum_bars
from carendmr.ysf import dashboard as d
from carendmr.ysf import protocol as p
from carendmr.ysf.client import DataReceived
from carendmr.ysf.config import YsfConfig
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_ysf_021270 import _receiver
from tests.test_ysf_pruefschritt2_021295 import _data, _header, _voice
from tests.test_ysf_spektrum_021294 import SAMPLE

ROOT = Path(__file__).resolve().parents[1]


def test_empfaenger_merkt_den_raum_des_letzten_durchgangs() -> None:
    receiver, _, _, _ = _receiver()
    receiver.handle(_data(_header("76/DC6PZ"), source="DC6PZ"))
    assert receiver.radio_room == 76
    receiver.handle(_data(_header("76/DC6PZ", p.FI_TERMINATOR), source="DC6PZ", eot=True))
    assert receiver.radio_room is None and receiver.last_radio_room == 76
    receiver.handle(_data(_voice(2), source="DK5BS"))                       # ohne lesbare Funkdaten
    receiver.handle(_data(_voice(3), source="DK5BS", eot=True))
    assert receiver.last_radio_room is None


def test_backend_gibt_den_raum_weiter(tmp_path: Path) -> None:
    from tests.test_ysf_senden_021291 import _backend

    backend, _ = _backend(tmp_path, local=YsfConfig(callsign="DK7EE", host="85.215.138.68", port=42000,
                                                     options="63;76;79"))
    assert backend.connect(Channel(26200))
    receiver = backend._receiver
    receiver.radio_room = 76                                  # Fake-Empfänger: Raum aus den Funkdaten
    backend._talker_started("DC6PZ")
    now = backend.current()
    assert (now.callsign, now.talkgroup, now.room) == ("DC6PZ", 26200, 76)
    receiver.last_radio_room = 76
    backend._talker_ended("DC6PZ", 3.3)
    (last,) = backend.recent(5)
    assert (last.callsign, last.room, last.duration) == ("DC6PZ", 76, 3.3)


def test_spektrum_nimmt_den_raum_aus_den_funkdaten() -> None:
    snap = d.parse_dashboard(SAMPLE)                          # laut Dashboard war DC6LP zuletzt in 79
    bars = {b.talkgroup: b for b in ysf_spectrum_bars(snap, reflector=26200, options="63;76",
                                                        talker="DC6LP", talker_room=76)}
    assert bars[76].active and bars[76].station == "DC6LP"
    assert not bars[79].active                                # Funkdaten gehen vor


def test_spektrum_ohne_dashboard_mit_raeumen_aus_den_optionen() -> None:
    bars = ysf_spectrum_bars(None, reflector=26201, options="62;20", talker="DL1ABC", talker_room=20)
    assert [(b.talkgroup, b.active, b.kind) for b in bars] == [(20, True, "room"), (62, False, "room")]
    (single,) = ysf_spectrum_bars(None, reflector=26201, talker="DL1ABC", talker_room=20)
    assert single.kind == "reflector" and single.active       # ohne Optionen: ein Balken


def test_fenster_zeigt_den_raum(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    heard = Heard(callsign="DC6PZ", name="Jens", room=76)
    assert window.room_text(heard, "de") == "Raum 76"
    assert window.room_text(heard, "de", short=True) == "(Raum 76)"
    assert window.room_text(Heard(callsign="DL1ABC"), "de") == ""
    source = (ROOT / "carendmr/digifunk/window.py").read_text(encoding="utf-8")
    assert "self.room_text(heard, lang)" in source and "self.room_text(heard, lang, short=True)" in source
    window.close()
