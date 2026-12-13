"""0.2.1.341: DigiFunk Studio – Navigation wie die Kacheln am Gerät, Runden, Aktivität mit Spektrum,
QSO-Ansicht im Cockpit (Wunsch Axel 13.12.)."""
from __future__ import annotations

import base64
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.rounds import Round, RoundScheduler
from carendmr.digifunk.scanner import ActivityBoard
from carendmr.digifunk.studio_more import MoreBridge, activity_rows, qso_facts
from carendmr.digifunk.web import DigiFunkWebApp
from carendmr.qrz.service import QrzProfile
from tests.test_digifunk_studio_021337 import _web_bridge, call, login, qt  # noqa: F401 (Fixture)
from tests.test_digifunk_studio_021338 import CareDevice

WEBAPP = Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "webapp"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkqNnwHwAE9AJpYx1y3QAAAABJRU5ErkJggg==")


class QsoInfo:
    def __init__(self, configured=True, own=(50.1, 8.7), photo=PNG) -> None:
        self.configured = configured
        self.own = own
        self._photo = photo

    def qrz_configured(self):
        return self.configured

    def own_position(self):
        return self.own

    def profile(self, call):
        if not self.configured:
            return None
        return QrzProfile(call, "Joaquim", "Silva", "Rio de Mouro", "Lisboa", "Portugal", "IM58JS", 38.77, -9.33,
                          "https://example.invalid/p.png", cq_zone="14", itu_zone="37", lotw="1")

    def photo(self, call):
        return self._photo


class Book:
    def __init__(self) -> None:
        self.logged = []

    def stations(self):
        return [SimpleNamespace(source_id=2680001, callsign="CR7CBJ", name="Joaquim")]

    def qrz_has_key(self):
        return True

    def log_qso(self, summary, adif=True, qrz=None):
        self.logged.append((summary.callsign, adif, qrz))
        return SimpleNamespace(callsign=summary.callsign, udp_ok=False, udp="", qrz_started=bool(qrz), errors=[])


class MoreDevice(CareDevice):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.clock = [1000.0]
        self.board = ActivityBoard(clock=lambda: self.clock[0])
        self.channels = [Channel(91, "World", 2, "group"), Channel(262, "Deutschland", 2, "group"),
                         Channel(9990, "Papagei", 2, "private")]
        self.board.set_talkgroups([91, 262])
        self.scanner = False
        self.selected = []
        self.feed = 0
        self.book = Book()
        self.info = QsoInfo()
        self.heard = SimpleNamespace(callsign="CR7CBJ", source_id=2680001, name="Joaquim", city="", country="Portugal",
                                     talkgroup=91)

    def bridge(self):
        bridge = super().bridge()

        def need_feed():
            self.feed += 1

        bridge.more = MoreBridge(
            rounds_store=self.rounds, rounds_next=RoundScheduler(self.rounds).next_start, board=self.board,
            channels=lambda: self.channels, network=lambda: "dmr", scanner_enabled=lambda: self.scanner,
            set_scanner=lambda on: setattr(self, "scanner", on), select=self.selected.append,
            feed_state=lambda: "on", need_feed=need_feed,
            spectrum=lambda: tuple(self.settings.settings.spectrum_talkgroups) or (91, 262),
            channel_name=lambda tg: {91: "World", 262: "Deutschland"}.get(tg, ""), logbook=lambda: self.book,
            station_info=lambda: self.info, current=lambda: self.heard)
        return bridge


@pytest.fixture
def more(tmp_path):
    device = MoreDevice(tmp_path)
    app = DigiFunkWebApp(tmp_path, _web_bridge())
    app.auth.set_password("geheim123")
    app.studio.bridge = device.bridge()
    token, csrf = login(app)

    def run(path, body=None, query=""):
        return call(app, "/api/v1" + path, body, token=token, csrf=csrf, query=query)

    return run, device


# ---------------------------------------------------------------- Runden
def test_runden_anlegen_aendern_loeschen_mit_verlauf(more):
    run, device = more
    response, data = run("/rounds")
    assert response.status == 200 and data["rounds"] == [] and data["weekdays"][0] == "Mo"
    assert data["remind_choices"] == [0, 5, 10, 15, 30] and data["record_choices"][0] == 0
    response, data = run("/rounds", {"action": "put", "name": "OV-Runde C08", "talkgroup": "2623", "timeslot": 2,
                                     "days": [2], "start": "20:00", "remind_minutes": 10, "record_minutes": 60,
                                     "switch": True, "enabled": True})
    assert response.status == 200, data
    item = data["rounds"][0]
    assert item["label"] == "OV-Runde C08" and item["days_text"] == "Mi" and item["record_minutes"] == 60
    assert data["change"]["text"] == "Funkrunde OV-Runde C08 angelegt" and data["change"]["undo"]
    assert device.rounds.load()[0].talkgroup == 2623
    response, data = run("/rounds", {"action": "enabled", "id": item["id"], "enabled": False})
    assert data["rounds"][0]["enabled"] is False and "aus" in data["change"]["text"]
    response, data = run("/rounds", {"action": "put", "id": item["id"], "start": "20.15", "name": "C08"})
    assert data["rounds"][0]["start"] == "20:15" and data["rounds"][0]["talkgroup"] == 2623   # Rest bleibt
    response, data = run("/undo", {"id": data["change"]["id"]})
    assert response.status == 200 and device.rounds.load()[0].start == "20:00"
    response, data = run("/rounds", {"action": "remove", "id": item["id"]})
    assert data["rounds"] == [] and "gelöscht" in data["change"]["text"]


