"""Reflektorliste für YSF (Qt-frei): Nummer → Name, Adresse, Port.

Quelle wie bei Pi-Star/WPSD: ``YSF_Hosts.txt`` (Pi-Star Host Files, täglich aus
dvref.com erzeugt). Format je Zeile: ``Nummer;Name;Beschreibung;Adresse;Port;Anzahl;``.
Gespeichert in ``config/ysf_hosts.local.txt``; geladen beim Start im Hintergrund,
wenn sie fehlt oder älter als 7 Tage ist. Ohne Liste kennt CarenDMR nur die
eingebauten Einträge (``FALLBACK_HOSTS``) und den Reflektor aus ``ysf.local.json``.
"""
from __future__ import annotations

import logging
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.ysf")

HOSTS_URL = "https://www.pistar.uk/downloads/YSF_Hosts.txt"
HOSTS_FILE = "ysf_hosts.local.txt"
MAX_AGE_SECONDS = 7 * 24 * 3600
DOWNLOAD_TIMEOUT = 20.0
MAX_BYTES = 2_000_000


@dataclass(frozen=True)
class YsfHost:
    number: int
    name: str
    description: str
    host: str
    port: int

    def label(self) -> str:
        return f"{self.number:05d} {self.name}".strip()


# Laut Pi-Star YSF_Hosts.txt vom 07.12.2026 – nur Notbehelf, die geladene Liste geht vor.
FALLBACK_HOSTS = (
    YsfHost(26200, "DE-Deutschland", "Multistream D", "85.215.138.68", 42000),
)


def parse_hosts(text: str) -> dict[int, YsfHost]:
    hosts: dict[int, YsfHost] = {}
    for line in str(text).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(";")
        if len(parts) < 5:
            continue
        try:
            number = int(parts[0].strip())
            port = int(parts[4].strip())
        except ValueError:
            continue
        host = parts[3].strip()
        if not host or not 1 <= port <= 65535 or not 0 <= number <= 99999:
            continue
        hosts[number] = YsfHost(number, " ".join(parts[1].split()), " ".join(parts[2].split()), host, port)
    return hosts


def _default_fetch(timeout: float) -> str:
    request = urllib.request.Request(HOSTS_URL, headers={"User-Agent": "CarenDMR"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (feste https-Adresse)
        return response.read(MAX_BYTES).decode("utf-8", errors="replace")


def _run_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, name="ysf-hosts", daemon=True).start()


class YsfHostBook:
    """``lookup(nummer)`` → ``YsfHost`` oder None; ``cached(nummer)`` → Name oder ""."""

    def __init__(self, project_root: Path, *, fetch: Callable[[float], str] | None = None,
                 clock: Callable[[], float] = time.time,
                 run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.path = Path(project_root) / "config" / HOSTS_FILE
        self._fetch = fetch or _default_fetch
        self._clock = clock
        self._run_async = run_async or _run_thread
        self._lock = threading.Lock()
        self._hosts: dict[int, YsfHost] = {}
        self._mtime: float | None = None
        self._running = False
        self.error = ""

    def _loaded(self) -> dict[int, YsfHost]:
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            return {}
        if mtime != self._mtime:
            try:
                self._hosts = parse_hosts(self.path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                self._hosts = {}
            self._mtime = mtime
        return self._hosts

    def lookup(self, number: int) -> YsfHost | None:
        try:
            key = int(number)
        except (TypeError, ValueError):
            return None
        with self._lock:
            host = self._loaded().get(key)
        if host is None:
            host = next((h for h in FALLBACK_HOSTS if h.number == key), None)
        return host

    def cached(self, number: int) -> str:
        host = self.lookup(number)
        return host.name if host is not None else ""

    def search(self, text: str, limit: int = 60) -> tuple[YsfHost, ...]:
        """Weltliste durchsuchen (0.2.1.302): Nummer, Land („GB“, „DE-“), Name oder Beschreibung.

        Alle Suchwörter müssen vorkommen (Groß/klein egal). Vorn stehen genaue Nummern,
        dann Treffer am Namensanfang (Landeskennung), dann der Rest – je nach Nummer.
        """
        words = [w for w in str(text).replace(";", " ").casefold().split() if w]
        if not words:
            return ()
        with self._lock:
            hosts = dict(self._loaded())
        for fallback in FALLBACK_HOSTS:
            hosts.setdefault(fallback.number, fallback)
        found = []
        for host in hosts.values():
            name = host.name.casefold()
            haystack = f"{host.number:05d} {name} {host.description.casefold()}"
            if not all(word in haystack for word in words):
                continue
            first = words[0]
            if first.isdigit() and f"{host.number:05d}".startswith(first.zfill(5) if len(first) == 5 else first):
                rank = 0
            elif name.startswith(first.rstrip("-")):
                rank = 1
            else:
                rank = 2
            found.append((rank, host.number, host))
        found.sort(key=lambda item: (item[0], item[1]))
        return tuple(host for _rank, _number, host in found[:max(1, int(limit))])

    def count(self) -> int:
        with self._lock:
            return len(self._loaded())

    def is_due(self) -> bool:
        try:
            return self._clock() - self.path.stat().st_mtime > MAX_AGE_SECONDS
        except OSError:
            return True

    def start_if_due(self) -> bool:
        return self.is_due() and self.start()

    def start(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
        self._run_async(self._load)
        return True

    def _load(self) -> None:
        error = ""
        try:
            text = self._fetch(DOWNLOAD_TIMEOUT)
            hosts = parse_hosts(text)
            if len(hosts) < 10:
                raise ValueError("Die YSF-Reflektorliste ist leer oder unlesbar.")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(self.path)
            _log.info("YSF-Reflektorliste geladen: %d Einträge", len(hosts))
        except Exception as error_:          # ohne Internet: alte Liste bzw. eingebaute Einträge
            error = str(error_) or type(error_).__name__
            _log.warning("YSF-Reflektorliste nicht geladen: %s", error)
        with self._lock:
            self._running = False
            self.error = error
