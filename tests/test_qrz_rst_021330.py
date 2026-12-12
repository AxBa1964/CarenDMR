"""0.2.1.330: QRZ.com-Upload schickt RST 59/59 (wie ADIF-Datei und UDP)."""
from __future__ import annotations

from datetime import datetime, timezone

from carendmr.adif_udp import build_adif
from carendmr.qrz.logbook import build_dmr_adif


def test_qrz_adif_hat_rst_59():
    adif = build_dmr_adif(callsign="kk4jmw", station_callsign="dk7ee",
                          qso_at=datetime(2026, 12, 12, 7, 47, tzinfo=timezone.utc), talkgroup=91, timeslot=2)
    assert "<rst_sent:2>59" in adif and "<rst_rcvd:2>59" in adif
    assert adif.endswith("<eor>")


def test_gleiche_werte_wie_udp():
    udp = build_adif(callsign="KK4JMW", station_callsign="DK7EE",
                     qso_at=datetime(2026, 12, 12, 7, 47, tzinfo=timezone.utc), talkgroup=91, timeslot=2)
    assert "<RST_SENT:2>59" in udp and "<RST_RCVD:2>59" in udp
