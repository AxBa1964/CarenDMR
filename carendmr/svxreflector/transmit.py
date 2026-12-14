"""FM-Senden zum SvxReflector – vorerst NUR gegen den eigenen Testreflektor (0.2.1.363).

Vorgaben des FM-Funknetzes (DJ1JAY) gelten auch hier: nur PTT (kein VOX, kein
Selbstauftasten – gesendet wird nur zwischen ``start`` und ``stop``), Zeitlimit,
leiser Grundpegel. Gesendet wird nur an Reflektoren im Heimnetz
(``ensure_home_network``); das echte FM-Funknetz bleibt gesperrt, bis CarenFM
dort freigegeben ist.

Ton: Mikrofon 16 kHz mono (float) → Pegel → int16 → 20-ms-Rahmen (320 Werte) →
Opus → UDP-Audio, am Ende ``UDP_FLUSH_SAMPLES``.
"""
from __future__ import annotations

import ipaddress
import logging
import math
import socket
import threading
import time
from pathlib import Path
from dataclasses import dataclass
from typing import Callable

from . import protocol as p

_log = logging.getLogger("carendmr.svxreflector.transmit")

# Leiser Grundpegel („unteres Mittel“): −6 dB unter der DMR-Mikrofonverstärkung.
DEFAULT_LEVEL = 0.5
# Zeitlimit je Durchgang (Sekunden).
TX_LIMIT_SECONDS = 120.0
HOME_ONLY_TEXT = ("Senden im FM-Netz geht vorerst nur gegen den eigenen Testreflektor "
                  "im Heimnetz.")


@dataclass(frozen=True)
class TxReport:
    """Messwerte eines Durchgangs (gesendete int16-Werte, nach Pegel und Begrenzung).

    Spitze = 20·log10(max|x| / 32768), Mittel = RMS in dBFS (20·log10(rms / 32768)).
    Stille ergibt ``-inf``.
    """

    seconds: float
    frames: int
    peak_dbfs: float
    rms_dbfs: float
    clipped_samples: int
    reason: str

    def text(self) -> str:
        def db(value: float) -> str:
            return "Stille" if math.isinf(value) else f"{value:.1f} dBFS".replace(".", ",")
        clip = f", {self.clipped_samples} Werte begrenzt" if self.clipped_samples else ""
        return (f"FM gesendet: {self.seconds:.1f} s".replace(".", ",")
                + f", {self.frames} Rahmen, Spitze {db(self.peak_dbfs)}, Mittel {db(self.rms_dbfs)}"
                + f"{clip} ({self.reason}).")


# Gleiche Spalten wie der CSV-Export des Testreflektor-Dashboards (/api/durchgaenge.csv),
# damit Sende- und Empfangsseite im Prüfprotokoll nebeneinander passen.
CSV_HEADER = "Zeit;Station;TG;Dauer s;Pakete;verloren;Spitze dBFS;Mittel dBFS;Ende;Hinweise"


def report_csv_row(report: TxReport, *, station: str, talkgroup, when: float | None = None) -> str:
    """Eine CSV-Zeile (Semikolon, deutsches Komma). „Pakete“ = gesendete Opus-Rahmen,
    „verloren“ bleibt leer (sieht nur der Reflektor)."""
    def num(value: float) -> str:
        return "" if math.isinf(value) else f"{value:.1f}".replace(".", ",")
    notes = f"{report.clipped_samples} Werte begrenzt" if report.clipped_samples else ""
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(when if when is not None else time.time()))
    return ";".join([stamp, station, "" if talkgroup is None else str(talkgroup),
                     f"{report.seconds:.1f}".replace(".", ","), str(report.frames), "",
                     num(report.peak_dbfs), num(report.rms_dbfs), report.reason, notes])


