"""0.2.1.337: DigiFunk Studio Stufe 1 – Schnittstelle, Kopplung per Code, Einstellungs-Katalog."""
from __future__ import annotations

import json
import threading
import urllib.request
from dataclasses import replace

import pytest

from carendmr.digifunk.radio import Channel, Heard
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.settings_catalog import CatalogError, describe, entry, missing_fields, parse_value
from carendmr.digifunk.studio import (
    PairingCodes,
    StudioBridge,
    StudioHub,
    channel_dict,
    event_bytes,
    heard_dict,
    pair_url,
)
from carendmr.digifunk.web import COOKIE, DigiFunkWebApp, Request, WebBridge, WebServer


class FakeEditor:
    def __init__(self, network: str, items: list[Channel], hot: list) -> None:
        self.network = network
        self.items = items
        self.hot = hot

    def favorites(self):
        return tuple(self.items)

    def hotlist(self):
        return tuple(self.hot)

    def add(self, talkgroup, timeslot=2, call_type="group", name=""):
        if talkgroup == 9990:
            call_type = "private"
        channel = Channel(talkgroup, name, timeslot, call_type)
        self.items.append(channel)
        return channel

    def remove(self, index):
        del self.items[index]

    def reorder(self, order):
        self.items[:] = [self.items[i] for i in order]

    def toggle_timeslot(self, index):
        channel = self.items[index]
        self.items[index] = replace(channel, timeslot=1 if channel.timeslot == 2 else 2)

    def toggle_call_type(self, index):
        from carendmr.digifunk.menu_services import MenuError

        channel = self.items[index]
        if channel.talkgroup == 9990:
            raise MenuError("Papagei nur als Privatruf.")
        self.items[index] = replace(channel, call_type="private" if channel.call_type == "group" else "group")

    def rename(self, index, name):
        self.items[index] = replace(self.items[index], name=name)

    def put_on_hotlist(self, slot, index):
        self.hot[slot - 1] = self.items[index]

    def clear_hotlist(self, slot):
        self.hot[slot - 1] = None


class Device:
    """Nachgebildetes DigiFunk: Qt-Thread = sofort ausführen."""

    def __init__(self, root) -> None:
        self.settings = SettingsStore(root)
        self.applied: list[dict] = []
        self.tuned: list = []
        self.network = "dmr"
        self.volume = 100
        self.muted = False
        self.editors = {
            "dmr": FakeEditor("dmr", [Channel(91, "Weltweit"), Channel(9990, "Papagei", 2, "private"),
                                      Channel(262, "Deutschland"), Channel(2623, "Hessen")], [None] * 4),
            "ysf": FakeEditor("ysf", [Channel(26200, "DE-Deutschland", room=63, room_name="Bundesweit")], [None] * 4),
        }
        self.editors["dmr"].hot[0] = self.editors["dmr"].items[0]

    def set_volume(self, value):
        self.volume = max(0, min(400, value))
        return self.volume

    def bridge(self) -> StudioBridge:
        return StudioBridge(
            call=lambda work: work(), settings=self.settings, apply_settings=self.applied.append,
            favorites=lambda net: self.editors[net], networks=lambda: ("dmr", "ysf"),
            select=lambda net, index: self.tuned.append((net, index)), tune=lambda tg: self.tuned.append(tg),
            use_network=lambda net: setattr(self, "network", net), set_volume=self.set_volume,
            set_muted=lambda value: setattr(self, "muted", value),
            tg_search=lambda text: [(2623, "Hessen")] if "hes" in text.lower() else [], version="0.2.1.337")


def _web_bridge():
    return WebBridge(status=dict, favorites=lambda: None, select_talkgroup=lambda tg: None)


@pytest.fixture
def studio(tmp_path):
    device = Device(tmp_path)
    app = DigiFunkWebApp(tmp_path, _web_bridge())
    app.auth.set_password("geheim123")
    app.studio.bridge = device.bridge()
    return app, device


