"""Rundenprotokoll (Qt-frei, 0.2.1.377, Wunsch 15.12.2026).

Während einer Funkrunde hält DigiFunk fest, **wer wann spricht** – automatisch aus den
erkannten Rufzeichen bzw. DMR-IDs des Empfangs, nicht über eine Mikrofonweitergabe:

- je Durchgang Rufzeichen, Beginn und Dauer; eigene Durchgänge mit dem eigenen Rufzeichen
  (nur, solange DigiFunk auf der TG der Runde steht);
- Teilnehmer in der Reihenfolge des ersten Einstiegs, mit Zahl der Durchgänge, letzter und
  gesamter Sprechzeit; wer in dieser Reihenfolge als Nächstes dran ist;
- Rundendauer ab Beginn.

Ganz kurze Tastendrücke (unter ``MIN_TURN_SECONDS``) zählen nicht; setzt dieselbe Station
nach höchstens ``MERGE_GAP_SECONDS`` wieder ein, wird das ein Durchgang. Ohne Durchgang auf
der TG endet das Protokoll nach ``IDLE_END_MINUTES`` von selbst (``idle_expired``); von Hand
jederzeit mit ``stop``.

Gespeichert wird beim Beenden in ``Runden/`` – gleicher Name wie die Rundenaufnahme
(``Funkrunde_<Datum>_<Uhrzeit>_<Name>``): ``.json`` (vollständig), ``.csv`` (Tabellenkalkulation,
Semikolon, UTF-8 mit BOM für Excel) und ``.txt`` (Zusammenfassung zum Lesen).
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

LOG_DIR = "Runden"
MIN_TURN_SECONDS = 2.0        # kürzere Durchgänge (Kerchunk, Tastendruck) zählen nicht
MERGE_GAP_SECONDS = 1.5       # dieselbe Station setzt kurz wieder ein: ein Durchgang
IDLE_END_MINUTES = 20         # so lange ohne Durchgang auf der TG: Protokoll endet von selbst
OWN_KEY = "__own__"


def _safe_name(text: str) -> str:
    name = re.sub(r"[^\w\-]+", "_", str(text or ""), flags=re.UNICODE).strip("_")
    return name[:30] or "Runde"


def file_stem(label: str, begin: datetime) -> str:
    """Wie die Rundenaufnahme: ``Funkrunde_2026-12-15_19-30_Rundspruch_NI``."""
    return f"Funkrunde_{begin.strftime('%Y-%m-%d_%H-%M')}_{_safe_name(label)}"


def clock_text(seconds: float) -> str:
    """„0:42“, „12:05“, „1:02:03“."""
    total = max(0, int(round(seconds)))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


@dataclass(frozen=True)
class Turn:
    """Ein Durchgang."""
    callsign: str
    source_id: int
    start: datetime
    seconds: float
    own: bool = False


@dataclass
class Participant:
    callsign: str
    source_id: int = 0
    own: bool = False
    first_at: datetime | None = None
    turns: int = 0
    total_seconds: float = 0.0
    last_seconds: float = 0.0
    last_at: datetime | None = None


@dataclass
class _Open:
    key: str
    callsign: str
    source_id: int
    own: bool
    start: datetime
    last_seen: datetime


@dataclass(frozen=True)
class RoundResult:
    label: str
    talkgroup: int
    started_at: datetime
    ended_at: datetime
    turns: tuple[Turn, ...]
    participants: tuple[Participant, ...]
    paths: tuple[Path, ...] = field(default_factory=tuple)

    @property
    def seconds(self) -> float:
        return (self.ended_at - self.started_at).total_seconds()


def _key(callsign: str, source_id: int) -> str:
    return f"id:{source_id}" if source_id else f"cs:{callsign.strip().upper()}"


class RoundLog:
    """Protokoll einer laufenden Funkrunde; ``update`` kommt aus der Anzeige-Schleife."""

    def __init__(self, project_root: Path, *, clock: Callable[[], datetime] = datetime.now) -> None:
        self.output_dir = Path(project_root) / LOG_DIR
        self._clock = clock
        self.label = ""
        self.talkgroup = 0
        self.started_at: datetime | None = None
        self.stem = ""
        self.manual = False
        self._turns: list[Turn] = []
        self._people: dict[str, Participant] = {}
        self._open: _Open | None = None
        self._last_activity: datetime | None = None
        self._last_key = ""

    # ------------------------------------------------------------ Zustand
    @property
    def active(self) -> bool:
        return self.started_at is not None

    def start(self, label: str, talkgroup: int, *, now: datetime | None = None, manual: bool = False) -> None:
        """Neues Protokoll; ein laufendes wird vorher nicht gespeichert (``stop`` zuerst rufen)."""
        begin = now or self._clock()
        self.label = str(label or f"TG {talkgroup}")
        self.talkgroup = int(talkgroup)
        self.started_at = begin
        self.stem = file_stem(self.label, begin)
        self.manual = manual
        self._turns = []
        self._people = {}
        self._open = None
        self._last_activity = max(begin, self._clock())   # Leerlauf zählt ab jetzt, nicht ab Rundenbeginn
        self._last_key = ""
        _log.info("Rundenprotokoll %s (TG %s) beginnt", self.label, self.talkgroup)

    def duration(self, now: datetime | None = None) -> float:
        if self.started_at is None:
            return 0.0
        return max(0.0, ((now or self._clock()) - self.started_at).total_seconds())

    # ------------------------------------------------------------ Erfassung
    def update(self, current=None, transmitting: bool = False, *, own_callsign: str = "",
               on_round_channel: bool = False, now: datetime | None = None) -> None:
        """Aktuellen Funkstatus übernehmen.

        ``current`` ist die gerade gehörte Station (``Heard`` mit ``callsign``, ``source_id``,
        ``talkgroup``, ``seconds`` = bisherige Dauer) oder None. Eigene Durchgänge zählen nur mit
        ``on_round_channel`` (DigiFunk steht auf der TG der Runde).
        """
        if not self.active:
            return
        now = now or self._clock()
        speaker = None
        if transmitting and on_round_channel:
            own = str(own_callsign or "").strip().upper() or "ICH"
            speaker = (OWN_KEY, own, 0, True, now)
        elif current is not None and int(getattr(current, "talkgroup", 0) or 0) == self.talkgroup:
            callsign = str(getattr(current, "callsign", "") or "").strip().upper()
            source_id = int(getattr(current, "source_id", 0) or 0)
            if callsign or source_id:
                running = float(getattr(current, "seconds", 0.0) or 0.0)
                begin = now - timedelta(seconds=max(0.0, running))
                speaker = (_key(callsign, source_id), callsign or str(source_id), source_id, False, begin)
        opened = self._open
        if speaker is None:
            if opened is not None and (now - opened.last_seen).total_seconds() > MERGE_GAP_SECONDS:
                self._close(opened)
            return
        key, callsign, source_id, own, begin = speaker
        self._last_activity = now
        if opened is not None and opened.key == key:
            opened.last_seen = now
            if callsign and not callsign.isdigit():
                opened.callsign = callsign
            return
        if opened is not None:
            self._close(opened)
        if begin < self.started_at:
            begin = self.started_at
        resumed = self._turns[-1] if self._turns else None
        if resumed is not None and _turn_key(resumed) == key and \
                (begin - (resumed.start + timedelta(seconds=resumed.seconds))).total_seconds() <= MERGE_GAP_SECONDS:
            self._undo(resumed)                       # dieselbe Station setzt kurz wieder ein
            begin = resumed.start
        self._open = _Open(key, callsign, source_id, own, begin, now)

    def _close(self, opened: _Open) -> None:
        self._open = None
        seconds = (opened.last_seen - opened.start).total_seconds()
        if seconds < MIN_TURN_SECONDS:
            return
        turn = Turn(opened.callsign, opened.source_id, opened.start, seconds, opened.own)
        self._turns.append(turn)
        person = self._people.get(opened.key)
        if person is None:
            person = Participant(opened.callsign, opened.source_id, opened.own, first_at=opened.start)
            self._people[opened.key] = person
        person.callsign = opened.callsign or person.callsign
        person.turns += 1
        person.total_seconds += seconds
        person.last_seconds = seconds
        person.last_at = opened.start
        self._last_key = opened.key

    def _undo(self, turn: Turn) -> None:
        self._turns.pop()
        key = _turn_key(turn)
        person = self._people[key]
        person.turns -= 1
        person.total_seconds -= turn.seconds
        if person.turns <= 0:
            del self._people[key]
        else:
            earlier = [t for t in self._turns if _turn_key(t) == key]
            person.last_seconds = earlier[-1].seconds
            person.last_at = earlier[-1].start
        self._last_key = _turn_key(self._turns[-1]) if self._turns else ""

    # ------------------------------------------------------------ Abfragen
    def turns(self) -> tuple[Turn, ...]:
        return tuple(self._turns)

    def participants(self) -> tuple[Participant, ...]:
        """Teilnehmer in der Reihenfolge ihres ersten Durchgangs."""
        return tuple(self._people.values())

    def speaking(self, now: datetime | None = None) -> tuple[str, float, bool] | None:
        """(Rufzeichen, Sekunden bisher, eigener Durchgang) oder None."""
        opened = self._open
        if opened is None:
            return None
        now = now or self._clock()
        return opened.callsign, max(0.0, (now - opened.start).total_seconds()), opened.own

    def next_up(self) -> Participant | None:
        """Wer in der Reihenfolge des ersten Einstiegs nach dem letzten Sprecher dran ist."""
        people = list(self._people.items())
        if len(people) < 2:
            return None
        current = self._open.key if self._open is not None else self._last_key
        keys = [key for key, _person in people]
        if current not in keys:
            return people[0][1]
        return people[(keys.index(current) + 1) % len(people)][1]

    def idle_expired(self, now: datetime | None = None) -> bool:
        if not self.active or self._last_activity is None or self._open is not None:
            return False
        return (now or self._clock()) - self._last_activity >= timedelta(minutes=IDLE_END_MINUTES)

    # ------------------------------------------------------------ Ende
    def stop(self, now: datetime | None = None) -> RoundResult | None:
        """Beenden und speichern; None, wenn keine Runde lief. Ohne Durchgang keine Dateien."""
        if not self.active:
            return None
        now = now or self._clock()
        if self._open is not None:
            self._open.last_seen = min(self._open.last_seen, now)
            self._close(self._open)
        ended = now
        if self._last_activity is not None and self.idle_expired(now):
            ended = self._last_activity                  # Leerlauf nicht zur Rundendauer zählen
        result = RoundResult(self.label, self.talkgroup, self.started_at, ended,
                             tuple(self._turns), tuple(self._people.values()))
        self.started_at = None
        self._open = None
        if not result.turns:
            _log.info("Rundenprotokoll %s ohne Durchgang beendet", result.label)
            return result
        try:
            paths = save_result(self.output_dir, self.stem, result)
        except OSError as error:
            _log.warning("Rundenprotokoll nicht gespeichert: %s", error)
            return result
        return RoundResult(result.label, result.talkgroup, result.started_at, result.ended_at,
                           result.turns, result.participants, paths)


def _turn_key(turn: Turn) -> str:
    return OWN_KEY if turn.own else _key(turn.callsign, turn.source_id)


# ------------------------------------------------------------ Dateien
def result_dict(result: RoundResult) -> dict:
    return {
        "name": result.label, "talkgroup": result.talkgroup,
        "begin": result.started_at.isoformat(timespec="seconds"),
        "end": result.ended_at.isoformat(timespec="seconds"),
        "duration_seconds": round(result.seconds, 1),
        "participants": [
            {"order": index, "callsign": p.callsign, "dmr_id": p.source_id or None, "own": p.own,
             "first": p.first_at.isoformat(timespec="seconds") if p.first_at else None,
             "turns": p.turns, "total_seconds": round(p.total_seconds, 1)}
            for index, p in enumerate(result.participants, 1)],
        "turns": [
            {"callsign": t.callsign, "dmr_id": t.source_id or None, "own": t.own,
             "start": t.start.isoformat(timespec="seconds"), "seconds": round(t.seconds, 1)}
            for t in result.turns],
    }


def csv_text(result: RoundResult) -> str:
    """Eine Zeile je Durchgang: Nr;Beginn;Rufzeichen;DMR-ID;Dauer (s);Dauer."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Nr", "Beginn", "Rufzeichen", "DMR-ID", "Dauer (s)", "Dauer"])
    for index, turn in enumerate(result.turns, 1):
        writer.writerow([index, turn.start.strftime("%Y-%m-%d %H:%M:%S"), turn.callsign,
                         turn.source_id or "", f"{turn.seconds:.1f}".replace(".", ","),
                         clock_text(turn.seconds)])
    return out.getvalue()


