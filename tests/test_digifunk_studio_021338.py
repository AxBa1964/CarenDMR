"""0.2.1.338: DigiFunk Studio Stufe 2 – Leute, Stationen, WLAN, Tasten, Sicherung, Verlauf/Rückgängig."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from carendmr.digifunk.bindings import CASE_BUTTONS, KeyBindings
from carendmr.digifunk.blocklist import Blocklist
from carendmr.digifunk.callwatch import Watchlist
from carendmr.digifunk.friends import FriendList
from carendmr.digifunk.menu_services import FavoritesEditor
from carendmr.digifunk.net_favorites import NetworkFavorites
from carendmr.digifunk.packages import PackageError, PackageService
from carendmr.digifunk.rounds import RoundsStore
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.stations import StationBook
from carendmr.digifunk.studio import StudioBridge
from carendmr.digifunk.studio_care import CareBridge
from carendmr.digifunk.studio_journal import ChangeJournal, JournalError
from carendmr.digifunk.web import DigiFunkWebApp
from carendmr.digifunk.wifi_profiles import WifiProfiles
from tests.test_digifunk_studio_021337 import _web_bridge, call, login, qt  # noqa: F401 (Fixture)
from tests.test_digifunk_wlan_021336 import FakeNmcli


class CareDevice:
    """DigiFunk mit echten Diensten auf Dateien; Qt-Thread = sofort ausführen."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / "config").mkdir(parents=True, exist_ok=True)
        (root / "config" / "brandmeister.local.json").write_text(json.dumps(
            {"callsign": "DK7EE", "dmr_id": 2632198, "password": "streng-geheim", "host": "master2.bm262.de"}),
            encoding="utf-8")
        self.settings = SettingsStore(root)
        self.favorites = NetworkFavorites(root)
        self.friends = FriendList(root)
        self.watch = Watchlist(root)
        self.block = Blocklist(root)
        self.bindings = KeyBindings(root)
        self.rounds = RoundsStore(root)
        self.nmcli = FakeNmcli()
        self.wifi = WifiProfiles(runner=self.nmcli, which=lambda name: "/usr/bin/nmcli")
        self.journal = ChangeJournal(root)
        self.busy = ""
        self.reloaded: list[tuple] = []
        self.switched: list[str] = []
        self.restarted = 0
        self.synced = 0
        self.applied: list[dict] = []

    def editor(self, network: str):
        return FavoritesEditor(self.favorites, network)

    def reload(self, areas) -> bool:
        self.reloaded.append(tuple(areas))
        areas = set(areas)
        if "settings" in areas:
            self.settings.settings = self.settings._load()
        if areas & {"dmr", "ysf"}:
            self.favorites.reload()
        if "friends" in areas:
            self.friends.reload()
        if "watch" in areas:
            self.watch.reload()
        if "block" in areas:
            self.block.reload()
        if "keys" in areas:
            self.bindings.load()
        return "station" in areas

    def packages(self):
        return PackageService(self.root, self.favorites, self.rounds, media_roots=())

    def care(self) -> CareBridge:
        def restart():
            self.restarted += 1

        def sync():
            self.synced += 1

        return CareBridge(
            journal=self.journal, reload=self.reload, friends=self.friends, watch=self.watch, block=self.block,
            sync_people=sync, last_seen=lambda call, dmr_id: None, suggest_name=lambda text: "Andreas",
            stations=lambda: StationBook(self.root), switch_station=self.switched.append,
            wifi=self.wifi, radio_busy=lambda: self.busy, bindings=lambda: self.bindings,
            buttons=lambda: CASE_BUTTONS, knob_reverse=lambda: self.settings.settings.knob_reverse,
            set_knob_reverse=lambda value: self.settings.update(knob_reverse=value),
            packages=self.packages, restart=restart)

    def bridge(self) -> StudioBridge:
        return StudioBridge(
            call=lambda work: work(), settings=self.settings, apply_settings=self.applied.append,
            favorites=self.editor, networks=lambda: ("dmr", "ysf"), select=lambda net, index: None,
            tune=lambda tg: None, use_network=lambda net: None, version="0.2.1.338", care=self.care())