def call(app, path, body=None, *, token="", csrf="", query=""):
    headers = {}
    raw = b""
    if body is not None:
        headers = {"content-type": "application/json", "x-csrf-token": csrf}
        raw = json.dumps(body).encode()
    response = app.handle(Request("POST" if body is not None else "GET", path, {}, {COOKIE: token} if token else {},
                                  headers, raw, query))
    data = json.loads(response.body) if "json" in response.content_type else response.body
    return response, data


def login(app):
    response, data = call(app, "/api/v1/login", {"password": "geheim123"})
    assert response.status == 200, data
    return response.set_cookie, data["csrf"]


# ---------------------------------------------------------------- Katalog
def test_katalog_kennt_jede_einstellung():
    assert missing_fields() == []


def test_katalog_prueft_werte():
    assert parse_value(entry("tx_warning_seconds"), 20) == 20
    assert parse_value(entry("spectrum_alerts"), ["262", 91]) == (262, 91)
    assert parse_value(entry("spectrum_home"), [0]) == 0
    assert parse_value(entry("night_start"), "21:30") == "21:30"
    assert parse_value(entry("mic_rj45_gain_db"), 10) == 10
    for key, wrong in (("tx_warning_seconds", 7), ("voice_enabled", "ja"), ("mic_rj45_gain_db", 99),
                       ("night_start", "25:99"), ("web_enabled", True), ("tx_warning_seconds", True),
                       ("spectrum_alerts", ["abc"])):
        with pytest.raises(CatalogError):
            parse_value(entry(key), wrong)


def test_katalog_beschreibung_ist_json(tmp_path):
    data = describe(SettingsStore(tmp_path).settings, "en")
    text = json.dumps(data)
    assert "Voice assistant" in text and "last_channel" not in text
    groups = [g["key"] for g in data["groups"]]
    assert groups[:3] == ["sound", "assist", "display"]


# ---------------------------------------------------------------- Anmeldung
def test_studio_seiten_ohne_anmeldung(studio):
    app, _device = studio
    response, body = call(app, "/studio/")
    assert response.status == 200 and b"DigiFunk" in body and "Content-Security-Policy" in response.headers
    assert call(app, "/studio/studio.js")[0].content_type.startswith("text/javascript")
    assert call(app, "/studio/icons/favorites.svg")[0].content_type == "image/svg+xml"
    assert call(app, "/studio/../web.py")[0].status == 404
    assert call(app, "/studio/icons/../web.py")[0].status == 404
    assert call(app, "/studio")[0].location == "/studio/"


def test_ohne_anmeldung_keine_daten(studio):
    app, _device = studio
    response, data = call(app, "/api/v1/session")
    device = data.pop("device")                  # seit 0.2.1.440: Art und Bereiche des Geräts, keine Daten
    assert device["kind"] == "digifunk" and "cockpit" in device["features"]
    assert data == {"configured": True, "logged_in": False, "csrf": "", "version": "0.2.1.337"}
    assert call(app, "/api/v1/settings")[0].status == 401
    assert call(app, "/api/v1/favorites")[0].status == 401


def test_kennwort_und_csrf(studio):
    app, _device = studio
    assert call(app, "/api/v1/login", {"password": "falsch"})[0].status == 403
    token, csrf = login(app)
    assert call(app, "/api/v1/session", token=token)[1]["logged_in"]
    # ändernde Aufrufe nur mit Schlüssel und als JSON
    assert call(app, "/api/v1/tune", {"talkgroup": 262}, token=token, csrf="falsch")[0].status == 403
    request = Request("POST", "/api/v1/tune", {"talkgroup": "262"}, {COOKIE: token},
                      {"content-type": "application/x-www-form-urlencoded", "x-csrf-token": csrf}, b"talkgroup=262")
    assert app.handle(request).status == 415
    assert call(app, "/api/v1/tune", {"talkgroup": 262}, token=token, csrf=csrf)[0].status == 200
    response, _ = call(app, "/api/v1/logout", {}, token=token, csrf=csrf)
    assert response.clear_cookie
    assert call(app, "/api/v1/settings", token=token)[0].status == 401


