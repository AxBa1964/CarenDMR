"""0.2.1.347: Talkgroups in der Web-Verwaltung der Box aus der BrandMeister-Liste übernehmen."""
from __future__ import annotations

import re

from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.talkgroup_names import TalkgroupNames, search_talkgroups
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore

BM = {"91": "Worldwide", "262": "Deutschland", "2621": "Berlin/Brandenburg",
      "2629": "Sachsen/Thüringen", "26200": "TAC 1", "26207": "Sachsen-Anhalt",
      "2350": "UK Wide", "9990": "Parrot"}


# ----------------------------------------------------------- Suche

def test_search_by_prefix_lists_germany_sorted():
    hits, total = search_talkgroups(BM, "262")
    assert [tg for tg, _ in hits] == [262, 2621, 2629, 26200, 26207]
    assert total == 5


def test_search_by_name_ignores_case():
    hits, _ = search_talkgroups(BM, "sachsen")
    assert [tg for tg, _ in hits] == [2629, 26207]


def test_search_limit_and_total():
    names = {str(26200 + i): f"TG {i}" for i in range(50)}
    hits, total = search_talkgroups(names, "262", limit=10)
    assert len(hits) == 10 and total == 50


def test_search_empty_query():
    assert search_talkgroups(BM, "  ") == ([], 0)


# ------------------------------------------------- Liste (TalkgroupNames)

def test_catalog_downloads_once_and_refresh_now(tmp_path):
    calls = []

    def fetch(_timeout):
        calls.append(1)
        return BM

    names = TalkgroupNames(tmp_path, fetch=fetch)
    assert names.stored() == {}
    assert names.catalog()["262"] == "Deutschland"
    assert names.catalog()["262"] == "Deutschland"
    assert len(calls) == 1  # zweiter Aufruf aus der Datei
    assert names.refresh_now() == len(BM)
    assert len(calls) == 2
    assert names.stored_at() is not None


def test_refresh_now_error_keeps_old_list(tmp_path):
    TalkgroupNames(tmp_path, fetch=lambda _t: BM).catalog()

    def broken(_t):
        raise OSError("kein Netz")

    names = TalkgroupNames(tmp_path, fetch=broken)
    try:
        names.refresh_now()
        raise AssertionError("Fehler erwartet")
    except OSError:
        pass
    assert names.stored()["262"] == "Deutschland"


# ------------------------------------------------------------------ Web

class _Names:
    def __init__(self, data=None, fail=False):
        self.data = dict(BM if data is None else data)
        self.fail = fail
        self.refreshed = 0

    def catalog(self):
        return self.data

    def stored(self):
        return self.data

    def stored_at(self):
        return 1765700000.0 if self.data else None

    def refresh_now(self):
        if self.fail:
            raise OSError("kein Netz")
        self.refreshed += 1
        return len(self.data)


def _app(tmp_path, names=None):
    names = names or _Names()
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    favorites_factory=lambda _r: BoxFavoritesService(tmp_path),
                    talkgroup_names_factory=lambda _r: names)
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token, names


def _get(app, token, form):
    return app.handle(Request("GET", "/talkgroups", form, {SESSION_COOKIE: token})).body


def _csrf(html):
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_section_shown_for_dmr_only(tmp_path):
    app, token, _ = _app(tmp_path)
    assert "Aus BrandMeister übernehmen" in _get(app, token, {})
    assert "Aus BrandMeister übernehmen" not in _get(app, token, {"netz": "fm"})


def test_search_shows_checkboxes_with_labels(tmp_path):
    app, token, _ = _app(tmp_path)
    page = _get(app, token, {"netz": "dmr", "bm": "262"})
    assert "5 Treffer für „262“" in page
    assert 'name="tg_2621"' in page
    assert 'aria-label="2621 Berlin/Brandenburg"' in page
    assert "UK Wide" not in page
    assert 'value="bm_add"' in page


def test_search_without_hits(tmp_path):
    app, token, _ = _app(tmp_path)
    assert "Keine Talkgroup gefunden" in _get(app, token, {"netz": "dmr", "bm": "999999"})


def test_search_without_list(tmp_path):
    app, token, _ = _app(tmp_path, _Names(data={}))
    page = _get(app, token, {"netz": "dmr", "bm": "262"})
    assert "nicht verfügbar" in page


