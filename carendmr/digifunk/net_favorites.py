"""Favoriten je Netz für DigiFunk – DMR/FM wie bisher, dazu YSF (0.2.1.290).

Die Box-Favoriten (``box/favorites.py``) kennen nur DMR und FM und bleiben
unverändert (Konzept „Nichts kaputt machen“). YSF-Favoriten liegen darum in einer
eigenen Datei ``config/digifunk_ysf_favorites.local.json`` – mit demselben Baustein,
dort im FM-Abschnitt (Reflektornummer statt TG, kein Zeitschlitz, keine Rufart).

Ab 0.2.1.302 trägt ein YSF-Favorit auch seinen **Senderaum** (DG-ID, dorthin geht
PTT, mit Namen) und **Mithör-Räume**. Derselbe Reflektor darf darum mehrmals in der
Liste stehen – mit anderem Senderaum (FAV 1 = 26200 Raum 63, FAV 2 = 26200 Raum 76).
Alte Einträge ohne Raum bleiben gültig.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from carendmr.box.favorites import HOTLIST_SLOTS, NETWORKS, BoxFavoritesError, BoxFavoritesService

YSF_FAVORITES_FILE = "digifunk_ysf_favorites.local.json"
_YSF_SECTION = "fm"            # Abschnitt ohne Zeitschlitz/Rufart
MAX_ROOM = 99
MAX_LISTEN_ROOMS = 10          # YSFO-Optionen haben 36 Zeichen: „76;63;79;…“ passt sicher


def clean_rooms(rooms, *, without: int | None = None) -> tuple[int, ...]:
    """Mithör-Räume: Zahlen 0–99, ohne Doppelte und ohne den Senderaum, sortiert."""
    result = []
    for room in rooms or ():
        try:
            number = int(room)
        except (TypeError, ValueError):
            continue
        if 0 <= number <= MAX_ROOM and number != without and number not in result:
            result.append(number)
    return tuple(sorted(result)[:MAX_LISTEN_ROOMS])


@dataclass(frozen=True)
class YsfChannel:
    """YSF-Favorit: Reflektor (``talkgroup``), Name, Senderaum und Mithör-Räume."""

    talkgroup: int
    name: str = ""
    room: int | None = None
    room_name: str = ""
    listen: tuple[int, ...] = ()
    timeslot: int = 0          # wie BoxChannel im FM-Abschnitt (keine Bedeutung bei YSF)
    call_type: str = ""

    def normalized(self, network: str = _YSF_SECTION) -> "YsfChannel":
        number = int(self.talkgroup)
        if not 1 <= number <= 99999:
            raise BoxFavoritesError("Die Reflektornummer muss zwischen 1 und 99999 liegen.")
        room = self.room
        if room is not None:
            room = int(room)
            if not 0 <= room <= MAX_ROOM:
                raise BoxFavoritesError("Der Raum muss zwischen 0 und 99 liegen.")
        listen = clean_rooms(self.listen, without=room) if room is not None else ()
        name = self.room_name.strip() if room is not None else ""
        return YsfChannel(number, self.name.strip(), room, name, listen)

    def key(self, network: str = _YSF_SECTION) -> tuple:
        return (int(self.talkgroup), self.room)

    def label(self) -> str:
        base = f"{self.name} ({self.talkgroup})" if self.name else str(self.talkgroup)
        return base if self.room is None else f"{base} Raum {self.room}"

    def to_dict(self, network: str = _YSF_SECTION) -> dict:
        data = {"talkgroup": self.talkgroup, "name": self.name}
        if self.room is not None:
            data["room"] = self.room
            if self.room_name:
                data["room_name"] = self.room_name
            if self.listen:
                data["listen"] = list(self.listen)
        return data

    @classmethod
    def from_dict(cls, item: dict) -> "YsfChannel":
        talkgroup = item.get("talkgroup", item.get("target"))
        if talkgroup is None:
            raise KeyError("talkgroup")
        room = item.get("room")
        listen = item.get("listen") or ()
        if not isinstance(listen, (list, tuple)):
            listen = ()
        return cls(int(talkgroup), str(item.get("name") or ""),
                   None if room is None else int(room), str(item.get("room_name") or ""),
                   tuple(listen))

    @classmethod
    def of(cls, channel) -> "YsfChannel":
        """Aus einem ``Channel`` (oder BoxChannel) der Oberfläche."""
        return cls(int(channel.talkgroup), str(channel.name or ""), getattr(channel, "room", None),
                   str(getattr(channel, "room_name", "") or ""), tuple(getattr(channel, "listen", ()) or ()))


class _YsfStore(BoxFavoritesService):
    """YSF-Favoriten mit Räumen; Speichern, Sortieren und Hotliste wie bei der Box."""

    def __init__(self, project_root: Path) -> None:   # noqa: D107 – nur anderer Dateiname
        self._path = Path(project_root) / "config" / YSF_FAVORITES_FILE
        self._data = {n: {"favorites": [], "hotlist": [None] * HOTLIST_SLOTS} for n in NETWORKS}
        self.load()

    def load(self) -> None:
        super().load()                 # Datei lesen wie bisher (Box-Format), dann Räume ergänzen
        import json

        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        section = raw.get(_YSF_SECTION, {}) if isinstance(raw, dict) else {}
        if not isinstance(section, dict):
            section = {}

        def parse(item):
            try:
                return YsfChannel.from_dict(item).normalized()
            except (BoxFavoritesError, KeyError, TypeError, ValueError, AttributeError):
                return None

        favorites = [c for c in (parse(i) for i in section.get("favorites", []) or []) if c is not None]
        hotlist = [None] * HOTLIST_SLOTS
        for index, item in enumerate((section.get("hotlist", []) or [])[:HOTLIST_SLOTS]):
            if isinstance(item, dict):
                hotlist[index] = parse(item)
        self._data[_YSF_SECTION] = {"favorites": favorites, "hotlist": hotlist}

    def add_favorite(self, network: str, channel):
        try:
            return super().add_favorite(network, YsfChannel.of(channel))
        except BoxFavoritesError as error:
            raise _ysf_error(error) from error

    def update_favorite(self, network: str, index: int, channel):
        try:
            return super().update_favorite(network, index, YsfChannel.of(channel))
        except BoxFavoritesError as error:
            raise _ysf_error(error) from error


def _ysf_error(error: BoxFavoritesError) -> BoxFavoritesError:
    if "bereits" in str(error):
        return BoxFavoritesError("Dieser Reflektor mit diesem Raum ist bereits in der Liste.")
    return error


class NetworkFavorites:
    """Gleiche Methoden wie ``BoxFavoritesService``; ``network`` ``ysf`` geht in die eigene Datei."""

    def __init__(self, project_root: Path, *, box=None, ysf=None) -> None:
        self.box = box if box is not None else BoxFavoritesService(Path(project_root))
        self.ysf = ysf if ysf is not None else _YsfStore(Path(project_root))

    def _route(self, network: str):
        if network == "ysf":
            return self.ysf, _YSF_SECTION
        return self.box, network

    def favorites(self, network: str):
        service, net = self._route(network)
        return service.favorites(net)

    def hotlist(self, network: str):
        service, net = self._route(network)
        return service.hotlist(net)

    def add_favorite(self, network: str, channel):
        service, net = self._route(network)
        return service.add_favorite(net, channel)

    def update_favorite(self, network: str, index: int, channel):
        service, net = self._route(network)
        return service.update_favorite(net, index, channel)

    def remove_favorite(self, network: str, index: int) -> None:
        service, net = self._route(network)
        service.remove_favorite(net, index)

    def move_favorite(self, network: str, index: int, delta: int) -> None:
        service, net = self._route(network)
        service.move_favorite(net, index, delta)

    def reorder(self, network: str, order: list[int]) -> None:
        service, net = self._route(network)
        service.reorder(net, order)

    def assign_hotlist(self, network: str, slot: int, favorite_index: int) -> None:
        service, net = self._route(network)
        service.assign_hotlist(net, slot, favorite_index)

    def clear_hotlist(self, network: str, slot: int) -> None:
        service, net = self._route(network)
        service.clear_hotlist(net, slot)

    def __getattr__(self, name: str):       # alles Übrige wie die Box-Favoriten
        return getattr(self.box, name)


class YsfFavoriteHelp:
    """Für „Neu +“/„Räume …“ im YSF-Netz: Weltliste durchsuchen, Raumliste holen (0.2.1.302)."""

    SEARCH_LIMIT = 60

    def __init__(self, hosts, rooms) -> None:
        self.hosts = hosts          # ``ysf.hosts.YsfHostBook``
        self.room_book = rooms      # ``ysf.rooms.YsfRoomBook``

    def search(self, text: str):
        if self.hosts is None:
            return ()
        return self.hosts.search(text, limit=self.SEARCH_LIMIT)

    def count(self) -> int:
        try:
            return int(self.hosts.count()) if self.hosts is not None else 0
        except Exception:
            return 0

    def reflector_name(self, number: int) -> str:
        try:
            return self.hosts.cached(int(number)) if self.hosts is not None else ""
        except Exception:
            return ""

    def rooms(self, number: int):
        if self.room_book is None:
            return ()
        try:
            return self.room_book.rooms(int(number))
        except Exception:
            return ()