def test_koppeln_mit_einmal_code(studio):
    app, _device = studio
    code = app.studio.pairing.create()
    assert len(code) == 6 and code.isdigit()
    response, data = call(app, "/api/v1/pair", {"code": f"{code[:3]} {code[3:]}"})
    assert response.status == 200 and response.set_cookie and data["csrf"]
    assert call(app, "/api/v1/pair", {"code": code})[0].status == 403          # nur einmal
    assert pair_url("http://192.168.1.5:8090", code) == f"http://192.168.1.5:8090/studio/#pair={code}"


def test_code_laeuft_ab():
    now = [0.0]
    codes = PairingCodes(clock=lambda: now[0], seconds=120)
    code = codes.create()
    assert codes.remaining(code) == 120
    now[0] = 121
    assert not codes.consume(code)


def test_fehlversuche_sperren(studio):
    app, _device = studio
    for _ in range(5):
        call(app, "/api/v1/pair", {"code": "000000"})
    response, data = call(app, "/api/v1/login", {"password": "geheim123"})
    assert response.status == 429 and "warten" in data["error"]


# ---------------------------------------------------------------- Einstellungen
def test_einstellungen_lesen_und_aendern(studio):
    app, device = studio
    token, csrf = login(app)
    _, data = call(app, "/api/v1/settings", token=token)
    keys = [item["key"] for group in data["groups"] for item in group["items"]]
    assert "voice_enabled" in keys and "night_start" in keys and "last_channel" not in keys
    response, data = call(app, "/api/v1/settings", {"changes": {"tx_warning_seconds": 20, "night_enabled": True}},
                          token=token, csrf=csrf)
    assert response.status == 200
    assert data["previous"] == {"tx_warning_seconds": 10, "night_enabled": False}
    assert device.settings.settings.tx_warning_seconds == 20 and device.settings.settings.night_enabled
    assert device.applied == [{"tx_warning_seconds": 20, "night_enabled": True}]
    assert SettingsStore(device.settings.path.parent.parent).settings.tx_warning_seconds == 20   # gespeichert
    for wrong in ({"tx_warning_seconds": 7}, {"web_enabled": False}, {"last_channel": {}}, {"gibtsnicht": 1}):
        response, data = call(app, "/api/v1/settings", {"changes": wrong}, token=token, csrf=csrf)
        assert response.status == 400 and data["error"]


# ---------------------------------------------------------------- Gruppen und Bedienung
def test_gruppen_bearbeiten(studio):
    app, device = studio
    token, csrf = login(app)
    _, data = call(app, "/api/v1/favorites", token=token, query="network=dmr")
    assert [i["talkgroup"] for i in data["items"]] == [91, 9990, 262, 2623]
    assert data["hotlist"] == [0, None, None, None] and data["networks"] == ["dmr", "ysf"]

    def act(**body):
        return call(app, "/api/v1/favorites", {"network": "dmr", **body}, token=token, csrf=csrf)

    _, data = act(action="add", talkgroup=26232, timeslot=1, name="Hessen-Süd")
    assert data["items"][-1] == channel_dict(Channel(26232, "Hessen-Süd", 1))
    _, data = act(action="order", order=[4, 0, 1, 2, 3])
    assert [i["talkgroup"] for i in data["items"]] == [26232, 91, 9990, 262, 2623]
    assert data["hotlist"][0] == 1                       # FAV 1 bleibt bei 91
    _, data = act(action="hotlist", slot=2, index=0)
    assert data["hotlist"][:2] == [1, 0]
    _, data = act(action="timeslot", index=0)
    assert data["items"][0]["timeslot"] == 2
    _, data = act(action="rename", index=0, name="Südhessen")
    assert data["items"][0]["name"] == "Südhessen"
    response, data = act(action="call_type", index=2)
    assert response.status == 400 and "Privatruf" in data["error"]
    assert act(action="order", order=[0, 1])[0].status == 409
    assert act(action="remove", index=99)[0].status == 409
    _, data = act(action="clear_hotlist", slot=2)
    assert data["hotlist"][1] is None
    _, data = act(action="remove", index=0)
    assert len(data["items"]) == 4
    assert act(action="senden")[0].status == 400
    _, data = call(app, "/api/v1/favorites", token=token, query="network=ysf")
    assert data["items"][0]["room"] == 63