@pytest.fixture
def care(tmp_path):
    device = CareDevice(tmp_path)
    app = DigiFunkWebApp(tmp_path, _web_bridge())
    app.auth.set_password("geheim123")
    app.studio.bridge = device.bridge()
    token, csrf = login(app)

    def post(path, body):
        return call(app, "/api/v1" + path, body, token=token, csrf=csrf)

    def get(path, query=""):
        return call(app, "/api/v1" + path, token=token, query=query)

    return device, post, get, app


# ---------------------------------------------------------------- Journal
def test_journal_merkt_aenderung_und_nimmt_sie_zurueck(tmp_path):
    (tmp_path / "config").mkdir()
    target = tmp_path / "config" / "digifunk_sperrliste.local.json"
    journal = ChangeJournal(tmp_path)
    _result, entry = journal.change(("block",), "Sperrliste: DL1ABC", lambda: target.write_text("eins"))
    assert entry is not None and entry.source == "browser" and journal.undoable(entry)
    undo = journal.undo(entry.id)
    assert not target.exists()                       # vorher gab es die Datei nicht
    assert undo.text.startswith("Rückgängig:") and journal.undoable(undo)
    journal.undo(undo.id)                            # Rückgängig vom Rückgängig
    assert target.read_text() == "eins"
    with pytest.raises(JournalError):
        journal.undo(entry.id)                       # schon zurückgenommen
    texts = [e["text"] for e in journal.entries()]
    assert texts[-1] == "Sperrliste: DL1ABC" and len(texts) == 3


def test_journal_schuetzt_spaetere_aenderungen(tmp_path):
    (tmp_path / "config").mkdir()
    target = tmp_path / "config" / "digifunk_tasten.local.json"
    journal = ChangeJournal(tmp_path)
    _r, first = journal.change(("keys",), "erste", lambda: target.write_text("1"))
    _r, second = journal.change(("keys",), "zweite", lambda: target.write_text("2"))
    assert not journal.undoable(first) and journal.undoable(second)
    with pytest.raises(JournalError, match="später"):
        journal.undo(first.id)
    journal.undo(second.id)
    assert target.read_text() == "1" and journal.undoable(first)


