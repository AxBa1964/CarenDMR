"""Update der Box aus dem Git-Repository (Web → System → Update, 0.2.1.195).

Seit 0.2.1.211 kommen Updates nur vom Zweig ``box-stabil``: Dorthin kommt ein
Stand erst, wenn er am Pi getestet ist (``tools/box_freigeben.py``). So bekommt
die Box nie einen ungetesteten ``main``-Stand. Ein kurzer Hinweissatz zur
Version steht in ``box_update.json`` (``{"version": …, "hinweis": …}``); er
wird nur angesagt, wenn die Version passt.

Die Box ist ein ``git clone`` von GitHub (Einrichtungsanleitung). Das Update
macht genau das, was bisher von Hand per SSH lief: ``git fetch`` + nur
Vorspulen (``merge --ff-only``) auf ``origin/main`` – nie Überschreiben, nie
Zusammenführen. Haben sich die Box-Pakete geändert (``requirements-box.txt``),
werden sie nachinstalliert. Danach startet der Dienst neu.

Lokale Änderungen oder ein anderer Zweig → kein Update (Klartext-Hinweis).
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

BRANCH = "box-stabil"
NOTE_FILE = "box_update.json"
REMOTE = "origin"
REQUIREMENTS = "requirements-box.txt"
GIT_TIMEOUT = 120
START_FETCH_TIMEOUT = 10      # Prüfung beim Start: nie lange auf GitHub warten (0.2.1.213)
PIP_TIMEOUT = 900

CommandResult = tuple[int, str, str]
Runner = Callable[[Sequence[str], Path, int], CommandResult]


def _default_runner(args: Sequence[str], cwd: Path, timeout: int) -> CommandResult:
    proc = subprocess.run(list(args), cwd=str(cwd), capture_output=True, text=True,
                          timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


class UpdateError(RuntimeError):
    """Update nicht möglich (Klartext für die Web-Seite)."""


@dataclass(frozen=True)
class UpdateInfo:
    installed: str
    available: str
    behind: int
    note: str = ""          # kurzer Satz zur neuen Version (box_update.json), sonst leer

    @property
    def update_available(self) -> bool:
        return self.behind > 0


_VERSION = re.compile(r'__version__\s*=\s*"([^"]+)"')


class BoxUpdater:
    def __init__(self, project_root: Path, *, runner: Runner | None = None,
                 python: str | None = None, branch: str = BRANCH,
                 fetch_timeout: int = GIT_TIMEOUT) -> None:
        self.root = Path(project_root)
        self.branch = branch
        self._fetch_timeout = int(fetch_timeout)
        self._run = runner or _default_runner
        self._python = python or str(self.root / ".venv" / "bin" / "python")

    def _git(self, *args: str, timeout: int = GIT_TIMEOUT) -> str:
        try:
            code, out, err = self._run(["git", *args], self.root, timeout)
        except FileNotFoundError as error:
            raise UpdateError("git ist auf der Box nicht installiert.") from error
        except subprocess.TimeoutExpired as error:
            raise UpdateError("git antwortet nicht (Zeitüberschreitung).") from error
        if code != 0:
            raise UpdateError((err or out).strip() or f"git-Fehler {code}")
        return out.strip()

    def _preflight(self) -> None:
        if not (self.root / ".git").exists():
            raise UpdateError("Diese Installation ist kein Git-Ordner – Update hier nicht möglich.")
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD")
        if branch != self.branch:
            raise UpdateError(
                f"Die Box steht auf dem Zweig „{branch}“, Updates kommen aber vom Zweig "
                f"„{self.branch}“. Einmalig von Hand umstellen: git fetch {REMOTE} {self.branch} "
                f"und git checkout -B {self.branch} --track {REMOTE}/{self.branch}")
        if self._git("status", "--porcelain", "--untracked-files=no"):
            raise UpdateError("Im Programmordner gibt es lokale Änderungen. Update bitte von Hand "
                              "(git status).")

    def _version_at(self, ref: str) -> str:
        text = self._git("show", f"{ref}:carendmr/version.py")
        found = _VERSION.search(text)
        return found.group(1) if found else "?"

    def _note_at(self, ref: str, version: str) -> str:
        """Hinweissatz aus ``box_update.json`` – nur, wenn er zu ``version`` gehört."""
        try:
            data = json.loads(self._git("show", f"{ref}:{NOTE_FILE}"))
        except (UpdateError, ValueError):
            return ""
        if not isinstance(data, dict) or str(data.get("version", "")).strip() != version:
            return ""
        return " ".join(str(data.get("hinweis", "")).split())

    def check(self) -> UpdateInfo:
        self._preflight()
        remote_ref = f"{REMOTE}/{self.branch}"
        try:
            self._git("fetch", "--quiet", REMOTE,
                      f"+refs/heads/{self.branch}:refs/remotes/{remote_ref}",
                      timeout=self._fetch_timeout)
        except UpdateError as error:
            raise UpdateError(f"GitHub nicht erreichbar: {error}") from error
        behind = int(self._git("rev-list", "--count", f"HEAD..{remote_ref}") or "0")
        ahead = int(self._git("rev-list", "--count", f"{remote_ref}..HEAD") or "0")
        if ahead:
            raise UpdateError("Die Box hat eigene Commits, die nicht auf GitHub sind. "
                              "Update bitte von Hand.")
        available = self._version_at(remote_ref)
        note = self._note_at(remote_ref, available) if behind else ""
        return UpdateInfo(self._version_at("HEAD"), available, behind, note)

    def switch_branch(self, branch: str) -> str:
        """Box auf einen anderen Zweig stellen (``--box-zweig``, 0.2.1.212).

        Zum Testen einer neuen Version vor der Freigabe (``main``) und wieder
        zurück (``box-stabil``). Nur ohne lokale Änderungen; der Stand von GitHub
        wird genau übernommen (auch ein älterer). Danach Pakete wie beim Update.
        """
        if not (self.root / ".git").exists():
            raise UpdateError("Diese Installation ist kein Git-Ordner.")
        if self._git("status", "--porcelain", "--untracked-files=no"):
            raise UpdateError("Im Programmordner gibt es lokale Änderungen (git status).")
        remote_ref = f"{REMOTE}/{branch}"
        try:
            self._git("fetch", "--quiet", REMOTE, f"+refs/heads/{branch}:refs/remotes/{remote_ref}")
        except UpdateError as error:
            raise UpdateError(f"GitHub nicht erreichbar oder Zweig fehlt: {error}") from error
        old_version = self._version_at("HEAD")
        old = self._git("rev-parse", "HEAD")
        self._git("checkout", "--quiet", "-B", branch, "--track", remote_ref)
        text = f"Box steht jetzt auf „{branch}“, Version {self._version_at('HEAD')} (vorher {old_version})."
        changed = self._git("diff", "--name-only", old, "HEAD").splitlines()
        if REQUIREMENTS in changed:
            text += " " + self._install_requirements()
        return text

    def _install_requirements(self) -> str:
        try:
            code, _out, err = self._run(
                [self._python, "-m", "pip", "install", "-r", REQUIREMENTS], self.root, PIP_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as error:
            code, err = 1, str(error)
        if code != 0:
            return ("Achtung: Die Box-Pakete konnten nicht nachinstalliert werden "
                    f"({(err or '').strip()[-200:]}).")
        return "Box-Pakete aktualisiert."

    def install(self) -> str:
        info = self.check()
        if not info.update_available:
            return f"Die Box ist aktuell (Version {info.installed})."
        old = self._git("rev-parse", "HEAD")
        self._git("merge", "--ff-only", f"{REMOTE}/{self.branch}")
        changed = self._git("diff", "--name-only", old, "HEAD").splitlines()
        text = f"Update von {info.installed} auf {info.available} installiert."
        if REQUIREMENTS in changed:
            text += " " + self._install_requirements()
        return text


BRANCH_ALIASES = {"main": "main", "test": "main", "stabil": BRANCH, BRANCH: BRANCH}


def run_switch_branch(project_root: Path, name: str, *, say: Callable[[str], None] = print,
                      updater: BoxUpdater | None = None,
                      restart: Callable[[], object] | None = None) -> int:
    """``python main.py --box-zweig main|stabil`` – Testversion holen bzw. zurück."""
    branch = BRANCH_ALIASES.get(str(name).strip().lower())
    if branch is None:
        say(f"Unbekannter Zweig „{name}“. Erlaubt: main (Testversion) oder stabil.")
        return 2
    try:
        say((updater or BoxUpdater(project_root)).switch_branch(branch))
    except UpdateError as error:
        say(f"Nicht umgestellt: {error}")
        return 1
    if branch != BRANCH:
        say("Hinweis: Auf „main“ meldet „Prüfe Update“, dass die Box nicht auf box-stabil steht. "
            "Nach dem Test zurück mit: .venv/bin/python main.py --box-zweig stabil")
    if restart is None:
        from carendmr.box import system_control

        restart = system_control.restart_service
    try:
        restart()
        say("Box-Dienst neu gestartet.")
    except Exception as error:
        say(f"Box-Dienst bitte von Hand neu starten (sudo systemctl restart carendmr-box): {error}")
    return 0