def test_add_selected_with_bm_names(tmp_path):
    app, token, _ = _app(tmp_path)
    csrf = _csrf(_get(app, token, {"netz": "dmr", "bm": "262"}))
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "bm": "262", "aktion": "bm_add",
        "tg_262": "1", "tg_2621": "1"}, {SESSION_COOKIE: token})).body
    assert "2 Favoriten übernommen" in page
    favs = BoxFavoritesService(tmp_path).favorites("dmr")
    assert [(f.talkgroup, f.name, f.timeslot, f.call_type) for f in favs] == [
        (262, "Deutschland", 2, "group"), (2621, "Berlin/Brandenburg", 2, "group")]
    # Trefferliste bleibt stehen, Übernommene sind als „schon Favorit“ markiert
    assert "schon Favorit" in page
    assert 'name="tg_262"' not in page and 'name="tg_2629"' in page


def test_add_skips_existing(tmp_path):
    BoxFavoritesService(tmp_path).add_favorite("dmr", BoxChannel(262, "DL", 2, "group"))
    app, token, _ = _app(tmp_path)
    csrf = _csrf(_get(app, token, {}))
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "bm_add", "tg_262": "1", "tg_91": "1"},
        {SESSION_COOKIE: token})).body
    assert "1 Favorit übernommen (91)" in page
    assert "Schon in der Liste: 262" in page
    names = [f.name for f in BoxFavoritesService(tmp_path).favorites("dmr")]
    assert names == ["DL", "Worldwide"]  # eigener Name bleibt


def test_parrot_added_as_private(tmp_path):
    app, token, _ = _app(tmp_path)
    csrf = _csrf(_get(app, token, {}))
    app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "bm_add", "tg_9990": "1"}, {SESSION_COOKIE: token}))
    fav = BoxFavoritesService(tmp_path).favorites("dmr")[0]
    assert (fav.talkgroup, fav.call_type) == (9990, "private")


def test_add_nothing_selected(tmp_path):
    app, token, _ = _app(tmp_path)
    csrf = _csrf(_get(app, token, {}))
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "bm_add"}, {SESSION_COOKIE: token})).body
    assert "Keine Talkgroup angekreuzt" in page


def test_add_requires_csrf(tmp_path):
    app, token, _ = _app(tmp_path)
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": "falsch", "netz": "dmr", "aktion": "bm_add", "tg_262": "1"},
        {SESSION_COOKIE: token})).body
    assert "Sitzung abgelaufen" in page
    assert BoxFavoritesService(tmp_path).favorites("dmr") == ()


def test_refresh_button(tmp_path):
    app, token, names = _app(tmp_path)
    csrf = _csrf(_get(app, token, {}))
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "bm_refresh"}, {SESSION_COOKIE: token})).body
    assert f"neu geladen: {len(BM)} Talkgroups" in page and names.refreshed == 1


def test_refresh_error_is_plain_text(tmp_path):
    app, token, _ = _app(tmp_path, _Names(fail=True))
    csrf = _csrf(_get(app, token, {}))
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "dmr", "aktion": "bm_refresh"}, {SESSION_COOKIE: token})).body
    assert "konnte nicht geladen werden" in page and "gilt weiter" in page


def test_no_download_without_search(tmp_path):
    class Strict(_Names):
        def catalog(self):
            raise AssertionError("ohne Suche kein Download")

    app, token, _ = _app(tmp_path, Strict())
    assert "Gespeicherte BrandMeister-Liste: 8 Talkgroups" in _get(app, token, {})


def test_bm_actions_rejected_for_fm(tmp_path):
    app, token, _ = _app(tmp_path)
    csrf = _csrf(_get(app, token, {"netz": "fm"}))
    page = app.handle(Request("POST", "/talkgroups", {
        "csrf": csrf, "netz": "fm", "aktion": "bm_add", "tg_262": "1"}, {SESSION_COOKIE: token})).body
    assert "nur für DMR" in page


def test_query_is_escaped(tmp_path):
    app, token, _ = _app(tmp_path)
    page = _get(app, token, {"netz": "dmr", "bm": "<script>x"})
    assert "<script>x" not in page


# ------------------------------------------- Startmeldung --box-web

def test_start_message_names_localhost_and_own_host():
    from carendmr.box.web.server import start_message

    text = start_message("0.0.0.0", 8080, hostname="AB-PC", platform="linux")
    assert "http://localhost:8080" in text
    assert "http://ab-pc.local:8080" in text
    assert "carendmr-box.local" not in text
    assert "http://carendmr-box.local:8080" in start_message("0.0.0.0", 8080, hostname="carendmr-box",
                                                          platform="linux")


def test_start_message_windows_only_localhost():
    from carendmr.box.web.server import start_message

    text = start_message("0.0.0.0", 8080, hostname="SHACK", platform="win32")
    assert "http://localhost:8080" in text and ".local" not in text
