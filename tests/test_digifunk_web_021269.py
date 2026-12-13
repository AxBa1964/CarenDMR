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
    from tests.test_digifunk_studio_021337 import call

    app, *_rest = make_app(tmp_path)
    response, data = call(app, "/api/v1/login", {"password": "egal"})
    assert response.status == 503 and "am Gerät" in data["error"]
    assert not (tmp_path / "config" / "digifunk_web.local.json").exists()


def test_alte_adressen_fuehren_ins_studio(tmp_path):
    """0.2.1.343: Die klassische Web-Verwaltung ist ausgebaut – jede alte Adresse öffnet das Studio."""
    app, *_rest = make_app(tmp_path)
    app.auth.set_password("geheim123")
    for path in ("/", "/favoriten", "/listen", "/einstellungen", "/logbuch", "/anmelden", "/abmelden", "/irgendwas"):
        response = app.handle(Request("GET", path))
        assert response.location == "/studio/", path
    assert app.handle(Request("POST", "/anmelden", {"password": "geheim123"})).status == 404
    assert app.handle(Request("GET", "/studio")).location == "/studio/"
    body = app.handle(Request("GET", "/studio/")).body
    assert "DigiFunk Studio" in (body.decode("utf-8") if isinstance(body, bytes) else body)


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
        with urllib.request.urlopen(f"http://127.0.0.1:{server.port}/") as answer:   # folgt der Umleitung
            page = answer.read().decode("utf-8")
            assert answer.url.endswith("/studio/") and "DigiFunk Studio" in page
            assert answer.headers["X-Frame-Options"] == "DENY"
        try:
            urllib.request.urlopen(urllib.request.Request(
                f"http://127.0.0.1:{server.port}/api/v1/login", data=b'{"password": "falsch"}',
                headers={"Content-Type": "application/json"}))
        except urllib.error.HTTPError as error:
            assert error.code == 403
        else:
            raise AssertionError("falsches Kennwort angenommen")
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
    from tests.test_digifunk_studio_021337 import call

    for _ in range(MAX_FAILED_LOGINS):
        assert call(app, "/api/v1/login", {"password": "falsch"})[0].status == 403
    assert call(app, "/api/v1/login", {"password": "geheim123"})[0].status == 429
    now[0] += LOCK_SECONDS
    assert call(app, "/api/v1/login", {"password": "geheim123"})[0].set_cookie
