"""Spracherkennung der Box (0.2.1.208): Vosk, offline, mit festem Wortschatz.

Vosk und das Sprachmodell sind optional: Fehlen sie, meldet ``load_recognizer``
einen Klartext-Grund, und die Box läuft ohne Spracherkennung weiter.

Modell (nicht im Repository, bei der Einrichtung geladen):
``vosk-model-small-de-0.15`` (45 MB, Apache 2.0) von alphacephei.com/vosk/models,
ausgepackt nach ``voices/vosk-model-small-de-0.15`` im Projektordner.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Protocol

SAMPLE_RATE = 16_000
# Wörter am Ende mit geringerer Sicherheit werden verworfen (0.2.1.209): Am Pi
# wurde aus „… neun neun neun null“ zweimal „… null eins“ (Geräusch nach dem Sprechen).
# Nicht zu streng: ein richtiges „sieben“ hatte im Test nur 0,59–0,67.
DEFAULT_MIN_CONFIDENCE = 0.45
DEFAULT_MODEL_DIR = "voices/vosk-model-small-de-0.15"
MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-de-0.15.zip"

_log = logging.getLogger("carendmr.box.voice")


class RecognizerUnavailable(RuntimeError):
    """Spracherkennung nicht nutzbar (Klartext-Grund für die Ansage)."""


class Recognizer(Protocol):
    def recognize(self, pcm16: bytes, vocabulary: list[str] | None = None) -> str: ...


def resolve_model_path(project_root: Path, configured: str = "") -> Path:
    path = Path(configured) if configured else Path(project_root) / DEFAULT_MODEL_DIR
    if not path.is_absolute():
        path = Path(project_root) / path
    return path


def check_model_dir(path: Path) -> None:
    """Prüft grob, ob ``path`` ein ausgepacktes Vosk-Modell ist."""
    if not path.is_dir():
        raise RecognizerUnavailable(
            "Spracherkennung ist nicht eingerichtet. Das Sprachmodell fehlt.")
    if not (path / "am").is_dir() or not (path / "conf").is_dir():
        raise RecognizerUnavailable(
            "Spracherkennung ist nicht eingerichtet. Das Sprachmodell ist unvollständig.")


class VoskRecognizer:
    """Erkennt kurze Befehle. Das Modell wird einmal geladen und wiederverwendet.

    ``use_grammar``: Mit True kennt die Erkennung nur die übergebenen Wörter
    (Befehle, Zahlwörter, Favoritennamen) – deutlich treffsicherer für Befehle.
    Wörter, die das Modell nicht kennt, überspringt Vosk mit einer Warnung.
    """

    def __init__(self, model_path: Path, *, use_grammar: bool = True,
                 vosk_module: Any | None = None,
                 min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> None:
        self._path = Path(model_path)
        self._min_confidence = float(min_confidence)
        # Wörter des letzten Laufs mit Sicherheit (für --box-voice-test):
        # (Wort, Sicherheit 0…1, behalten?)
        self.last_words: list[tuple[str, float, bool]] = []
        self._use_grammar = bool(use_grammar)
        self._vosk = vosk_module
        self._model: Any | None = None
        self._lock = threading.Lock()

    def _module(self) -> Any:
        if self._vosk is None:
            try:
                import vosk  # type: ignore[import-not-found]
            except ImportError as error:
                raise RecognizerUnavailable(
                    "Spracherkennung ist nicht eingerichtet. Das Paket vosk fehlt.") from error
            try:
                vosk.SetLogLevel(-2)   # auch Warnungen (unbekannte Wörter) unterdrücken
            except Exception:
                pass
            self._vosk = vosk
        return self._vosk

    def load(self) -> None:
        """Modell laden (dauert auf dem Pi einige Sekunden; im Hintergrund aufrufen)."""
        with self._lock:
            if self._model is not None:
                return
            check_model_dir(self._path)
            vosk = self._module()
            try:
                self._model = vosk.Model(str(self._path))
            except Exception as error:
                raise RecognizerUnavailable(
                    f"Das Sprachmodell konnte nicht geladen werden: {error}") from error

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def recognize(self, pcm16: bytes, vocabulary: list[str] | None = None) -> str:
        self.load()
        vosk = self._module()
        if self._use_grammar and vocabulary:
            grammar = json.dumps(list(vocabulary) + ["[unk]"], ensure_ascii=False)
            rec = vosk.KaldiRecognizer(self._model, SAMPLE_RATE, grammar)
        else:
            rec = vosk.KaldiRecognizer(self._model, SAMPLE_RATE)
        try:
            rec.SetWords(True)           # Sicherheit je Wort
        except Exception:
            pass
        step = SAMPLE_RATE * 2 // 5          # 0,2 s je Häppchen
        for start in range(0, len(pcm16), step):
            rec.AcceptWaveform(pcm16[start:start + step])
        try:
            result = json.loads(rec.FinalResult() or "{}")
        except json.JSONDecodeError:
            self.last_words = []
            return ""
        words = result.get("result")
        if isinstance(words, list) and words:
            return self._filter_words(words)
        self.last_words = []
        text = str(result.get("text", "")).replace("[unk]", " ")
        return " ".join(text.split())

    def _filter_words(self, words: list) -> str:
        """Unsichere Wörter **am Ende** verwerfen; der Rest bleibt, wie erkannt."""
        items = [(str(w.get("word", "")), float(w.get("conf", 1.0))) for w in words
                 if str(w.get("word", "")) and str(w.get("word", "")) != "[unk]"]
        keep = len(items)
        while keep > 0 and items[keep - 1][1] < self._min_confidence:
            keep -= 1
        self.last_words = [(word, conf, index < keep) for index, (word, conf) in enumerate(items)]
        return " ".join(word for word, _ in items[:keep])


LEAD_SILENCE = 0.3     # s Stille vor der Aufnahme
TAIL_SILENCE = 0.6     # s Stille danach (sonst geht das letzte Wort verloren)
TAIL_KEEP = 0.25       # s nach dem letzten lauten Stück behalten
FRAME = 320            # 20 ms


def trim_tail(data: Any, *, rel_threshold: float = 0.12, keep_seconds: float = TAIL_KEEP) -> Any:
    """Leises Ende (Rauschen, Atmen) hinter dem letzten lauten 20-ms-Stück abschneiden."""
    import numpy as np

    data = np.asarray(data, dtype="float32").reshape(-1)
    frames = data.size // FRAME
    if frames < 3:
        return data
    rms = np.sqrt(np.mean(np.square(data[:frames * FRAME].reshape(frames, FRAME)), axis=1))
    threshold = float(rms.max()) * rel_threshold
    loud = np.nonzero(rms >= threshold)[0]
    if loud.size == 0:
        return data
    end = min(data.size, (int(loud[-1]) + 1) * FRAME + int(keep_seconds * SAMPLE_RATE))
    return data[:end]


def to_pcm16(samples: Any, gain: float = 1.0, *, target_peak: float = 0.7,
             pad: bool = True) -> bytes:
    """Float-Aufnahme (16 kHz mono, −1…1) → 16-Bit-PCM für Vosk.

    - Das INMP441 ist leise: Nach dem Mikrofon-Gain wird auf ``target_peak``
      angehoben (nur verstärken, höchstens 30-fach).
    - Leises Ende abschneiden und mit echter Stille auffüllen (0.2.1.209): Ohne
      Stille danach ging im Test das letzte Wort verloren („… neun neun neun“
      statt „… null“), und Geräusche nach dem Sprechen wurden zu Wörtern.
    """
    import numpy as np

    data = np.asarray(samples, dtype="float32").reshape(-1) * float(gain)
    if data.size == 0:
        return b""
    peak = float(np.max(np.abs(data)))
    if peak > 1e-4:
        data = data * min(30.0, max(1.0, target_peak / peak))
    data = np.clip(data, -1.0, 1.0)
    if pad:
        data = np.concatenate([np.zeros(int(LEAD_SILENCE * SAMPLE_RATE), dtype="float32"),
                               trim_tail(data),
                               np.zeros(int(TAIL_SILENCE * SAMPLE_RATE), dtype="float32")])
    return (data * 32767.0).astype("<i2").tobytes()