def append_report_csv(path, report: TxReport, *, station: str, talkgroup,
                      when: float | None = None) -> None:
    """Hängt einen Durchgang an die CSV an (legt sie mit Kopfzeile und BOM für Excel an)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8-sig" if new else "utf-8", newline="") as handle:
        if new:
            handle.write(CSV_HEADER + "\r\n")
        handle.write(report_csv_row(report, station=station, talkgroup=talkgroup, when=when) + "\r\n")


def _dbfs(value: float) -> float:
    return 20.0 * math.log10(value / 32768.0) if value > 0 else float("-inf")


class _LevelMeter:
    def __init__(self) -> None:
        self.peak = 0
        self.sum_squares = 0.0
        self.count = 0
        self.clipped = 0

    def add(self, frame: list[int]) -> None:
        for value in frame:
            magnitude = abs(int(value))
            if magnitude > self.peak:
                self.peak = magnitude
            if magnitude >= 32767:
                self.clipped += 1
            self.sum_squares += float(value) * float(value)
        self.count += len(frame)

    def report(self, seconds: float, frames: int, reason: str) -> TxReport:
        rms = math.sqrt(self.sum_squares / self.count) if self.count else 0.0
        return TxReport(round(seconds, 2), frames, _dbfs(float(self.peak)), _dbfs(rms),
                        self.clipped, reason)


class FmTransmitError(RuntimeError):
    """Senden nicht erlaubt oder nicht möglich (Klartext für die Ansage)."""


def ensure_home_network(host: str, *, resolve=None) -> None:
    """Nur private Adressen oder localhost – schützt das echte FM-Funknetz."""
    name = host.strip().rstrip(".").casefold()
    if "fm-funknetz" in name:
        raise FmTransmitError(HOME_ONLY_TEXT)
    # mDNS-Namen (*.local) gibt es nur im eigenen Netz. Windows liefert für sie oft
    # auch die öffentliche IPv6 des Pi – die darf hier nicht sperren (Axels Test 14.12.).
    if name.endswith(".local") or name == "localhost":
        return
    try:
        infos = (resolve or socket.getaddrinfo)(host, None)
    except OSError as error:
        raise FmTransmitError(f"{host} ist nicht auflösbar: {error}") from error
    if not infos:
        raise FmTransmitError(f"{host} ist nicht auflösbar.")
    for info in infos:
        address = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        if not (address.is_private or address.is_loopback or address.is_link_local):
            raise FmTransmitError(HOME_ONLY_TEXT)


def to_frames(samples, gain: float, rest: list[int]) -> list[list[int]]:
    """Float-Samples (−1…1) → int16-Rahmen à 320 Werte; Rest bleibt in ``rest``."""
    import numpy as np

    data = np.asarray(samples, dtype="float32").reshape(-1)
    pcm = np.clip(data * float(gain), -1.0, 1.0)
    rest.extend(int(v) for v in (pcm * 32767.0).astype("int16"))
    size = p.AUDIO_FRAME_SAMPLES
    frames = [rest[i:i + size] for i in range(0, len(rest) - size + 1, size)]
    del rest[:len(frames) * size]
    return frames


class FmTransmitter:
    """Ein Sendedurchgang: ``start`` öffnet das Mikrofon, ``stop`` beendet ihn."""

    def __init__(
        self,
        *,
        send_audio: Callable[[bytes], None],
        flush_audio: Callable[[], None],
        encoder,
        microphone: Callable[[threading.Event, float, Callable], None],
        gain: Callable[[], float] = lambda: 1.0,
        level: float = DEFAULT_LEVEL,
        max_seconds: float = TX_LIMIT_SECONDS,
        on_end: Callable[[str], None] | None = None,
        on_report: Callable[[TxReport], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._send = send_audio
        self._flush = flush_audio
        self._encoder = encoder
        self._microphone = microphone
        self._gain = gain
        self._level = float(level)
        self._max = float(max_seconds)
        self._on_end = on_end
        self._on_report = on_report
        self._clock = clock
        self.report: TxReport | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.frames_sent = 0
        self.stopped_by_limit = False

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="CarenFM-Senden", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        rest: list[int] = []
        meter = _LevelMeter()
        started = self._clock()
        send_error: list[str] = []
        try:
            gain = float(self._gain()) * self._level
        except Exception:
            gain = self._level

        def on_block(block) -> None:
            if self._stop.is_set():
                return
            for frame in to_frames(block, gain, rest):
                try:
                    self._send(self._encoder.encode(frame))
                except Exception as error:   # Verbindung weg: sofort aufhören zu senden
                    send_error.append(str(error) or type(error).__name__)
                    self._stop.set()
                    return
                meter.add(frame)
                self.frames_sent += 1

        reason = "PTT losgelassen"
        try:
            self._microphone(self._stop, self._max, on_block)
            if send_error:
                reason = f"Verbindung unterbrochen: {send_error[0]}"
            elif not self._stop.is_set():
                self.stopped_by_limit = True
                reason = f"Zeitlimit {self._max:g} Sekunden"
        except Exception as error:
            reason = f"Mikrofon: {error}"
            _log.warning("FM-Senden abgebrochen: %s", error)
        finally:
            if not send_error:
                try:
                    self._flush()
                except Exception:
                    pass
            self.report = meter.report(self._clock() - started, self.frames_sent, reason)
            _log.info("%s", self.report.text())
            if self._on_report is not None:
                try:
                    self._on_report(self.report)
                except Exception:
                    pass
            if self._on_end is not None:
                try:
                    self._on_end(reason)
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3.0)
