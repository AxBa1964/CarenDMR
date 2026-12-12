"""0.2.1.339: DigiFunk Studio Stufe 3 – Logbuch, Statistik, Karte, Aufnahmen, Abgleich mit dem Desktop,
Befehlspalette, Tastenbild wie die echte Front."""
from __future__ import annotations

import json
import re
import threading
import urllib.request
import wave
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pytest

from carendmr.application.favorite_service import FavoriteService
from carendmr.digifunk.bindings import CASE_BUTTONS
from carendmr.digifunk.logbook import DigiLogbook, LoggedQso
from carendmr.digifunk.studio import CSP, StudioBridge
from carendmr.digifunk.studio_desk import (
    DeskBridge, PositionCache, compare_favorites, desktop_export, logbook_stats, map_points, parse_desktop_favorites,
)
from carendmr.digifunk.web import DigiFunkWebApp, Response, WebServer, byte_range
from tests.test_digifunk_studio_021337 import _web_bridge, call, login, qt  # noqa: F401 (Fixture)
from tests.test_digifunk_studio_021338 import CareDevice

WEBAPP = Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "webapp"


class FakeHistory:
    def __init__(self) -> None:
        self.logids: dict[tuple[str, str], str] = {}
        self.unworked: list[int] = []

    def qrz_logid(self, callsign: str, worked_at: str) -> str:
        return self.logids.get((callsign, worked_at), "")

    def set_worked(self, source_id: int, worked: bool) -> None:
        self.unworked.append(source_id)


def qso(call: str, when: str, **extra) -> LoggedQso:
    return LoggedQso(call, when, **extra)


class DeskDevice(CareDevice):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.history = FakeHistory()
        self.book = DigiLogbook(root, self.history)
        self.info = None
        self.recorder = None

    def log(self, entry: LoggedQso) -> None:
        self.book._journal(entry)

    def bridge(self) -> StudioBridge:
        bridge = super().bridge()
        bridge.desk = DeskBridge(root=self.root, logbooks=lambda: (self.book,), station_info=lambda: self.info,
                                 recorder=lambda: self.recorder)
        return bridge


@pytest.fixture
def desk(tmp_path):
    device = DeskDevice(tmp_path)
    app = DigiFunkWebApp(tmp_path, _web_bridge())
    app.auth.set_password("geheim123")
    app.studio.bridge = device.bridge()
    token, csrf = login(app)

    def post(path, body):
        return call(app, "/api/v1" + path, body, token=token, csrf=csrf)

    def get(path, query=""):
        return call(app, "/api/v1" + path, token=token, query=query)

    return device, post, get, app


# ---------------------------------------------------------------- Logbuch
def test_logbuch_tabelle_dmr_und_ysf(desk):
    device, post, get, _app = desk
    device.log(qso("DL1ABC", "2026-12-10T18:00:00+00:00", name="Anna", country="Germany", talkgroup=262, source_id=2621))
    device.log(qso("CR7CBJ", "2026-12-12T08:45:00+00:00", name="Joaquim", country="Portugal", talkgroup=91))
    device.log(qso("DC6PZ", "2026-12-11T19:00:00+00:00", network="ysf", talkgroup=26200, room=76))
    device.history.logids[("CR7CBJ", "2026-12-12T08:45:00+00:00")] = "123456"
    response, data = get("/logbook")
    assert response.status == 200, data
    assert [q["callsign"] for q in data["qsos"]] == ["CR7CBJ", "DC6PZ", "DL1ABC"]      # neueste zuerst
    assert data["qsos"][0]["qrz"] is True and data["qsos"][2]["qrz"] is False
    assert data["qsos"][1]["network"] == "ysf" and data["qsos"][1]["room"] == 76
    assert data["qrz_ready"] is False


def test_logbuch_qso_loeschen_steht_im_verlauf(desk):
    device, post, get, _app = desk
    device.log(qso("DL1ABC", "2026-12-10T18:00:00+00:00", source_id=2621))
    device.log(qso("DK5AC", "2026-12-11T18:00:00+00:00"))
    _r, data = get("/logbook")
    wanted = next(q["id"] for q in data["qsos"] if q["callsign"] == "DL1ABC")
    response, data = post("/logbook", {"action": "delete", "id": wanted})
    assert response.status == 200, data
    assert [q["callsign"] for q in data["qsos"]] == ["DK5AC"]
    assert data["change"]["text"].startswith("Logbuch: QSO DL1ABC") and data["change"]["undo"] is False
    assert device.history.unworked == [2621]                 # „gearbeitet“ zurückgesetzt
    response, data = post("/logbook", {"action": "delete", "id": wanted})
    assert response.status == 409                            # schon weg
    response, data = post("/logbook", {"action": "delete", "id": data.get("x", ""), "qrz": True})
    assert response.status == 409
    response, data = post("/logbook", {"action": "irgendwas", "id": wanted})
    assert response.status == 400


