"""YSF (C4FM) am DigiFunkPortable (0.2.1.445, Axel 26.12.2026: „wie beim Großen“).

Die Box-Technik, auf der das Portable läuft, kann YSF seit 0.2.1.353 (Reflektor, Raum = DG-ID,
Empfang und Senden über den Sprach-Codec, Favoriten in ``box_ysf_favorites.local.json``,
vorbelegt 26200 Raum 63 Deutschland und Raum 99 Echo). Hier kommt nur die Bedienung dazu:

- Netz wechseln (``actions.switch_network`` wie X doppelt an Carens Box),
- Reflektor suchen (Weltliste von pistar.uk, ``ysf/hosts.py``) über die Bildschirmtastatur,
- Raum wählen (Raumliste vom Dashboard, bei 26200 ysf-deutschland.de, ``ysf/rooms.py``).

Ein gewählter Reflektor/Raum wird wie bei der Box zum YSF-Favoriten (falls noch nicht da) und
verbunden. Carens Box bleibt unverändert.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.portable")

MAX_HOSTS = 40
NO_ROOM = (0, "ohne Raum")
SWITCH_WAIT = 20.0               # so lange auf den Wechsel ins YSF-Netz warten


class PortableYsf:
    def __init__(self, project_root: Path, actions=None, *, hosts=None, rooms=None,
                 run: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.root = Path(project_root)
        self.actions = actions
        self._hosts = hosts
        self._rooms = rooms
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self.found: list = []                    # Suchergebnis (YsfHost)
        self.room_list: list[tuple[int, str]] = []
        self.reflector: tuple[int, str] = (0, "")   # Reflektor der Raumliste
        self.loading = False
        self.message = ""
        import time

        self._sleep = time.sleep

    # ------------------------------------------------------------ Zustand
    @property
    def active(self) -> bool:
        return str(getattr(self.actions, "network", "dmr") or "dmr") == "ysf"

    def current_reflector(self) -> int:
        if not self.active:
            return 0
        try:
            return int(getattr(self.actions.operation, "talkgroup", 0) or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def hosts(self):
        if self._hosts is None:
            from carendmr.ysf.hosts import YsfHostBook

            self._hosts = YsfHostBook(self.root)
            try:
                self._hosts.start_if_due()          # Weltliste höchstens einmal am Tag laden
            except Exception as error:
                _log.info("YSF-Reflektorliste: %s", error)
        return self._hosts

    @property
    def rooms(self):
        if self._rooms is None:
            from carendmr.ysf.rooms import YsfRoomBook

            self._rooms = YsfRoomBook(self.root)
        return self._rooms

    def name_of(self, number: int) -> str:
        try:
            host = self.hosts.lookup(int(number))
        except Exception:
            host = None
        return (getattr(host, "name", "") or "").strip()

    # ------------------------------------------------------------ Reflektor suchen
    def search(self, text: str) -> int:
        try:
            self.found = list(self.hosts.search(text, limit=MAX_HOSTS))
        except Exception as error:
            self.found = []
            self.message = str(error)[:40]
            return 0
        self.message = "" if self.found else "nichts gefunden"
        return len(self.found)

    # ------------------------------------------------------------ Räume
    def load_rooms(self, number: int, name: str = "") -> None:
        """Raumliste im Hintergrund laden (Dashboard, höchstens wenige Sekunden)."""
        number = int(number)
        self.reflector = (number, name or self.name_of(number))
        cached = []
        try:
            cached = [(room.dgid, room.name) for room in self.rooms.cached(number)]
        except Exception:
            pass
        self.room_list = [NO_ROOM] + [r for r in cached if r[0]]
        self.loading = True
        self.message = "Räume laden ..."

        def job() -> None:
            try:
                rooms = [(room.dgid, room.name) for room in self.rooms.rooms(number)]
            except Exception as error:
                rooms = []
                _log.info("YSF-Räume %s: %s", number, error)
            if self.reflector[0] != number:
                return
            if rooms:
                self.room_list = [NO_ROOM] + [r for r in rooms if r[0]]
            self.loading = False
            self.message = "" if len(self.room_list) > 1 else "keine Raumliste"
        self._run(job)

    # ------------------------------------------------------------ Verbinden
    def connect(self, number: int, name: str, room: int) -> None:
        """Reflektor/Raum als YSF-Favorit (falls neu) anlegen und verbinden (Hintergrund)."""
        actions = self.actions
        if actions is None:
            return
        from carendmr.box.ysf_favorites import BoxYsfChannel

        number, room = int(number), int(room or 0)
        label = str(name or "").strip()

        def job() -> None:
            if not self.active and callable(getattr(actions, "switch_network", None)):
                actions.switch_network()            # erst ins YSF-Netz (läuft im Hintergrund)
                for _ in range(int(SWITCH_WAIT / 0.25)):
                    if self.active:
                        break
                    self._sleep(0.25)
                if not self.active:
                    self.message = "YSF nicht erreichbar"
                    return
            fav = getattr(actions, "_fav", None)
            try:
                favorites = list(fav.favorites("ysf"))
                index = next((i for i, c in enumerate(favorites)
                              if int(c.talkgroup) == number and int(getattr(c, "room", 0) or 0) == room), -1)
                if index < 0:
                    fav.add_favorite("ysf", BoxYsfChannel(number, label, room))
                    favorites = list(fav.favorites("ysf"))
                    index = next((i for i, c in enumerate(favorites)
                                  if int(c.talkgroup) == number and int(getattr(c, "room", 0) or 0) == room), -1)
            except Exception as error:
                self.message = f"nicht gespeichert: {error}"[:40]
                _log.warning("YSF-Favorit %s Raum %s: %s", number, room, error)
                return
            if index < 0:
                return
            clear = getattr(actions, "clear_receive_mute", None)
            if callable(clear):
                clear()
            actions._browse_index = index
            actions.select_browsed()
        self._run(job)
