"""0.2.1.194: Web – Seite „Sprach-Codec“ (Status, Download einrichten, entfernen)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from carendmr.application.codec_setup_service import (
    MANIFEST_FILE, SETUP_HINT, CodecReport, CodecSetupError, CodecState,
)
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


class _Codec:
    def __init__(self, root: Path, state=CodecState.FILES_MISSING, fail=None) -> None:
        self.root = root
        self.state = state
        self.fail = fail
        self.calls: list[str] = []
        self.firmware_path = root / "firmware" / "D002.032.bin"

    def status(self):
        msg = ("Der Sprach-Codec ist bereit." if self.state in (CodecState.READY_FILES,)
               else "Es fehlen: D002.032.bin. " + SETUP_HINT)
        return CodecReport(self.state, msg, Path("b"), self.firmware_path, Path("c"))

    def download_and_install(self):
        self.calls.append("download")
        if self.fail:
            raise self.fail
        self.firmware_path.parent.mkdir(parents=True, exist_ok=True)
        (self.firmware_path.parent / MANIFEST_FILE).write_text(
            json.dumps({"installed_at": "2026-12-02T10:00:00+00:00", "source": "Download"}),
            encoding="utf-8")
        self.state = CodecState.READY_FILES
        return self.status()

    def remove_files(self):
        self.calls.append("remove")
        self.state = CodecState.FILES_MISSING
        return self.status()


def _app(tmp_path, codec):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    codec_factory=lambda _r: codec)
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    html = app.handle(Request("GET", "/codec", {}, {SESSION_COOKIE: token})).body
    found = re.search(r'name="csrf" value="([^"]+)"', html)
    return app, token, (found.group(1) if found else ""), html


def test_seite_zeigt_status_ohne_pc_hinweis(tmp_path):
    _, _, _, html = _app(tmp_path, _Codec(tmp_path))
    assert "nicht eingerichtet" in html and "Hauptfenster" not in html
    assert 'value="download"' in html and 'value="remove"' not in html
    assert 'href="/codec"' in html


def test_download_richtet_ein(tmp_path):
    codec = _Codec(tmp_path)
    app, token, csrf, _ = _app(tmp_path, codec)
    html = app.handle(Request("POST", "/codec", {"csrf": csrf, "aktion": "download"},
                              {SESSION_COOKIE: token})).body
    assert codec.calls == ["download"]
    assert "Sprach-Codec eingerichtet" in html and "<strong>bereit</strong>" in html
    assert "Quelle: Download" in html and 'value="remove"' in html


def test_download_fehler_klartext(tmp_path):
    codec = _Codec(tmp_path, fail=CodecSetupError("Prüfsumme stimmt nicht."))
    app, token, csrf, _ = _app(tmp_path, codec)
    html = app.handle(Request("POST", "/codec", {"csrf": csrf, "aktion": "download"},
                              {SESSION_COOKIE: token})).body
    assert "Prüfsumme stimmt nicht." in html


def test_entfernen(tmp_path):
    codec = _Codec(tmp_path, state=CodecState.READY_FILES)
    app, token, csrf, _ = _app(tmp_path, codec)
    html = app.handle(Request("POST", "/codec", {"csrf": csrf, "aktion": "remove"},
                              {SESSION_COOKIE: token})).body
    assert codec.calls == ["remove"] and "Codec-Dateien entfernt" in html


def test_bridge_fehlt_kein_download_knopf(tmp_path):
    _, _, _, html = _app(tmp_path, _Codec(tmp_path, state=CodecState.BRIDGE_MISSING))
    assert 'value="download"' not in html and "MD380-Bridge fehlt" in html


def test_csrf_pflicht(tmp_path):
    codec = _Codec(tmp_path)
    app, token, _, _ = _app(tmp_path, codec)
    html = app.handle(Request("POST", "/codec", {"csrf": "falsch", "aktion": "download"},
                              {SESSION_COOKIE: token})).body
    assert codec.calls == [] and "Sitzung abgelaufen" in html


def test_einrichtung_kennt_codec_schritt(tmp_path):
    app, token, _, _ = _app(tmp_path, _Codec(tmp_path, state=CodecState.READY_FILES))
    html = app.handle(Request("GET", "/einrichtung", {}, {SESSION_COOKIE: token})).body
    assert 'href="/codec">Sprach-Codec</a> – <strong>erledigt' in html
