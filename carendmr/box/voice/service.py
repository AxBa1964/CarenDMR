"""Ablauf eines Sprachbefehls (0.2.1.208): zuhören → erkennen → Befehl.

``start()`` öffnet das Mikrofon in einem eigenen Thread, ``finish()`` schließt es,
lässt die Erkennung laufen und gibt ``(Befehl, erkannter Text)`` zurück.
Mikrofon und Erkennung sind injiziert – Tests laufen ohne Audio und ohne Vosk.
"""
from __future__ import annotations

import logging
import threading
from typing import Any, Callable

from .commands import Command, parse_command, vocabulary
from .recognizer import Recognizer, to_pcm16

_log = logging.getLogger("carendmr.box.voice")

DEFAULT_MAX_SECONDS = 6.0
MIN_SECONDS = 0.3

# record(stop_event, max_seconds) → Float-Aufnahme 16 kHz mono
RecordFunc = Callable[[threading.Event, float], Any]


class VoiceCommandService:
    def __init__(
        self,
        record: RecordFunc,
        recognizer: Recognizer,
        *,
        favorites: Callable[[], list[tuple[str, str]]] = lambda: [],
        gain: Callable[[], float] = lambda: 1.0,
        max_seconds: float = DEFAULT_MAX_SECONDS,
    ) -> None:
        self._record = record
        self._recognizer = recognizer
        self._favorites = favorites
        self._gain = gain
        self._max_seconds = float(max_seconds)
        self._stop: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self._audio: Any = None
        self._error: Exception | None = None

    @property
    def listening(self) -> bool:
        return self._thread is not None

    def start(self) -> bool:
        """Mikrofon öffnen. False, wenn schon zugehört wird."""
        if self._thread is not None:
            return False
        self._stop = threading.Event()
        self._audio = None
        self._error = None

        def run(stop: threading.Event = self._stop) -> None:
            try:
                self._audio = self._record(stop, self._max_seconds)
            except Exception as error:   # Mikrofon nicht verfügbar u. ä.
                self._error = error

        self._thread = threading.Thread(target=run, daemon=True, name="box-voice-record")
        self._thread.start()
        return True

    def finish(self) -> tuple[Command | None, str]:
        """Mikrofon schließen und erkennen. Wirft bei Mikrofon-/Erkennungsfehlern."""
        thread, stop = self._thread, self._stop
        self._thread = None
        if thread is None or stop is None:
            return None, ""
        stop.set()
        thread.join(timeout=self._max_seconds + 3.0)
        if self._error is not None:
            raise self._error
        return self.recognize(self._audio)

    def recognize(self, audio: Any) -> tuple[Command | None, str]:
        """Aufnahme (Float, 16 kHz mono) → (Befehl, Text). Auch für ``--box-voice-test``."""
        import numpy as np

        samples = np.asarray(audio if audio is not None else [], dtype="float32").reshape(-1)
        if samples.size < int(16_000 * MIN_SECONDS):
            return None, ""
        favorites = []
        try:
            favorites = list(self._favorites())
        except Exception:
            favorites = []
        words = vocabulary([name for name, _ in favorites])
        try:
            gain = float(self._gain())
        except Exception:
            gain = 1.0
        text = self._recognizer.recognize(to_pcm16(samples, gain), words)
        _log.info("Sprachbefehl erkannt: %r", text)
        return parse_command(text, favorites), text
