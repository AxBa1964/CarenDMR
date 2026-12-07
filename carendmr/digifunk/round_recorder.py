"""Funkrunde aufzeichnen (Qt-frei, 0.2.1.248).

Zeichnet ab Beginn einer Funkrunde für die eingestellte Dauer auf, als WAV
(8 kHz, 16 bit, mono) in ``Mitschnitte/Funkrunde_<Datum>_<Uhrzeit>_<Name>.wav``.

- **Empfang** nur von der Talkgroup der Runde (andere TGs bleiben draußen).
- **Eigene Durchgänge** nur, solange DigiFunk auf der TG der Runde steht
  (``on_round_channel``, setzt das Fenster).
- Die Datei wird fortlaufend geschrieben, nicht im Speicher gesammelt; lange Pausen
  zwischen den Durchgängen werden auf ``MAX_PAUSE_SECONDS`` gekürzt. Innerhalb eines
  Durchgangs wird lückenlos angehängt (Lücken unter ``GAP_TOLERANCE`` = Netz-Jitter).
- Ohne jeden Ton wird keine Datei behalten.

Freie Aufnahme (Aufnahme-Knopf in der Statusleiste, 0.2.1.275): dieselbe Technik, aber
``Aufnahme_<Datum>_<Uhrzeit>.wav``, Empfang aller TGs, eigene Durchgänge immer (nur der
Sende-Ton, kein offenes Mikrofon) und ohne feste Dauer (Sicherheitsgrenze ``FREE_MAX_HOURS``).

Die Aufrufe ``add_rx``/``add_tx`` kommen aus den Audio-Threads, darum die Sperre.
"""
from __future__ import annotations

import array
import logging
import re
import sys
import threading
import time
import wave
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

_log = logging.getLogger("carendmr.digifunk")

SAMPLE_RATE = 8000
RECORD_DIR = "Mitschnitte"
MAX_PAUSE_SECONDS = 1.0
# 0.2.1.280: Stille erst ab 0,5 s Lücke – kürzere Lücken sind Netz-Jitter mitten im Durchgang
# (Pakete à 60 ms kommen mal später, mal im Pulk). Bisher galten schon 20 ms als Pause: die
# eingefügte Stille holte der nächste Pulk nie auf → hakelige Aufnahme (Pi 07.12.2026).
GAP_TOLERANCE = SAMPLE_RATE // 2
FREE_MAX_HOURS = 4           # freie Aufnahme endet spätestens nach 4 Stunden (Speicherkarte)
FREE_PREFIX = "Aufnahme"


def _safe_name(text: str) -> str:
    name = re.sub(r"[^\w\-]+", "_", str(text or ""), flags=re.UNICODE).strip("_")
    return name[:30] or "Runde"


