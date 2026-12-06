"""DigiFunk nur einmal starten (Qt-frei, 0.2.1.226).

Zwei laufende DigiFunk teilen sich Soundkarte, GPIO und die BrandMeister-Kennung –
das zweite bekommt keinen Ton und keine Verbindung (Pi-Test 06.12.2026). Die
Sperre ist eine gesperrte Datei ``logs/digifunk.lock`` mit der Prozessnummer.
Das Betriebssystem gibt sie frei, sobald der Prozess endet (auch bei Absturz
oder ``os.execv`` beim Neustart, weil Python Dateien nicht vererbt).
"""
from __future__ import annotations

import os
from pathlib import Path

LOCK_FILE = "digifunk.lock"


def lock_path(project_root: Path) -> Path:
    return Path(project_root) / "logs" / LOCK_FILE


class InstanceLock:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._fd: int | None = None

    def acquire(self) -> bool:
        """True, wenn diese Instanz die einzige ist (Sperre gehalten bis ``release``)."""
        if self._fd is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            _lock(fd)
        except OSError:
            os.close(fd)
            return False
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        self._fd = fd
        return True

    def other_pid(self) -> int | None:
        """Prozessnummer der laufenden Instanz laut Sperrdatei (oder None)."""
        try:
            text = self.path.read_text(encoding="ascii", errors="replace").strip()
        except OSError:
            return None
        return int(text) if text.isdigit() else None

    def release(self) -> None:
        if self._fd is None:
            return
        try:
            _unlock(self._fd)
        except OSError:
            pass
        os.close(self._fd)
        self._fd = None


def _lock(fd: int) -> None:
    try:
        import fcntl
    except ImportError:  # Windows (Tests am PC)
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        return
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(fd: int) -> None:
    try:
        import fcntl
    except ImportError:
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        return
    fcntl.flock(fd, fcntl.LOCK_UN)


def already_running_message(pid: int | None) -> str:
    who = f" (Prozess {pid})" if pid else ""
    return (f"DigiFunk läuft schon{who} – ein zweites Mal starten geht nicht (Soundkarte, "
            "Bedienfeld und Anmeldung wären doppelt belegt).\n"
            "Beenden: im Menü „Programm beenden“ oder  pkill -f \"main.py --digifunk\"")
