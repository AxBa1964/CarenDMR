"""Aufnahme am DigiFunkPortable (0.2.1.445, Axel 26.12.2026: „interessantes QSO unterwegs aufnehmen“).

Dieselbe Technik wie die freie Aufnahme des großen DigiFunk (``digifunk/round_recorder.py``):
WAV 8 kHz mono, fortlaufend auf die Karte geschrieben, lange Pausen auf 1 s gekürzt, daneben
Audacity-Textmarken (wer wann sprach). Aufgenommen werden **beide Seiten**: jede Gegenstation
(DMR und YSF, gesperrte Stationen nicht) und die eigenen Durchgänge so, wie sie gesendet werden.

Angebunden wird am Empfangseingang des Box-Mischers (``mixer.write_rx`` – dort kommen DMR und YSF
mit 8 kHz an) und am Sendeweg (``audio_send_service.set_tx_pcm_observer``, den die Box sonst nicht
nutzt). Ordner ``Mitschnitte`` im Datenordner, wie beim DigiFunk – so findet ihn das Studio.

Schutz der SD-Karte (nie wird automatisch gelöscht):
- Start nur mit mindestens ``MIN_FREE_START`` frei und wenn der Ordner unter ``MAX_FOLDER`` liegt,
- eine laufende Aufnahme endet bei weniger als ``MIN_FREE_RUN`` frei oder vollem Ordner,
- spätestens nach 4 Stunden (``round_recorder.FREE_MAX_HOURS``).
"""
from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path
from typing import Callable

from carendmr.digifunk.round_recorder import RECORD_DIR, SAMPLE_RATE, RoundRecorder

_log = logging.getLogger("carendmr.portable")

GB = 1024 ** 3
MB = 1024 ** 2
MIN_FREE_START = 1 * GB
MIN_FREE_RUN = 500 * MB
MAX_FOLDER = 2 * GB
BYTES_PER_HOUR = SAMPLE_RATE * 2 * 3600          # ≈ 58 MB je Stunde Dauerbetrieb


class _Recorder(RoundRecorder):
    """Textmarken auch mit Rufzeichen statt DMR-ID (YSF liefert nur das Rufzeichen)."""

    def add_station(self, talkgroup: int, samples, station: str) -> None:
        self._append(samples, ("rx", str(station or "?"), int(talkgroup or 0)))

    def _speaker_text(self, who) -> str:
        kind, source, talkgroup = who
        if kind == "rx" and isinstance(source, str):
            stamp = self._wallclock().strftime("%H:%M:%S")
            return f"{stamp} {source} TG {talkgroup}" if talkgroup else f"{stamp} {source}"
        return super()._speaker_text(who)


def folder_bytes(folder: Path) -> int:
    try:
        return sum(entry.stat().st_size for entry in Path(folder).iterdir() if entry.is_file())
    except OSError:
        return 0


def _free_bytes(path: Path) -> int:
    probe = Path(path)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free


class PortableRecording:
    def __init__(self, project_root: Path, *, clock: Callable[[], float] = time.monotonic,
                 free_bytes: Callable[[Path], int] = _free_bytes,
                 folder_size: Callable[[Path], int] = folder_bytes) -> None:
        self.root = Path(project_root)
        self.recorder = _Recorder(self.root)
        self._clock = clock
        self._free = free_bytes
        self._folder_size = folder_size
        self._started = 0.0
        self.message = ""                    # letzter Hinweis („Aufnahme gespeichert …“)
        self.who: Callable[[], tuple[str, int]] = lambda: ("", 0)    # (Station, TG) gerade
        self.blocked: Callable[[], bool] = lambda: False             # Sperrliste

    @property
    def folder(self) -> Path:
        return self.recorder.output_dir

    @property
    def active(self) -> bool:
        return self.recorder.active

    def elapsed(self) -> str:
        """Laufzeit „mm:ss“ (ab 1 Stunde „h:mm:ss“) oder leer."""
        if not self.active:
            return ""
        seconds = int(max(0.0, self._clock() - self._started))
        hours, rest = divmod(seconds, 3600)
        minutes, secs = divmod(rest, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"

    # ------------------------------------------------------------ Steuerung
    def start(self) -> bool:
        if self.active:
            return True
        free = self._free(self.folder)
        if free < MIN_FREE_START:
            self.message = f"Zu wenig Platz ({free // MB} MB frei, 1 GB nötig)"
            _log.warning("Aufnahme nicht gestartet: %s", self.message)
            return False
        if self._folder_size(self.folder) >= MAX_FOLDER:
            self.message = "Ordner Mitschnitte voll (2 GB) - bitte im Studio löschen"
            _log.warning("Aufnahme nicht gestartet: %s", self.message)
            return False
        path = self.recorder.start_free()
        self._started = self._clock()
        self.message = "Aufnahme läuft"
        _log.info("Aufnahme gestartet: %s", path.name)
        return True

    def stop(self, reason: str = "") -> Path | None:
        if not self.active:
            return None
        path = self.recorder.stop()
        if path is None:
            self.message = reason or "Aufnahme beendet - nichts aufgenommen"
        else:
            self.message = reason or f"Gespeichert: {path.name}"
        _log.info("Aufnahme beendet: %s", self.message)
        return path

    def toggle(self) -> bool:
        """An/aus; True = läuft jetzt."""
        if self.active:
            self.stop()
            return False
        return self.start()

    def tick(self) -> None:
        """Alle paar Sekunden: SD-Karte schützen, Zeitgrenze."""
        if not self.active:
            return
        if self.recorder.expired():
            self.stop("Aufnahme nach 4 Stunden beendet")
            return
        if self._free(self.folder) < MIN_FREE_RUN:
            self.stop("Aufnahme beendet: Speicherkarte fast voll")
        elif self._folder_size(self.folder) >= MAX_FOLDER:
            self.stop("Aufnahme beendet: Ordner Mitschnitte voll (2 GB)")

    # ------------------------------------------------------------ Ton
    def add_rx(self, samples) -> None:
        if not self.active:
            return
        try:
            if self.blocked():
                return
            station, talkgroup = self.who()
        except Exception:
            station, talkgroup = "", 0
        self.recorder.add_station(talkgroup, samples, station)

    def add_tx(self, samples) -> None:
        if self.active:
            self.recorder.add_tx(samples)

    def install(self, mixer, audio_send_service=None) -> bool:
        """Am Mischer (Empfang DMR/YSF, 8 kHz) und am Sendeweg anbinden (nur dieses Objekt)."""
        original = getattr(mixer, "write_rx", None)
        if not callable(original):
            return False

        def write_rx(samples, src_rate=None):
            if src_rate in (None, SAMPLE_RATE) and self.active:
                try:
                    self.add_rx(samples)
                except Exception as error:       # Aufnahme darf den Empfang nie stören
                    _log.debug("Aufnahme Empfang: %s", error)
            return original(samples, src_rate=src_rate)

        mixer.write_rx = write_rx
        if audio_send_service is not None and hasattr(audio_send_service, "set_tx_pcm_observer"):
            audio_send_service.set_tx_pcm_observer(self.add_tx)
        _log.info("Aufnahme angebunden (Ordner %s)", RECORD_DIR)
        return True
