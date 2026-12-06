"""Mitschnitte von DigiFunk (Qt-frei, Idee 6, 0.2.1.261).

Jeder empfangene Durchgang wird als eigene WAV-Datei (8 kHz, 16 bit, mono) in
``Mitschnitte/Durchgaenge/`` abgelegt – ein Ringspeicher: Dateien älter als die
Löschfrist (1, 7 oder 30 Tage) und alles über ``MAX_CLIPS`` werden gelöscht.

Vor allem für „**letzten Durchgang nochmal**“ (Taste „Nochmal hören“ oder
Menü → Audio → Mitschnitte). Abgespielt wird in den offenen Empfangsausgang
(wie die Quittung des Sprachassistenten), ohne Verbindung direkt am Lautsprecher.

- Nur Gegenstationen, nicht die eigenen Durchgänge; gesperrte Stationen nie
  (``RxHub`` reicht ihren Ton nicht weiter).
- Kürzer als ``MIN_SECONDS`` (Antasten) wird nicht gespeichert.
- Geschrieben wird erst am Ende des Durchgangs, in einem eigenen Thread – der
  Empfang wartet nie auf die Speicherkarte.

Dateiname: ``20261206_213045_DL1ABC_TG262.wav`` (Rufzeichen, sonst DMR-ID).
Ob und wie Mitschnitte weitergegeben werden dürfen, klärt der Nutzer.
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
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

SAMPLE_RATE = 8000
CLIP_DIR = Path("Mitschnitte") / "Durchgaenge"
RETENTION_CHOICES = (1, 7, 30)          # Tage
MAX_CLIPS = 300
MIN_SECONDS = 1.0
MAX_SECONDS = 300.0                     # länger wird abgeschnitten (Sendezeitlimit)
_NAME = re.compile(r"^(\d{8})_(\d{6})_([A-Za-z0-9\-]+)_TG(\d+)\.wav$")


@dataclass(frozen=True)
class Clip:
    path: Path
    started: datetime
    station: str
    talkgroup: int

    @property
    def seconds(self) -> float:
        try:
            with wave.open(str(self.path), "rb") as handle:
                return handle.getnframes() / float(handle.getframerate() or SAMPLE_RATE)
        except (OSError, wave.Error, EOFError):
            return 0.0


def parse_clip(path: Path) -> Clip | None:
    match = _NAME.match(path.name)
    if match is None:
        return None
    try:
        started = datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return Clip(path, started, match.group(3), int(match.group(4)))


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9\-]+", "-", str(text or "")).strip("-")[:20] or "unbekannt"


class ClipRecorder:
    """Sammelt den Ton je Durchgang (Beobachter am ``RxHub``) und schreibt ihn als WAV."""

    def __init__(self, project_root: Path, *, enabled: Callable[[], bool] = lambda: True,
                 retention_days: Callable[[], int] = lambda: 7,
                 callsign_lookup: Callable[[int], str] | None = None,
                 now: Callable[[], datetime] = datetime.now,
                 run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.folder = Path(project_root) / CLIP_DIR
        self._enabled = enabled
        self._retention = retention_days
        self.callsign_lookup = callsign_lookup
        self._now = now
        self._run_async = run_async or (lambda job: threading.Thread(
            target=job, name="digifunk-clip", daemon=True).start())
        self._lock = threading.Lock()
        self._key: tuple[int, int | None] | None = None
        self._source = 0
        self._talkgroup = 0
        self._started: datetime | None = None
        self._samples = array.array("h")
        self.last_saved: Path | None = None

    def configure(self, *, enabled: Callable[[], bool] | None = None,
                  retention_days: Callable[[], int] | None = None) -> None:
        """Einstellungen aus der Oberfläche anschließen."""
        if enabled is not None:
            self._enabled = enabled
        if retention_days is not None:
            self._retention = retention_days

    # ------------------------------------------------------------- Empfang
    def on_activity(self, activity) -> None:
        if not getattr(activity, "active", False):
            self._finish()
            return
        key = (int(getattr(activity, "source_id", 0) or 0), getattr(activity, "stream_id", None))
        with self._lock:
            same = key == self._key
        if same:
            return
        self._finish()
        if not self._enabled():
            return
        with self._lock:
            self._key = key
            self._source = key[0]
            self._talkgroup = int(getattr(activity, "talkgroup", 0) or 0)
            self._started = self._now()
            self._samples = array.array("h")

    def on_pcm(self, source_id, talkgroup, _timeslot, stream_id, samples, _errors=0) -> None:
        with self._lock:
            if self._key is None or int(source_id or 0) != self._source:
                return
            if len(self._samples) < MAX_SECONDS * SAMPLE_RATE:
                self._samples.extend(int(v) for v in samples)
            if not self._talkgroup:
                self._talkgroup = int(talkgroup or 0)

    def _finish(self) -> None:
        with self._lock:
            if self._key is None:
                return
            samples, source, talkgroup, started = self._samples, self._source, self._talkgroup, self._started
            self._key, self._samples, self._started = None, array.array("h"), None
        if len(samples) < MIN_SECONDS * SAMPLE_RATE or started is None:
            return
        self._run_async(lambda: self._save(samples, source, talkgroup, started))

    def _station(self, source: int) -> str:
        if self.callsign_lookup is not None:
            try:
                call = str(self.callsign_lookup(source) or "")
            except Exception:
                call = ""
            if call:
                return _safe(call.upper())
        return str(source)

    def _save(self, samples: array.array, source: int, talkgroup: int, started: datetime) -> None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            name = f"{started:%Y%m%d_%H%M%S}_{self._station(source)}_TG{talkgroup}.wav"
            path = self.folder / name
            data = samples
            if sys.byteorder != "little":
                data = array.array("h", samples)
                data.byteswap()
            tmp = path.with_suffix(".tmp")
            with wave.open(str(tmp), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(SAMPLE_RATE)
                handle.writeframes(data.tobytes())
            tmp.replace(path)
            self.last_saved = path
            self.prune()
        except OSError as error:
            _log.warning("Mitschnitt nicht gespeichert: %s", error)

    # ------------------------------------------------------------- Ablage
    def clips(self) -> list[Clip]:
        """Alle Mitschnitte, neueste zuerst."""
        try:
            found = [parse_clip(p) for p in self.folder.glob("*.wav")]
        except OSError:
            return []
        return sorted((c for c in found if c is not None), key=lambda c: (c.started, c.path.name),
                      reverse=True)

    def last(self) -> Clip | None:
        clips = self.clips()
        return clips[0] if clips else None

    def prune(self) -> int:
        """Ringspeicher: älter als die Löschfrist und alles über ``MAX_CLIPS`` löschen."""
        try:
            days = int(self._retention())
        except Exception:
            days = 7
        limit = self._now() - timedelta(days=max(1, days))
        removed = 0
        for index, clip in enumerate(self.clips()):
            if index >= MAX_CLIPS or clip.started < limit:
                try:
                    clip.path.unlink()
                    removed += 1
                except OSError as error:
                    _log.warning("Mitschnitt nicht gelöscht: %s", error)
        return removed

    def remove(self, clip: Clip) -> None:
        clip.path.unlink(missing_ok=True)


def read_clip(path: Path):
    """WAV → (Float-Samples −1…1, Rate)."""
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    data = np.frombuffer(frames, dtype="<i2").astype("float32") / 32768.0
    return data, rate


class ClipPlayer:
    """Spielt einen Mitschnitt im Hintergrund; ``stop`` bricht ab."""

    def __init__(self, speaker_index: Callable[[], int | None] | None = None) -> None:
        self._speaker_index = speaker_index
        self._stop = threading.Event()
        self._until = 0.0
        self._output = None

    @property
    def playing(self) -> bool:
        return time.monotonic() < self._until

    def play(self, clip: Clip) -> float:
        """Startet die Wiedergabe; Rückgabe: Länge in Sekunden."""
        from carendmr.digifunk.rx_output import active_output

        self.stop()
        samples, rate = read_clip(clip.path)
        seconds = len(samples) / float(rate or SAMPLE_RATE)
        output = active_output()
        self._stop = threading.Event()
        self._until = time.monotonic() + seconds
        if output is not None:
            self._output = output
            output.announce(samples, rate)        # in den offenen Empfang gemischt
            return seconds
        stop = self._stop

        def job() -> None:
            from carendmr.box.keypad.announce import play_audio

            index = self._speaker_index() if self._speaker_index is not None else None
            try:
                play_audio(samples, rate, device_index=index, stop=stop)
            except Exception as error:
                _log.warning("Mitschnitt nicht abgespielt: %s", error)

        threading.Thread(target=job, name="digifunk-clip-play", daemon=True).start()
        return seconds

    def stop(self) -> None:
        self._stop.set()
        self._until = 0.0
        output, self._output = self._output, None
        if output is not None:
            clear = getattr(output, "clear_announcement", None)
            if callable(clear):
                clear()