def test_runden_fehler_klar(more):
    run, _device = more
    response, data = run("/rounds", {"action": "put", "talkgroup": "", "days": [1], "start": "19:30"})
    assert response.status == 400 and "Talkgroup" in data["error"]
    response, data = run("/rounds", {"action": "put", "talkgroup": 262, "days": [], "start": "19:30"})
    assert response.status == 400 and "Wochentag" in data["error"]
    response, data = run("/rounds", {"action": "put", "talkgroup": 262, "days": [1], "start": "abends"})
    assert response.status == 400 and "19:30" in data["error"]
    response, data = run("/rounds", {"action": "remove", "id": "gibtsnicht"})
    assert response.status == 409
    response, data = run("/rounds", {"action": "sprengen"})
    assert response.status == 400


def test_naechste_runde(more):
    run, device = more
    device.rounds.put(Round(name="Täglich", talkgroup=262, start="23:59"))
    _response, data = run("/rounds")
    assert data["next"]["label"] == "Täglich" and re.match(r"\d\d\.\d\d\. 23:59", data["next"]["at"])


# ---------------------------------------------------------------- Aktivität
def _activity(tg, call, active, sid):
    return SimpleNamespace(target=tg, source_id=sid, callsign=call, session_id=f"{tg}{sid}", active=active)


def test_aktivitaet_zeilen_wie_am_geraet(more):
    run, device = more
    device.board.on_activity(_activity(262, "DL1ABC", True, 1))
    device.clock[0] += 40
    device.board.on_activity(_activity(262, "DL1ABC", False, 1))
    device.clock[0] += 100
    device.board.on_activity(_activity(91, "CR7CBJ", True, 2))
    device.clock[0] += 12
    response, data = run("/activity")
    assert response.status == 200 and device.feed == 1                   # Feed läuft, solange abgefragt wird
    rows = {row["talkgroup"]: row for row in data["rows"]}
    assert list(rows) == [91, 262]                                       # nur Gruppen, kein Privatruf
    assert rows[91]["active"] == {"station": "CR7CBJ", "seconds": 12}
    assert rows[262]["active"] is None and rows[262]["last"] == {"station": "DL1ABC", "ago": 112}
    assert rows[262]["count"] == 1
    assert data["spectrum"]["effective"] == [91, 262] and data["spectrum"]["own"] == []
    assert data["spectrum"]["names"]["262"] == "Deutschland" and data["spectrum"]["max"] == 24


def test_aktivitaet_scanner_und_hinhoeren(more):
    run, device = more
    _response, data = run("/activity", {"action": "scan", "on": True})
    assert device.scanner is True and data["scanner"] is True and data["message"] == "Scanner ein"
    _response, data = run("/activity", {"action": "go", "talkgroup": 262})
    assert device.selected[-1].talkgroup == 262 and "gewählt" in data["message"]
    response, data = run("/activity", {"action": "go", "talkgroup": 9990})
    assert response.status == 409                                        # Privatruf ist keine Gruppe


def test_spektrum_ueber_einstellungen_mit_rueckgaengig(more):
    run, device = more
    response, data = run("/settings", {"changes": {"spectrum_talkgroups": [91, 262, 26232],
                                                   "spectrum_alerts": [26232], "spectrum_home": 262}})
    assert response.status == 200, data
    _response, act = run("/activity")
    assert act["spectrum"]["own"] == [91, 262, 26232] and act["spectrum"]["alerts"] == [26232]
    assert act["spectrum"]["home"] == 262
    run("/undo", {"id": data["change"]["id"]})
    assert device.settings.settings.spectrum_talkgroups == ()