def test_waehlen_netz_lautstaerke_suche(studio):
    app, device = studio
    token, csrf = login(app)
    call(app, "/api/v1/tune", {"talkgroup": 2623}, token=token, csrf=csrf)
    call(app, "/api/v1/tune", {"network": "ysf", "index": 0}, token=token, csrf=csrf)
    assert device.tuned == [2623, ("ysf", 0)]
    assert call(app, "/api/v1/tune", {"talkgroup": "abc"}, token=token, csrf=csrf)[0].status == 400
    call(app, "/api/v1/network", {"network": "ysf"}, token=token, csrf=csrf)
    assert device.network == "ysf"
    assert call(app, "/api/v1/network", {"network": "dstar"}, token=token, csrf=csrf)[0].status == 400
    _, data = call(app, "/api/v1/volume", {"volume": 250, "muted": True}, token=token, csrf=csrf)
    assert data == {"muted": True, "volume": 250} and device.muted
    _, data = call(app, "/api/v1/tg-search", token=token, query="q=hes")
    assert data["results"] == [{"talkgroup": 2623, "name": "Hessen"}]


def test_kein_senden_ueber_das_netz(studio):
    app, _device = studio
    token, csrf = login(app)
    for path in ("/api/v1/ptt", "/api/v1/transmit", "/api/v1/tx"):
        assert call(app, path, {"on": True}, token=token, csrf=csrf)[0].status == 404
    import carendmr.digifunk.studio as studio_module

    source = open(studio_module.__file__, encoding="utf-8").read()
    assert "ptt_down" not in source and "start_tx" not in source


# ---------------------------------------------------------------- Live
def test_hub_meldet_nur_aenderungen():
    hub = StudioHub()
    assert hub.publish({"a": 1}) and not hub.publish({"a": 1})
    seq, snap = hub.latest()
    assert snap == {"a": 1}
    assert hub.wait(seq, 0.01) is None
    threading.Timer(0.05, lambda: hub.publish({"a": 2})).start()
    assert hub.wait(seq, 2.0)[1] == {"a": 2}
    hub.close()
    with pytest.raises(ConnectionAbortedError):
        hub.wait(seq + 1, 0.01)
    assert event_bytes({"x": "ä"}).startswith(b"event: state\ndata: {")


def test_heard_als_daten():
    heard = Heard("DK7EE", "Axel", "Hanau", "Germany", 262, 3.14, 7.0, 2631234)
    assert heard_dict(heard) == {"callsign": "DK7EE", "source_id": 2631234, "name": "Axel", "city": "Hanau", "country": "Germany",
                                 "talkgroup": 262, "seconds": 3.1, "duration": 7.0, "room": None}


def test_echter_server_mit_live_strom(studio):
    app, _device = studio
    server = WebServer(app, host="127.0.0.1", port=0)
    assert server.start()
    try:
        base = f"http://127.0.0.1:{server.port}"
        app.studio.hub.publish({"state": "connected", "network": "dmr"})
        request = urllib.request.Request(base + "/api/v1/login", data=b'{"password": "geheim123"}',
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5) as response:
            cookie = response.headers["Set-Cookie"].split(";")[0]
        events = urllib.request.Request(base + "/api/v1/events", headers={"Cookie": cookie})
        with urllib.request.urlopen(events, timeout=5) as stream:
            assert stream.headers["Content-Type"].startswith("text/event-stream")
            assert stream.readline() == b"event: state\n"
            assert json.loads(stream.readline()[len(b"data: "):]) == {"state": "connected", "network": "dmr"}
            stream.readline()
            app.studio.hub.publish({"state": "transmitting", "network": "dmr"})
            assert stream.readline() == b"event: state\n"
            assert b"transmitting" in stream.readline()
        with urllib.request.urlopen(base + "/studio/", timeout=5) as page:
            assert b"DigiFunk" in page.read()
    finally:
        server.stop()


