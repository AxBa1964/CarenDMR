"""WLAN am DigiFunkPortable: gespeicherte Netze, suchen, verbinden, speichern (0.2.1.423).

Wie beim DigiFunk (Axel 25.12.2026). Die eigentliche Arbeit macht ``carendmr.digifunk.wifi_profiles``
(nur ``nmcli``, Qt-frei): Profilname = Anzeigename, Rangfolge = ``autoconnect-priority`` (höher =
bevorzugt), ein neues Netz wird erst gespeichert, wenn die Testverbindung klappt, Kennwörter liegen
nur bei NetworkManager.

Alle nmcli-Aufrufe dauern (Suchen einige Sekunden, Verbinden bis 30 s) und laufen deshalb im
Hintergrund; die Seiten zeigen nur die zuletzt gelesenen Listen und ``message``.
"""
from __future__ import annotations

import logging
import threading
from typing import Callable

from carendmr.digifunk.wifi_profiles import (
    KIND_PRIORITY, WifiError, WifiProfiles, move, suggested_name,
)

_log = logging.getLogger("carendmr.portable")

KINDS = (("home", "Zuhause"), ("phone", "Handy"), ("club", "OV"), ("other", "Sonstiges"))


class PortableWifi:
    def __init__(self, profiles: WifiProfiles | None = None, *,
                 run: Callable[[Callable[[], None]], None] | None = None) -> None:
        self._wifi = profiles or WifiProfiles()
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._lock = threading.Lock()
        self.busy = False
        self.message = ""
        self.saved: list = []          # WifiProfile, bevorzugtes zuerst
        self.found: list = []          # WifiNetwork, stärkstes zuerst
        self.scanned = False

    # ----------------------------------------------------------- Hintergrund
    def _start(self, text: str | None, job: Callable[[], str | None]) -> bool:
        """``text`` None = stiller Lauf (alte Meldung bleibt stehen)."""
        with self._lock:
            if self.busy:
                return False
            self.busy = True
            if text is not None:
                self.message = text

        def wrapped() -> None:
            try:
                done = job()
                if done is not None:
                    self.message = done
            except WifiError as error:
                self.message = str(error)[:120]
            except Exception as error:
                self.message = f"Nicht möglich: {error}"[:120]
                _log.warning("WLAN: %s", error)
            finally:
                self.busy = False
        self._run(wrapped)
        return True

    def _reload(self) -> None:
        self.saved = self._wifi.profiles(self.found if self.scanned else None)

    # ----------------------------------------------------------- Abfragen
    def refresh(self) -> bool:
        """Gespeicherte Netze neu lesen (beim Öffnen der Seite)."""
        return self._start(None, lambda: self._reload())

    def scan(self) -> bool:
        def job() -> str:
            self.found = self._wifi.scan()
            self.scanned = True
            self._reload()
            return f"{len(self.found)} Netze gefunden" if self.found else "Kein Netz gefunden"
        return self._start("Suche Netze ...", job)

    # ----------------------------------------------------------- Ändern
    def connect(self, uuid: str) -> bool:
        profile = next((p for p in self.saved if p.uuid == uuid), None)
        name = profile.name if profile else "Netz"

        def job() -> str:
            self._wifi.connect(uuid)
            self._reload()
            return f"Verbunden mit {name}"
        return self._start(f"Verbinde mit {name} ...", job)

    def add(self, ssid: str, password: str, kind: str, security: str = "psk") -> bool:
        taken = [p.name for p in self.saved]
        name = suggested_name(kind, ssid, "de", taken)
        priority = KIND_PRIORITY.get(kind, KIND_PRIORITY["other"])

        def job() -> str:
            self._wifi.add(ssid, password, name, priority, security=security)
            self._reload()
            return f"Gespeichert als {name}"
        return self._start(f"Verbinde mit {ssid} ...", job)

    def remove(self, uuid: str) -> bool:
        def job() -> str:
            self._wifi.remove(uuid)
            self._reload()
            return "Netz gelöscht"
        return self._start("Lösche ...", job)

    def shift(self, uuid: str, delta: int) -> bool:
        """In der Rangfolge nach oben (−1) oder unten (+1)."""
        order = move([p.uuid for p in self.saved], uuid, delta)

        def job() -> str:
            self._wifi.set_order(order)
            self._reload()
            return "Reihenfolge gespeichert"
        return self._start("Speichere Reihenfolge ...", job)

    # ----------------------------------------------------------- Hilfen
    def profile(self, uuid: str):
        return next((p for p in self.saved if p.uuid == uuid), None)

    def network(self, ssid: str):
        return next((n for n in self.found if n.ssid == ssid), None)

    def profile_for_ssid(self, ssid: str):
        return next((p for p in self.saved if p.ssid == ssid), None)