def test_logbuch_qrz_loeschen_ohne_logid_gibt_klartext(desk):
    device, post, get, _app = desk
    device.log(qso("DL1ABC", "2026-12-10T18:00:00+00:00"))
    wanted = get("/logbook")[1]["qsos"][0]["id"]
    response, data = post("/logbook", {"action": "delete", "id": wanted, "qrz": True})
    assert response.status == 400 and "QRZ" in data["error"]
    assert len(get("/logbook")[1]["qsos"]) == 1              # nichts gelöscht


def test_logbuch_adif_herunterladen(desk):
    device, post, get, _app = desk
    response, data = get("/logbook/adif")
    assert response.status == 404
    device.book.adif_path.parent.mkdir(parents=True, exist_ok=True)
    device.book.adif_path.write_text("<EOH>\n<CALL:6>DL1ABC<EOR>\n", encoding="utf-8")
    response, data = get("/logbook/adif")
    assert response.status == 200 and response.file == device.book.adif_path
    assert response.download_name == "digifunk_qsos.adi"


def test_statistik_zaehlt_laender_monate_und_neue_laender():
    now = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc).astimezone()
    entries = [qso("DL1ABC", "2026-11-02T18:00:00+00:00", country="Germany", talkgroup=262),
               qso("DL1ABC", "2026-12-12T09:00:00+00:00", country="Germany", talkgroup=262),
               qso("CR7CBJ", "2026-12-10T08:45:00+00:00", country="Portugal", talkgroup=91, name="Joaquim"),
               qso("DC6PZ", "2026-12-11T19:00:00+00:00", network="ysf", talkgroup=26200)]
    stats = logbook_stats(entries, now=now)
    assert stats["total"] == 4 and stats["stations"] == 3 and stats["countries"] == 2
    assert stats["today"] == 1 and stats["this_month"] == 3
    assert stats["by_country"][0] == {"country": "Germany", "qsos": 2, "stations": 1,
                                      "first": "2026-11-02T18:00:00+00:00", "first_call": "DL1ABC"}
    assert stats["new_countries"][0]["country"] == "Portugal"          # zuletzt neu dazugekommen
    assert len(stats["by_month"]) == 12 and stats["by_month"][-1] == {"month": "2026-12", "qsos": 3}
    assert stats["by_month"][-2] == {"month": "2026-11", "qsos": 1}
    assert sum(stats["by_hour"]) == 4 and sum(stats["by_weekday"]) == 4
    assert stats["by_talkgroup"][0] == {"network": "dmr", "talkgroup": 262, "qsos": 2}
    assert stats["top_stations"][0] == {"callsign": "DL1ABC", "name": "", "qsos": 2}
    assert stats["networks"] == {"dmr": 3, "ysf": 1}
    assert logbook_stats([])["total"] == 0


def test_statistik_ueber_die_schnittstelle(desk):
    device, post, get, _app = desk
    device.log(qso("DL1ABC", "2026-12-10T18:00:00+00:00", country="Germany"))
    response, data = get("/logbook/stats")
    assert response.status == 200 and data["total"] == 1 and data["by_country"][0]["country"] == "Germany"


# ---------------------------------------------------------------- Karte
class FakeInfo:
    def __init__(self, configured=True, own=(50.1, 8.7)) -> None:
        self.configured = configured
        self.own = own
        self.known = {"DL1ABC": (52.5, 13.4)}
        self.asked: list[str] = []

    def qrz_configured(self) -> bool:
        return self.configured

    def own_position(self):
        return self.own

    def locator(self) -> str:
        return "JO40HC"

    def position(self, callsign):
        self.asked.append(callsign)
        return self.known.get(callsign)

    def grid(self, callsign) -> str:
        return "JO62QM" if callsign == "DL1ABC" else ""


