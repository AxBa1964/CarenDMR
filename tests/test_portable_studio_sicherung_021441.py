"""0.2.1.441: Studio am Portable – Sicherung, Tastenbild, Cockpit-Aufteilung."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from carendmr.portable.config import CONFIG_FILE
from carendmr.portable.operation_settings import KeyAssignment
from carendmr.portable.studio import PortableStudio
from carendmr.portable.studio_care import FRONT, KeysApi, PortableBackup

from test_portable_studio_021440 import FakeActions, call, pair, runner

WEBAPP = Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "webapp"


def _favorites(root):
    from carendmr.box.ysf_favorites import BoxFavorites

    service = BoxFavorites(root)
    service.load()
    return service


def test_sicherung_mit_den_dateien_des_portable(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / CONFIG_FILE).write_text(json.dumps({"tones": "laut", "key_actions": {"F1": "mute"}}), encoding="utf-8")
    (config / "audio_send.local.json").write_text(json.dumps({"tx_input_gain_db": 24}), encoding="utf-8")
    (config / "brandmeister.local.json").write_text(json.dumps({"callsign": "DK7EE", "password": "geheim"}),
                                                    encoding="utf-8")
    (config / "qrz_logbook.local.json").write_text(json.dumps({"api_key": "AAAA-BBBB"}), encoding="utf-8")
    backup = PortableBackup(tmp_path, _favorites(tmp_path))
    info = backup.save_backup()
    data = json.loads(info.path.read_text(encoding="utf-8"))
    assert set(data["files"]) == {CONFIG_FILE, "audio_send.local.json"}
    text = info.path.read_text(encoding="utf-8")
    assert "geheim" not in text and "AAAA-BBBB" not in text and "DK7EE" not in text   # nie Station/QRZ
    assert "rounds" not in data and data["device"] == "portable"
    # ändern, Vorschau, einspielen
    (config / CONFIG_FILE).write_text(json.dumps({"tones": "aus"}), encoding="utf-8")
    preview = backup.preview(info)
    assert "Einstellungen und Tasten" in preview["parts"] and "Mikrofon" in preview["parts"]
    assert "Funkrunden" not in preview["parts"] and "rounds" not in preview
    done = backup.apply(info)
    assert "Einstellungen und Tasten" in done and "Funkrunden" not in done
    assert json.loads((config / CONFIG_FILE).read_text(encoding="utf-8"))["tones"] == "laut"
    assert json.loads((config / "brandmeister.local.json").read_text(encoding="utf-8"))["password"] == "geheim"


def test_paket_vom_digifunk_laedt_nur_die_gruppen(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "brandmeister.local.json").write_text(json.dumps({"callsign": "DK7EE", "dmr_id": 1}),
                                                                 encoding="utf-8")
    package = {"digifunk_backup": 1, "name": "DigiFunk", "created": "2026-12-26T18:00:00",
               "favorites": {"dmr": {"favorites": [{"talkgroup": 91, "name": "Weltweit"}], "hotlist": []}},
               "rounds": [{"name": "Sonntagsrunde"}],
               "files": {"digifunk.local.json": {"x": 1},
                         "brandmeister.local.json": {"callsign": "DK7EE", "dmr_id": 99}}}
    backup = PortableBackup(tmp_path, _favorites(tmp_path))
    info = backup.upload("digifunk.json", json.dumps(package))
    done = backup.apply(info)
    assert done == ["Favoriten und Hotlist"]
    assert json.loads((tmp_path / "config" / "brandmeister.local.json").read_text())["dmr_id"] == 1   # Kennung bleibt
    assert not (tmp_path / "config" / "digifunk.local.json").exists()


def test_tastenbild_kurz_lang_zusammen(tmp_path):
    """Seit 0.2.1.446: je Taste kurz und lang, dazu „zusammen drücken“ (Gerätefunktionen aus 0.2.1.445)."""
    keys = KeyAssignment(tmp_path)
    api = KeysApi(keys)
    data = api.describe()
    assert data["front"] == "portable" and data["presses"] == ["short", "long"]
    assert [b["id"] for b in data["buttons"]] == [k for row in FRONT for k in row]
    by_id = {b["id"]: b for b in data["buttons"]}
    assert by_id["PLUS"]["fixed"] and by_id["PLUS"]["short"]["fixed"] and by_id["PLUS"]["long"]["fixed"]
    assert by_id["OK"]["short"]["fixed"] and not by_id["OK"]["long"]["fixed"] and by_id["OK"]["fixed"] is None
    assert not by_id["F1"]["short"]["fixed"]
    assert "save" in [c["value"] for c in by_id["F1"]["long"]["choices"]]       # Platz speichern nur F lang
    assert "save" not in [c["value"] for c in by_id["OK"]["long"]["choices"]]
    assert {c["id"] for c in data["combos"]} == {"PLUS+MINUS", "LEFT+RIGHT", "F1+F4", "F2+F3"}
    assert api.assign("F2", "mute") == "Taste F2 kurz: Stumm"
    assert keys.key_binding("F2", "short") == ("mute", False)
    api.assign("OK", "qso", "long")
    assert keys.key_binding("OK", "long")[0] == "qso"
    api.assign("F2+F3", "record", "combo")
    assert keys.key_binding("F2+F3", "combo")[0] == "record"
    saved = json.loads((tmp_path / "config" / CONFIG_FILE).read_text(encoding="utf-8"))
    assert saved["key_actions"]["F2"] == "mute" and saved["key_gestures"]["OK:lang"] == "qso"
    for bad in (("OK", "mute", "short"), ("PLUS", "mute", "long"), ("F1", "senden", "short"),
                ("OK", "save", "long"), ("F9", "mute", "short")):
        with pytest.raises(ValueError):
            api.assign(*bad)
    api.reset()
    assert keys.key_binding("F2", "short")[0] == "fav2" and keys.key_binding("F2+F3", "combo")[0] == "none"


def test_studio_routen_fuer_tasten_und_sicherung(tmp_path):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    keys = KeyAssignment(tmp_path)
    studio.attach(FakeActions(), keys=keys)
    features = call(studio.app, "/api/v1/session")[1]["device"]["features"]
    assert "tasten" in features and "sicherung" in features
    token, csrf = pair(studio)
    response, data = call(studio.app, "/api/v1/keys", token=token)
    assert response.status == 200 and data["front"] == "portable"
    response, data = call(studio.app, "/api/v1/keys", {"action": "assign", "button": "F3", "value": "heard"},
                          token=token, csrf=csrf)
    assert response.status == 200 and keys.current()["F3"] == "heard" and data["change"]
    assert call(studio.app, "/api/v1/keys", {"action": "assign", "button": "PLUS", "value": "mute"},
                token=token, csrf=csrf)[0].status == 400
    response, data = call(studio.app, "/api/v1/keys", {"action": "assign", "button": "LEFT+RIGHT", "press": "combo",
                                                        "value": "record"}, token=token, csrf=csrf)
    assert response.status == 200 and keys.key_binding("LEFT+RIGHT", "combo")[0] == "record"
    response, data = call(studio.app, "/api/v1/backup", {"action": "save_backup"}, token=token, csrf=csrf)
    assert response.status == 200, data
    assert data["packages"] and data["packages"][0]["kind"] == "sicherung"


def test_taegliche_sicherung(tmp_path):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    studio.attach(FakeActions())
    studio._backup = PortableBackup(tmp_path, _favorites(tmp_path))
    studio._auto_backup()
    studio._auto_backup()                      # am selben Tag nur einmal
    assert len(list((tmp_path / "Pakete" / "Automatisch").glob("*.json"))) == 1


def test_webapp_tastenbild_und_cockpit_wie_digifunk():
    js = (WEBAPP / "studio.js").read_text(encoding="utf-8")
    css = (WEBAPP / "studio.css").read_text(encoding="utf-8")
    assert "renderFrontPortable" in js and 'data.front === "portable"' in js
    assert 'body[data-device="portable"] .cockpit' in css and '"now now channel"' in css
