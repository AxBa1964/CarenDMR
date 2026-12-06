"""Automatischer Serverwechsel von DigiFunk (Qt-frei, Idee 5, 0.2.1.262).

Antwortet der BrandMeister-Master nach einem Abriss auch nach mehreren Versuchen
nicht, weicht DigiFunk auf den anderen deutschen Master aus (master2 ↔ master1,
``brandmeister/masters.py``). Bedingungen:

- nur, wenn eingeschaltet (Einstellungen, Vorgabe **aus**),
- nur, wenn die Station direkt an einem bekannten Master hängt (nicht über einen
  eigenen UDPProvider o. Ä.),
- nicht bei „Internet nicht erreichbar“, „Anmeldung abgelehnt“ oder fehlender Station –
  da hilft ein anderer Server nicht.

**Nicht belegt** (Analyse A5, Pi-Test): ob das Hotspot-Kennwort auf beiden Mastern
gilt und statische TGs dort ankommen. Lehnt der Ausweichserver die Anmeldung ab,
geht DigiFunk sofort zum vorigen Server zurück und wechselt in dieser Sitzung nicht
mehr. Beim nächsten Start gilt wieder der eigene Server (``restore_home``).

Geändert wird nur ``host``/``port`` in ``config/brandmeister.local.json`` über die
vorhandene ``BrandMeisterConfigStore`` – alle anderen Angaben bleiben, wie sie sind.
"""
from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

CONFIG_FILE = "brandmeister.local.json"
SWITCH_AFTER_ATTEMPTS = 3          # so viele vergebliche Neuversuche (≈ 35 s), dann wechseln
NO_SWITCH_REASONS = ("no_internet", "rejected", "station_missing")


def _key(host: str, port: int) -> str:
    return f"{host.strip().lower()}:{int(port)}"


class ServerSwitch:
    def __init__(self, project_root: Path, settings: Callable[[], object], save: Callable[..., object]) -> None:
        from carendmr.brandmeister.config import BrandMeisterConfigStore

        self.store = BrandMeisterConfigStore(Path(project_root) / "config" / CONFIG_FILE)
        self._settings = settings
        self._save = save
        self.blocked = False                 # nach Ablehnung: in dieser Sitzung nicht mehr wechseln

    @property
    def enabled(self) -> bool:
        return bool(getattr(self._settings(), "server_auto", False)) and not self.blocked

    def current(self) -> tuple[str, int] | None:
        try:
            config = self.store.load()
        except ValueError:
            return None
        return config.host, int(config.port)

    def alternative(self):
        """Der andere bekannte Master oder None (eigener Server, unbekannt, keine Datei)."""
        from carendmr.brandmeister.masters import MASTERS, by_host

        current = self.current()
        if current is None or by_host(*current) is None:
            return None
        return next((m for m in MASTERS if _key(m.host, m.port) != _key(*current)), None)

    def on_alternate(self) -> str:
        """Host des Ausweichservers, wenn gerade nicht der eigene gilt, sonst ""."""
        home = str(getattr(self._settings(), "server_home", "") or "")
        current = self.current()
        if not home or current is None or _key(*current) == home:
            return ""
        return current[0]

    def _write(self, host: str, port: int) -> None:
        config = self.store.load()
        self.store.save(replace(config, host=host, port=int(port)))

    def switch(self) -> str | None:
        """Auf den anderen Master wechseln; Rückgabe: neuer Host oder None."""
        target = self.alternative()
        current = self.current()
        if target is None or current is None:
            return None
        if not getattr(self._settings(), "server_home", ""):
            self._save(server_home=_key(*current))
        try:
            self._write(target.host, target.port)
        except (OSError, ValueError) as error:
            _log.warning("Serverwechsel nicht möglich: %s", error)
            return None
        _log.info("Serverwechsel: %s → %s", current[0], target.host)
        return target.host

    def restore_home(self) -> str | None:
        """Zurück zum eigenen Server (beim Start und nach Ablehnung); Rückgabe: Host oder None."""
        home = str(getattr(self._settings(), "server_home", "") or "")
        current = self.current()
        if not home or current is None:
            return None
        self._save(server_home="")
        if _key(*current) == home:
            return None
        host, _sep, port = home.rpartition(":")
        try:
            self._write(host, int(port))
        except (OSError, ValueError) as error:
            _log.warning("Eigener Server nicht wiederhergestellt: %s", error)
            return None
        _log.info("Zurück zum eigenen Server %s", host)
        return host
