"""Sperrliste von DigiFunk (Qt-frei, Idee 4, 0.2.1.257).

Rufzeichen oder DMR-IDs, die man nicht hören will (Störer, Dauerbaken, kaputter Ton).
Sendet eine gesperrte Station, gilt **nur hier am Gerät**:

- Ton stumm (``RxHub`` sperrt die Ausgabe, bevor der erste Rahmen geschrieben wird),
- nicht in „Zuletzt gehört“, nicht im Logbuch, nicht im Rückruf,
- nicht in Aufzeichnungen und Mitschnitten,
- die Hauptansicht zeigt nur „gesperrte Station sendet“.

Bei BrandMeister wird niemand gesperrt; solange sie sendet, ist die TG belegt
(je TG kommt nur ein Sprachstrom an) – man hört dann Stille.

Datei: ``config/digifunk_sperrliste.local.json``.
"""
from __future__ import annotations

import json
import logging
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

_log = logging.getLogger("carendmr.digifunk")

BLOCKLIST_FILE = "digifunk_sperrliste.local.json"


class BlocklistError(ValueError):
    """Klartext für die Anzeige."""


@dataclass(frozen=True)
class BlockEntry:
    callsign: str = ""
    dmr_id: int = 0

    def label(self) -> str:
        if self.callsign and self.dmr_id:
            return f"{self.callsign} · ID {self.dmr_id}"
        return self.callsign or f"ID {self.dmr_id}"


def _clean_call(text: str) -> str:
    return str(text or "").strip().upper()


class Blocklist:
    """Gesperrte Stationen; ``blocked`` ist schnell und darf aus jedem Thread kommen.

    Auch Grundlage der Beobachtungsliste (``callwatch.Watchlist``, 0.2.1.263): andere
    Datei (``FILE``), anderer Name im Protokoll (``LABEL``).
    """

    FILE = BLOCKLIST_FILE
    LABEL = "Sperrliste"

    def __init__(self, project_root: Path) -> None:
        self.path = Path(project_root) / "config" / self.FILE
        self._lock = threading.Lock()
        self._entries: tuple[BlockEntry, ...] = ()
        self._ids: frozenset[int] = frozenset()
        self._calls: frozenset[str] = frozenset()
        self._set(self._load())

    # -------------------------------------------------------------- Datei
    def _load(self) -> tuple[BlockEntry, ...]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ()
        items = raw.get("stations") if isinstance(raw, dict) else None
        entries = []
        for item in items if isinstance(items, list) else ():
            if not isinstance(item, dict):
                continue
            try:
                dmr_id = max(0, int(item.get("dmr_id", 0) or 0))
            except (TypeError, ValueError):
                dmr_id = 0
            call = _clean_call(item.get("callsign", ""))
            if call or dmr_id:
                entries.append(BlockEntry(call, dmr_id))
        return tuple(entries)

    def _save(self, entries: tuple[BlockEntry, ...]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"stations": [asdict(e) for e in entries]}, ensure_ascii=False,
                                  indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def _set(self, entries: tuple[BlockEntry, ...]) -> None:
        with self._lock:
            self._entries = tuple(entries)
            self._ids = frozenset(e.dmr_id for e in entries if e.dmr_id)
            self._calls = frozenset(e.callsign for e in entries if e.callsign)

    def reload(self) -> None:
        """Datei neu lesen (Rückgängig im Studio, 0.2.1.338)."""
        self._set(self._load())

    # ------------------------------------------------------------- Abfrage
    def entries(self) -> tuple[BlockEntry, ...]:
        return self._entries

    def __len__(self) -> int:
        return len(self._entries)

    def blocked(self, source_id: int = 0, callsign: str = "") -> bool:
        """Gesperrt, wenn DMR-ID oder Rufzeichen auf der Liste stehen."""
        try:
            source = int(source_id or 0)
        except (TypeError, ValueError):
            source = 0
        if source and source in self._ids:
            return True
        call = _clean_call(callsign)
        return bool(call) and call in self._calls

    # ------------------------------------------------------------- Ändern
    def add(self, callsign: str = "", dmr_id: int = 0) -> BlockEntry:
        call = _clean_call(callsign)
        if call.isdigit():                  # unbekannte Stationen heißen nur nach ihrer ID
            dmr_id, call = dmr_id or int(call), ""
        dmr_id = max(0, int(dmr_id or 0))
        if not call and not dmr_id:
            raise BlocklistError("Rufzeichen oder DMR-ID fehlt.")
        entry = BlockEntry(call, dmr_id)
        if self.blocked(dmr_id, call):
            return entry                    # schon gesperrt
        entries = (*self._entries, entry)
        self._save(entries)
        self._set(entries)
        _log.info("%s: %s eingetragen", self.LABEL, entry.label())
        return entry

    @staticmethod
    def parse_text(text: str) -> BlockEntry:
        """Eingabe „DL1ABC“ oder „2621234“ (DMR-ID) prüfen, ohne etwas zu speichern."""
        text = _clean_call(text).replace(" ", "")
        if not text:
            raise BlocklistError("Rufzeichen oder DMR-ID fehlt.")
        if text.isdigit():
            return BlockEntry("", int(text))
        if not any(c.isalpha() for c in text) or not text.replace("/", "").replace("-", "").isalnum():
            raise BlocklistError("Kein gültiges Rufzeichen.")
        return BlockEntry(text, 0)

    def add_text(self, text: str) -> BlockEntry:
        """Eingabe „DL1ABC“ oder „2621234“ (DMR-ID)."""
        entry = self.parse_text(text)
        return self.add(callsign=entry.callsign, dmr_id=entry.dmr_id)

    def replace_text(self, index: int, text: str) -> BlockEntry:
        """Eintrag ändern (0.2.1.273): gleiche Stelle in der Liste, neuer Text."""
        entry = self.parse_text(text)
        entries = list(self._entries)
        if not 0 <= index < len(entries):
            raise BlocklistError("Eintrag nicht gefunden.")
        others = entries[:index] + entries[index + 1:]
        if any((entry.callsign and e.callsign == entry.callsign) or (entry.dmr_id and e.dmr_id == entry.dmr_id)
               for e in others):
            raise BlocklistError(f"{entry.label()} steht schon in der Liste.")
        old = entries[index]
        entries[index] = entry
        self._save(tuple(entries))
        self._set(tuple(entries))
        _log.info("%s: %s geändert in %s", self.LABEL, old.label(), entry.label())
        return entry

    def remove(self, index: int) -> BlockEntry:
        entries = list(self._entries)
        if not 0 <= index < len(entries):
            raise BlocklistError("Eintrag nicht gefunden.")
        entry = entries.pop(index)
        self._save(tuple(entries))
        self._set(tuple(entries))
        _log.info("%s: %s entfernt", self.LABEL, entry.label())
        return entry
