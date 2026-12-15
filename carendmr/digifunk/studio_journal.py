"""DigiFunk Studio – Änderungsverlauf mit Rückgängig (Qt-frei, Stufe 2, 0.2.1.338).

Konzept ``docs/digifunk/software/DIGIFUNK_WEBAPP_KONZEPT.md``, „Rückgängig für alles“: Jede Änderung an
den Listen und Einstellungen steht im Verlauf (wann, was, Gerät oder Browser) und lässt
sich zurücknehmen – auch Änderungen, die am Gerät gemacht wurden.

Technik: Jeder **Bereich** (Einstellungen, Gruppen DMR/YSF, Funkfreunde, Ausguck,
Sperrliste, Tasten, Funkrunden, Station) ist eine oder mehrere Dateien unter ``config/``.
Das Journal kennt den letzten Inhalt jeder Datei:

- ``change(areas, text, work)``: Änderung aus dem Browser – Inhalt vorher merken,
  ``work()`` ausführen, Inhalt nachher merken.
- ``scan()``: regelmäßig aufgerufen; hat sich eine Datei ohne das Journal geändert, war
  es das Gerät → Eintrag „Am Gerät: …“.
- ``undo(id)``: Dateien auf den Stand vorher zurück – **nur, wenn sie seitdem niemand
  mehr geändert hat** (sonst würde eine spätere Änderung still verloren gehen). Das
  Zurücknehmen ist selbst wieder ein Eintrag (und damit wieder rückgängig zu machen).

Die Inhalte liegen nur im Arbeitsspeicher (sie können Kennwörter enthalten, z. B. die
Station); der Verlauf ohne Inhalte steht in ``data/digifunk_aenderungen.json``.
Nach einem Neustart bleibt der Verlauf lesbar, „Rückgängig“ gilt nur für die laufende
Sitzung.
"""
from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

_log = logging.getLogger("carendmr.digifunk")

HISTORY_FILE = "digifunk_aenderungen.json"
MAX_ENTRIES = 200                 # im Verlauf
MAX_UNDO = 60                     # davon mit gemerkten Inhalten
SOURCE_BROWSER = "browser"
SOURCE_DEVICE = "device"

# Bereich → Dateien unter config/ (Reihenfolge = Anzeige)
AREAS: dict[str, tuple[str, ...]] = {
    "settings": ("digifunk.local.json",),
    "dmr": ("box_favorites.local.json",),
    "ysf": ("digifunk_ysf_favorites.local.json",),
    "friends": ("digifunk_funkfreunde.local.json",),
    "watch": ("digifunk_beobachten.local.json",),
    "block": ("digifunk_sperrliste.local.json",),
    "keys": ("digifunk_tasten.local.json",),
    "rounds": ("digifunk_runden.local.json",),
    "station": ("brandmeister.local.json", "digifunk_station.local.json"),
}
AREA_NAMES = {
    "settings": {"de": "Einstellungen", "en": "Settings"},
    "dmr": {"de": "Gruppen DMR", "en": "Groups DMR"},
    "ysf": {"de": "Gruppen YSF", "en": "Groups YSF"},
    "friends": {"de": "Funkfreunde", "en": "Friends"},
    "watch": {"de": "Ausguck", "en": "Lookout"},
    "block": {"de": "Sperrliste", "en": "Block list"},
    "keys": {"de": "Tasten", "en": "Buttons"},
    "rounds": {"de": "Funkrunden", "en": "Nets"},
    "station": {"de": "Station", "en": "Station"},
}
# Am Gerät ändern sich manche Werte laufend (Lautstärke, letzter Kanal): kein Eintrag dafür.
QUIET_SETTINGS = ("volume", "last_channel", "night_saved_volume", "setup_requested")


def area_name(area: str, language: str = "de") -> str:
    names = AREA_NAMES.get(area, {})
    return names.get(language, names.get("de", area))


@dataclass
class Entry:
    id: int
    time: str                       # ISO, Sekunden
    source: str                     # browser / device
    areas: tuple[str, ...]
    text: str
    before: dict[str, bytes | None] = field(default_factory=dict, repr=False)
    after: dict[str, bytes | None] = field(default_factory=dict, repr=False)
    undone: bool = False

    def public(self, undoable: bool) -> dict:
        return {"id": self.id, "time": self.time, "source": self.source, "areas": list(self.areas),
                "text": self.text, "undo": undoable, "undone": self.undone}


