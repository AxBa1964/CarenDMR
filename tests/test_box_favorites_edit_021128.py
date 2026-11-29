"""0.2.1.128: Favoriten im Web nachträglich bearbeiten (Name/Talkgroup/Zeitschlitz/Rufart)."""
from __future__ import annotations

import re

import pytest

from carendmr.box.favorites import BoxChannel, BoxFavoritesError, BoxFavoritesService
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


# -------------------------------------------------------- Service

def test_update_favorite_changes_name(tmp_path):
    service = BoxFavoritesService(tmp_path)
    service.add_favorite("dmr", BoxChannel(91, "World-Wide", 2, "group"))
    service.update_favorite("dmr", 0, BoxChannel(91, "weltweit", 2, "group"))
    assert service.favorites("dmr")[0].name == "weltweit"
    # übersteht Neuladen
    assert BoxFavoritesService(tmp_path).favorites("dmr")[0].name == "weltweit"


def test_update_favorite_rejects_duplicate(tmp_path):
    service = BoxFavoritesService(tmp_path)
    service.add_favorite("dmr", BoxChannel(262, "DL", 2, "group"))
    service.add_favorite("dmr", BoxChannel(91, "WW", 2, "group"))
    # Favorit 1 (91) auf 262 ändern kollidiert mit Favorit 0
    with pytest.raises(BoxFavoritesError, match="bereits"):
        service.update_favorite("dmr", 1, BoxChannel(262, "X", 2, "group"))


def test_update_favorite_bad_index(tmp_path):
    with pytest.raises(BoxFavoritesError, match="nicht vorhanden"):
        BoxFavoritesService(tmp_path).update_favorite("dmr", 5, BoxChannel(1, "x", 2, "group"))


# ------------------------------------------------------------ Web

def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    favorites_factory=lambda _r: BoxFavoritesService(tmp_path))
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def _csrf(app, token):
    html = app.handle(Request("GET", "/talkgroups", {}, {SESSION_COOKIE: token})).body
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_list_has_edit_link(tmp_path):
    app, token = _app(tmp_path)
    BoxFavoritesService(tmp_path).add_favorite("dmr", BoxChannel(91, "World-Wide", 2, "group"))
    page = app.handle(Request("GET", "/talkgroups", {}, {SESSION_COOKIE: token})).body
    assert 'href="/talkgroups?netz=dmr&edit=0"' in page
    assert "bearbeiten" in page


def test_edit_view_prefilled(tmp_path):
    app, token = _app(tmp_path)
    BoxFavoritesService(tmp_path).add_favorite("dmr", BoxChannel(91, "World-Wide", 2, "group"))
    page = app.handle(Request("GET", "/talkgroups", {"netz": "dmr", "edit": "0"},
                              {SESSION_COOKIE: token})).body
    assert "Favorit bearbeiten" in page
    assert 'value="World-Wide"' in page and 'value="91"' in page
    assert 'name="aktion" value="update"' in page


def test_update_via_post(tmp_path):
    app, token = _app(tmp_path)
    BoxFavoritesService(tmp_path).add_favorite("dmr", BoxChannel(91, "World-Wide", 2, "group"))
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "update", "index": "0",
        "name": "weltweit", "talkgroup": "91", "timeslot": "2", "call_type": "group"},
        {SESSION_COOKIE: token})).body
    assert "Favorit geändert" in page
    assert BoxFavoritesService(tmp_path).favorites("dmr")[0].name == "weltweit"
