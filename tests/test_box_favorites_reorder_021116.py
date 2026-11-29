"""0.2.1.116: Box-Web Talkgroups aufgeräumt – Drag-and-Drop-Umsortierung,
kompakte Favoriten-/Hotliste, breiteres Layout.

Die Maus-Umsortierung schickt die neue Reihenfolge als Aktion „reorder"
(Permutation der Indizes). Die Logik liegt serverseitig und ist hier getestet;
das JavaScript ist nur die Hülle, die genau diese Aktion absendet.
"""
from __future__ import annotations

import pytest

from carendmr.box.favorites import BoxChannel, BoxFavoritesError, BoxFavoritesService
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore
from carendmr.box.web import pages


# ------------------------------------------------------ Service.reorder

def _service_with(tmp_path, names):
    service = BoxFavoritesService(tmp_path)
    for tg, name in names:
        service.add_favorite("dmr", BoxChannel(tg, name, 2, "group"))
    return service


def test_reorder_permutes_favorites(tmp_path):
    service = _service_with(tmp_path, [(262, "DL"), (91, "WW"), (2623, "NDS")])
    service.reorder("dmr", [2, 0, 1])
    labels = [f.label() for f in service.favorites("dmr")]
    assert labels == ["NDS (2623)", "DL (262)", "WW (91)"]
    # Übersteht Neuladen.
    assert [f.label() for f in BoxFavoritesService(tmp_path).favorites("dmr")] == labels


def test_reorder_rejects_bad_permutation(tmp_path):
    service = _service_with(tmp_path, [(262, "DL"), (91, "WW")])
    with pytest.raises(BoxFavoritesError, match="Reihenfolge"):
        service.reorder("dmr", [0, 0])
    with pytest.raises(BoxFavoritesError, match="Reihenfolge"):
        service.reorder("dmr", [0, 1, 2])
    # Unverändert.
    assert [f.talkgroup for f in service.favorites("dmr")] == [262, 91]


# ---------------------------------------------------------------- Web

def _app(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    favorites_factory=lambda _r: BoxFavoritesService(tmp_path))
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def _csrf(app, token):
    import re

    html = app.handle(Request("GET", "/talkgroups", {}, {SESSION_COOKIE: token})).body
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_web_reorder_action(tmp_path):
    app, token = _app(tmp_path)
    service = BoxFavoritesService(tmp_path)
    for tg, name in [(262, "DL"), (91, "WW"), (2623, "NDS")]:
        service.add_favorite("dmr", BoxChannel(tg, name, 2, "group"))
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "reorder", "order": "2,0,1"},
        {SESSION_COOKIE: token})).body
    assert "Reihenfolge gespeichert" in page
    assert [f.talkgroup for f in BoxFavoritesService(tmp_path).favorites("dmr")] == [2623, 262, 91]


def test_web_reorder_bad_order_shows_hint(tmp_path):
    app, token = _app(tmp_path)
    BoxFavoritesService(tmp_path).add_favorite("dmr", BoxChannel(262, "DL", 2, "group"))
    csrf = _csrf(app, token)
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "reorder", "order": "0,1"},
        {SESSION_COOKIE: token})).body
    assert "Reihenfolge passt nicht" in page


def test_page_has_drag_table_and_compact_buttons(tmp_path):
    service = BoxFavoritesService(tmp_path)
    service.add_favorite("dmr", BoxChannel(262, "Deutschland", 2, "group"))
    html = pages.favorites_page("dmr", service.favorites("dmr"), service.hotlist("dmr"), "T")
    # Tabelle mit ziehbaren Zeilen und Umsortier-Formular.
    assert 'id="fav-rows"' in html and 'draggable="true"' in html
    assert 'id="reorder-form"' in html and 'value="reorder"' in html
    # Kompakte Icon-Buttons statt drei großer Textschaltflächen:
    # der sichtbare Button-Text ist weg, die Bedeutung bleibt als aria-label/title.
    assert ">nach oben</button>" not in html  # kein großer Textbutton mehr
    assert "▲" in html and "▼" in html and "✕" in html
    assert 'aria-label="Deutschland (262): nach oben"' in html
    # Ausklappbare Abschnitte.
    assert "<details><summary>Favorit hinzufügen" in html
    assert "<details><summary>Sichern und laden" in html


def test_hotlist_preselects_current_assignment(tmp_path):
    service = BoxFavoritesService(tmp_path)
    service.add_favorite("dmr", BoxChannel(262, "Deutschland", 2, "group"))
    service.add_favorite("dmr", BoxChannel(91, "World-wide", 2, "group"))
    service.assign_hotlist("dmr", 1, 1)  # Platz 1 = World-wide (Index 1)
    html = pages.favorites_page("dmr", service.favorites("dmr"), service.hotlist("dmr"), "T")
    # Platz 1 hat den World-wide-Favoriten (Index 1) vorausgewählt.
    assert 'value="1" selected' in html
    # Freie Plätze zeigen den Platzhalter, nicht den ersten Favoriten.
    assert "frei, bitte wählen" in html


def test_wider_layout(tmp_path):
    service = BoxFavoritesService(tmp_path)
    html = pages.favorites_page("dmr", service.favorites("dmr"), service.hotlist("dmr"), "T")
    assert "max-width:68rem" in html
