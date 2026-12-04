"""0.2.1.211: Update per Sprache und beim Start, Quelle nur Zweig ``box-stabil``.

Ohne Audio und ohne Vosk; Git-Teile mit echten Wegwerf-Repositories.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import UPDATE_UNAVAILABLE, BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.update_offer import (
    DECLINED, INSTALLING, NOTHING_TO_CONFIRM, RESTARTING, UpdateOffer, spoken_version,
)
from carendmr.box.updater import BRANCH, BoxUpdater, UpdateError, UpdateInfo
from carendmr.box.voice import commands as vc
from carendmr.box.voice.service import VoiceCommandService

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import box_freigeben  # noqa: E402

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git fehlt")


# ------------------------------------------------------------------ Git-Hilfen
def _git(cwd: Path, *args: str) -> str:
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "PATH": os.environ["PATH"], "HOME": str(cwd)}
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          env=env).stdout.strip()


def _commit(repo: Path, version: str, note: dict | None = None) -> str:
    (repo / "carendmr").mkdir(exist_ok=True)
    (repo / "carendmr" / "version.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    if note is not None:
        (repo / "box_update.json").write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", version)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def stabil(tmp_path):
    upstream = tmp_path / "up"
    upstream.mkdir()
    _git(upstream, "init", "-q", "-b", "box-stabil")
    _commit(upstream, "0.2.1.210")
    box = tmp_path / "box"
    _git(tmp_path, "clone", "-q", str(upstream), str(box))
    return upstream, box


# ------------------------------------------------------------------- Updater
def test_quelle_ist_box_stabil():
    assert BRANCH == "box-stabil"


@needs_git
def test_hinweissatz_nur_zur_passenden_version(stabil):
    upstream, box = stabil
    _commit(upstream, "0.2.1.211", {"version": "0.2.1.211", "hinweis": "Fehler beim Senden behoben."})
    info = BoxUpdater(box).check()
    assert info == UpdateInfo("0.2.1.210", "0.2.1.211", 1, "Fehler beim Senden behoben.")
    _commit(upstream, "0.2.1.212")            # alter Satz gehört nicht zu 212
    assert BoxUpdater(box).check().note == ""


@needs_git
def test_box_auf_main_bekommt_umstell_hinweis(stabil):
    _, box = stabil
    _git(box, "checkout", "-q", "-b", "main")
    with pytest.raises(UpdateError, match="box-stabil") as error:
        BoxUpdater(box).check()
    assert "git checkout -B box-stabil --track origin/box-stabil" in str(error.value)


@needs_git
def test_main_staende_kommen_nicht_auf_die_box(stabil):
    upstream, box = stabil
    _git(upstream, "checkout", "-q", "-b", "main")
    _commit(upstream, "0.2.1.299")             # ungetestet auf main
    info = BoxUpdater(box).check()
    assert not info.update_available and info.available == "0.2.1.210"


# -------------------------------------------------------------- Angebot
class FakeUpdater:
    def __init__(self, info=None, error=None, install_text="Update von 0.2.1.210 auf 0.2.1.211 installiert."):
        self.info, self.error, self.install_text = info, error, install_text
        self.installed = 0

    def check(self):
        if self.error:
            raise self.error
        return self.info

    def install(self):
        self.installed += 1
        if self.error:
            raise self.error
        return self.install_text


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def _offer(updater, clock=None, restarts=None):
    return UpdateOffer(lambda: updater, restart=lambda: restarts.append(1) if restarts is not None else None,
                       clock=clock or Clock())


def test_sprechbare_version():
    assert spoken_version("0.2.1.211") == "0 Punkt 2 Punkt 1 Punkt 211"


def test_kein_update():
    offer = _offer(FakeUpdater(UpdateInfo("0.2.1.211", "0.2.1.211", 0)))
    assert offer.check() == "Kein Update. Version 0 Punkt 2 Punkt 1 Punkt 211 ist aktuell."
    assert offer.check(quiet=True) == "" and not offer.pending


def test_update_mit_und_ohne_hinweis():
    offer = _offer(FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 3, "Fehler beim Senden behoben")))
    text = offer.check(quiet=True)
    assert text.startswith("Ein Update auf Version 0 Punkt 2 Punkt 1 Punkt 211 ist verfügbar. "
                           "Fehler beim Senden behoben. ")
    assert "Ja sagen" in text and offer.pending
    offer = _offer(FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 3)))
    assert "verfügbar. Zum Installieren" in offer.check()


def test_fehler_beim_pruefen():
    offer = _offer(FakeUpdater(error=UpdateError("GitHub nicht erreichbar: x")))
    assert offer.check() == "Update-Prüfung nicht möglich. GitHub nicht erreichbar: x"
    assert offer.check(quiet=True) == ""            # beim Start ohne Internet: still


def test_ja_installiert_und_startet_neu():
    updater, restarts, said = FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 1)), [], []
    offer = _offer(updater, restarts=restarts)
    offer.check()
    offer.confirm(said.append)
    assert said == [INSTALLING, RESTARTING] and updater.installed == 1 and restarts == [1]
    assert not offer.pending


def test_ja_ohne_angebot_und_nach_ablauf():
    clock, said = Clock(), []
    updater = FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 1))
    offer = _offer(updater, clock=clock)
    offer.confirm(said.append)
    assert said == [NOTHING_TO_CONFIRM]
    offer.check()
    clock.now = 301.0
    offer.confirm(said.append)
    assert said[-1] == NOTHING_TO_CONFIRM and updater.installed == 0


def test_nein_verwirft():
    offer = _offer(FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 1)))
    offer.check()
    assert offer.decline() == DECLINED and not offer.pending
    assert offer.decline() == NOTHING_TO_CONFIRM


def test_fehlgeschlagenes_update_startet_nicht_neu():
    updater, restarts, said = FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 1)), [], []
    offer = _offer(updater, restarts=restarts)
    offer.check()
    updater.error = UpdateError("lokale Änderungen")
    offer.confirm(said.append)
    assert said[-1].startswith("Das Update ist fehlgeschlagen. lokale Änderungen")
    assert "bisherigen Stand" in said[-1] and restarts == []


# ------------------------------------------------------------- Sprachbefehle
@pytest.mark.parametrize("text, kind", [
    ("prüfe update", vc.UPDATE_CHECK),
    ("update", vc.UPDATE_CHECK),
    ("ja", vc.YES),
    ("nein", vc.NO),
])
def test_update_befehle(text, kind):
    assert vc.parse_command(text).kind == kind


def test_ja_nein_nur_allein():
    # „nein“ zwischen Ziffern ist kein Nein (Verwechslung mit „neun“)
    assert vc.parse_command("neun nein neun null").kind == vc.TALKGROUP


def test_ja_nein_nur_bei_offenem_angebot_im_wortschatz():
    assert not {"ja", "nein"} & set(vc.vocabulary([]))
    assert {"ja", "nein"} <= set(vc.vocabulary([], confirm=True))
    assert {"prüfe update", "update"} <= set(vc.vocabulary([]))
    assert "Prüfe Update" in vc.HELP_TEXT


class VocabRecognizer:
    def __init__(self):
        self.vocabularies = []

    def recognize(self, pcm16, vocabulary=None):
        self.vocabularies.append(list(vocabulary or []))
        return "ja"


def test_dienst_nimmt_ja_nein_bei_angebot_auf():
    rec = VocabRecognizer()
    pending = [False]
    service = VoiceCommandService(lambda s, m: None, rec, confirm_words=lambda: pending[0])
    audio = np.zeros(16_000, dtype="float32")
    service.recognize(audio)
    assert "ja" not in rec.vocabularies[-1]
    pending[0] = True
    command, _ = service.recognize(audio)
    assert "ja" in rec.vocabularies[-1] and command.kind == vc.YES


# -------------------------------------------------------------- Aktionen
class FakeOperation:
    receive_muted = False


def _actions(tmp_path, updates):
    out = FakeVoice()
    actions = BoxKeypadActions(FakeOperation(), BoxFavoritesService(tmp_path),
                               Announcer(out, synchronous=True), background=lambda f: f(),
                               updates=updates)
    return actions, out


def test_aktionen_pruefen_ja_nein(tmp_path):
    restarts = []
    updater = FakeUpdater(UpdateInfo("0.2.1.210", "0.2.1.211", 1))
    actions, out = _actions(tmp_path, _offer(updater, restarts=restarts))
    assert not actions.update_pending
    actions.run_voice_command(vc.Command(vc.UPDATE_CHECK))
    assert out.spoken[0] == "Ich suche nach einem Update."
    assert out.spoken[1].startswith("Ein Update auf Version") and actions.update_pending
    actions.run_voice_command(vc.Command(vc.NO))
    assert out.spoken[-1] == DECLINED and updater.installed == 0
    actions.run_voice_command(vc.Command(vc.UPDATE_CHECK))
    actions.run_voice_command(vc.Command(vc.YES))
    assert out.spoken[-2:] == [INSTALLING, RESTARTING] and restarts == [1]


def test_aktionen_ohne_updater(tmp_path):
    actions, out = _actions(tmp_path, None)
    actions.run_voice_command(vc.Command(vc.UPDATE_CHECK))
    assert out.spoken == [UPDATE_UNAVAILABLE] and not actions.update_pending


# ------------------------------------------------------- Freigabe-Werkzeug
@pytest.fixture()
def release_repos(tmp_path):
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    work = tmp_path / "work"
    _git(tmp_path, "clone", "-q", str(remote), str(work))
    _git(work, "checkout", "-q", "-b", "main")
    commits = {
        "210": _commit(work, "0.2.1.210"),
        "211": _commit(work, "0.2.1.211", {"version": "0.2.1.211", "hinweis": "Update per Sprache."}),
    }
    (work / "doku.md").write_text("Nachtrag\n", encoding="utf-8")
    commits["211doc"] = _commit(work, "0.2.1.211")        # Doku-Nachtrag, gleiche Version
    commits["212"] = _commit(work, "0.2.1.212")           # noch ungetestet
    _git(work, "push", "-q", "origin", "main")

    def git(args):
        proc = subprocess.run(["git", *args], cwd=work, capture_output=True, text=True,
                              env={**os.environ, "HOME": str(tmp_path)})
        return proc.returncode, (proc.stdout if proc.returncode == 0 else proc.stderr).strip()
    return remote, work, git, commits


@needs_git
def test_freigabe_nimmt_letzten_stand_der_version(release_repos):
    remote, _, git, commits = release_repos
    lines = []
    assert box_freigeben.main(["0.2.1.211", "--ja"], git=git, out=lines.append) == 0
    assert _git(remote, "rev-parse", "box-stabil") == commits["211doc"]
    assert any("Hinweissatz: Update per Sprache." in line for line in lines)
    assert any("Zweig wird angelegt" in line for line in lines)


@needs_git
def test_freigabe_nur_vorwaerts_und_mit_rueckfrage(release_repos):
    remote, _, git, commits = release_repos
    assert box_freigeben.main(["0.2.1.212"], git=git, ask=lambda _: "n", out=lambda _: None) == 1
    assert box_freigeben.main(["0.2.1.212", "--ja"], git=git, out=lambda _: None) == 0
    lines = []
    assert box_freigeben.main(["0.2.1.211", "--ja"], git=git, out=lines.append) == 2
    assert "nur vorwärts" in lines[-1]
    assert _git(remote, "rev-parse", "box-stabil") == commits["212"]
    assert box_freigeben.main(["0.2.1.299", "--ja"], git=git, out=lines.append) == 2
    assert "gibt es" in lines[-1]
