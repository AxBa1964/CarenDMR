"""Funkfreunde (Qt-frei, Wunsch 07.12.2026, 0.2.1.276).

Eigene Liste des engeren Kreises: Rufzeichen (oder DMR-ID) mit Namen, z. B.
„DO4ADK – Andreas“, und je Freund „melden, wenn online“. Getrennt von „Rufzeichen
beobachten“ (Diplome, Sonderstationen), aber dieselbe Technik: der Last-Heard-Feed von
BrandMeister (``callwatch.CallWatch``). „Online“ heißt: spricht gerade irgendwo bei
BrandMeister – „angemeldet, ohne zu sprechen“ liefert BrandMeister nicht (siehe callwatch).

Der Name wird beim Anlegen aus den Kontaktdaten (RadioID, Vorname) vorgeschlagen und
kann geändert werden. Datei: ``config/digifunk_funkfreunde.local.json``.
"""
from __future__ import annotations

import json
import logging
import threading
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from carendmr.digifunk.blocklist import BlocklistError

_log = logging.getLogger("carendmr.digifunk")

FRIENDS_FILE = "digifunk_funkfreunde.local.json"
FRIEND_REPEAT_SECONDS = 1800.0      # derselbe Freund frühestens nach 30 Min. wieder gemeldet
MAX_FRIENDS = 200


@dataclass(frozen=True)
class Friend:
    callsign: str = ""
    dmr_id: int = 0
    name: str = ""
    notify: bool = True

    def station(self) -> str:
        return self.callsign or f"ID {self.dmr_id}"

    def label(self) -> str:
        """„DO4ADK · Andreas“ bzw. nur das Rufzeichen – Rufzeichen zuerst (Axel 11.12., 0.2.1.315)."""
        return f"{self.station()} · {self.name}" if self.name else self.station()


def parse_friend_station(text: str) -> tuple[str, int]:
    """„do4adk“ → ("DO4ADK", 0), „2621234“ → ("", 2621234); Fehler als Klartext."""
    value = str(text or "").strip().upper().replace(" ", "")
    if not value:
        raise BlocklistError("Rufzeichen oder DMR-ID fehlt.")
    if value.isdigit():
        dmr_id = int(value)
        if not 1 <= dmr_id <= 9_999_999_999:
            raise BlocklistError("DMR-ID ist ungültig.")
        return "", dmr_id
    if not (3 <= len(value) <= 12 and value.replace("/", "").replace("-", "").isalnum()
            and any(c.isdigit() for c in value)):
        raise BlocklistError("Rufzeichen ist ungültig.")
    return value, 0


class FriendList:
    """Funkfreunde; ``matches`` (für den Feed, jeder Thread) gilt nur für „melden: ein“."""

    FILE = FRIENDS_FILE
    LABEL = "Funkfreunde"

    def __init__(self, project_root: Path) -> None:
        self.path = Path(project_root) / "config" / self.FILE
        self._lock = threading.Lock()
        self._friends: tuple[Friend, ...] = ()
        self._ids: frozenset[int] = frozenset()
        self._calls: frozenset[str] = frozenset()
        self._set(self._load())

    # -------------------------------------------------------------- Datei
    def _load(self) -> tuple[Friend, ...]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ()
        items = raw.get("friends") if isinstance(raw, dict) else None
        friends = []
        for item in items if isinstance(items, list) else ():
            if not isinstance(item, dict):
                continue
            try:
                dmr_id = max(0, int(item.get("dmr_id", 0) or 0))
            except (TypeError, ValueError):
                dmr_id = 0
            call = str(item.get("callsign", "") or "").strip().upper()
            if call or dmr_id:
                friends.append(Friend(call, dmr_id, str(item.get("name", "") or "").strip(),
                                      bool(item.get("notify", True))))
        return tuple(friends[:MAX_FRIENDS])

    def _save(self, friends: tuple[Friend, ...]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"friends": [asdict(f) for f in friends]}, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        tmp.replace(self.path)

    def _set(self, friends: tuple[Friend, ...]) -> None:
        notify = [f for f in friends if f.notify]
        with self._lock:
            self._friends = friends
            self._ids = frozenset(f.dmr_id for f in notify if f.dmr_id)
            self._calls = frozenset(f.callsign for f in notify if f.callsign)

    def _store(self, friends: tuple[Friend, ...]) -> None:
        self._save(friends)
        self._set(friends)

    def reload(self) -> None:
        """Datei neu lesen (Rückgängig im Studio, 0.2.1.338)."""
        self._set(self._load())

    # -------------------------------------------------------------- Lesen
    def entries(self) -> tuple[Friend, ...]:
        with self._lock:
            return self._friends

    def __len__(self) -> int:
        return len(self.entries())

    def wanted(self) -> bool:
        """Feed nötig? Nur, wenn mindestens ein Freund gemeldet werden soll."""
        with self._lock:
            return bool(self._ids or self._calls)

    def matches(self, source_id: int = 0, callsign: str = "") -> bool:
        call = str(callsign or "").strip().upper()
        with self._lock:
            return bool((source_id and int(source_id) in self._ids) or (call and call in self._calls))

    def find(self, source_id: int = 0, callsign: str = "") -> Friend | None:
        call = str(callsign or "").strip().upper()
        for friend in self.entries():
            if (source_id and friend.dmr_id == int(source_id)) or (call and friend.callsign == call):
                return friend
        return None

    # -------------------------------------------------------------- Ändern
    def _check_duplicate(self, callsign: str, dmr_id: int, skip: int | None = None) -> None:
        for index, friend in enumerate(self.entries()):
            if index == skip:
                continue
            if (callsign and friend.callsign == callsign) or (dmr_id and friend.dmr_id == dmr_id):
                raise BlocklistError(f"{friend.station()} steht schon in der Liste.")

    def add(self, text: str, name: str = "") -> Friend:
        callsign, dmr_id = parse_friend_station(text)
        self._check_duplicate(callsign, dmr_id)
        friends = self.entries()
        if len(friends) >= MAX_FRIENDS:
            raise BlocklistError("Die Liste ist voll.")
        friend = Friend(callsign, dmr_id, str(name or "").strip())
        self._store(friends + (friend,))
        _log.info("Funkfreunde: %s hinzugefügt", friend.station())
        return friend

    def update(self, index: int, text: str, name: str) -> Friend:
        friends = list(self.entries())
        if not 0 <= index < len(friends):
            raise BlocklistError("Eintrag nicht gefunden.")
        callsign, dmr_id = parse_friend_station(text)
        self._check_duplicate(callsign, dmr_id, skip=index)
        friends[index] = replace(friends[index], callsign=callsign, dmr_id=dmr_id, name=str(name or "").strip())
        self._store(tuple(friends))
        return friends[index]

    def set_notify(self, index: int, notify: bool) -> Friend:
        friends = list(self.entries())
        if not 0 <= index < len(friends):
            raise BlocklistError("Eintrag nicht gefunden.")
        friends[index] = replace(friends[index], notify=bool(notify))
        self._store(tuple(friends))
        return friends[index]

    def remove(self, index: int) -> None:
        friends = list(self.entries())
        if 0 <= index < len(friends):
            del friends[index]
            self._store(tuple(friends))


def suggest_name(project_root: Path, text: str) -> str:
    """Vorname aus den Kontaktdaten (RadioID) oder ""."""
    from carendmr.digifunk.callback import CallbackError, find_stations

    try:
        found = find_stations(project_root, text)
    except (CallbackError, OSError, Exception):
        return ""
    for contact in found:
        name = str(getattr(contact, "first_name", "") or "").strip()
        if name:
            return name
    return ""