class RoundRecorder:
    def __init__(self, project_root: Path, *, clock=time.monotonic) -> None:
        self.output_dir = Path(project_root) / RECORD_DIR
        self._clock = clock
        self._lock = threading.Lock()
        self._wave: wave.Wave_write | None = None
        self._path: Path | None = None
        self._talkgroup: int | None = 0     # None = freie Aufnahme (alle TGs)
        self._label = ""
        self._started = 0.0
        self._until = 0.0
        self._written = 0            # Samples in der Datei
        self._last_audio = None      # Uhrzeit des letzten Tons
        self.on_round_channel = False

    # ---------------------------------------------------------------- Zustand
    @property
    def active(self) -> bool:
        with self._lock:
            return self._wave is not None

    @property
    def talkgroup(self) -> int | None:
        return self._talkgroup

    @property
    def free(self) -> bool:
        """Freie Aufnahme (Knopf) statt Funkrunde."""
        return self._talkgroup is None

    @property
    def label(self) -> str:
        return self._label

    @property
    def path(self) -> Path | None:
        return self._path

    def remaining_seconds(self) -> float:
        with self._lock:
            return max(0.0, self._until - self._clock()) if self._wave is not None else 0.0

    def expired(self) -> bool:
        with self._lock:
            return self._wave is not None and self._clock() >= self._until

    # ------------------------------------------------------------ Steuerung
    def start(self, label: str, talkgroup: int, minutes: int, *, now: datetime | None = None) -> Path:
        """Funkrunde aufzeichnen; eine laufende Aufzeichnung wird vorher abgeschlossen."""
        stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M")
        return self._open(f"Funkrunde_{stamp}_{_safe_name(label)}", label, int(talkgroup),
                          max(1, int(minutes)) * 60)

    def start_free(self, *, now: datetime | None = None) -> Path:
        """Freie Aufnahme (Knopf): Datei nach Datum und Uhrzeit, ohne Rufzeichen."""
        stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
        return self._open(f"{FREE_PREFIX}_{stamp}", "", None, FREE_MAX_HOURS * 3600)

    def _open(self, stem: str, label: str, talkgroup: int | None, seconds: float) -> Path:
        self.stop()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / f"{stem}.wav"
        suffix = 2
        while path.exists():
            path = self.output_dir / f"{stem}_{suffix}.wav"
            suffix += 1
        handle = wave.open(str(path), "wb")
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        with self._lock:
            self._wave = handle
            self._path = path
            self._talkgroup = talkgroup
            self._label = label
            self._started = self._clock()
            self._until = self._started + seconds
            self._written = 0
            self._last_audio = None
        _log.info("Aufzeichnung %s nach %s", label or FREE_PREFIX, path)
        return path

    def stop(self) -> Path | None:
        """Abschließen; Pfad der Datei oder None (nichts aufgezeichnet)."""
        with self._lock:
            handle, path, written = self._wave, self._path, self._written
            self._wave = None
        if handle is None:
            return None
        try:
            handle.close()
        except OSError as error:
            _log.warning("Aufzeichnung nicht abgeschlossen: %s", error)
        if not written:
            try:
                path.unlink()
            except OSError:
                pass
            _log.info("Funkrunde %s: nichts aufgezeichnet", self._label)
            return None
        _log.info("Funkrunde %s: %.0f s aufgezeichnet in %s", self._label, written / SAMPLE_RATE, path)
        return path

    # ------------------------------------------------------------------ Ton
    def add_rx(self, talkgroup: int, samples) -> None:
        if self._talkgroup is None or int(talkgroup or 0) == self._talkgroup:
            self._append(samples)

    def add_tx(self, samples) -> None:
        if self.on_round_channel or self._talkgroup is None:
            self._append(samples)

    def _append(self, samples) -> None:
        data = array.array("h", (max(-32768, min(32767, int(v))) for v in samples))
        if not data:
            return
        with self._lock:
            if self._wave is None:
                return
            now = self._clock()
            if now >= self._until:
                return
            pause = array.array("h")
            if self._last_audio is not None:
                gap = int((now - self._last_audio) * SAMPLE_RATE) - len(data)
                if gap > GAP_TOLERANCE:
                    pause = array.array("h", [0]) * min(gap, int(MAX_PAUSE_SECONDS * SAMPLE_RATE))
            self._last_audio = now
            if sys.byteorder != "little":
                pause.byteswap()
                data.byteswap()
            try:
                self._wave.writeframesraw(pause.tobytes() + data.tobytes())
                self._written += len(pause) + len(data)
            except (OSError, ValueError) as error:     # z. B. Karte voll: Aufzeichnung endet
                _log.warning("Aufzeichnung abgebrochen: %s", error)
                self._until = now


# ---------------------------------------------------------------- Aufnahmen auflisten (0.2.1.277)
_RECORDING = re.compile(r"^(Aufnahme|Funkrunde)_(\d{4}-\d{2}-\d{2})_(\d{2}-\d{2}(?:-\d{2})?)(?:_(.+?))?\.wav$")


@dataclass(frozen=True)
class Recording:
    path: Path
    started: datetime
    title: str            # „Aufnahme“ bzw. „Funkrunde Abendrunde“

    @property
    def seconds(self) -> float:
        try:
            with wave.open(str(self.path), "rb") as handle:
                return handle.getnframes() / float(handle.getframerate() or SAMPLE_RATE)
        except (OSError, wave.Error, EOFError):
            return 0.0


def parse_recording(path: Path) -> Recording | None:
    match = _RECORDING.match(path.name)
    if match is None:
        return None
    kind, day, clock, rest = match.groups()
    fmt = "%Y-%m-%d %H-%M-%S" if clock.count("-") == 2 else "%Y-%m-%d %H-%M"
    try:
        started = datetime.strptime(f"{day} {clock}", fmt)
    except ValueError:
        return None
    title = kind
    if kind == "Funkrunde" and rest:
        name = re.sub(r"_\d+$", "", rest).replace("_", " ")     # „_2“ = zweite Datei derselben Minute
        title = f"{kind} {name}"
    return Recording(path, started, title)


def list_recordings(project_root: Path) -> list[Recording]:
    """Aufnahmen (Knopf) und Funkrunden-Aufzeichnungen in ``Mitschnitte/``, neueste zuerst."""
    folder = Path(project_root) / RECORD_DIR
    try:
        found = [parse_recording(p) for p in folder.glob("*.wav")]
    except OSError:
        return []
    return sorted((r for r in found if r is not None), key=lambda r: (r.started, r.path.name), reverse=True)
