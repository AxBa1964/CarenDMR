"""0.2.1.195: Web – Update der Box aus Git (nur Vorspulen, Dienst-Neustart)."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from carendmr.box.updater import BoxUpdater, UpdateError, UpdateInfo
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git fehlt")


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                               "GIT_COMMITTER_EMAIL": "t@t", "PATH": __import__("os").environ["PATH"],
                               "HOME": str(cwd)}).stdout


def _commit(repo: Path, version: str, extra: dict[str, str] | None = None) -> None:
    (repo / "carendmr").mkdir(exist_ok=True)
    (repo / "carendmr" / "version.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    for name, text in (extra or {}).items():
        (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", version)


@pytest.fixture()
def repos(tmp_path):
    upstream = tmp_path / "up"
    upstream.mkdir()
    _git(upstream, "init", "-q", "-b", "box-stabil")
    _commit(upstream, "0.2.1.1", {"requirements-box.txt": "a\n"})
    box = tmp_path / "box"
    _git(tmp_path, "clone", "-q", str(upstream), str(box))
    _git(box, "config", "user.email", "t@t")
    _git(box, "config", "user.name", "t")
    return upstream, box


def test_aktuell(repos):
    _, box = repos
    info = BoxUpdater(box).check()
    assert info == UpdateInfo("0.2.1.1", "0.2.1.1", 0)
    assert "aktuell" in BoxUpdater(box).install()


def test_update_vorspulen_und_pakete(repos):
    upstream, box = repos
    _commit(upstream, "0.2.1.2")
    _commit(upstream, "0.2.1.3", {"requirements-box.txt": "a\nb\n"})
    pip_calls = []

    def runner(args, cwd, timeout):
        if args[0] != "git":
            pip_calls.append(list(args))
            return 0, "", ""
        proc = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
        return proc.returncode, proc.stdout, proc.stderr

    updater = BoxUpdater(box, runner=runner, python="py")
    info = updater.check()
    assert info.update_available and info.behind == 2 and info.available == "0.2.1.3"
    text = updater.install()
    assert text.startswith("Update von 0.2.1.1 auf 0.2.1.3 installiert.")
    assert "Box-Pakete aktualisiert" in text
    assert pip_calls == [["py", "-m", "pip", "install", "-r", "requirements-box.txt"]]
    assert '"0.2.1.3"' in (box / "carendmr" / "version.py").read_text(encoding="utf-8")


def test_lokale_aenderung_blockiert(repos):
    upstream, box = repos
    _commit(upstream, "0.2.1.2")
    (box / "requirements-box.txt").write_text("geändert\n", encoding="utf-8")
    with pytest.raises(UpdateError, match="lokale Änderungen"):
        BoxUpdater(box).install()


def test_anderer_zweig_blockiert(repos):
    _, box = repos
    _git(box, "checkout", "-q", "-b", "test")
    with pytest.raises(UpdateError, match="Zweig"):
        BoxUpdater(box).check()


def test_eigene_commits_blockieren(repos):
    upstream, box = repos
    _commit(upstream, "0.2.1.2")
    _commit(box, "0.2.1.9")
    with pytest.raises(UpdateError, match="eigene Commits"):
        BoxUpdater(box).check()


def test_kein_git_ordner(tmp_path):
    with pytest.raises(UpdateError, match="kein Git-Ordner"):
        BoxUpdater(tmp_path).check()


class _FakeUpdater:
    def __init__(self, behind: int) -> None:
        self.behind = behind

    def check(self):
        return UpdateInfo("0.2.1.1", "0.2.1.5", self.behind)

    def install(self):
        return "Update von 0.2.1.1 auf 0.2.1.5 installiert."


def _app(tmp_path, behind, restarts):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    updater_factory=lambda _r: _FakeUpdater(behind),
                    restart_later=lambda: restarts.append(1))
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    html = app.handle(Request("GET", "/system", {}, {SESSION_COOKIE: token})).body
    csrf = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    return app, token, csrf, html


def test_web_suchen_und_installieren(tmp_path):
    restarts = []
    app, token, csrf, html = _app(tmp_path, 4, restarts)
    assert 'value="update_check"' in html and 'value="update_install"' not in html
    page = app.handle(Request("POST", "/system", {"csrf": csrf, "aktion": "update_check"},
                              {SESSION_COOKIE: token})).body
    assert "Update verfügbar: 0.2.1.5" in page and 'value="update_install"' in page
    page = app.handle(Request("POST", "/system", {"csrf": csrf, "aktion": "update_install"},
                              {SESSION_COOKIE: token})).body
    assert "installiert" in page and "startet in wenigen Sekunden neu" in page
    assert restarts == [1]


def test_web_aktuell(tmp_path):
    restarts = []
    app, token, csrf, _ = _app(tmp_path, 0, restarts)
    page = app.handle(Request("POST", "/system", {"csrf": csrf, "aktion": "update_check"},
                              {SESSION_COOKIE: token})).body
    assert "Die Box ist aktuell (Version 0.2.1.1)." in page and restarts == []