def test_karte_standorte_mit_merkliste(tmp_path):
    entries = [qso("DL1ABC", "2026-12-10T18:00:00+00:00", name="Anna"), qso("DL1ABC", "2026-12-11T18:00:00+00:00"),
               qso("CR7CBJ", "2026-12-12T08:45:00+00:00")]
    info = FakeInfo()
    cache = PositionCache(tmp_path)
    data = map_points(entries, info, cache)
    assert data["own"] == {"lat": 50.1, "lon": 8.7, "locator": "JO40HC"}
    assert data["points"] == [{"callsign": "DL1ABC", "name": "Anna", "country": "", "qsos": 2,
                               "last": "2026-12-11T18:00:00+00:00", "lat": 52.5, "lon": 13.4, "grid": "JO62QM"}]
    assert data["pending"] == 1 and data["stations"] == 2 and data["hint"] == ""
    # nach einem Neustart: Standort aus der Datei, ohne neue Abfrage
    info2 = FakeInfo()
    info2.known = {}
    data = map_points(entries, info2, PositionCache(tmp_path))
    assert data["points"][0]["callsign"] == "DL1ABC" and "DL1ABC" not in info2.asked


def test_karte_ohne_qrz_zeigt_hinweis(tmp_path):
    data = map_points([qso("DL1ABC", "2026-12-10T18:00:00+00:00")], FakeInfo(configured=False, own=None),
                      PositionCache(tmp_path))
    assert data["hint"] == "qrz" and data["points"] == [] and data["pending"] == 0 and data["own"] is None
    assert map_points([], None, PositionCache(tmp_path))["hint"] == "qrz"


def test_karte_ueber_die_schnittstelle(desk):
    device, post, get, _app = desk
    device.info = FakeInfo()
    device.log(qso("DL1ABC", "2026-12-10T18:00:00+00:00"))
    response, data = get("/logbook/map")
    assert response.status == 200 and data["points"][0]["lat"] == 52.5
    assert json.loads((device.root / "data" / "digifunk_orte.json").read_text())["DL1ABC"]["grid"] == "JO62QM"


def test_karte_erlaubt_nur_osm_kacheln():
    assert "img-src 'self' data: https://tile.openstreetmap.org;" in CSP
    assert "connect-src 'self'" in CSP and "script-src 'self';" in CSP


