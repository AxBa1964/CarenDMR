"""Update der Box aus dem Git-Repository (Web → System → Update, 0.2.1.195).

Die Box ist ein ``git clone`` von GitHub (Einrichtungsanleitung). Das Update
macht genau das, was bisher von Hand per SSH lief: ``git fetch`` + nur
Vorspulen (``merge --ff-only``) auf ``origin/main`` – nie Überschreiben, nie
Zusammenführen. Haben sich die Box-Pakete geändert (``requirements-box.txt``),
werden sie nachinstalliert. Danach startet der Dienst neu.

Lokale Änderungen oder ein anderer Zweig → kein Update (Klartext-Hinweis).
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

BRANCH = "main"
REMOTE = "origin"
REQUIREMENTS = "requirements-box.txt"
GIT_TIMEOUT = 120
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

    @property
    def update_available(self) -> bool:
        return self.behind > 0


_VERSION = re.compile(r'__version__\s*=\s*"([^"]+)"')


class BoxUpdater:
    def __init__(self, project_root: Path, *, runner: Runner | None = None,
                 python: str | None = None) -> None:
        self.root = Path(project_root)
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
        if branch != BRANCH:
            raise UpdateError(f"Die Box steht auf dem Zweig „{branch}“, nicht auf „{BRANCH}“. "
                              "Update bitte von Hand.")
        if self._git("status", "--porcelain", "--untracked-files=no"):
            raise UpdateError("Im Programmordner gibt es lokale Änderungen. Update bitte von Hand "
                              "(git status).")

    def _version_at(self, ref: str) -> str:
        text = self._git("show", f"{ref}:carendmr/version.py")
        found = _VERSION.search(text)
        return found.group(1) if found else "?"

    def check(self) -> UpdateInfo:
        self._preflight()
        try:
            self._git("fetch", "--quiet", REMOTE, BRANCH)
        except UpdateError as error:
            raise UpdateError(f"GitHub nicht erreichbar: {error}") from error
        behind = int(self._git("rev-list", "--count", f"HEAD..{REMOTE}/{BRANCH}") or "0")
        ahead = int(self._git("rev-list", "--count", f"{REMOTE}/{BRANCH}..HEAD") or "0")
        if ahead:
            raise UpdateError("Die Box hat eigene Commits, die nicht auf GitHub sind. "
                              "Update bitte von Hand.")
        return UpdateInfo(self._version_at("HEAD"), self._version_at(f"{REMOTE}/{BRANCH}"), behind)

    def install(self) -> str:
        info = self.check()
        if not info.update_available:
            return f"Die Box ist aktuell (Version {info.installed})."
        old = self._git("rev-parse", "HEAD")
        self._git("merge", "--ff-only", f"{REMOTE}/{BRANCH}")
        changed = self._git("diff", "--name-only", old, "HEAD").splitlines()
        text = f"Update von {info.installed} auf {info.available} installiert."
        if REQUIREMENTS in changed:
            try:
                code, out, err = self._run(
                    [self._python, "-m", "pip", "install", "-r", REQUIREMENTS], self.root, PIP_TIMEOUT)
            except (OSError, subprocess.TimeoutExpired) as error:
                code, err = 1, str(error)
            if code != 0:
                text += (" Achtung: Die Box-Pakete konnten nicht nachinstalliert werden "
                         f"({(err or '').strip()[-200:]}).")
            else:
                text += " Box-Pakete aktualisiert."
        return text
