"""Getestete Version für die Box freigeben: Zweig ``box-stabil`` vorsetzen (0.2.1.211).

Die Box holt Updates nur von ``box-stabil``. Nach einem erfolgreichen Test am Pi:

    python tools/box_freigeben.py 0.2.1.211

Das Skript sucht in ``origin/main`` den letzten Stand mit genau dieser Version
(spätere Versionen bleiben draußen), zeigt Version und Hinweissatz
(``box_update.json``) und schiebt ``box-stabil`` nach Rückfrage dorthin vor.
Nur Vorspulen – nie zurück, nie erzwingen (kein force-push).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence

REMOTE = "origin"
SOURCE = "main"
TARGET = "box-stabil"
NOTE_FILE = "box_update.json"
_VERSION = re.compile(r'__version__\s*=\s*"([^"]+)"')

Git = Callable[[Sequence[str]], tuple[int, str]]


class ReleaseError(RuntimeError):
    pass


def _make_git(root: Path) -> Git:
    def git(args: Sequence[str]) -> tuple[int, str]:
        proc = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True)
        return proc.returncode, (proc.stdout if proc.returncode == 0 else proc.stderr).strip()
    return git


def _ok(git: Git, *args: str) -> str:
    code, out = git(args)
    if code != 0:
        raise ReleaseError(f"git {' '.join(args)}: {out}")
    return out


def version_key(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError as error:
        raise ReleaseError(f"Ungültige Versionsnummer: {version}") from error


def version_at(git: Git, ref: str) -> str:
    code, text = git(["show", f"{ref}:carendmr/version.py"])
    found = _VERSION.search(text) if code == 0 else None
    return found.group(1) if found else ""


def note_at(git: Git, ref: str, version: str) -> str:
    code, text = git(["show", f"{ref}:{NOTE_FILE}"])
    if code != 0:
        return ""
    try:
        data = json.loads(text)
    except ValueError:
        return ""
    if not isinstance(data, dict) or str(data.get("version", "")).strip() != version:
        return ""
    return " ".join(str(data.get("hinweis", "")).split())


def find_release_commit(git: Git, version: str) -> str:
    """Letzter Commit (erste Elternlinie von origin/main) mit genau dieser Version."""
    wanted = version_key(version)
    for commit in _ok(git, "rev-list", "--first-parent", f"{REMOTE}/{SOURCE}").split():
        found = version_at(git, commit)
        if not found:
            continue
        key = version_key(found)
        if key == wanted:
            return commit
        if key < wanted:
            break
    raise ReleaseError(f"Version {version} gibt es in {REMOTE}/{SOURCE} nicht.")


def plan(git: Git, version: str) -> tuple[str, str, str]:
    """→ (Commit, bisherige Version auf box-stabil oder "", Hinweissatz)."""
    _ok(git, "fetch", "--quiet", REMOTE)
    commit = find_release_commit(git, version)
    code, current = git(["rev-parse", "--verify", "--quiet", f"refs/remotes/{REMOTE}/{TARGET}"])
    previous = ""
    if code == 0 and current:
        previous = version_at(git, current)
        if git(["merge-base", "--is-ancestor", current, commit])[0] != 0:
            raise ReleaseError(f"{TARGET} steht auf {previous or current[:10]} und liegt nicht "
                               f"vor Version {version} – Freigabe nur vorwärts.")
        if current == commit:
            raise ReleaseError(f"Version {version} ist bereits freigegeben.")
    return commit, previous, note_at(git, commit, version)


def release(git: Git, commit: str) -> None:
    _ok(git, "push", REMOTE, f"{commit}:refs/heads/{TARGET}")


def main(argv: list[str] | None = None, *, git: Git | None = None,
         ask: Callable[[str], str] = input, out: Callable[[str], None] = print) -> int:
    parser = argparse.ArgumentParser(description="Getestete Version für die Box freigeben.")
    parser.add_argument("version", help="getestete Version, z. B. 0.2.1.211")
    parser.add_argument("--ja", action="store_true", help="ohne Rückfrage freigeben")
    args = parser.parse_args(argv)
    git = git or _make_git(Path(__file__).resolve().parent.parent)
    try:
        commit, previous, note = plan(git, args.version)
        out(f"Freigabe für die Box: Version {args.version} (Commit {commit[:10]})")
        out(f"Bisher auf {TARGET}: {previous or '– (Zweig wird angelegt)'}")
        out(f"Hinweissatz: {note or '– (die Box sagt nur die Versionsnummer)'}")
        if not args.ja and ask("Freigeben? (j/n) ").strip().lower() not in ("j", "ja", "y"):
            out("Nicht freigegeben.")
            return 1
        release(git, commit)
    except ReleaseError as error:
        out(f"Fehler: {error}")
        return 2
    out(f"Freigegeben. Boxen finden Version {args.version} jetzt mit „prüfe Update“ "
        "und beim nächsten Start.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
