"""0.2.1.192: Web-Favoriten – Scrollposition und Fokus nach dem Umsortieren halten."""
from __future__ import annotations

import re

from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request, _moved_focus
from carendmr.box.web.auth import AdminAuth, SessionStore


def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    favorites_factory=lambda _r: BoxFavoritesService(tmp_path))
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    service = BoxFavoritesService(tmp_path)
    for tg, name in [(262, "DL"), (91, "WW"), (2623, "NDS")]:
        service.add_favorite("dmr", BoxChannel(tg, name, 2, "group"))
    html = app.handle(Request("GET", "/talkgroups", {}, {SESSION_COOKIE: token})).body
    csrf = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    return app, token, csrf


def test_seite_merkt_und_stellt_scrollposition_her(tmp_path):
    app, token, _ = _app(tmp_path)
    html = app.handle(Request("GET", "/talkgroups", {}, {SESSION_COOKIE: token})).body
    assert "sessionStorage.setItem('favScroll'" in html
    assert "window.scrollTo(0" in html
    # auch beim Ziehen mit der Maus (form.submit() löst kein submit-Ereignis aus)
    drop = html[html.index("addEventListener('drop'"):]
    assert drop.index("favScroll") < drop.index("reorder-form').submit()")


def test_nach_unten_fokus_auf_neuer_stelle(tmp_path):
    app, token, csrf = _app(tmp_path)
    html = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "down", "index": "0"},
        {SESSION_COOKIE: token})).body
    assert html.count("data-focus") == 2  # Knopf + Skript
    row = html[html.index('data-index="1"'):]
    row = row[:row.index("</tr>")]
    assert "DL (262)" in row and 'value="down" aria-label="DL (262): nach unten" title="nach unten" data-focus' in row


def test_moved_focus_grenzen():
    assert _moved_focus("up", {"index": "0"}, 3) == (0, "up")
    assert _moved_focus("down", {"index": "2"}, 3) == (2, "down")
    assert _moved_focus("up", {"index": "2"}, 3) == (1, "up")
    assert _moved_focus("remove", {"index": "1"}, 3) is None
    assert _moved_focus("up", {"index": "x"}, 3) is None