def test_journal_erkennt_aenderungen_am_geraet(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    settings = config / "digifunk.local.json"
    settings.write_text(json.dumps({"volume": 100, "language": "de"}))
    journal = ChangeJournal(tmp_path)
    settings.write_text(json.dumps({"volume": 150, "language": "de", "last_channel": {"tg": 262}}))
    assert journal.scan() == []                      # Lautstärke und letzter Kanal: kein Eintrag
    (config / "digifunk_funkfreunde.local.json").write_text('{"friends": []}')
    found = journal.scan()
    assert len(found) == 1 and found[0].source == "device" and found[0].text == "Am Gerät: Funkfreunde geändert"
    assert journal.undoable(found[0])
    journal.undo(found[0].id)
    assert not (config / "digifunk_funkfreunde.local.json").exists()
    # Verlauf bleibt nach Neustart lesbar, Rückgängig nicht mehr
    again = ChangeJournal(tmp_path)
    assert [e["text"] for e in again.entries()][-1] == "Am Gerät: Funkfreunde geändert"
    assert not any(e["undo"] for e in again.entries())


def test_journal_ohne_rueckgaengig_fuer_station(tmp_path):
    (tmp_path / "config").mkdir()
    journal = ChangeJournal(tmp_path)
    _r, entry = journal.change(("station",), lambda: "Station geändert",
                               lambda: (tmp_path / "config" / "brandmeister.local.json").write_text("x"),
                               undoable=False)
    assert entry.text == "Station geändert" and not journal.undoable(entry)


# ---------------------------------------------------------------- Leute
def test_leute_eintragen_aendern_entfernen(care):
    device, post, get, _app = care
    response, data = post("/people", {"action": "friend_add", "station": "do4adk", "name": "Andreas"})
    assert response.status == 200, data
    assert data["friends"][0]["label"] == "DO4ADK · Andreas" and data["friends"][0]["notify"] is True
    assert data["change"]["text"] == "Funkfreunde: DO4ADK · Andreas eingetragen" and data["change"]["undo"]
    assert device.synced == 1
    _r, data = post("/people", {"action": "friend_notify", "index": 0, "notify": False})
    assert data["friends"][0]["notify"] is False and not device.friends.wanted()
    _r, data = post("/people", {"action": "watch_add", "station": "DL0ABC"})
    _r, data = post("/people", {"action": "block_add", "station": "2621234"})
    assert [e["label"] for e in data["watch"]] == ["DL0ABC"] and data["block"][0]["dmr_id"] == 2621234
    assert device.block.blocked(source_id=2621234)
    _r, data = post("/people", {"action": "watch_add", "station": "dl0abc"})
    assert [e["label"] for e in data["watch"]] == ["DL0ABC"]                      # nicht doppelt
    response, data = post("/people", {"action": "friend_add", "station": "DO4ADK"})
    assert response.status == 400 and "schon" in data["error"]
    response, data = post("/people", {"action": "block_remove", "index": 7})
    assert response.status == 409
    _r, data = get("/people/suggest", "q=DO4ADK")
    assert data["name"] == "Andreas"


def test_leute_rueckgaengig_laedt_liste_neu(care):
    device, post, get, _app = care
    _r, data = post("/people", {"action": "block_add", "station": "DL1ABC"})
    response, undo = post("/undo", {"id": data["change"]["id"]})
    assert response.status == 200, undo
    assert not device.block.blocked(callsign="DL1ABC") and ("block",) in device.reloaded
    _r, data = get("/people")
    assert data["block"] == []
    response, again = post("/undo", {"id": data.get("change") or undo["change"]["id"]})
    assert response.status == 200 and device.block.blocked(callsign="DL1ABC")


# ---------------------------------------------------------------- Stationen
def test_stationen_ohne_kennwort_im_browser(care):
    device, post, get, _app = care
    _r, data = post("/stations", {"action": "add", "callsign": "dk7ee", "dmr_id": "2632198", "password": "pw1"})
    _r, data = post("/stations", {"action": "add", "callsign": "DO1XYZ", "dmr_id": "2631234", "password": "pw2"})
    assert [s["callsign"] for s in data["stations"]] == ["DK7EE", "DO1XYZ"] and data["stations"][0]["active"]
    assert "pw" not in json.dumps(data)
    second = data["stations"][1]["id"]
    _r, data = post("/stations", {"action": "update", "id": second, "callsign": "DO1XYZ", "dmr_id": "263123402",
                                  "password": ""})
    assert data["stations"][1]["hotspot_suffix"] == 2
    assert json.loads((device.root / "config" / "digifunk_stationen.local.json").read_text())["stations"][1][
        "password"] == "pw2"                                     # leeres Kennwort = bleibt
    device.busy = "transmitting"
    response, data = post("/stations", {"action": "switch", "id": second})
    assert response.status == 409 and device.switched == []
    device.busy = ""
    response, data = post("/stations", {"action": "switch", "id": second})
    assert data == {"restarting": True} and device.switched == [second]
    _r, data = get("/history")
    assert any("Station gewechselt auf DO1XYZ" in e["text"] for e in data["entries"])
    response, data = post("/stations", {"action": "remove", "id": data and "1"})
    assert response.status == 400 and "aktive" in data["error"]


# ---------------------------------------------------------------- WLAN
def test_wlan_liste_suche_und_rangfolge(care):
    device, post, get, _app = care
    _r, data = get("/wifi")
    assert data["available"] and [p["name"] for p in data["profiles"]] == ["Zuhause", "Handy"]
    assert data["state"]["ssid"] == "FritzBox: DK7EE" and "psk" not in json.dumps(data)
    _r, data = get("/wifi/scan")
    assert [n["ssid"] for n in data["networks"]][:2] == ["FritzBox: DK7EE", "OV-Gast"]
    _r, data = post("/wifi", {"action": "order", "order": ["u-phone", "u-home"]})
    assert [p["name"] for p in data["profiles"]] == ["Handy", "Zuhause"] and data["change"]["text"] == "WLAN-Rangfolge geändert"
    response, data = post("/wifi", {"action": "order", "order": ["u-phone"]})
    assert response.status == 409


def test_wlan_wechsel_nicht_beim_senden_und_mit_rueckfrage(care):
    device, post, get, _app = care
    device.busy = "transmitting"
    response, data = post("/wifi", {"action": "connect", "uuid": "u-phone"})
    assert response.status == 409 and "gesendet" in data["error"] and device.nmcli.active == "u-home"
    device.busy = "connected"
    response, data = post("/wifi", {"action": "connect", "uuid": "u-phone"})
    assert response.status == 409 and data["confirm"] is True and device.nmcli.active == "u-home"
    response, data = post("/wifi", {"action": "connect", "uuid": "u-phone", "confirm": True})
    assert response.status == 200 and device.nmcli.active == "u-phone"
    # Umbenennen braucht keine Rückfrage
    _r, data = post("/wifi", {"action": "rename", "uuid": "u-home", "name": "Daheim"})
    assert "Daheim" in [p["name"] for p in data["profiles"]]


def test_wlan_neues_netz_mit_art(care):
    device, post, get, _app = care
    response, data = post("/wifi", {"action": "add", "ssid": "OV-Gast", "kind": "club", "password": "ovpasswort",
                                    "security": "psk"})
    assert response.status == 200, data
    added = next(p for p in data["profiles"] if p["ssid"] == "OV-Gast")
    assert added["name"] == "OV" and added["priority"] == 30 and added["active"]
    response, data = post("/wifi", {"action": "add", "ssid": "X", "password": "kurz"})
    assert response.status == 400 and "8 Zeichen" in data["error"]


def test_wlan_ohne_networkmanager(care, tmp_path):
    device, post, get, app = care
    app.studio.bridge.care.wifi = WifiProfiles(runner=device.nmcli, which=lambda name: None)
    _r, data = get("/wifi")
    assert data == {"available": False, "profiles": [], "state": None}


# ---------------------------------------------------------------- Tasten
def test_tasten_belegen_der_letzte_gewinnt(care):
    device, post, get, _app = care
    _r, data = get("/keys")
    assert [b["id"] for b in data["buttons"]] == list(CASE_BUTTONS)
    assert data["buttons"][0]["short"]["action"] == "hotlist_1"
    assert not any(a["value"] == "ptt" for a in data["actions"])        # PTT ist fest
    _r, data = post("/keys", {"action": "assign", "button": "FN", "press": "short", "value": "hotlist_1"})
    fn = next(b for b in data["buttons"] if b["id"] == "FN")
    assert fn["short"]["action"] == "hotlist_1" and data["buttons"][0]["short"]["action"] == "none"
    assert "vorher auf F1 short" in data["change"]["text"]
    _r, undo = post("/undo", {"id": data["change"]["id"]})
    assert device.bindings.action_for("F1").value == "hotlist_1" and device.bindings.action_for("FN").value == "none"
    response, data = post("/keys", {"action": "assign", "button": "PTT", "press": "short", "value": "menu"})
    assert response.status == 400
    response, data = post("/keys", {"action": "assign", "button": "F1", "press": "short", "value": "ptt"})
    assert response.status >= 400 or device.bindings.action_for("F1").value != "ptt"
    _r, data = post("/keys", {"action": "knob_reverse", "value": True})
    assert data["knob_reverse"] is True and device.settings.settings.knob_reverse
    _r, data = post("/keys", {"action": "reset"})
    assert device.bindings.action_for("F1").value == "hotlist_1"


# ---------------------------------------------------------------- Sicherung
def test_sicherung_vorschau_laden_und_rueckgaengig(care):
    device, post, get, _app = care
    editor = device.editor("dmr")
    editor.add(2623, name="Hessen")
    _r, data = post("/backup", {"action": "save_package", "name": "Zuhause"})
    assert data["packages"][0]["name"] == "Zuhause" and data["packages"][0]["favorites"] >= 1
    package_id = data["packages"][0]["id"]
    editor.add(26232, name="Nordhessen")
    editor.remove(next(i for i, c in enumerate(editor.favorites()) if c.talkgroup == 2623))
    _r, preview = get("/backup/preview", f"id={package_id}")
    assert "Hessen (2623)" in preview["favorites"]["added"]
    assert "Nordhessen (26232)" in preview["favorites"]["removed"]
    assert preview["parts"][0] == "Favoriten und Hotlist"
    response, data = post("/backup", {"action": "apply", "id": package_id})
    assert response.status == 200, data
    talkgroups = [c.talkgroup for c in device.editor("dmr").favorites()]
    assert 2623 in talkgroups and 26232 not in talkgroups
    assert data["change"]["undo"] and "„Zuhause“ geladen" in data["change"]["text"]
    assert any(p["name"].startswith("Vorher") for p in data["packages"])       # vorher gesichert
    _r, undo = post("/undo", {"id": data["change"]["id"]})
    talkgroups = [c.talkgroup for c in device.editor("dmr").favorites()]
    assert 26232 in talkgroups and 2623 not in talkgroups


def test_sicherung_ohne_kennwort_herunterladen_und_hochladen(care):
    device, post, get, _app = care
    _r, data = post("/backup", {"action": "save_backup"})
    backup = next(p for p in data["packages"] if p["kind"] == "sicherung")
    response, body = get("/backup/download", f"id={backup['id']}")
    assert response.download_name == backup["id"] and "streng-geheim" not in json.dumps(body)
    assert body["files"]["brandmeister.local.json"]["callsign"] == "DK7EE"
    _r, preview = get("/backup/preview", f"id={backup['id']}")
    assert preview["station"] == "DK7EE" and "Station" in preview["parts"]
    response, data = post("/backup", {"action": "upload", "file_name": "Urlaub.json", "content": json.dumps(body)})
    assert response.status == 200 and any(p["id"] == "Urlaub.json" for p in data["packages"])
    response, data = post("/backup", {"action": "upload", "file_name": "x.json", "content": "{\"a\": 1}"})
    assert response.status == 400 and "kein CarenDMR-Paket" in data["error"]
    for bad in ("../config/brandmeister.local.json", "Automatisch/../../x.json", "/etc/passwd"):
        response, data = get("/backup/download", f"id={bad}")
        assert response.status == 404, bad


def test_sicherung_backup_laden_braucht_neustart(care):
    device, post, get, _app = care
    _r, data = post("/backup", {"action": "save_backup"})
    backup = next(p for p in data["packages"] if p["kind"] == "sicherung")
    response, data = post("/backup", {"action": "apply", "id": backup["id"]})
    assert response.status == 200 and data["restart"] is True
    response, data = post("/restart", {})
    assert data == {"restarting": True} and device.restarted == 1
    device.busy = "transmitting"
    response, data = post("/restart", {})
    assert response.status == 409 and device.restarted == 1


def test_automatische_sicherung_behaelt_sieben(tmp_path):
    device = CareDevice(tmp_path)
    today = [datetime(2026, 12, 1, 3, 5)]
    service = PackageService(tmp_path, device.favorites, device.rounds, media_roots=(), clock=lambda: today[0])
    for day in range(1, 11):
        today[0] = datetime(2026, 12, day, 3, 5)
        service.auto_backup()
    autos = service.list_auto()
    assert len(autos) == 7 and autos[0].created.startswith("2026-12-10")
    assert service.last_auto_day() == "2026-12-10"
    assert service.list() == ()                                    # nicht im normalen Archiv
    assert service.find(service.file_id(autos[0])).path == autos[0].path
    with pytest.raises(PackageError):
        service.find("Automatisch/../../config/x.json")


# ---------------------------------------------------------------- Gruppen und Einstellungen aus Stufe 1
def test_gruppen_und_einstellungen_stehen_im_verlauf(care):
    device, post, get, _app = care
    _r, data = post("/favorites", {"network": "dmr", "action": "add", "talkgroup": 26232, "name": "Nordhessen"})
    assert data["change"]["text"] == "Gruppen DMR: 26232 Nordhessen hinzugefügt"
    _r, data = post("/settings", {"changes": {"volume_step": 25}})
    assert data["change"]["text"].startswith("Einstellung: ") and data["change"]["undo"]
    _r, undo = post("/undo", {"id": data["change"]["id"]})
    assert device.settings.settings.volume_step != 25 and ("settings",) in device.reloaded
    _r, history = get("/history")
    texts = [e["text"] for e in history["entries"]]
    assert texts[0].startswith("Rückgängig: Einstellung") and "Gruppen DMR: 26232 Nordhessen hinzugefügt" in texts


def test_stufe2_braucht_anmeldung_und_csrf(care):
    device, post, get, app = care
    for path in ("/people", "/keys", "/backup", "/history", "/wifi", "/stations"):
        response, _data = call(app, "/api/v1" + path)
        assert response.status == 401, path
    token, csrf = login(app)
    response, data = call(app, "/api/v1/people", {"action": "block_add", "station": "DL1ABC"}, token=token,
                          csrf="falsch")
    assert response.status == 403 and not device.block.blocked(callsign="DL1ABC")


# ---------------------------------------------------------------- Oberfläche
def test_oberflaeche_hat_alle_bereiche():
    webapp = Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "webapp"
    html = (webapp / "index.html").read_text(encoding="utf-8")
    script = (webapp / "studio.js").read_text(encoding="utf-8")
    for route in ("tasten", "einrichtung", "sicherung", "verlauf"):
        assert f'href="#/{route}"' in html and f'id="view-{route}"' in html
        assert f'"{route}"' in script
    # 0.2.1.341: „Leute“ heißt jetzt wie die Kacheln am Gerät – Funkfreunde und Ausguck (eine Ansicht)
    for route in ("funkfreunde", "ausguck"):
        assert f'href="#/{route}"' in html and f'"{route}"' in script
    assert 'id="view-leute"' in html
    assert ".innerHTML" not in script and "/undo" in script
    assert '"/ptt"' not in script and "/transmit" not in script


def test_fenster_verdrahtet_stufe2():
    source = (Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "window.py").read_text(encoding="utf-8")
    assert "care=self.studio_care_bridge()" in source
    assert "def studio_reload(self, areas)" in source and "journal.scan(self.language)" in source
    assert "self.auto_backup_tick()" in source


def test_echtes_fenster_pflege_und_rueckgaengig(qt, tmp_path):
    import threading

    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    try:
        app = window.web_app
        app.auth.set_password("geheim123")
        assert app.studio.bridge.care is not None
        token, csrf = login(app)

        def run(path, body=None, query=""):
            box = {}
            worker = threading.Thread(target=lambda: box.update(result=call(
                app, "/api/v1" + path, body, token=token, csrf=csrf, query=query)))
            worker.start()
            while worker.is_alive():               # wie der Anzeigetakt: Arbeit im Qt-Thread abholen
                window.web_bridge.run_pending()
                worker.join(0.01)
            return box["result"]

        response, data = run("/people", {"action": "watch_add", "station": "DL1ABC"})
        assert response.status == 200, data
        assert window.callwatch.watchlist.matches(callsign="DL1ABC")
        response, data = run("/undo", {"id": data["change"]["id"]})
        assert response.status == 200, data
        assert not window.callwatch.watchlist.matches(callsign="DL1ABC")
        response, data = run("/keys", {"action": "assign", "button": "F9", "press": "long", "value": "menu"})
        assert response.status == 200, data
        assert window.bindings.action_for("F9", "long").value == "menu"
        response, data = run("/backup", {"action": "save_backup"})
        assert response.status == 200, data
        response, data = run("/history")
        assert any(e["text"].startswith("Taste F9 lang") for e in data["entries"])
        snapshot = window.studio_snapshot()
        assert snapshot["rev"]["history"] >= 3 and snapshot["last_change"]["id"] == snapshot["rev"]["history"]
        # Am Gerät geändert → steht im Verlauf (Quelle Gerät)
        window.friendwatch.watchlist.add("DO4ADK", "Andreas")
        found = window.studio_journal.scan()
        assert found and found[0].source == "device" and found[0].areas == ("friends",)
        # Nächtliche Sicherung: einmal am Tag, nicht vor 3 Uhr
        from datetime import datetime

        before = len(window.package_service().list_auto())        # beim Start schon eine (nach 3 Uhr)
        window._auto_backup_day = ""
        assert not window.auto_backup_tick(datetime(2099, 12, 13, 2, 0))
        assert window.auto_backup_tick(datetime(2099, 12, 13, 3, 1))
        assert not window.auto_backup_tick(datetime(2099, 12, 13, 4, 0))
        assert len(window.package_service().list_auto()) == before + 1
    finally:
        window.close()
