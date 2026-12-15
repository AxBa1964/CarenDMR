"""Funkrunden (Qt-frei, 0.2.1.247): Erinnerung und Umschalten auf die TG, nie Senden.

Eine Funkrunde hat Name, Talkgroup, Zeitschlitz, Wochentage und Uhrzeit. Vorher
erinnert DigiFunk (Vorgabe 5 Minuten), zur Uhrzeit schaltet es auf die TG um –
gesendet wird nie automatisch. Auf Wunsch wird die Runde aufgezeichnet (0.2.1.248,
``digifunk/round_recorder.py``). Gespeichert in ``config/digifunk_runden.local.json``.
Mit ``protocol`` (Vorgabe an, 0.2.1.377) führt DigiFunk ein Rundenprotokoll: wer wann wie
lange spricht (``digifunk/round_log.py``).
"""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime, time, timedelta
from pathlib import Path

_log = logging.getLogger("carendmr.digifunk")

ROUNDS_FILE = "digifunk_runden.local.json"
REMIND_CHOICES = (0, 5, 10, 15, 30)       # Minuten vorher, 0 = keine Erinnerung
RECORD_CHOICES = (0, 30, 60, 90, 120)     # Aufzeichnung in Minuten ab Beginn, 0 = aus (0.2.1.248)
START_GRACE = timedelta(minutes=10)       # so lange nach Beginn wird noch umgeschaltet
WEEKDAYS = {"de": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
            "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")}


class RoundsError(ValueError):
    """Klartext für die Anzeige."""


@dataclass(frozen=True)
class Round:
    name: str = ""
    talkgroup: int = 0
    timeslot: int = 2
    days: tuple[int, ...] = (0, 1, 2, 3, 4, 5, 6)    # 0 = Montag
    start: str = "19:30"
    remind_minutes: int = 5
    switch: bool = True
    enabled: bool = True
    record_minutes: int = 0
    protocol: bool = True                 # Rundenprotokoll führen (0.2.1.377)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @property
    def start_time(self) -> time:
        return parse_time(self.start)

    def label(self) -> str:
        return self.name or f"TG {self.talkgroup}"


def parse_time(text: str) -> time:
    """„19:30“, „19.30“, „1930“ oder „930“ → Uhrzeit."""
    value = str(text or "").strip().replace(".", ":").replace(" ", "")
    if ":" not in value and value.isdigit() and len(value) in (3, 4):
        value = f"{value[:-2]}:{value[-2:]}"
    try:
        hours, minutes = (int(part) for part in value.split(":"))
        return time(hours, minutes)
    except (ValueError, TypeError) as error:
        raise RoundsError("Uhrzeit bitte als 19:30 eingeben.") from error


def days_text(days: tuple[int, ...], language: str = "de") -> str:
    names = WEEKDAYS.get(language, WEEKDAYS["de"])
    if len(days) == 7:
        return "täglich" if language == "de" else "daily"
    return ", ".join(names[d] for d in sorted(days))


def _validated(item: Round) -> Round:
    if not 1 <= int(item.talkgroup) <= 99_999_999:
        raise RoundsError("Talkgroup fehlt.")
    days = tuple(sorted({int(d) for d in item.days if 0 <= int(d) <= 6}))
    if not days:
        raise RoundsError("Mindestens einen Wochentag wählen.")
    start = parse_time(item.start).strftime("%H:%M")
    remind = item.remind_minutes if item.remind_minutes in REMIND_CHOICES else 5
    timeslot = item.timeslot if item.timeslot in (1, 2) else 2
    record = item.record_minutes if item.record_minutes in RECORD_CHOICES else 0
    return replace(item, talkgroup=int(item.talkgroup), days=days, start=start,
                   remind_minutes=remind, timeslot=timeslot, record_minutes=record, name=str(item.name).strip()[:40])


class RoundsStore:
    def __init__(self, project_root: Path) -> None:
        self.path = Path(project_root) / "config" / ROUNDS_FILE

    def load(self) -> tuple[Round, ...]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ()
        return self._parse(raw.get("rounds", []) if isinstance(raw, dict) else [])

    @staticmethod
    def _parse(entries) -> tuple[Round, ...]:
        rounds = []
        for entry in entries if isinstance(entries, list) else []:
            try:
                rounds.append(_validated(Round(
                    name=str(entry.get("name", "")), talkgroup=int(entry.get("talkgroup", 0)),
                    timeslot=int(entry.get("timeslot", 2)), days=tuple(entry.get("days", ())),
                    start=str(entry.get("start", "")), remind_minutes=int(entry.get("remind_minutes", 5)),
                    switch=entry.get("switch") is not False, enabled=entry.get("enabled") is not False,
                    record_minutes=int(entry.get("record_minutes", 0)),
                    protocol=entry.get("protocol") is not False,
                    id=str(entry.get("id") or uuid.uuid4().hex[:8]))))
            except (RoundsError, TypeError, ValueError, AttributeError) as error:
                _log.warning("Funkrunde übersprungen: %s", error)
        return tuple(sorted(rounds, key=lambda r: (r.start, r.days, r.talkgroup)))

    def replace_all(self, entries) -> tuple[Round, ...]:
        """Alle Funkrunden ersetzen (Paket laden, 0.2.1.251); ungültige werden übersprungen."""
        rounds = self._parse(entries)
        self._save(rounds)
        return rounds

    def _save(self, rounds) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"rounds": [{**asdict(r), "days": list(r.days)} for r in rounds]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def put(self, item: Round) -> Round:
        """Neu anlegen oder ändern (gleiche ``id``)."""
        item = _validated(item)
        rounds = [r for r in self.load() if r.id != item.id] + [item]
        self._save(rounds)
        return item

    def remove(self, round_id: str) -> None:
        self._save([r for r in self.load() if r.id != round_id])


@dataclass(frozen=True)
class RoundEvent:
    kind: str            # "remind" oder "start"
    round: Round
    at: datetime         # Beginn der Runde

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.round.id, self.kind, self.at.strftime("%Y-%m-%d %H:%M"))


class RoundScheduler:
    """Liefert fällige Erinnerungen und Starts – jedes Ereignis einmal (``done``)."""

    def __init__(self, store: RoundsStore) -> None:
        self.store = store
        self._done: set[tuple[str, str, str]] = set()

    def due(self, now: datetime) -> list[RoundEvent]:
        events: list[RoundEvent] = []
        for item in self.store.load():
            if not item.enabled:
                continue
            for day in (now.date() - timedelta(days=1), now.date(), now.date() + timedelta(days=1)):
                if day.weekday() not in item.days:
                    continue
                begin = datetime.combine(day, item.start_time)
                if item.remind_minutes:
                    remind_at = begin - timedelta(minutes=item.remind_minutes)
                    event = RoundEvent("remind", item, begin)
                    if remind_at <= now < begin and event.key not in self._done:
                        events.append(event)
                event = RoundEvent("start", item, begin)
                if begin <= now < begin + START_GRACE and event.key not in self._done:
                    events.append(event)
        return events

    def done(self, event: RoundEvent) -> None:
        self._done.add(event.key)

    def next_start(self, now: datetime) -> RoundEvent | None:
        """Nächste aktive Runde (für die Anzeige auf der Seite)."""
        best: RoundEvent | None = None
        for item in self.store.load():
            if not item.enabled:
                continue
            for offset in range(8):
                day: date = now.date() + timedelta(days=offset)
                begin = datetime.combine(day, item.start_time)
                if day.weekday() in item.days and begin >= now:
                    if best is None or begin < best.at:
                        best = RoundEvent("start", item, begin)
                    break
        return best
