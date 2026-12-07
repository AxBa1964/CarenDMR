"""0.2.1.294: YSF-Spektrum – Räume aus dem Dashboard von YSF 26200."""
from __future__ import annotations

from pathlib import Path

from carendmr.digifunk.spectrum import IDLE_LEVEL, SpectrumBar
from carendmr.digifunk.ysf_spectrum import describe_bar, option_rooms, ysf_spectrum_bars
from carendmr.ysf import dashboard as d

ROOT = Path(__file__).resolve().parents[1]

# Aufbau wie die echte Antwort von api/data.php?view=dashboard (gekürzt, 07.12.2026)
SAMPLE = {
    "ok": True,
    "generated_at": "2026-12-07T13:27:57+01:00",
    "rows": [
        {"pstatus": "TC", "pdgid": "79", "pcall": "DL1KRI", "pgid_desc": "DL-Nordwest",
         "ptime": "13:26:49(00:02)", "pdate_time": "2026-12-07 13:26:47"},
        {"pstatus": "TX", "pdgid": "96", "pcall": "DL1FBK", "pgid_desc": "Hessen-Nord",
         "ptime": "13:27:50(00:07)", "pdate_time": "2026-12-07 13:27:50", "live_elapsed_seconds": 7},
        {"pstatus": "TC", "pdgid": "79", "pcall": "DC6LP", "pgid_desc": "DL-Nordwest",
         "ptime": "13:20:10(00:10)", "pdate_time": "2026-12-07 13:20:00"},
        {"pstatus": "TC", "pdgid": "63", "pcall": "DL8RO", "pgid_desc": "Deutschland",
         "ptime": "13:21:24(00:03)", "pdate_time": "2026-12-07 13:21:21"},
        {"pstatus": "TC", "pdgid": "74", "pcall": "DH1YFG", "pgid_desc": "DE-Ostwestfalen",
         "ptime": "12:56:40(00:01)", "pdate_time": "2026-12-07 12:56:39"},     # älter als 15 Min.
        {"pstatus": "TC", "pdgid": "x", "pcall": "KAPUTT"},
    ],
    "rooms": [{"pdgid": "63", "pgid_desc": "Deutschland"}, {"pdgid": "79", "pgid_desc": "DL-Nordwest"},
              {"pdgid": "21", "pgid_desc": "DGID 21"}, {"pdgid": "96", "pgid_desc": "Hessen-Nord"}],
    "counts": {"rooms": 4},
    "reflector": {"pREF_ID": "26200", "pdgid_loc": "9", "pdgid_def": "63",
                  "pdgid_list": "[9, 21, 63, 74, 76, 79, 96]"},
}


def test_antwort_wird_gelesen() -> None:
    snap = d.parse_dashboard(SAMPLE)
    assert snap.default_dgid == 63 and snap.local_dgid == 9
    assert snap.allowed == (9, 21, 63, 74, 76, 79, 96)
    assert [r.dgid for r in snap.room_list()] == [21, 63, 74, 76, 79, 96]     # ohne lokalen Raum 9
    assert snap.room_name(79) == "DL-Nordwest" and snap.room_name(21) == ""   # „DGID 21“ ist kein Name
    rooms = {a.dgid: a for a in snap.activity}
    assert set(rooms) == {79, 96, 63}                                          # 74 zu alt
    assert rooms[96].live and rooms[96].station == "DL1FBK"
    assert rooms[79].station == "DL1KRI" and rooms[79].age_seconds == 68      # 13:27:57 − (13:26:47 + 2 s)
    assert rooms[79].stations == ("DL1KRI", "DC6LP")
    assert snap.activity[0].dgid == 96                                         # live zuerst
    assert snap.last_room["DH1YFG"] == 74


def test_fehlerantwort() -> None:
    for bad in ({"ok": False, "error": "Datenbank"}, [], "x"):
        try:
            d.parse_dashboard(bad)
        except d.DashboardError:
            continue
        raise AssertionError(bad)


def test_nur_26200_hat_ein_dashboard() -> None:
    assert d.dashboard_for(26200) == "https://ysf-deutschland.de/"
    assert d.dashboard_for(26201) is None
    assert d.api_url("https://ysf-deutschland.de/") == "https://ysf-deutschland.de/api/data.php?view=dashboard"
    assert d.user_agent().startswith("CarenDMR/")