def summary_text(result: RoundResult) -> str:
    lines = [f"Funkrunde {result.label} – TG {result.talkgroup}",
             f"{result.started_at.strftime('%d.%m.%Y %H:%M')} bis {result.ended_at.strftime('%H:%M')}, "
             f"Dauer {clock_text(result.seconds)}",
             f"{len(result.participants)} Teilnehmer, {len(result.turns)} Durchgänge", "",
             "Teilnehmer (Reihenfolge des Einstiegs):"]
    for index, person in enumerate(result.participants, 1):
        lines.append(f"{index:>2}. {person.callsign:<10} ab {person.first_at.strftime('%H:%M')}  "
                     f"{person.turns}× · gesamt {clock_text(person.total_seconds)}")
    lines += ["", "Durchgänge:"]
    for turn in result.turns:
        lines.append(f"{turn.start.strftime('%H:%M:%S')}  {turn.callsign:<10} {clock_text(turn.seconds)}")
    return "\n".join(lines) + "\n"


def save_result(folder: Path, stem: str, result: RoundResult) -> tuple[Path, ...]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    base = folder / stem
    suffix = 2
    while base.with_suffix(".json").exists():
        base = folder / f"{stem}_{suffix}"
        suffix += 1
    json_path, csv_path, txt_path = (base.with_suffix(ext) for ext in (".json", ".csv", ".txt"))
    json_path.write_text(json.dumps(result_dict(result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    csv_path.write_text(csv_text(result), encoding="utf-8-sig")
    txt_path.write_text(summary_text(result), encoding="utf-8")
    _log.info("Rundenprotokoll gespeichert: %s", json_path)
    return json_path, csv_path, txt_path


@dataclass(frozen=True)
class SavedRound:
    path: Path
    name: str
    talkgroup: int
    begin: datetime
    duration_seconds: float
    participants: int
    turns: int


def list_saved(project_root: Path) -> list[SavedRound]:
    """Gespeicherte Protokolle, neueste zuerst."""
    found = []
    for path in sorted((Path(project_root) / LOG_DIR).glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            found.append(SavedRound(path, str(data.get("name", "")), int(data.get("talkgroup", 0)),
                                    datetime.fromisoformat(data["begin"]),
                                    float(data.get("duration_seconds", 0.0)),
                                    len(data.get("participants", [])), len(data.get("turns", []))))
        except (OSError, ValueError, KeyError, TypeError) as error:
            _log.warning("Rundenprotokoll %s nicht lesbar: %s", path.name, error)
    return sorted(found, key=lambda item: item.begin, reverse=True)