class JournalError(ValueError):
    """Klartext für die Anzeige."""


def _settings_view(content: bytes | None) -> dict:
    """Einstellungen ohne die laufend wechselnden Werte (für die Erkennung am Gerät)."""
    try:
        data = json.loads(content.decode("utf-8")) if content else {}
    except (UnicodeDecodeError, ValueError):
        return {"_raw": content}
    if not isinstance(data, dict):
        return {"_raw": content}
    return {k: v for k, v in data.items() if k not in QUIET_SETTINGS}


class ChangeJournal:
    def __init__(self, project_root: Path, *, clock: Callable[[], datetime] = datetime.now,
                 areas: dict[str, tuple[str, ...]] | None = None) -> None:
        self.root = Path(project_root)
        self.config = self.root / "config"
        self.history_path = self.root / "data" / HISTORY_FILE
        self.areas = dict(areas or AREAS)
        self._clock = clock
        self._lock = threading.RLock()
        self._entries: list[Entry] = self._load_history()
        self._next_id = max((e.id for e in self._entries), default=0) + 1
        self._known: dict[str, bytes | None] = {}
        self._stamps: dict[str, tuple[int, int] | None] = {}
        for name in self._all_files():
            self._known[name] = self._read(name)
            self._stamps[name] = self._stamp(name)

    # ------------------------------------------------------------ Dateien
    def _all_files(self) -> list[str]:
        seen: list[str] = []
        for files in self.areas.values():
            seen.extend(f for f in files if f not in seen)
        return seen

    def files(self, areas: Iterable[str]) -> list[str]:
        names: list[str] = []
        for area in areas:
            if area not in self.areas:
                raise JournalError(f"Unbekannter Bereich: {area}")
            names.extend(f for f in self.areas[area] if f not in names)
        return names

    def _read(self, name: str) -> bytes | None:
        try:
            return (self.config / name).read_bytes()
        except OSError:
            return None

    def _stamp(self, name: str) -> tuple[int, int] | None:
        try:
            info = (self.config / name).stat()
        except OSError:
            return None
        return (info.st_mtime_ns, info.st_size)

    def _write(self, name: str, content: bytes | None) -> None:
        path = self.config / name
        if content is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".undo.tmp")
        tmp.write_bytes(content)
        tmp.replace(path)

    def _areas_of(self, names: Iterable[str]) -> tuple[str, ...]:
        names = set(names)
        return tuple(area for area, files in self.areas.items() if names & set(files))

    # ------------------------------------------------------------ Verlauf
    def _load_history(self) -> list[Entry]:
        try:
            raw = json.loads(self.history_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        entries = []
        for item in raw.get("entries", []) if isinstance(raw, dict) else []:
            try:
                entries.append(Entry(int(item["id"]), str(item["time"]), str(item.get("source", "")),
                                     tuple(str(a) for a in item.get("areas", [])), str(item.get("text", "")),
                                     undone=bool(item.get("undone", False))))
            except (KeyError, TypeError, ValueError):
                continue
        return entries[-MAX_ENTRIES:]

    def _save_history(self) -> None:
        data = {"entries": [e.public(False) for e in self._entries[-MAX_ENTRIES:]]}
        for item in data["entries"]:
            item.pop("undo", None)
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.history_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            tmp.replace(self.history_path)
        except OSError as error:
            _log.warning("Änderungsverlauf nicht gespeichert: %s", error)

    def _add(self, source: str, areas: tuple[str, ...], text: str,
             before: dict[str, bytes | None], after: dict[str, bytes | None]) -> Entry:
        entry = Entry(self._next_id, self._clock().isoformat(timespec="seconds"), source, areas, text,
                      before, after)
        self._next_id += 1
        self._entries.append(entry)
        del self._entries[:-MAX_ENTRIES]
        kept = [e for e in self._entries if e.before or e.after]
        for old in kept[:-MAX_UNDO]:                       # nur die letzten mit Inhalten
            old.before, old.after = {}, {}
        self._save_history()
        return entry

    # ------------------------------------------------------------ Ändern
    def change(self, areas: Iterable[str], text: str | Callable[[], str], work: Callable[[], object], *,
               source: str = SOURCE_BROWSER, undoable: bool = True):
        """``work()`` ausführen und als eine Änderung merken. Rückgabe: (Ergebnis, Eintrag|None).

        ``text`` darf eine Funktion sein, die erst nach der Arbeit gefragt wird.
        """
        areas = tuple(areas)
        names = self.files(areas)
        with self._lock:
            self.scan()                                    # Gerät hat vorher geändert? Erst das.
            before = {n: self._read(n) for n in names}
            try:
                result = work()
            finally:
                after = {n: self._read(n) for n in names}
                for name in names:
                    self._known[name] = after[name]
                    self._stamps[name] = self._stamp(name)
            changed = {n for n in names if before[n] != after[n]}
            if not changed:
                return result, None
            text = str(text() if callable(text) else text)
            if not undoable:                               # z. B. Station: Kennwort, Ordner
                entry = self._add(source, self._areas_of(changed), text, {}, {})
            else:
                entry = self._add(source, self._areas_of(changed), text,
                                  {n: before[n] for n in changed}, {n: after[n] for n in changed})
            _log.info("Studio: %s", text)
            return result, entry

    def note(self, text: str, *, areas: Iterable[str] = (), source: str = SOURCE_BROWSER) -> Entry:
        """Eintrag ohne Rückgängig (z. B. WLAN, Station gewechselt)."""
        with self._lock:
            return self._add(source, tuple(areas), text, {}, {})

    def scan(self, language: str = "de") -> list[Entry]:
        """Änderungen, die nicht über das Journal liefen (= am Gerät), als Einträge."""
        found = []
        with self._lock:
            changed: dict[str, tuple[bytes | None, bytes | None]] = {}
            for name in self._all_files():
                stamp = self._stamp(name)
                if stamp == self._stamps.get(name):
                    continue
                self._stamps[name] = stamp
                content = self._read(name)
                old = self._known.get(name)
                self._known[name] = content
                if content == old:
                    continue
                if name == AREAS["settings"][0] and _settings_view(old) == _settings_view(content):
                    continue
                changed[name] = (old, content)
            for area, files in self.areas.items():
                names = [n for n in files if n in changed]
                if not names:
                    continue
                text = ("Am Gerät: " if language == "de" else "On the device: ") + area_name(area, language) \
                    + (" geändert" if language == "de" else " changed")
                found.append(self._add(SOURCE_DEVICE, (area,), text, {n: changed[n][0] for n in names},
                                       {n: changed[n][1] for n in names}))
                for name in names:
                    changed.pop(name)
        return found

    # ------------------------------------------------------------ Zurück
    def _find(self, entry_id: int) -> Entry | None:
        return next((e for e in self._entries if e.id == entry_id), None)

    def undoable(self, entry: Entry) -> bool:
        if not entry.after or entry.undone:
            return False
        return all(self._read(name) == content for name, content in entry.after.items())

    def undo(self, entry_id: int, *, reload: Callable[[tuple[str, ...]], object] | None = None,
             language: str = "de") -> Entry:
        """Dateien eines Eintrags zurücksetzen; ``reload(areas)`` lädt die Dienste neu."""
        with self._lock:
            self.scan(language)
            entry = self._find(int(entry_id))
            if entry is None:
                raise JournalError("Diese Änderung steht nicht mehr im Verlauf.")
            if entry.undone:
                raise JournalError("Diese Änderung ist schon zurückgenommen.")
            if not entry.after:
                raise JournalError("Diese Änderung lässt sich nicht zurücknehmen.")
            if not self.undoable(entry):
                raise JournalError("Danach wurde dort noch etwas geändert – erst die spätere Änderung "
                                   "zurücknehmen.")
            snapshot = dict(entry.before)

            def restore() -> None:
                for name, content in snapshot.items():
                    self._write(name, content)
                if reload is not None:
                    reload(entry.areas)

            prefix = "Rückgängig: " if language == "de" else "Undone: "
            _result, undo_entry = self.change(entry.areas, prefix + entry.text, restore, source=SOURCE_BROWSER)
            entry.undone = True
            self._save_history()
            return undo_entry or entry

    # ------------------------------------------------------------ Lesen
    def entries(self, limit: int = 100) -> list[dict]:
        with self._lock:
            items = self._entries[-limit:]
            return [e.public(self.undoable(e)) for e in reversed(items)]

    def last(self) -> dict | None:
        with self._lock:
            return self._entries[-1].public(self.undoable(self._entries[-1])) if self._entries else None


def entry_public(journal: ChangeJournal, entry: Entry | None) -> dict | None:
    if entry is None:
        return None
    return entry.public(journal.undoable(entry))

