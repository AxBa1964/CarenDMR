"""Vorwarnung vor dem Sendezeitlimit (Qt-frei, 0.2.1.243).

Das Sendezeitlimit (0–300 s, 0 = unbegrenzt) steht in den Audio-Einstellungen
des Funkkerns (``AudioSendService.tx_safety_limit_seconds``). Einige Sekunden vor
dem Ende spielt DigiFunk einmal einen kurzen Doppelton und zeigt die Restzeit an.
Der Ton ist leise und kurz: Das Mikrofon kann ihn mit aufnehmen – wie bei
Funkgeräten mit Sendezeitbegrenzung üblich.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

WARNING_CHOICES = (0, 5, 10, 20, 30)      # Sekunden vor dem Ende; 0 = aus
DEFAULT_WARNING_SECONDS = 10
TONE_HZ = 1000.0
TONE_SECONDS = 0.09
TONE_GAP = 0.08
TONE_LEVEL = 0.25



def format_tx_time(seconds: float) -> str:
    """Laufende Sendezeit „m:ss“ (0.2.1.308)."""
    total = max(0, int(seconds))
    return f"{total // 60}:{total % 60:02d}"


class TxWarning:
    """Wacht während des Sendens; ``update`` wird regelmäßig von der Oberfläche gerufen."""

    def __init__(self, limit_seconds: Callable[[], int | float | None],
                 warning_seconds: Callable[[], int],
                 tone: Callable[[], None] | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = limit_seconds
        self._warning = warning_seconds
        self._tone = tone
        self._clock = clock
        self._started: float | None = None
        self._warned = False

    def start(self) -> None:
        """Senden hat begonnen (PTT gedrückt und Funk sendet)."""
        self._started = self._clock()
        self._warned = False

    def stop(self) -> None:
        self._started = None
        self._warned = False

    @property
    def active(self) -> bool:
        return self._started is not None

    def elapsed(self) -> float | None:
        """Sekunden seit Beginn des Sendens (Anzeige der Sendezeit, 0.2.1.308); None ohne Senden."""
        if self._started is None:
            return None
        return max(0.0, self._clock() - self._started)

    def remaining(self) -> float | None:
        """Restliche Sendezeit in Sekunden; None ohne Senden oder ohne Limit."""
        if self._started is None:
            return None
        try:
            limit = float(self._limit() or 0)
        except Exception:
            return None
        if limit <= 0:
            return None
        return max(0.0, limit - (self._clock() - self._started))

    def update(self, transmitting: bool) -> float | None:
        """Restzeit zum Anzeigen, sobald die Vorwarnung erreicht ist, sonst None.

        Beim ersten Erreichen klingt der Ton (einmal je Durchgang).
        """
        if not transmitting:
            self.stop()
            return None
        if self._started is None:
            self.start()
        try:
            warning = int(self._warning() or 0)
        except Exception:
            warning = 0
        remaining = self.remaining()
        if warning <= 0 or remaining is None or remaining > warning:
            return None
        if not self._warned:
            self._warned = True
            _log.info("Sendezeit: noch %.0f s – Vorwarnung", remaining)
            if self._tone is not None:
                try:
                    self._tone()
                except Exception as error:      # Ton darf das Senden nie stören
                    _log.warning("Vorwarnton nicht gespielt: %s", error)
        return remaining


def warning_tone_samples(rate: int = 16_000):
    """Zwei kurze Töne (1 kHz) mit weichen Flanken als float32."""
    import numpy as np

    t = np.arange(int(rate * TONE_SECONDS)) / rate
    fade = np.minimum(1.0, np.minimum(t, TONE_SECONDS - t) / 0.01)
    beep = (TONE_LEVEL * np.sin(2 * np.pi * TONE_HZ * t) * fade).astype("float32")
    gap = np.zeros(int(rate * TONE_GAP), dtype="float32")
    return np.concatenate([beep, gap, beep]), rate


def play_warning_tone(speaker_index: Callable[[], int | None] | None = None) -> None:
    """Ton im Hintergrund: in den offenen Empfangs-Ausgang, sonst direkt (wie die Quittung)."""

    def job() -> None:
        from carendmr.digifunk.rx_output import active_output

        samples, rate = warning_tone_samples()
        output = active_output()
        if output is not None:
            output.announce(samples, rate)
            return
        from carendmr.box.keypad.announce import play_audio

        index = speaker_index() if speaker_index is not None else None
        play_audio(samples, rate, device_index=index, stop=threading.Event())

    threading.Thread(target=job, name="digifunk-tx-warning", daemon=True).start()