# ---------------------------------------------------------------- Aufnahmen
def _wav(path: Path, seconds: float = 1.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\0\0" * int(8000 * seconds))


def test_aufnahmen_liste_abspielen_loeschen(desk):
    device, post, get, _app = desk
    root = device.root
    rec = root / "Mitschnitte" / "Aufnahme_2026-12-12_08-45-10.wav"
    _wav(rec, 2.0)
    rec.with_suffix(".txt").write_text("0\t1\tDL1ABC\n", encoding="utf-8")
    _wav(root / "Mitschnitte" / "Funkrunde_2026-12-11_19-30_Abendrunde.wav", 1.0)
    _wav(root / "Mitschnitte" / "Durchgaenge" / "20261212_084500_CR7CBJ_TG91.wav", 1.5)
    (root / "Mitschnitte" / "fremd.wav").write_bytes(b"x")                    # unbekannter Name: nicht zeigen
    response, data = get("/recordings")
    assert response.status == 200, data
    kinds = [(i["kind"], i["title"]) for i in data["items"]]
    assert kinds == [("recording", "Aufnahme"), ("round", "Funkrunde Abendrunde"), ("clip", "CR7CBJ")]
    first = data["items"][0]
    assert first["seconds"] == 2.0 and first["labels"] is True and first["active"] is False
    response, body = get("/recordings/file", f"id=r%3A{rec.name}")
    assert response.status == 200 and response.file == rec and response.content_type == "audio/wav"
    assert response.download_name is None
    response, body = get("/recordings/file", f"id=r%3A{rec.name}&download=1")
    assert response.download_name == rec.name
    response, body = get("/recordings/file", f"id=r%3A{rec.name}&labels=1")
    assert response.file == rec.with_suffix(".txt")
    for bad in ("r%3A..%2Fconfig%2Fbrandmeister.local.json", "r%3Afremd.wav", "x%3AAufnahme_2026-12-12_08-45-10.wav",
                "c%3A..%2F..%2Fconfig%2Fdigifunk.local.json"):
        response, body = get("/recordings/file", f"id={bad}")
        assert response.status == 404, bad
    response, data = post("/recordings", {"action": "remove", "id": first["id"]})
    assert response.status == 200 and not rec.exists() and not rec.with_suffix(".txt").exists()
    assert data["change"]["text"].startswith("Aufnahme „Aufnahme_2026-12-12")
    assert len(data["items"]) == 2


def test_laufende_aufnahme_wird_nicht_geloescht(desk):
    device, post, get, _app = desk
    rec = device.root / "Mitschnitte" / "Aufnahme_2026-12-12_08-45-10.wav"
    _wav(rec)

    class Recorder:
        active = True
        path = rec

    device.recorder = Recorder()
    _r, data = get("/recordings")
    assert data["items"][0]["active"] is True
    response, data = post("/recordings", {"action": "remove", "id": f"r:{rec.name}"})
    assert response.status == 409 and rec.exists()


def test_bytebereich_fuer_spulen():
    assert byte_range("", 1000) == (0, 999)
    assert byte_range("bytes=0-", 1000) == (0, 999)
    assert byte_range("bytes=100-199", 1000) == (100, 199)
    assert byte_range("bytes=900-5000", 1000) == (900, 999)
    assert byte_range("bytes=-100", 1000) == (900, 999)
    assert byte_range("bytes=2000-", 1000) == (None, 0)
    assert byte_range("unsinn", 1000) == (0, 999)


def test_server_sendet_datei_mit_range(tmp_path):
    target = tmp_path / "a.wav"
    target.write_bytes(bytes(range(256)) * 4)

    from types import SimpleNamespace

    from carendmr.digifunk.studio import StudioHub

    class App:
        studio = SimpleNamespace(hub=StudioHub())

        def handle(self, request):
            return Response(file=target, content_type="audio/wav")

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # nie über einen Proxy

    server = WebServer(App(), host="127.0.0.1", port=0)
    assert server.start()
    try:
        url = f"http://127.0.0.1:{server.port}/x"
        with opener.open(url, timeout=5) as response:
            assert response.status == 200 and len(response.read()) == 1024
            assert response.headers["Accept-Ranges"] == "bytes"
        request = urllib.request.Request(url, headers={"Range": "bytes=10-19"})
        with opener.open(request, timeout=5) as response:
            assert response.status == 206 and response.read() == bytes(range(10, 20))
            assert response.headers["Content-Range"] == "bytes 10-19/1024"
    finally:
        server.stop()


# ---------------------------------------------------------------- Abgleich mit dem Desktop
def test_desktop_datei_json_und_csv(tmp_path):
    service = FavoriteService(tmp_path / "favorites.local.json")
    from carendmr.domain import FavoriteChannel

    service.add(FavoriteChannel(262, 2, "group", default_name="Deutschland"))
    service.add(FavoriteChannel(9990, 2, "private", custom_name="Papagei"))
    service.export_json(tmp_path / "a.json")
    service.export_csv(tmp_path / "a.csv")
    for name in ("a.json", "a.csv"):
        text = (tmp_path / name).read_text(encoding="utf-8-sig")
        items = parse_desktop_favorites(text)
        assert items == [{"talkgroup": 262, "timeslot": 2, "call_type": "group", "name": "Deutschland"},
                         {"talkgroup": 9990, "timeslot": 2, "call_type": "private", "name": "Papagei"}], name
    from carendmr.digifunk.studio import ApiError

    for wrong in ("", "{\"format\": \"paket\"}", "[1, 2]", "a;b\n1;2"):
        with pytest.raises(ApiError):
            parse_desktop_favorites(wrong)


def test_desktop_vergleich_nebeneinander():
    device = [{"talkgroup": 91, "timeslot": 2, "call_type": "group", "name": "World"},
              {"talkgroup": 262, "timeslot": 2, "call_type": "group", "name": "Deutschland"},
              {"talkgroup": 2623, "timeslot": 2, "call_type": "group", "name": "NI/HB"}]
    pc = [{"talkgroup": 262, "timeslot": 2, "call_type": "group", "name": "Deutschland"},
          {"talkgroup": 2623, "timeslot": 2, "call_type": "group", "name": "Niedersachsen"},
          {"talkgroup": 26232, "timeslot": 2, "call_type": "group", "name": "Hessen Süd"}]
    rows = compare_favorites(device, pc)
    assert [(r["talkgroup"], r["state"]) for r in rows] == [(91, "device"), (262, "same"), (2623, "names"), (26232, "pc")]
    assert rows[3]["device"] is None and rows[0]["pc"] is None


def test_desktop_abgleich_uebernimmt_und_ist_rueckgaengig(desk):
    device, post, get, _app = desk
    device.editor("dmr").seed_defaults()
    pc = json.dumps([{"target": 262, "timeslot": 2, "call_type": "group", "default_name": "Deutschland", "custom_name": ""},
                     {"target": 26232, "timeslot": 2, "call_type": "group", "default_name": "Hessen Süd"},
                     {"target": 2623, "timeslot": 2, "call_type": "group", "custom_name": "Mein Hessen"}])
    response, data = post("/desktop/compare", {"content": pc, "file_name": "Favoriten.json"})
    assert response.status == 200, data
    states = {r["talkgroup"]: r["state"] for r in data["rows"]}
    assert states[26232] == "pc" and states[91] == "device"
    wanted = [r for r in data["rows"] if r["state"] in ("pc", "names")]
    response, data = post("/desktop/take", {"items": [{**r, "name": r["pc"], "rename": r["state"] == "names"}
                                                      for r in wanted]})
    assert response.status == 200, data
    assert data["added"] == 1 and data["change"]["undo"] is True
    groups = {c.talkgroup: c.name for c in device.editor("dmr").favorites()}
    assert groups[26232] == "Hessen Süd"
    response, _ = post("/undo", {"id": data["change"]["id"]})
    assert response.status == 200
    assert 26232 not in {c.talkgroup for c in device.editor("dmr").favorites()}
    response, data = post("/desktop/take", {"items": []})
    assert response.status == 400


def test_geraet_gruppen_fuer_den_desktop(desk, tmp_path):
    device, post, get, _app = desk
    device.editor("dmr").seed_defaults()
    response, body = get("/desktop/export")
    assert response.status == 200 and response.download_name == "DigiFunk_Gruppen_DMR.json"
    target = tmp_path / "pc" / "favorites.local.json"
    target.parent.mkdir()
    (tmp_path / "import.json").write_text(response.body, encoding="utf-8")
    service = FavoriteService(target)
    assert service.import_json(tmp_path / "import.json") == len(device.editor("dmr").favorites())
    papagei = next(f for f in service.favorites if f.target == 9990)
    assert papagei.call_type == "private"
    assert desktop_export([])  == []


# ---------------------------------------------------------------- Oberfläche
def test_oberflaeche_hat_die_neuen_bereiche(desk):
    _device, _post, _get, app = desk
    response, body = call(app, "/studio/index.html")
    html = body.decode("utf-8")
    for needle in ('id="view-logbuch"', 'id="view-aufnahmen"', 'id="view-pc"', 'id="palette"', 'href="#/logbuch"',
                   'id="front"', 'rel="manifest"', 'aria-keyshortcuts="Control+K"', "OpenStreetMap"):
        assert needle in html, needle
    response, body = call(app, "/studio/manifest.webmanifest")
    assert response.status == 200 and response.content_type == "application/manifest+json"
    assert body["start_url"].startswith("/studio/")


def test_tastenbild_kennt_jede_taste_am_gehaeuse():
    script = (WEBAPP / "studio.js").read_text(encoding="utf-8")

    def keys(name):
        match = re.search(rf"const {name} = \[(.*?)\];", script)
        return re.findall(r'"([A-Z0-9_]+)"', match.group(1))

    left, side, grid = keys("FRONT_LEFT"), keys("FRONT_SIDE"), keys("FRONT_GRID")
    assert left == ["POWER", "MUTE", "REC"]
    assert side == ["TG_PREV", "TG_NEXT", "VOL_DOWN", "VOL_UP", "SAVE", "BUDDY"]
    assert grid == ["F1", "F2", "F3", "DMR", "YSF", "F4", "F5", "F6", "FN", "AGC", "F7", "F8", "F9", "FUNC", "PTT"]
    placed = set(left) | set(side) | set(grid)
    assert set(CASE_BUTTONS) <= placed                        # keine Taste vergessen
    assert placed - set(CASE_BUTTONS) == {"POWER", "PTT"}     # fest
    assert ".innerHTML" not in script and "insertAdjacentHTML" not in script     # Texte nur per textContent


def test_kein_senden_aus_dem_browser():
    script = (WEBAPP / "studio.js").read_text(encoding="utf-8").lower()
    assert '"/ptt' not in script and "/api/v1/ptt" not in script


# ---------------------------------------------------------------- mit dem echten Hauptfenster
def test_fenster_verbindet_stufe_3(qt, tmp_path):
    from tests.test_digifunk_menu_021221 import make_window

    window, backend, radio = make_window(tmp_path)
    try:
        app = window.web_app
        app.auth.set_password("geheim123")
        desk = app.studio.bridge.desk
        assert isinstance(desk, DeskBridge) and desk.root == window.settings.path.parent.parent
        token, csrf = login(app)
        box = {}

        def work():
            box["rec"] = call(app, "/api/v1/recordings", token=token)
            box["log"] = call(app, "/api/v1/logbook", token=token)

        worker = threading.Thread(target=work)
        worker.start()
        while worker.is_alive():
            window.web_bridge.run_pending()
            worker.join(0.01)
        response, data = box["rec"]
        assert response.status == 200 and data["items"] == []
        response, data = box["log"]
        assert response.status in (200, 503)
    finally:
        window.close()