# ---------------------------------------------------------------- QSO
def test_qso_angaben_wie_am_geraet(more):
    run, _device = more
    response, data = run("/qso")                                         # ohne Angabe: wer gerade spricht
    assert response.status == 200, data
    assert data["callsign"] == "CR7CBJ" and data["name"] == "Joaquim Silva"
    assert data["place"] == "Rio de Mouro, Lisboa, Portugal" and data["grid"] == "IM58JS"
    assert "LoTW ✓" in data["extra"] and data["compass"] == "SW" and 1800 < data["distance_km"] < 2000
    assert data["loggable"] and data["qrz_ready"] and data["photo_url"].startswith("/api/v1/qso/photo?callsign=CR7CBJ")
    response, photo = run("/qso/photo", query="callsign=CR7CBJ")
    assert response.status == 200 and response.content_type == "image/png" and photo == PNG


def test_qso_loggen(more):
    run, device = more
    response, data = run("/qso", {"action": "log", "callsign": "CR7CBJ", "source_id": 2680001, "adif": True, "qrz": True})
    assert response.status == 200, data
    assert device.book.logged == [("CR7CBJ", True, True)] and "CR7CBJ" in data["message"]
    response, data = run("/qso", {"action": "log", "callsign": "G4ABC", "source_id": 0})
    assert response.status == 409 and "Empfangshistorie" in data["error"]


def test_qso_ohne_qrz_und_ohne_hoerer(more):
    run, device = more
    device.info = QsoInfo(configured=False)
    _response, data = run("/qso", query="callsign=DL1ABC")
    assert data["qrz"] is False and "QRZ.com ist nicht eingerichtet" in data["hint"] and "photo_url" not in data
    device.info = QsoInfo(own=None)
    _response, data = run("/qso", query="callsign=DL1ABC")
    assert data["bearing"] is None and "Standort" in data["hint"]
    device.heard = None
    response, data = run("/qso")
    assert response.status == 404
    device.info = QsoInfo(photo=None)
    response, _data = run("/qso/photo", query="callsign=DL1ABC")
    assert response.status == 404


def test_qso_fakten_ohne_server():
    facts = qso_facts(QsoInfo(), "CR7CBJ", {"name": "J"})
    assert facts["bearing"] is not None and facts["photo"] is True
    facts = qso_facts(None, "", {"name": "Anna", "city": "Berlin", "country": "Germany"})
    assert facts["place"] == "Berlin, Germany" and facts["qrz"] is False
    board = ActivityBoard(clock=lambda: 5.0)
    assert activity_rows(board, [Channel(91, "World", 2, "group")])[0]["active"] is None


# ---------------------------------------------------------------- Oberfläche
def test_navigation_wie_die_kacheln_am_geraet():
    html = (WEBAPP / "index.html").read_text(encoding="utf-8")
    script = (WEBAPP / "studio.js").read_text(encoding="utf-8")
    nav = re.findall(r'<a href="#/(\w+)" data-route="\w+"><img[^>]*><span>([^<]+)</span>', html)
    names = [name for _route, name in nav]
    assert names[:9] == ["Cockpit", "Meine Gruppen", "Logbuch", "Runden", "Funkfreunde", "Ausguck", "Aufnahmen",
                         "Aktivität", "Einstellungen"]                   # Reihenfolge wie MENU_TILES am Gerät
    assert "Leute" not in names
    for route in ("runden", "aktivitaet"):
        assert f'id="view-{route}"' in html and f'"{route}"' in script
    assert 'if (name === "leute") name = "funkfreunde"' in script       # alte Lesezeichen
    assert 'id="now-qso"' in html and "pc-only" in html and 'id="qso"' in html
    assert ".innerHTML" not in script and '"/ptt"' not in script and "/transmit" not in script
    from carendmr.digifunk.i18n import tr
    from carendmr.digifunk.window import MENU_TILES

    device = [tr(f"tile.{tile}", "de") for tile in MENU_TILES]
    assert names[1:9] == device


def test_fenster_verdrahtet(qt, tmp_path):
    import threading

    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    try:
        app = window.web_app
        app.auth.set_password("geheim123")
        assert app.studio.bridge.more is not None
        token, csrf = login(app)

        def run(path, body=None, query=""):
            box = {}
            worker = threading.Thread(target=lambda: box.update(result=call(
                app, "/api/v1" + path, body, token=token, csrf=csrf, query=query)))
            worker.start()
            while worker.is_alive():
                window.web_bridge.run_pending()
                worker.join(0.01)
            return box["result"]

        response, data = run("/rounds", {"action": "put", "talkgroup": 262, "days": [0, 1], "start": "19:30"})
        assert response.status == 200, data
        assert window.rounds.store.load()[0].talkgroup == 262
        response, data = run("/activity")
        assert response.status == 200, data
        assert window._studio_feed_on and "studio" in window.feed_hub._demand
        window._studio_feed_until = 0.0
        window.studio_feed_tick()
        assert not window._studio_feed_on and "studio" not in window.feed_hub._demand
    finally:
        window.close()
