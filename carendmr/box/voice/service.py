"""Ablauf eines Sprachbefehls (0.2.1.208): zuhören → erkennen → Befehl.

``start()`` öffnet das Mikrofon in einem eigenen Thread, ``finish()`` schließt es,
lässt die Erkennung laufen und gibt ``(Befehl, erkannter Text)`` zurück.
Mikrofon und Erkennung sind injiziert – Tests laufen ohne Audio und ohne Vosk.
"""
from __future__ import annotations

import logging
import threading
from typing import Any, Callable

from .commands import HOTLIST, TALKGROUP, VOLUME_LEVEL, Command, parse_command, vocabulary
from .numbers import is_number_word
from .recognizer import Recognizer, to_pcm16

_log = logging.getLogger("carendmr.box.voice")

DEFAULT_MAX_SECONDS = 6.0
MIN_SECONDS = 0.3

_NUMBER_KINDS = (TALKGROUP, VOLUME_LEVEL, HOTLIST)


def _needs_digit_pass(text: str, command: Command | None) -> bool:
    """Zahlenbefehl oder Zahlwort im Text (oder gar nichts verstanden) → zweiter Durchgang."""
    if command is None:
        return bool(text.strip())
    if command.kind in _NUMBER_KINDS:
        return True
    return any(is_number_word(word) for word in text.split())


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
        confirm_words: Callable[[], bool] = lambda: False,
        max_seconds: float = DEFAULT_MAX_SECONDS,
    ) -> None:
        self._record = record
        self._recognizer = recognizer
        self._favorites = favorites
        self._gain = gain
        self._confirm_words = confirm_words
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
        try:
            gain = float(self._gain())
        except Exception:
            gain = 1.0
        try:
            confirm = bool(self._confirm_words())
        except Exception:
            confirm = False
        pcm = to_pcm16(samples, gain)
        text = self._recognizer.recognize(
            pcm, vocabulary([name for name, _ in favorites], confirm=confirm))
        command = parse_command(text, favorites)
        _log.info("Sprachbefehl erkannt: %r → %s", text, command.kind if command else "–")
        if favorites and _needs_digit_pass(text, command):
            # Zweiter Durchgang ohne Favoritennamen (0.2.1.209): Namen können Ziffern
            # verdrängen („wide“ aus „World-wide“ statt „zwei“).
            text2 = self._recognizer.recognize(pcm, vocabulary([], confirm=confirm))
            command2 = parse_command(text2, favorites)
            _log.info("Zweiter Durchgang (nur Befehle/Ziffern): %r → %s", text2,
                      command2.kind if command2 else "–")
            if command2 is not None and command2.kind in _NUMBER_KINDS:
                return command2, text2
        return command, text