def test_abruf_hoechstens_alle_30_s_und_seltener_bei_fehlern() -> None:
    now = [0.0]
    calls: list[str] = []
    fail = [False]

    def fetch(base: str) -> dict:
        calls.append(base)
        if fail[0]:
            raise d.DashboardError("weg")
        return SAMPLE

    watcher = d.DashboardWatcher(fetch=fetch, clock=lambda: now[0], start_thread=lambda job: job())
    base = "https://ysf-deutschland.de/"
    assert watcher.poll(base) and watcher.snapshot(base) is not None
    assert not watcher.poll(base)                     # sofort wieder: nein
    now[0] = 29.0
    assert not watcher.poll(base)
    now[0] = 30.0
    fail[0] = True
    assert watcher.poll(base) and watcher.error
    assert watcher.snapshot(base) is not None         # alter Stand bleibt
    now[0] = 30.0 + 59.0
    assert not watcher.poll(base)                     # Abstand verdoppelt (60 s)
    now[0] = 30.0 + 60.0
    assert watcher.poll(base)                         # → 120 s
    for _ in range(6):
        now[0] += d.MAX_INTERVAL_SECONDS
        watcher.poll(base)
    assert watcher._wait == d.MAX_INTERVAL_SECONDS      # höchstens 5 Min.
    assert watcher.snapshot("https://anderer/") is None
    assert len(calls) == 9


def test_optionen_als_raeume() -> None:
    assert option_rooms("63;76;79") == (63, 76, 79)
    assert option_rooms(" 63, 76 ;abc;0;150;63") == (63, 76)
    assert option_rooms("") == ()


def test_balken_eigene_raeume_und_betrieb() -> None:
    snap = d.parse_dashboard(SAMPLE)
    bars = ysf_spectrum_bars(snap, reflector=26200, options="63;76;79")
    by = {b.talkgroup: b for b in bars}
    assert [b.talkgroup for b in bars] == [63, 76, 79, 96]
    assert by[96].active and by[96].level == 1.0 and by[96].station == "DL1FBK"
    assert not by[76].active and by[76].level == IDLE_LEVEL and by[76].station == ""
    assert IDLE_LEVEL < by[79].level < 1.0 and by[79].station == "DL1KRI"
    assert all(b.kind == "room" for b in bars)
    assert by[79].describe("de") == "Raum 79 DL-Nordwest: zuletzt DL1KRI vor 1 Min."
    assert by[96].describe("de") == "Raum 96 Hessen-Nord: läuft gerade (DL1FBK)"
    assert by[76].describe("de") == "Raum 76: ruhig"


def test_selbst_gehoerter_sprecher_macht_seinen_raum_gruen() -> None:
    snap = d.parse_dashboard(SAMPLE)
    by = {b.talkgroup: b for b in ysf_spectrum_bars(snap, reflector=26200, options="63", talker="dc6lp")}
    assert by[79].active and by[79].station == "DC6LP"


def test_alter_abruf_live_verfaellt_und_zeiten_wachsen() -> None:
    snap = d.parse_dashboard(SAMPLE)
    by = {b.talkgroup: b for b in ysf_spectrum_bars(snap, reflector=26200, elapsed=120)}
    assert not by[96].active                          # „TX“ von vor 2 Min. ist kein „jetzt“
    assert by[79].age_seconds == 188
    late = ysf_spectrum_bars(snap, reflector=26200, options="79", elapsed=15 * 60 + 1)
    assert [(b.talkgroup, b.station) for b in late] == [(79, "")]


def test_ohne_dashboard_ein_balken_fuer_den_reflektor() -> None:
    quiet, = ysf_spectrum_bars(None, reflector=26201)
    assert quiet.kind == "reflector" and not quiet.active and quiet.describe("de") == "YSF 26201: ruhig"
    busy, = ysf_spectrum_bars(None, reflector=26201, talker="DG5NFY")
    assert busy.active and busy.describe("de") == "YSF 26201: läuft gerade (DG5NFY)"


def test_dmr_balken_unveraendert() -> None:
    assert SpectrumBar(262, 1.0, True, "DK7EE").describe("de") == "TG 262: läuft gerade (DK7EE)"
    assert describe_bar(SpectrumBar(9, 0.1, False, kind="room"), "en") == "Room 9: quiet"


def test_backend_meldet_verbundenen_reflektor(tmp_path: Path) -> None:
    from carendmr.digifunk.radio import Channel
    from carendmr.ysf.config import YsfConfig
    from tests.test_ysf_senden_021291 import _backend

    local = YsfConfig(callsign="DK7EE", host="85.215.138.68", port=42000, options="63;76;79")
    backend, _ = _backend(tmp_path, local=local)
    assert backend.connected_reflector is None
    assert backend.connect(Channel(26200))
    assert backend.connected_reflector == (26200, "63;76;79")
    backend.disconnect()
    assert backend.connected_reflector is None


def test_fenster_nutzt_ysf_spektrum_nur_im_ysf_netz() -> None:
    source = (ROOT / "carendmr/digifunk/window.py").read_text(encoding="utf-8")
    assert 'if self.radio.network == "ysf":\n                self.spectrum_view.set_bars(self.ysf_spectrum_bars(), lang)' in source
    assert "watcher.poll(base)" in source and "dashboard_for(number)" in source
