"""0.2.1.444: Studio – angemeldet bleiben (30 Tage, über Neustart) und Kennwort fürs Portable."""
from __future__ import annotations

import json
import urllib.request

from carendmr.box.web.auth import AdminAuth
from carendmr.digifunk.web_sessions import SESSIONS_FILE, PersistentSessionStore
from carendmr.portable import pages
from carendmr.portable.studio import PortableAuth, PortableStudio
from carendmr.portable.ui import PortableUi

from test_portable_studio_021440 import FakeActions, call, pair, runner


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


def test_anmeldung_uebersteht_neustart(tmp_path):
    clock = Clock()
    store = PersistentSessionStore(tmp_path, clock=clock)
    token = store.create()
    csrf = store.csrf_token(token)
    text = (tmp_path / "config" / SESSIONS_FILE).read_text(encoding="utf-8")
    assert token not in text and csrf in text                  # nur der Prüfwert des Tokens
    again = PersistentSessionStore(tmp_path, clock=clock)      # „Neustart“
    assert again.is_valid(token) and again.check_csrf(token, csrf)
    clock.now += 29 * 24 * 3600
    assert again.is_valid(token)
    clock.now += 2 * 24 * 3600                                 # nach 30 Tagen vorbei
    assert not again.is_valid(token)
    assert not PersistentSessionStore(tmp_path, clock=clock).is_valid(token)


def test_abmelden_und_neues_kennwort_beenden_anmeldungen(tmp_path):
    store = PersistentSessionStore(tmp_path)
    a, b, c = store.create(), store.create(), store.create()
    store.destroy(a)
    assert not PersistentSessionStore(tmp_path).is_valid(a)
    store.clear(keep=b)
    assert store.is_valid(b) and not store.is_valid(c)
    store.clear()
    assert len(PersistentSessionStore(tmp_path)) == 0


def test_kaputte_datei_schadet_nicht(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / SESSIONS_FILE).write_text("{kaputt", encoding="utf-8")
    store = PersistentSessionStore(tmp_path)
    assert store.is_valid(store.create())


def test_portable_kennwort_eigenes_vor_box_web(tmp_path):
    auth = PortableAuth(tmp_path)
    assert auth.is_configured() and not auth.has_password()
    AdminAuth(tmp_path).set_password("boxweb1")
    assert auth.has_password() and auth.verify("boxweb1")      # wie bisher
    auth.set_password("studio22")
    assert auth.verify("studio22") and not auth.verify("boxweb1")
    assert (tmp_path / "config" / "portable_studio.local.json").is_file()


def _studio(tmp_path):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    studio.attach(FakeActions())
    return studio


def test_kennwort_im_browser_festlegen(tmp_path):
    studio = _studio(tmp_path)
    assert "kennwort" in call(studio.app, "/api/v1/session")[1]["device"]["features"]
    token, csrf = pair(studio)
    other, _csrf2 = pair(studio)
    response, data = call(studio.app, "/api/v1/password", {"password": "kurz"}, token=token, csrf=csrf)
    assert response.status == 400
    response, data = call(studio.app, "/api/v1/password", {"password": "geheim77"}, token=token, csrf=csrf)
    assert response.status == 200 and data["configured"] is True
    assert studio.app.sessions.is_valid(token) and not studio.app.sessions.is_valid(other)
    response, data = call(studio.app, "/api/v1/login", {"password": "geheim77"})
    assert response.status == 200 and response.set_cookie
    # nach dem „Neustart“ noch angemeldet
    again = _studio(tmp_path)
    assert call(again.app, "/api/v1/session", token=token)[1]["logged_in"] is True


def test_digifunk_hat_keine_kennwort_route(tmp_path):
    from test_digifunk_studio_021337 import Device, _web_bridge
    from carendmr.digifunk.web import DigiFunkWebApp

    app = DigiFunkWebApp(tmp_path, _web_bridge())
    app.studio.bridge = Device(tmp_path).bridge()
    app.auth.set_password("geheim123")
    response, _ = call(app, "/api/v1/login", {"password": "geheim123"})
    token = response.set_cookie
    csrf = call(app, "/api/v1/session", token=token)[1]["csrf"]
    assert call(app, "/api/v1/password", {"password": "neu12345"}, token=token, csrf=csrf)[0].status == 404


def test_cookie_bleibt_im_browser(tmp_path):
    studio = _studio(tmp_path)
    studio.app.local_allowed = None
    studio.server.port = 0
    assert studio.start()
    try:
        code = studio.pair()
        request = urllib.request.Request(f"http://127.0.0.1:{studio.server.port}/api/v1/pair",
                                         data=json.dumps({"code": code}).encode(),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5) as response:
            cookie = response.headers["Set-Cookie"]
        assert "Max-Age=2592000" in cookie and "HttpOnly" in cookie
    finally:
        studio.stop()


def test_kennwort_am_geraet(tmp_path):
    studio = _studio(tmp_path)
    ui = PortableUi(FakeActions(), lambda *x: None, studio=studio, run=lambda job: job())
    ui._open(pages.STUDIO)
    assert any(b[0] == "do:studio_password" for b in ui.view().buttons)
    token, _csrf = pair(studio)
    ui._do("do:studio_password")
    assert ui.page == pages.KEYBOARD
    ui.kb_text = "abc"
    ui._keyboard_done()
    assert ui._kb_message == "mindestens 6 Zeichen" and ui.page == pages.KEYBOARD
    ui.kb_text = "portable9"
    ui._keyboard_done()
    assert ui.page == pages.STUDIO
    assert studio.app.auth.verify("portable9") and not studio.app.sessions.is_valid(token)
    assert dict(studio.lines())["Anmelden"] == "Code oder Kennwort"
