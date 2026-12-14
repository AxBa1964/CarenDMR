"""YSF-Favoriten der CarenDMR-Box (0.2.1.353).

Ein YSF-Favorit ist ein **Reflektor** (``talkgroup`` = Nummer, z. B. 26200) mit einem
**Raum** (DG-ID 1–99, 0 = ohne Raum). Derselbe Reflektor darf mehrmals in der Liste
stehen – mit anderem Raum (26200 Raum 63 „Deutschland“, 26200 Raum 99 „Echo“).

Eigene Datei ``config/box_ysf_favorites.local.json``. Die DMR/FM-Favoriten
(``box/favorites.py``) bleiben unverändert – DigiFunk benutzt sie mit.
``BoxFavorites`` bündelt beide hinter denselben Methoden (``favorites(netz)`` …).

Vorbelegung (Axel 14.12.2026): Reflektor 26200 „DE-Deutschland“ mit den Räumen
„Deutschland“ (63, Platz 1) und „Echo“ (99, Platz 2), solange die Datei noch fehlt.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .favorites import HOTLIST_SLOTS, BoxFavoritesError, BoxFavoritesService

YSF_FAVORITES_FILE = "box_ysf_favorites.local.json"
YSF_NETWORK = "ysf"
YSF_DEFAULT_REFLECTOR = 26200
MAX_ROOM = 99
NETWORKS = ("dmr", "ysf", "fm")       # alle Netze der Box (Web-Verwaltung, Tasten)


@dataclass(frozen=True)
class BoxYsfChannel:
    talkgroup: int                 # Reflektornummer
    name: str = ""
    room: int = 0                  # Raum (DG-ID), 0 = ohne Raum
    timeslot: int = 0              # keine Bedeutung bei YSF (gleiche Felder wie BoxChannel)
    call_type: str = ""

    def normalized(self, network: str = YSF_NETWORK) -> "BoxYsfChannel":
        number = int(self.talkgroup)
        if not 1 <= number <= 99999:
            raise BoxFavoritesError("Die Reflektornummer muss zwischen 1 und 99999 liegen.")
        room = int(self.room or 0)
        if not 0 <= room <= MAX_ROOM:
            raise BoxFavoritesError("Der Raum muss zwischen 0 und 99 liegen (0 = ohne Raum).")
        return BoxYsfChannel(number, str(self.name or "").strip(), room)

    def key(self, network: str = YSF_NETWORK) -> tuple:
        return (int(self.talkgroup), int(self.room or 0))

    def label(self) -> str:
        number = f"YSF {self.talkgroup}" + (f", Raum {self.room}" if self.room else "")
        return f"{self.name} ({number})" if self.name else number

    def to_dict(self, network: str = YSF_NETWORK) -> dict:
        return {"talkgroup": self.talkgroup, "name": self.name, "room": int(self.room or 0)}

    @classmethod
    def from_dict(cls, item: dict) -> "BoxYsfChannel":
        talkgroup = item.get("talkgroup", item.get("target"))
        if talkgroup is None:
            raise KeyError("talkgroup")
        return cls(int(talkgroup), str(item.get("name") or ""), int(item.get("room") or 0))


DEFAULT_FAVORITES = (
    BoxYsfChannel(YSF_DEFAULT_REFLECTOR, "Deutschland", 63),
    BoxYsfChannel(YSF_DEFAULT_REFLECTOR, "Echo", 99),
)


def _defaults() -> dict:
    favorites = list(DEFAULT_FAVORITES)
    hotlist: list = [None] * HOTLIST_SLOTS
    for slot, channel in enumerate(favorites[:HOTLIST_SLOTS]):
        hotlist[slot] = channel
    return {"favorites": favorites, "hotlist": hotlist}


class BoxYsfFavorites(BoxFavoritesService):
    """YSF-Favoriten und Hotliste; Speichern, Sortieren und Hotliste wie bei DMR."""

    def __init__(self, project_root: Path) -> None:   # noqa: D107 – eigene Datei
        self._path = Path(project_root) / "config" / YSF_FAVORITES_FILE
        self._data = {YSF_NETWORK: _defaults()}
        self.load()

    @staticmethod
    def _check(network: str) -> None:
        if network != YSF_NETWORK:
            raise BoxFavoritesError(f"Unbekanntes Netz: {network}")

    @staticmethod
    def _parse(item) -> BoxYsfChannel | None:
        if not isinstance(item, dict):
            return None
        try:
            return BoxYsfChannel.from_dict(item).normalized()
        except (BoxFavoritesError, KeyError, TypeError, ValueError):
            return None

    def load(self) -> None:
        if not self._path.is_file():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        section = raw.get(YSF_NETWORK) if isinstance(raw, dict) else None
        if not isinstance(section, dict):
            return
        favorites = [c for c in (self._parse(i) for i in section.get("favorites", []) or []) if c]
        hotlist: list = [None] * HOTLIST_SLOTS
        for index, item in enumerate((section.get("hotlist", []) or [])[:HOTLIST_SLOTS]):
            hotlist[index] = self._parse(item)
        self._data[YSF_NETWORK] = {"favorites": favorites, "hotlist": hotlist}

    def _save(self) -> None:
        section = self._data[YSF_NETWORK]
        payload = {YSF_NETWORK: {
            "favorites": [c.to_dict() for c in section["favorites"]],
            "hotlist": [c.to_dict() if c else None for c in section["hotlist"]],
        }}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._path)

    def add_favorite(self, network: str, channel):
        try:
            return super().add_favorite(network, _as_ysf(channel))
        except BoxFavoritesError as error:
            raise _ysf_error(error) from error

    def update_favorite(self, network: str, index: int, channel):
        try:
            return super().update_favorite(network, index, _as_ysf(channel))
        except BoxFavoritesError as error:
            raise _ysf_error(error) from error

    def import_network(self, network: str, text: str, *, replace_existing: bool = False) -> int:
        self._check(network)
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as error:
            raise BoxFavoritesError(f"Die Datei ist kein gültiges JSON: {error}") from error
        items = raw.get("favorites") if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            raise BoxFavoritesError("Die Datei enthält keine Favoritenliste.")
        section = self._data[YSF_NETWORK]
        if replace_existing:
            section["favorites"] = []
        known = {fav.key() for fav in section["favorites"]}
        added = 0
        for item in items:
            channel = self._parse(item)
            if channel is None or channel.key() in known:
                continue
            section["favorites"].append(channel)
            known.add(channel.key())
            added += 1
        if replace_existing:
            hotlist = raw.get("hotlist") if isinstance(raw, dict) else None
            if isinstance(hotlist, list):
                section["hotlist"] = [self._parse(e) for e in hotlist[:HOTLIST_SLOTS]] + \
                    [None] * max(0, HOTLIST_SLOTS - len(hotlist))
        self._save()
        return added


def _as_ysf(channel) -> BoxYsfChannel:
    return BoxYsfChannel(int(channel.talkgroup), str(getattr(channel, "name", "") or ""),
                         int(getattr(channel, "room", 0) or 0))


def _ysf_error(error: BoxFavoritesError) -> BoxFavoritesError:
    if "bereits" in str(error):
        return BoxFavoritesError("Dieser Reflektor mit diesem Raum ist bereits in der Liste.")
    return error


class BoxFavorites:
    """DMR/FM (``BoxFavoritesService``) und YSF (``BoxYsfFavorites``) hinter einer Schnittstelle."""

    def __init__(self, project_root: Path, *, box=None, ysf=None) -> None:
        self.box = box if box is not None else BoxFavoritesService(Path(project_root))
        self.ysf = ysf if ysf is not None else BoxYsfFavorites(Path(project_root))

    def _route(self, network: str):
        return self.ysf if network == YSF_NETWORK else self.box

    def load(self) -> None:
        self.box.load()
        self.ysf.load()

    def favorites(self, network: str):
        return self._route(network).favorites(network)

    def hotlist(self, network: str):
        return self._route(network).hotlist(network)

    def add_favorite(self, network: str, channel):
        return self._route(network).add_favorite(network, channel)

    def update_favorite(self, network: str, index: int, channel):
        return self._route(network).update_favorite(network, index, channel)

    def remove_favorite(self, network: str, index: int) -> None:
        self._route(network).remove_favorite(network, index)

    def move_favorite(self, network: str, index: int, delta: int) -> None:
        self._route(network).move_favorite(network, index, delta)

    def reorder(self, network: str, order: list[int]) -> None:
        self._route(network).reorder(network, order)

    def assign_hotlist(self, network: str, slot: int, favorite_index: int) -> None:
        self._route(network).assign_hotlist(network, slot, favorite_index)

    def clear_hotlist(self, network: str, slot: int) -> None:
        self._route(network).clear_hotlist(network, slot)

    def export_network(self, network: str) -> str:
        return self._route(network).export_network(network)

    def import_network(self, network: str, text: str, *, replace_existing: bool = False) -> int:
        return self._route(network).import_network(network, text, replace_existing=replace_existing)
