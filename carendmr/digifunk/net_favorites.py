"""Favoriten je Netz für DigiFunk – DMR/FM wie bisher, dazu YSF (0.2.1.290).

Die Box-Favoriten (``box/favorites.py``) kennen nur DMR und FM und bleiben
unverändert (Konzept „Nichts kaputt machen“). YSF-Favoriten liegen darum in einer
eigenen Datei ``config/digifunk_ysf_favorites.local.json`` – mit demselben Baustein,
dort im FM-Abschnitt (nur Nummer und Name: Reflektornummer statt TG).
"""
from __future__ import annotations

from pathlib import Path

from carendmr.box.favorites import HOTLIST_SLOTS, NETWORKS, BoxFavoritesService

YSF_FAVORITES_FILE = "digifunk_ysf_favorites.local.json"
_YSF_SECTION = "fm"            # Abschnitt ohne Zeitschlitz/Rufart


class _YsfStore(BoxFavoritesService):
    def __init__(self, project_root: Path) -> None:   # noqa: D107 – nur anderer Dateiname
        self._path = Path(project_root) / "config" / YSF_FAVORITES_FILE
        self._data = {n: {"favorites": [], "hotlist": [None] * HOTLIST_SLOTS} for n in NETWORKS}
        self.load()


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
