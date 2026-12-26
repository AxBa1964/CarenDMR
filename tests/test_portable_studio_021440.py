"""0.2.1.440: DigiFunk Studio fürs Portable – ein Studio, Gerät meldet seine Bereiche."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from carendmr.digifunk.studio import DIGIFUNK_FEATURES, device_info
from carendmr.digifunk.web import COOKIE, Request
from carendmr.portable import pages
from carendmr.portable.studio import (
    DEVICE,
    DeviceApi,
    LocalInterfaces,
    PortableStudio,
    SettingsApi,
    heard_entry,
    interface_addresses,
    throttled_text,
)

IP_OUTPUT = """1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever
3: wlan0    inet 192.168.1.40/24 brd 192.168.1.255 scope global dynamic wlan0\\       valid_lft 80000sec
5: ppp0    inet 10.120.4.7 peer 10.64.64.64/32 scope global ppp0\\       valid_lft forever
6: usb0    inet 192.168.0.100/24 brd 192.168.0.255 scope global usb0\\       valid_lft forever
3: wlan0    inet6 fe80::1234:5678/64 scope link \\       valid_lft forever preferred_lft forever
"""


def runner(args):
    if args[:2] == ["ip", "-o"]:
        return 0, IP_OUTPUT
    if args[0] == "vcgencmd":
        return 0, "throttled=0x50000\n"
    return 1, ""


# ---------------------------------------------------------------- Nachbildung des Geräts
class FakeFavorites:
    def __init__(self):
        from carendmr.box.favorites import BoxChannel

        self.items = [BoxChannel(91, "Weltweit"), BoxChannel(262, "Deutschland"), BoxChannel(2623, "Hessen")]
        self.hot = [self.items[0], None, None, None]

    def load(self):
        pass

    def favorites(self, network):
        return tuple(self.items)

    def hotlist(self, network):
        return tuple(self.hot)

    def add_favorite(self, network, channel):
        self.items.append(channel)
        return channel

    def remove_favorite(self, network, index):
        del self.items[index]

    def reorder(self, network, order):
        self.items[:] = [self.items[i] for i in order]

    def update_favorite(self, network, index, channel):
        self.items[index] = channel

    def assign_hotlist(self, network, slot, index):
        self.hot[slot - 1] = self.items[index]

    def clear_hotlist(self, network, slot):
        self.hot[slot - 1] = None


class FakeOperation:
    talkgroup = 262
    call_type = "group"
    timeslot = 2
    ready = True
    transmitting = False
    receive_muted = False

    def current_call(self):
        return SimpleNamespace(source_id=2621234, talkgroup=262, elapsed_seconds=4.2,
                               contact=SimpleNamespace(callsign="DL1ABC", display_name="Peter", city="Kassel",
                                                       country="Germany"))

    def recent_heard(self, count):
        return (SimpleNamespace(callsign="DO2XYZ", source_id=2625555, name="Sabine", city="Mainz", country="Germany",
                                talkgroup=262, ended_at="2026-12-26T10:00:00+00:00", duration_seconds=12.0),)

    def set_receive_muted(self, value):
        self.receive_muted = value


class FakeActions:
    def __init__(self):
        self._fav = FakeFavorites()
        self.operation = FakeOperation()
        self.level = 6
        self.calls = []
        self._browse_index = -1

    def volume_level(self):
        return self.level, 20

    def set_volume_level(self, level):
        self.level = level

    def favorite_name(self, tg):
        return {262: "Deutschland"}.get(tg, "")

    def select_browsed(self):
        self.calls.append(("select", self._browse_index))

    def tg_entry_finish(self, digits):
        self.calls.append(("tg", digits))

    def clear_receive_mute(self):
        self.operation.receive_muted = False


class Rows:
    """Quelle wie PortableSettings/OperationSettings: values() und change(key, step)."""

    def __init__(self):
        self.mic = 20
        self.tones = "leise"
        self.changes = []

    def values(self):
        return (("mic", f"{self.mic:+d} dB", False), ("tones", self.tones.capitalize(), self.tones != "aus"),
                ("mictest", "Starten (3 s)", False))

    def change(self, key, step=0):
        self.changes.append((key, step))
        if key == "mic":
            self.mic += 2 * step
        elif key == "tones":
            self.tones = {"leise": "laut", "laut": "aus", "aus": "leise"}[self.tones]


ROWS = (("mic", "Mikrofon", "step"), ("tones", "Töne", "toggle"), ("mictest", "Mikrofontest", "toggle"))


@pytest.fixture
def portable(tmp_path, monkeypatch):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    actions = FakeActions()
    studio.attach(actions)
    sound = Rows()
    studio.app.studio.bridge.settings_api = SettingsApi((("sound", "Klang", sound, lambda: ROWS),))
    studio.app.auth.set_password("geheim123")
    return studio, actions, sound


def call(app, path, body=None, *, token="", csrf="", query=""):
    headers, raw = {}, b""
    if body is not None:
        headers = {"content-type": "application/json", "x-csrf-token": csrf}
        raw = json.dumps(body).encode()
    response = app.handle(Request("POST" if body is not None else "GET", path, {}, {COOKIE: token} if token else {},
                                  headers, raw, query))
    data = json.loads(response.body) if "json" in response.content_type else response.body
    return response, data


def pair(studio):
    code = studio.pair()
    response, data = call(studio.app, "/api/v1/pair", {"code": code})
    assert response.status == 200, data
    return response.set_cookie, data["csrf"]


# ---------------------------------------------------------------- Gerät und Bereiche
def test_digifunk_bleibt_wie_bisher():
    info = device_info(None)
    assert info["kind"] == "digifunk"
    assert set(info["features"]) == set(DIGIFUNK_FEATURES)
    assert {"runden", "aufnahmen", "spektrum", "logbuch", "stationen"} <= set(info["features"])


def test_portable_meldet_nur_seine_bereiche(portable):
    studio, _actions, _sound = portable
    response, data = call(studio.app, "/api/v1/session")
    assert data["device"]["kind"] == "portable"
    assert data["device"]["features"] == list(DEVICE["features"])
    assert "runden" not in data["device"]["features"] and "aufnahmen" not in data["device"]["features"]
    assert data["configured"] is True           # Koppeln geht auch ohne eigenes Kennwort


def test_koppeln_mit_code_vom_display(portable):
    studio, _actions, _sound = portable
    token, csrf = pair(studio)
    assert token and csrf
    # Code gilt nur einmal
    response, _data = call(studio.app, "/api/v1/pair", {"code": studio._pair[0]})
    assert response.status == 403


def test_kennwort_der_box_web_verwaltung(portable):
    studio, _actions, _sound = portable
    response, data = call(studio.app, "/api/v1/login", {"password": "geheim123"})
    assert response.status == 200, data


# ---------------------------------------------------------------- Cockpit und Gruppen
def test_zustand_fuers_cockpit(portable):
    studio, _actions, _sound = portable
    snap = studio.snapshot()
    assert snap["state"] == "connected" and snap["networks"] == ["dmr"]
    assert snap["channel"]["talkgroup"] == 262 and snap["channel"]["name"] == "Deutschland"
    assert snap["current"]["callsign"] == "DL1ABC"
    assert snap["recent"][0]["callsign"] == "DO2XYZ" and snap["recent"][0]["seconds"] > 0
    assert snap["volume"] == 6 and snap["volume_levels"] == 20
    assert any(k == "Version" for k, _v in snap["facts"])


def test_waehlen_lautstaerke_stumm(portable):
    studio, actions, _sound = portable
    token, csrf = pair(studio)
    response, _ = call(studio.app, "/api/v1/volume", {"volume": 25}, token=token, csrf=csrf)
    assert response.status == 200 and actions.level == 20          # höchstens 20 Stufen
    call(studio.app, "/api/v1/volume", {"muted": True}, token=token, csrf=csrf)
    assert actions.operation.receive_muted is True
    call(studio.app, "/api/v1/tune", {"talkgroup": 2623}, token=token, csrf=csrf)
    call(studio.app, "/api/v1/tune", {"network": "dmr", "index": 1}, token=token, csrf=csrf)
    import time

    for _ in range(50):
        if len(actions.calls) == 2:
            break
        time.sleep(0.01)
    assert ("tg", "2623") in actions.calls and ("select", 1) in actions.calls


def test_gruppen_bearbeiten(portable):
    studio, actions, _sound = portable
    token, csrf = pair(studio)
    response, data = call(studio.app, "/api/v1/favorites", query="network=dmr", token=token)
    assert [i["talkgroup"] for i in data["items"]] == [91, 262, 2623]
    response, data = call(studio.app, "/api/v1/favorites", {"network": "dmr", "action": "add", "talkgroup": 9990},
                          token=token, csrf=csrf)
    assert response.status == 200, data
    assert data["items"][-1]["call_type"] == "private"                 # Papagei automatisch privat
    response, data = call(studio.app, "/api/v1/favorites", query="network=ysf", token=token)
    assert response.status == 400


def test_kein_senden_ueber_das_netz(portable):
    studio, _actions, _sound = portable
    token, csrf = pair(studio)
    for path in ("/api/v1/ptt", "/api/v1/transmit"):
        response, _ = call(studio.app, path, {}, token=token, csrf=csrf)
        assert response.status == 404


# ---------------------------------------------------------------- Einstellungen
def test_einstellungen_wie_am_geraet(portable):
    studio, _actions, sound = portable
    token, csrf = pair(studio)
    _response, data = call(studio.app, "/api/v1/settings", token=token)
    items = data["groups"][0]["items"]
    assert [i["key"] for i in items] == ["sound.mic", "sound.tones"]        # Mikrofontest nur am Gerät
    assert items[0]["kind"] == "step" and items[1]["kind"] == "cycle"
    response, data = call(studio.app, "/api/v1/settings", {"changes": {"sound.mic": 1}}, token=token, csrf=csrf)
    assert response.status == 200 and sound.mic == 22
    assert data["groups"][0]["items"][0]["value"] == "+22 dB"
    response, data = call(studio.app, "/api/v1/settings", {"changes": {"sound.tones": True}}, token=token, csrf=csrf)
    assert sound.tones == "laut"
    response, data = call(studio.app, "/api/v1/settings", {"changes": {"sound.mic": 5}}, token=token, csrf=csrf)
    assert response.status == 400
    response, data = call(studio.app, "/api/v1/settings", {"changes": {"sound.mictest": 1}}, token=token, csrf=csrf)
    assert response.status == 400


def test_alle_seiten_des_geraets_im_studio(tmp_path):
    """Neue Zeilen auf Klang/Betrieb/Tasten erscheinen im Studio von selbst (gleiche Zeilenliste)."""
    from carendmr.portable.operation_settings import KEY_ROWS, ROWS as OP_ROWS
    from carendmr.portable.settings import ROWS as SOUND_ROWS

    assert pages.page_rows(pages.SOUND) == SOUND_ROWS
    assert pages.page_rows(pages.OPERATION) == OP_ROWS
    assert pages.page_rows(pages.KEYS) == KEY_ROWS


# ---------------------------------------------------------------- Gerät, LTE, System
class FakeLte:
    installed = True
    busy = False
    mode = "auto"
    message = ""

    def __init__(self):
        self.set = []

    def lines(self):
        return (("Modus", "Automatisch"), ("LTE", "verbunden"))

    def set_mode(self, mode):
        self.set.append(mode)
        self.mode = mode
        return True


class FakeSystem:
    busy = False
    update_ready = False

    def __init__(self):
        self.checked = 0

    def lines(self):
        return (("Version", "0.2.1.440"), ("Stand", "-"))

    def check_update(self):
        self.checked += 1

    def install_update(self):
        return False


def test_geraeteseite_mit_lte_und_system():
    lte, system = FakeLte(), FakeSystem()
    api = DeviceApi(connection=SimpleNamespace(lines=lambda: (("Internet über", "WLAN"),)), lte=lte, system=system,
                    studio_lines=lambda: (("Studio", "Ein"),))
    cards = api.cards()
    assert [c["key"] for c in cards] == ["net", "lte", "system", "studio"]
    hotspot = next(b for b in cards[1]["buttons"] if b["action"] == "lte:hotspot")
    assert "WLAN wird getrennt" in hotspot["confirm"]
    assert api.action("lte:hotspot").startswith("Internet-Modus") and lte.mode == "hotspot"
    api.action("system:check")
    assert system.checked == 1
    with pytest.raises(ValueError):
        api.action("system:install")
    with pytest.raises(ValueError):
        api.action("ptt:on")


# ---------------------------------------------------------------- nur WLAN/Hotspot
def test_nur_ueber_wlan_nie_ueber_lte():
    assert interface_addresses(runner)["192.168.1.40"] == "wlan0"
    local = LocalInterfaces(runner)
    assert local.allowed("192.168.1.40")              # WLAN bzw. Hotspot
    assert local.allowed("127.0.0.1")
    assert local.allowed("fe80::1234:5678%wlan0")
    assert not local.allowed("10.120.4.7")            # LTE über PPP
    assert not local.allowed("192.168.0.100")         # LTE über USB (RNDIS)
    assert not local.allowed("8.8.8.8")


def test_echter_server_sperrt_fremde_schnittstelle(tmp_path):
    import urllib.error
    import urllib.request

    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    studio.attach(FakeActions())
    studio.app.local_allowed = lambda address: False      # wie über LTE angekommen
    assert studio.start()
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(f"http://127.0.0.1:{studio.server.port}/api/v1/session", timeout=5)
        assert error.value.code == 403
        studio.app.local_allowed = LocalInterfaces(runner).allowed
        with urllib.request.urlopen(f"http://127.0.0.1:{studio.server.port}/api/v1/session", timeout=5) as reply:
            assert json.loads(reply.read())["device"]["kind"] == "portable"
    finally:
        studio.stop()


def test_ein_aus_wird_gespeichert(tmp_path):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    assert studio.enabled is False                    # Vorgabe aus
    studio.attach(FakeActions())
    assert studio.set_enabled(True) is True
    assert json.loads((tmp_path / "config" / "portable.local.json").read_text())["studio"] is True
    studio.set_enabled(False)
    assert not studio.running
    assert PortableStudio(tmp_path, port=0, runner=runner).enabled is False


# ---------------------------------------------------------------- Display
def test_studio_seite_und_qr_am_display(tmp_path):
    from carendmr.portable.render import render_image
    from carendmr.portable.ui import PortableUi
    from carendmr.box.display.status import DisplayStatus

    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    actions = FakeActions()
    studio.attach(actions)
    ui = PortableUi(actions, lambda *a: None, studio=studio, run=lambda job: job())
    ui._open(pages.SETTINGS)
    assert "open:studio" in pages.settings_actions()
    ui._open(pages.STUDIO)
    view = ui.view()
    assert view.lines[0] == ("Studio", "Aus")
    assert view.buttons[1][2] is False                # Code erst, wenn das Studio läuft
    ui._do("do:studio_toggle")
    try:
        assert studio.running
        ui._do("do:studio_pair")
        assert ui.page == pages.STUDIO_QR
        view = ui.view()
        lines = dict(view.lines)
        assert len(lines["Code"].replace(" ", "")) == 6 and lines["Adresse"].startswith("digifunk-portable.local:")
        assert view.qr and len(view.qr) == len(view.qr[0])          # QR-Code (segno)
        image = render_image((DisplayStatus(clock="12:00"), view))
        assert image.size == (480, 320)
        assert pages.page_zones(view) == [("back", pages.BACK_HIT)]
    finally:
        studio.stop()


def test_hilfen():
    assert throttled_text(runner) == "ok (seit dem Start einmal Unterspannung)"
    entry = heard_entry(SimpleNamespace(callsign="", source_id=1234, ended_at="kaputt"))
    assert entry["callsign"] == "ID 1234" and entry["seconds"] == 0.0


def test_webapp_kennt_geraete_und_bereiche():
    from carendmr.digifunk.studio import WEBAPP_DIR

    html = (WEBAPP_DIR / "index.html").read_text(encoding="utf-8")
    script = (WEBAPP_DIR / "studio.js").read_text(encoding="utf-8")
    assert 'id="devices"' in html and 'id="view-geraet"' in html and 'id="devices-dialog"' in html
    assert "digifunk-portable.local:8090" in script and "digifunk.local:8090" in script
    assert 'item.kind === "step"' in script and 'item.kind === "cycle"' in script
    assert "/ptt" not in script


# ---------------------------------------------------------------- Stufe 3: Logbuch, Funkfreunde, Sperrliste
class FakeLogbook:
    network = "dmr"

    def __init__(self, root):
        self.adif_path = root / "data" / "carendmr_log.adi"

    def logged_qsos(self, limit=500):
        return ()

    def qrz_ready(self):
        return False

    def qrz_has_key(self):
        return False

    def udp_enabled(self):
        return False

    def entry_qrz_logid(self, entry):
        return ""


class FakeStations:
    def __init__(self, root):
        from carendmr.digifunk.blocklist import Blocklist
        from carendmr.digifunk.friends import FriendList

        self.friends = FriendList(root)
        self.blocklist = Blocklist(root)
        self.logbook = FakeLogbook(root)
        self.synced = 0
        self.qrz = False
        self.friend_mode = "aus"

    def sync(self):
        self.synced += 1
        return False

    # StationSettings
    def qrz_state(self):
        return self.qrz, False

    def locator(self):
        return ""

    def toggle_qrz(self):
        self.qrz = not self.qrz
        return self.qrz

    def cycle_friend_mode(self):
        self.friend_mode = "wlan" if self.friend_mode == "aus" else "aus"
        return self.friend_mode


@pytest.fixture
def portable3(tmp_path):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    stations = FakeStations(tmp_path)
    studio.attach(FakeActions(), stations=stations)
    return studio, stations


def test_stufe3_bereiche_nur_mit_stationen(portable, portable3):
    studio, _a, _s = portable
    assert "logbuch" not in call(studio.app, "/api/v1/session")[1]["device"]["features"]
    studio3, _st = portable3
    device = call(studio3.app, "/api/v1/session")[1]["device"]
    assert {"logbuch", "funkfreunde", "ausguck"} <= set(device["features"])
    assert "beobachten" not in device["features"]            # keinen Ausguck am Portable
    assert device["labels"] == {"ausguck": "Sperrliste"}


def test_funkfreunde_und_sperrliste_im_studio(portable3):
    studio, stations = portable3
    token, csrf = pair(studio)
    response, data = call(studio.app, "/api/v1/people", token=token)
    assert response.status == 200 and data["friends"] == [] and data["block"] == [] and data["watch"] is None
    response, data = call(studio.app, "/api/v1/people", {"action": "friend_add", "station": "DL1ABC", "name": "Peter"},
                          token=token, csrf=csrf)
    assert response.status == 200, data
    assert [f.callsign for f in stations.friends.entries()] == ["DL1ABC"]
    response, data = call(studio.app, "/api/v1/people", {"action": "block_add", "station": "DO9XX"},
                          token=token, csrf=csrf)
    assert response.status == 200, data
    assert len(stations.blocklist) == 1
    # dieselben Dateien wie am Gerät, im Verlauf rückgängig zu machen
    assert (studio.root / "config" / "digifunk_funkfreunde.local.json").is_file()
    _r, history = call(studio.app, "/api/v1/history", token=token)
    assert len(history["entries"]) >= 2


def test_logbuch_und_adif_download(portable3):
    studio, stations = portable3
    token, _csrf = pair(studio)
    response, data = call(studio.app, "/api/v1/logbook", token=token)
    assert response.status == 200 and data["qsos"] == []
    assert call(studio.app, "/api/v1/logbook/adif", token=token)[0].status == 404     # noch kein QSO
    stations.logbook.adif_path.parent.mkdir(parents=True)
    stations.logbook.adif_path.write_text("<CALL:6>DL1ABC <EOR>\n", encoding="utf-8")
    response, _body = call(studio.app, "/api/v1/logbook/adif", token=token)
    assert response.status == 200


def test_mikrofon_und_qrz_in_den_einstellungen(portable3):
    studio, stations = portable3
    token, csrf = pair(studio)
    _r, data = call(studio.app, "/api/v1/settings", token=token)
    keys = [i["key"] for g in data["groups"] for i in g["items"]]
    assert "station.qrz" in keys and "station.fmode" in keys
    assert not {"station.locator", "station.qrzkey", "station.friends", "station.blocks"} & set(keys)
    response, _data = call(studio.app, "/api/v1/settings", {"changes": {"station.qrz": True}}, token=token, csrf=csrf)
    assert response.status == 200 and stations.qrz is True