def test_qr_code_und_kopplungsseite(qt):
    pytest.importorskip("segno")
    from carendmr.digifunk.pages import PairPage
    from carendmr.digifunk.studio import qr_matrix

    matrix = qr_matrix("http://192.168.1.5:8090/studio/#pair=123456")
    assert matrix and len(matrix) == len(matrix[0]) >= 29
    page = PairPage(None, "de", lambda: ("123456", ["http://digifunk.local:8090", "http://192.168.1.5:8090"]))
    assert page.code_label.text() == "123 456"
    assert page.url == "http://192.168.1.5:8090/studio/#pair=123456"
    assert not page.qr.isHidden() and "http://192.168.1.5:8090/studio" in page.info_label.text()


def test_knopf_koppeln_nur_wenn_web_laeuft(qt, tmp_path):
    from types import SimpleNamespace

    from carendmr.digifunk.pages import SettingsPage

    running = [False]
    web = SimpleNamespace(running=lambda: running[0], configured=lambda: True, addresses=lambda: ["http://x:8090"],
                          error=lambda: "", set_password=lambda t: None, sync=lambda: None,
                          pair=lambda: ("123456", ["http://x:8090"]))
    page = SettingsPage(None, "de", SettingsStore(tmp_path), section="setup", web=web)
    assert page.web_pair_button.isHidden()
    running[0] = True
    page.update_texts()
    assert not page.web_pair_button.isHidden()


@pytest.fixture
def qt():
    from tests.test_digifunk_panel_021225 import qt as panel_qt  # noqa: F401

    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------- mit dem echten Hauptfenster
def test_fenster_verbindet_das_studio(qt, tmp_path):
    from tests.test_digifunk_menu_021221 import make_window

    window, backend, radio = make_window(tmp_path)
    try:
        app = window.web_app
        app.auth.set_password("geheim123")
        assert app.studio.bridge is not None
        snapshot = window.studio_snapshot()
        assert snapshot["networks"] == ["dmr"] and "rev" in snapshot and "wifi" in snapshot
        json.dumps(snapshot)                                   # muss als JSON gehen
        bridge = app.studio.bridge
        editor = bridge.favorites("dmr")
        editor.seed_defaults()
        editor.add(26232)
        count = len(editor.favorites())
        editor.reorder([count - 1, *range(count - 1)])
        assert bridge.favorites("dmr").favorites()[0].talkgroup == 26232
        bridge.favorites("dmr").rename(0, "  Hessen   Süd ")
        assert bridge.favorites("dmr").favorites()[0].name == "Hessen Süd"
        bridge.select("dmr", 0)
        assert radio.channel.talkgroup == 26232
        token, csrf = login(app)
        box = {}
        worker = threading.Thread(target=lambda: box.update(result=call(
            app, "/api/v1/settings", {"changes": {"rx_bass_db": 3, "main_tab": "spectrum"}}, token=token, csrf=csrf)))
        worker.start()
        while worker.is_alive():                   # wie der Anzeigetakt: Arbeit im Qt-Thread abholen
            window.web_bridge.run_pending()
            worker.join(0.01)
        response, data = box["result"]
        assert response.status == 200, data
        assert window.settings.settings.main_tab == "spectrum" and window.settings.settings.rx_bass_db == 3
    finally:
        window.close()


def test_tg_suche_in_der_namensliste(tmp_path):
    from carendmr.digifunk.tg_names import TalkgroupBook as TalkgroupNames

    names = TalkgroupNames(tmp_path)
    names.path.parent.mkdir(parents=True, exist_ok=True)
    names.path.write_text(json.dumps({"262": "Deutschland", "2623": "Hessen", "26232": "Hessen Süd",
                                      "91": "Worldwide"}), encoding="utf-8")
    assert names.search("262")[:3] == [(262, "Deutschland"), (2623, "Hessen"), (26232, "Hessen Süd")]
    assert names.search("hessen") == [(2623, "Hessen"), (26232, "Hessen Süd")]
    assert names.search("") == []
