"""DigiFunk – Web-Verwaltung im Heimnetz (Idee 17, 0.2.1.269)."""
from __future__ import annotations

import threading
import urllib.error
import urllib.request
from carendmr.digifunk.blocklist import Blocklist
from carendmr.digifunk.callwatch import Watchlist
from carendmr.digifunk.radio import Channel
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.web import (
    COOKIE,
    DigiFunkWebApp,
    Request,
    WebAuth,
    WebBridge,
    WebServer,
    home_network,
)
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Editor:
    def __init__(self):
        self.items = [Channel(91, "Weltweit"), Channel(262, "Deutschland")]

    def favorites(self):
        return tuple(self.items)

    def add(self, talkgroup):
        if talkgroup in [c.talkgroup for c in self.items]:
            raise ValueError("Schon vorhanden.")
        self.items.append(Channel(talkgroup, f"TG{talkgroup}"))
        return self.items[-1]

    def remove(self, index):
        self.items.pop(index)


class Pump:
    """Führt ``bridge.call`` sofort aus (statt im Qt-Thread)."""

    def __init__(self, bridge):
        self.bridge = bridge
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        while not self._stop.is_set():
            self.bridge.run_pending()
            self._stop.wait(0.005)

    def stop(self):
        self._stop.set()


def make_app(tmp_path):
    editor = Editor()
    selected = []
    store = SettingsStore(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    (data / "digifunk_qsos.adi").write_text("<call:6>DL1ABC<eor>\n", encoding="utf-8")
    bridge = WebBridge(status=lambda: {"Verbindung": "verbunden", "Kanal": "262 Deutschland"},
                       favorites=lambda: editor, select_talkgroup=selected.append,
                       blocklist=Blocklist(tmp_path), watchlist=Watchlist(tmp_path), settings=store,
                       adif_path=lambda: data / "digifunk_qsos.adi")
    app = DigiFunkWebApp(tmp_path, bridge)
    return app, bridge, editor, selected, store


def login(app):
    app.auth.set_password("geheim123")
    response = app.handle(Request("POST", "/anmelden", {"password": "geheim123"}))
    token = response.set_cookie
    return {COOKIE: token}, app.sessions.csrf_token(token)


def test_home_network_only():
    for address in ("192.168.1.20", "10.0.0.5", "172.16.3.4", "127.0.0.1", "::1", "fe80::1%eth0",
                    "fd00::5", "::ffff:192.168.1.2"):
        assert home_network(address), address
    for address in ("8.8.8.8", "2001:4860:4860::8888", "kaputt", "::ffff:8.8.8.8"):
        assert not home_network(address), address


def test_without_password_nothing_works(tmp_path):
    app, *_rest = make_app(tmp_path)
    response = app.handle(Request("GET", "/"))
    assert response.status == 503 and "am Gerät" in response.body
    assert not (tmp_path / "config" / "digifunk_web.local.json").exists()


def test_login_csrf_and_pages(tmp_path):
    app, bridge, editor, selected, store = make_app(tmp_path)
    pump = Pump(bridge)
    try:
        app.auth.set_password("geheim123")
        assert "Anmelden" in app.handle(Request("GET", "/")).body
        assert app.handle(Request("POST", "/anmelden", {"password": "falsch"})).status == 403
        cookies, csrf = login(app)
        assert "262 Deutschland" in app.handle(Request("GET", "/", cookies=cookies)).body
        assert app.handle(Request("POST", "/", {"talkgroup": "91", "csrf": "x"}, cookies)).status == 403
        body = app.handle(Request("POST", "/", {"talkgroup": "91", "csrf": csrf}, cookies)).body
        assert selected == [91] and "TG 91 gewählt." in body
        body = app.handle(Request("POST", "/favoriten", {"action": "add", "talkgroup": "2623", "csrf": csrf},
                                  cookies)).body
        assert "2623 TG2623 hinzugefügt." in body and len(editor.items) == 3
        body = app.handle(Request("POST", "/favoriten", {"action": "add", "talkgroup": "91", "csrf": csrf},
                                  cookies)).body
        assert "Schon vorhanden." in body
        app.handle(Request("POST", "/favoriten", {"action": "remove", "index": "0", "csrf": csrf}, cookies))
        assert [c.talkgroup for c in editor.items] == [262, 2623]
        body = app.handle(Request("POST", "/listen", {"list": "sperre", "action": "add", "station": "dl1abc",
                                                      "csrf": csrf}, cookies)).body
        assert "DL1ABC eingetragen." in body and bridge.blocklist.blocked(0, "DL1ABC")
        app.handle(Request("POST", "/listen", {"list": "beobachten", "action": "add", "station": "2621234",
                                               "csrf": csrf}, cookies))
        assert bridge.watchlist.matches(2621234)
        app.handle(Request("POST", "/listen", {"list": "sperre", "action": "remove", "index": "0",
                                               "csrf": csrf}, cookies))
        assert len(bridge.blocklist) == 0
        app.handle(Request("POST", "/einstellungen", {"tx_noise": "1", "csrf": csrf}, cookies))
        assert store.settings.tx_noise and not store.settings.watch_enabled
        download = app.handle(Request("GET", "/logbuch", {"download": "1"}, cookies))
        assert download.download_name == "digifunk_qsos.adi" and b"DL1ABC" in download.body
        body = app.handle(Request("GET", "/einstellungen", cookies=cookies)).body
        assert "geheim123" not in body and 'type="password"' not in body   # keine Zugangsdaten
        assert app.handle(Request("GET", "/abmelden", cookies=cookies)).clear_cookie
        assert "Anmelden" in app.handle(Request("GET", "/", cookies=cookies)).body
    finally:
        pump.stop()


def test_bridge_times_out_without_ui():
    bridge = WebBridge(status=dict, favorites=lambda: None, select_talkgroup=print)
    try:
        bridge.call(dict, timeout=0.05)
    except RuntimeError as error:
        assert "antwortet gerade nicht" in str(error)
    else:
        raise AssertionError("kein Fehler")


def test_real_server_on_loopback(tmp_path):
    app, bridge, *_rest = make_app(tmp_path)
    WebAuth(tmp_path).set_password("geheim123")
    server = WebServer(app, host="127.0.0.1", port=0)
    assert server.start() and server.running and server.port > 0
    pump = Pump(bridge)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.port}/") as answer:
            page = answer.read().decode("utf-8")
            assert "Anmelden" in page and answer.headers["X-Frame-Options"] == "DENY"
        try:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{server.port}/anmelden",
                                                          data=b"password=falsch"))
        except urllib.error.HTTPError as error:
            assert error.code == 403
    finally:
        pump.stop()
        server.stop()
    assert not server.running


