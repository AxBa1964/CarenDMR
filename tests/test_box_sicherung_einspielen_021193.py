"""0.2.1.193: Web – Sicherung einspielen (Passwort und Key bleiben erhalten)."""
from __future__ import annotations

import json
import re

import pytest

from carendmr.box.backup import BackupError, backup_json, parse_backup, restore_backup
from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _source_box(tmp_path):
    src = tmp_path / "quelle"
    fav = BoxFavoritesService(src)
    fav.add_favorite("dmr", BoxChannel(262, "DL", 2, "group"))
    fav.add_favorite("dmr", BoxChannel(9990, "Papagei", 2, "private"))
    fav.assign_hotlist("dmr", 1, 1)
    _write(src / "config" / "brandmeister.local.json",
           {"callsign": "DK7EE", "dmr_id": 2621234, "password": "geheim-quelle", "host": "x", "port": 62031})
    _write(src / "config" / "fm_funknetz.local.json", {"callsign": "DK7EE", "auth_key": "key-quelle"})
    return src


def test_sicherung_enthaelt_keine_geheimnisse(tmp_path):
    text = backup_json(_source_box(tmp_path))
    assert "geheim-quelle" not in text and "key-quelle" not in text
    assert json.loads(text)["audio"]["agc_enabled"] in (True, False)


def test_einspielen_ersetzt_und_behaelt_passwort(tmp_path):
    data = parse_backup(backup_json(_source_box(tmp_path)))
    dst = tmp_path / "ziel"
    BoxFavoritesService(dst).add_favorite("dmr", BoxChannel(91, "WW", 1, "group"))
    _write(dst / "config" / "brandmeister.local.json", {"callsign": "ALT", "password": "geheim-ziel"})
    restored = restore_backup(dst, data)
    assert restored == ["Favoriten", "Audio", "DMR-Station", "FM-Zugang"]
    fav = BoxFavoritesService(dst)
    assert [f.talkgroup for f in fav.favorites("dmr")] == [262, 9990]
    assert fav.hotlist("dmr")[0].talkgroup == 9990
    station = json.loads((dst / "config" / "brandmeister.local.json").read_text(encoding="utf-8"))
    assert station["callsign"] == "DK7EE" and station["password"] == "geheim-ziel"
    fm = json.loads((dst / "config" / "fm_funknetz.local.json").read_text(encoding="utf-8"))
    assert "auth_key" not in fm


@pytest.mark.parametrize("text", ["kein json", "[]", '{"x": 1}'])
def test_ungueltige_sicherung(text):
    with pytest.raises(BackupError):
        parse_backup(text)


def test_web_einspielen(tmp_path):
    text = backup_json(_source_box(tmp_path))
    dst = tmp_path / "ziel"
    app = BoxWebApp(dst, auth=AdminAuth(dst), sessions=SessionStore())
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    html = app.handle(Request("GET", "/system", {}, {SESSION_COOKIE: token})).body
    assert 'value="restore"' in html and 'id="backup_file"' in html and "FileReader" in html
    csrf = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    page = app.handle(Request("POST", "/system", {"csrf": csrf, "aktion": "restore", "backup_text": text},
                              {SESSION_COOKIE: token})).body
    assert "Sicherung eingespielt: Favoriten, Audio, DMR-Station, FM-Zugang." in page
    assert "BrandMeister-Passwort eintragen" in page and "Key eintragen" in page
    bad = app.handle(Request("POST", "/system", {"csrf": csrf, "aktion": "restore", "backup_text": "{}"},
                             {SESSION_COOKIE: token})).body
    assert "keine Sicherung der CarenDMR-Box" in bad
