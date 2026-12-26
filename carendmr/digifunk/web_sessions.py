"""Anmeldungen im DigiFunk Studio, die einen Neustart überstehen (0.2.1.444, Axel 26.12.2026).

Gleiche Schnittstelle wie ``box.web.auth.SessionStore`` (create, is_valid, csrf_token, check_csrf,
destroy), aber 30 Tage gültig und in ``config/studio_sessions.local.json`` gespeichert. In der Datei steht
nie das Sitzungs-Token selbst, nur sein SHA-256-Prüfwert – wer die Datei liest, kann sich damit nicht
anmelden. Das Kennwort steht ohnehin nur als PBKDF2-Hash in seiner eigenen Datei.

``clear()`` beendet alle Anmeldungen (neues Kennwort), auf Wunsch außer der eigenen.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
from pathlib import Path
from typing import Callable

SESSIONS_FILE = "studio_sessions.local.json"
SESSION_DAYS = 30
SESSION_SECONDS = SESSION_DAYS * 24 * 3600
MAX_SESSIONS = 20                    # Handy, PC, Tablet … ältere fallen heraus

_log = logging.getLogger("carendmr.digifunk.web")


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class PersistentSessionStore:
    def __init__(self, project_root: Path, *, ttl_seconds: float = SESSION_SECONDS,
                 clock: Callable[[], float] = time.time) -> None:
        self._path = Path(project_root) / "config" / SESSIONS_FILE
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: dict[str, dict] = self._load()

    @property
    def cookie_max_age(self) -> int:
        """Für das Cookie: der Browser behält die Anmeldung auch nach dem Schließen."""
        return int(self._ttl)

    # ------------------------------------------------------------ Datei
    def _load(self) -> dict[str, dict]:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        items = raw.get("sessions") if isinstance(raw, dict) else None
        if not isinstance(items, dict):
            return {}
        now = self._clock()
        return {key: value for key, value in items.items()
                if isinstance(value, dict) and isinstance(value.get("csrf"), str)
                and isinstance(value.get("expires"), (int, float)) and value["expires"] > now}

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"sessions": self._sessions}, indent=1) + "\n", encoding="utf-8")
            tmp.replace(self._path)
        except OSError as error:                 # dann gilt die Anmeldung eben nur bis zum Neustart
            _log.warning("Anmeldungen nicht gespeichert: %s", error)

    # ------------------------------------------------------------ wie SessionStore
    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            now = self._clock()
            self._sessions = {k: v for k, v in self._sessions.items() if v["expires"] > now}
            self._sessions[_digest(token)] = {"expires": now + self._ttl, "csrf": secrets.token_urlsafe(16)}
            while len(self._sessions) > MAX_SESSIONS:
                oldest = min(self._sessions, key=lambda k: self._sessions[k]["expires"])
                self._sessions.pop(oldest)
            self._save()
        return token

    def _get(self, token: str | None) -> dict | None:
        if not token:
            return None
        key = _digest(token)
        with self._lock:
            session = self._sessions.get(key)
            if session is None:
                return None
            if session["expires"] <= self._clock():
                self._sessions.pop(key, None)
                self._save()
                return None
            return session

    def is_valid(self, token: str | None) -> bool:
        return self._get(token) is not None

    def csrf_token(self, token: str | None) -> str | None:
        session = self._get(token)
        return session["csrf"] if session else None

    def check_csrf(self, token: str | None, csrf: str | None) -> bool:
        expected = self.csrf_token(token)
        return bool(expected) and bool(csrf) and hmac.compare_digest(expected, csrf)

    def destroy(self, token: str | None) -> None:
        if not token:
            return
        with self._lock:
            if self._sessions.pop(_digest(token), None) is not None:
                self._save()

    def clear(self, keep: str | None = None) -> None:
        """Alle Anmeldungen beenden (neues Kennwort); ``keep`` = die eigene bleibt."""
        with self._lock:
            kept = _digest(keep) if keep else None
            self._sessions = {k: v for k, v in self._sessions.items() if k == kept}
            self._save()

    def __len__(self) -> int:
        return len(self._sessions)