def test_settings_page_password_and_switch(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import dialogs
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    window.web_server.host, window.web_server.port = "127.0.0.1", 0
    page = window.build_page("settings")
    assert page.web_button.text() == "Web-Verwaltung: aus" and not page.web_password_button.isVisibleTo(page)
    answers = iter(["geheim123", "anders99"])
    monkeypatch.setattr(dialogs.TextDialog, "exec", lambda self: dialogs.TextDialog.DialogCode.Accepted)
    monkeypatch.setattr(dialogs.TextDialog, "text", property(lambda self: self.__dict__.setdefault(
        "_answer", next(answers))), raising=False)
    page.toggle_web()
    assert "verschieden" in page.message_label.text() and not window.settings.settings.web_enabled
    answers = iter(["geheim123", "geheim123"])
    page.toggle_web()
    assert window.settings.settings.web_enabled and window.web_server.running
    assert page.web_button.text() == "Web-Verwaltung: ein" and ":" in page.web_label.text()
    window.refresh()                                              # holt Web-Aufträge ab
    page.toggle_web()
    assert not window.web_server.running
    window.close()
    assert window.web_status()["Version"]


def test_login_lock_after_failures(tmp_path):
    from carendmr.digifunk.web import LOCK_SECONDS, MAX_FAILED_LOGINS

    now = [0.0]
    app, *_rest = make_app(tmp_path)
    app = DigiFunkWebApp(tmp_path, app.bridge, clock=lambda: now[0])
    app.auth.set_password("geheim123")
    for _ in range(MAX_FAILED_LOGINS):
        assert app.handle(Request("POST", "/anmelden", {"password": "falsch"})).status == 403
    assert app.handle(Request("POST", "/anmelden", {"password": "geheim123"})).status == 429
    now[0] += LOCK_SECONDS
    assert app.handle(Request("POST", "/anmelden", {"password": "geheim123"})).set_cookie
