"""0.2.1.331: netzübergreifende Funktionen auch im YSF-Netz (C4FM).

Schritt 1 Logbuch + QRZ.com, Schritt 2 Aufnahme + Mitschnitte, Schritt 3 Sperrliste.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from carendmr.adif_udp import build_adif
from carendmr.digifunk.blocklist import Blocklist
from carendmr.digifunk.logbook import DigiLogbook, mode_and_comment
from carendmr.digifunk.radio import Channel, DigiFunkRadio
from carendmr.digifunk.stations import DATA_FILES
from carendmr.digifunk.ysf_backend import RxTap, YsfBackend, ysf_source_id
from carendmr.digifunk.ysf_history import YsfHistory, base_callsign
from carendmr.qrz.logbook import build_dmr_adif
from tests.test_digifunk_ysf_netz_021290 import HOSTS_TEXT, FakeDmr, FakeHosts, FakeReceiver
from tests.test_ysf_021270 import FakeDecoder, FakeOutput
from carendmr.ysf.hosts import parse_hosts

AT = datetime(2026, 12, 12, 9, 30, tzinfo=timezone.utc)


def _history(root: Path, fallback=None) -> YsfHistory:
    contacts = {"DC6PZ": SimpleNamespace(first_name="Peter", last_name="", city="Hildesheim", state="",
                                         country="Germany")}
    return YsfHistory(root, fallback=fallback, contact=contacts.get, now=lambda: AT)


class FakeQrz:
    def __init__(self):
        self.calls = []

    def insert_dmr_qso(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(logid="777")


class FakeDmrHistory:
    def __init__(self):
        self.logs = {}

    def record_qrz_log(self, source_id, callsign, qso_at, logid):
        self.logs[(callsign, qso_at)] = logid

    def qrz_logid(self, callsign, qso_at):
        return self.logs.get((callsign, qso_at), "")


def _logbook(root: Path, history) -> tuple[DigiLogbook, FakeQrz]:
    qrz = FakeQrz()
    logbook = DigiLogbook(root, history, station_callsign=lambda: "DK7EE", qrz=qrz,
                          run_async=lambda job: job(), network="ysf")
    return logbook, qrz


# --- Schritt 1: Logbuch und QRZ.com ------------------------------------------------

def test_rufzeichen_gesaeubert():
    assert base_callsign("dl1abc/p") == "DL1ABC"
    assert base_callsign("DL1ABC-7 ") == "DL1ABC"
    assert base_callsign("PA/DL1ABC") == "DL1ABC"


def test_historie_nach_rufzeichen(tmp_path):
    history = _history(tmp_path)
    history.add_call("DC6PZ/P", reflector=26200, duration=12.0, room=76)
    history.add_call("DC6PZ", reflector=26200, duration=3.0, room=63)
    history.add_call("DL1ABC", reflector=26237, duration=0.4)
    summaries = history.list_station_summaries()
    assert [s.callsign for s in summaries] == ["DL1ABC", "DC6PZ"]
    peter = summaries[1]
    assert (peter.name, peter.city, peter.heard_count, peter.last_talkgroup, peter.room) == \
        ("Peter", "Hildesheim", 2, 26200, 63)
    assert peter.source_id == 0 and peter.network == "ysf"
    again = _history(tmp_path)                       # bleibt nach Neustart
    assert len(again.list_recent()) == 3


def test_ysf_qso_loggen_c4fm_und_qrz(tmp_path):
    dmr_history = FakeDmrHistory()
    history = _history(tmp_path, fallback=dmr_history)
    history.add_call("DC6PZ", reflector=26200, duration=12.0, room=63)
    history.add_call("DL1ABC", reflector=26200, duration=0.5)       # kurz angetastet
    logbook, qrz = _logbook(tmp_path, history)
    logbook.set_qrz_key("TEST-KEY")
    summary = logbook.last_station()
    assert summary.callsign == "DC6PZ"                               # DL1ABC unter 1 s fehlt
    result = logbook.log_qso(summary, qrz=True)
    assert result.qrz_started
    text = logbook.adif_path.read_text(encoding="utf-8")
    assert "<SUBMODE:4>C4FM" in text and "<COMMENT:26>CarenDMR YSF 26200 Raum 63" in text
    assert "<RST_SENT:2>59" in text
    assert qrz.calls[0]["mode"] == "C4FM" and qrz.calls[0]["comment"] == "CarenDMR YSF 26200 Raum 63"
    entry = logbook.logged_qsos()[0]
    assert (entry.network, entry.room, entry.talkgroup) == ("ysf", 63, 26200)
    assert logbook.entry_qrz_logid(entry) == "777"
    assert dmr_history.qrz_logid("DC6PZ", entry.worked_at) == "777"    # auch im DMR-Netz löschbar
    assert history.list_station_summaries("DC6PZ")[0].worked
    logbook.delete_qso(entry)
    assert not history.list_station_summaries("DC6PZ")[0].worked


def test_qrz_und_udp_baustein_mit_betriebsart():
    adif = build_dmr_adif(callsign="DC6PZ", station_callsign="DK7EE", qso_at=AT, talkgroup=26200,
                          timeslot=0, mode="C4FM", comment="CarenDMR YSF 26200")
    assert "<mode:4>C4FM" in adif and "<comment:18>CarenDMR YSF 26200" in adif and "<rst_sent:2>59" in adif
    dmr = build_dmr_adif(callsign="DC6PZ", station_callsign="DK7EE", qso_at=AT, talkgroup=262, timeslot=2)
    assert "<mode:3>DMR" in dmr and "TG 262 TS2" in dmr
    udp = build_adif(callsign="DC6PZ", station_callsign="DK7EE", qso_at=AT, talkgroup=26200, timeslot=0,
                     submode="C4FM", comment="CarenDMR YSF 26200")
    assert "<SUBMODE:4>C4FM" in udp
    assert mode_and_comment("dmr", 91, 2) == ("DMR", "CarenDMR BrandMeister TG 91 TS2")
    assert mode_and_comment("ysf", 26200, 0) == ("C4FM", "CarenDMR YSF 26200")


def test_alte_adif_datensaetze_aus_ysf_erkannt(tmp_path):
    logbook, _qrz = _logbook(tmp_path, _history(tmp_path))
    adif = build_adif(callsign="DC6PZ", station_callsign="DK7EE", qso_at=AT, talkgroup=26200, timeslot=0,
                      submode="C4FM", comment="CarenDMR YSF 26200 Raum 76")
    logbook._append_file(adif)
    entry = logbook.logged_qsos()[0]
    assert (entry.network, entry.talkgroup, entry.room) == ("ysf", 26200, 76)


def test_ysf_historie_je_station():
    assert "digifunk_ysf_historie.json" in DATA_FILES


# --- YSF-Netz-Baustein ---------------------------------------------------------------

class FakeClips:
    def __init__(self):
        self.events, self.pcm = [], []
        self.callsign_lookup = lambda source: f"ID{source}"

    def on_activity(self, activity):
        self.events.append((activity.active, activity.source_id, activity.talkgroup))

    def on_pcm(self, source, talkgroup, _slot, _stream, samples, _errors=0):
        self.pcm.append((source, talkgroup, len(samples)))


class FakeRecorder:
    def __init__(self):
        self.rx = []
        self.callsign_lookup = None

    def add_rx(self, talkgroup, samples, source_id=0):
        self.rx.append((talkgroup, source_id, len(samples)))


class DmrWithParts(FakeDmr):
    def __init__(self):
        super().__init__()
        self.clips, self.recorder = FakeClips(), FakeRecorder()


def _backend(tmp_path: Path, dmr) -> YsfBackend:
    FakeReceiver.instances.clear()
    backend = YsfBackend(tmp_path, callsign="DK7EE", hosts=FakeHosts(parse_hosts(HOSTS_TEXT)), dmr=dmr,
                         decoder_factory=FakeDecoder, output_factory=FakeOutput,
                         receiver_factory=FakeReceiver, start_thread=lambda job: None)
    backend.history = _history(tmp_path)
    backend.logbook.history = backend.history
    return backend


def test_ysf_hat_logbuch_aufnahme_mitschnitte(tmp_path):
    dmr = DmrWithParts()
    backend = _backend(tmp_path, dmr)
    assert backend.logbook is not None and backend.logbook.network == "ysf"
    assert backend.clips is dmr.clips and backend.recorder is dmr.recorder       # gemeinsam mit DMR
    backend.connect(Channel(26200))
    receiver = FakeReceiver.instances[-1]
    receiver.start_talker("DC6PZ")
    backend.feed_pcm((1,) * 160)
    receiver.end_talker("DC6PZ", 4.0)
    source = ysf_source_id("DC6PZ")
    assert source < 0
    assert dmr.clips.events == [(True, source, 26200), (False, source, 26200)]
    assert dmr.clips.pcm == [(source, 26200, 160)] and dmr.recorder.rx == [(26200, source, 160)]
    assert dmr.clips.callsign_lookup(source) == "DC6PZ"            # Dateiname mit Rufzeichen
    assert dmr.clips.callsign_lookup(2631234) == "ID2631234"        # DMR unverändert
    assert dmr.recorder.callsign_lookup(source) == "DC6PZ"          # Textmarken
    assert backend.logbook.last_station().callsign == "DC6PZ"
    backend.disconnect()


def test_sperrliste_macht_ysf_stumm(tmp_path):
    dmr = DmrWithParts()
    backend = _backend(tmp_path, dmr)
    blocklist = Blocklist(tmp_path)
    blocklist.add("DC6PZ")
    radio = DigiFunkRadio({"ysf": backend}, blocklist=blocklist, run_async=lambda job: job())
    assert backend.blocklist is blocklist and backend.logbook.blocked is not None
    backend.connect(Channel(26200))
    receiver = FakeReceiver.instances[-1]

    written = []
    output = SimpleNamespace(write=written.append, close=lambda: None)
    tap = RxTap(output, backend)
    receiver.start_talker("DC6PZ/P")
    tap.write((5,) * 160)
    assert written == [(0,) * 160]                                 # Ton stumm, Takt bleibt
    assert dmr.clips.events == [] and dmr.clips.pcm == []           # kein Mitschnitt
    receiver.end_talker("DC6PZ/P", 6.0)
    assert backend.history.list_recent() == ()                      # nicht in der Historie
    receiver.start_talker("DL1ABC")
    tap.write((5,) * 160)
    assert written[-1] == (5,) * 160
    radio.close()
