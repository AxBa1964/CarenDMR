"""``python main.py --box-voice-test`` – Spracherkennung am Pi prüfen (0.2.1.208).

Ohne Funk: Modell laden (Zeit messen), dann je Enter 4 Sekunden aufnehmen und
anzeigen, was erkannt wurde und welcher Befehl daraus würde. Mit ``--wav`` wird
stattdessen eine Datei erkannt. Vorher den Box-Dienst stoppen
(``sudo systemctl stop carendmr-box``), sonst ist das Mikrofon belegt.
"""
from __future__ import annotations

import threading
import time
import wave
from pathlib import Path
from typing import Callable

RECORD_SECONDS = 4.0
LAST_RECORDING = Path("logs") / "voice_test_last.wav"


def save_wav_16k(path: Path, samples) -> None:
    """Float-Aufnahme (16 kHz mono) als 16-Bit-WAV speichern (zum Nachhören)."""
    import numpy as np

    data = np.clip(np.asarray(samples, dtype="float32").reshape(-1), -1.0, 1.0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16_000)
        wf.writeframes((data * 32767.0).astype("<i2").tobytes())


def read_wav_16k(path: Path):
    """WAV (16 Bit, mono oder stereo) → Float-Samples 16 kHz mono."""
    import numpy as np

    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2:
            raise ValueError("Bitte eine WAV-Datei mit 16 Bit verwenden.")
        rate, channels = wf.getframerate(), wf.getnchannels()
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype("float32")
    data = data.reshape(-1, channels)[:, 0] / 32768.0
    if rate != 16_000 and data.size:
        target = int(round(data.size * 16_000 / rate))
        data = np.interp(np.linspace(0, data.size - 1, target), np.arange(data.size),
                         data).astype("float32")
    return data


def _favorites(project_root: Path) -> list[tuple[str, str]]:
    try:
        from carendmr.box.favorites import BoxFavoritesService

        return [((c.name or "").strip(), str(c.talkgroup))
                for c in BoxFavoritesService(project_root).favorites("dmr") if (c.name or "").strip()]
    except Exception:
        return []


def run_voice_test(project_root: Path, *, wav: str | None = None,
                   reader: Callable[[], str] = input, out: Callable[[str], None] = print) -> int:
    from carendmr.box.keypad.config import load_keypad_config
    from carendmr.box.voice.recognizer import RecognizerUnavailable, VoskRecognizer, resolve_model_path
    from carendmr.box.voice.service import VoiceCommandService

    project_root = Path(project_root)
    cfg = load_keypad_config(project_root).voice
    model = resolve_model_path(project_root, cfg.model)
    out(f"Modell: {model}  (fester Wortschatz: {'ja' if cfg.grammar else 'nein'}, "
        f"Mindest-Sicherheit am Ende: {cfg.min_confidence:.2f})")
    recognizer = VoskRecognizer(model, use_grammar=cfg.grammar, min_confidence=cfg.min_confidence)
    started = time.monotonic()
    try:
        recognizer.load()
    except RecognizerUnavailable as error:
        out(str(error))
        out("Einrichtung: docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md, Abschnitt 11.")
        return 2
    out(f"Modell geladen in {time.monotonic() - started:.1f} s.")
    favorites = _favorites(project_root)

    from carendmr.box.voice.recognizer import describe_audio

    def show(service: VoiceCommandService, audio, gain: float = 1.0) -> None:
        out(describe_audio(audio, gain))
        if not wav:
            try:
                save_wav_16k(project_root / LAST_RECORDING, audio)
                out(f"Aufnahme gespeichert: {LAST_RECORDING}")
            except Exception as error:
                out(f"Aufnahme nicht gespeichert: {error}")
        t0 = time.monotonic()
        command, text = service.recognize(audio)
        took = time.monotonic() - t0
        out(f"Erkannt ({took:.2f} s): „{text}“")
        words = getattr(recognizer, "last_words", [])
        if words:
            out("Wörter: " + ", ".join(f"{w} {c:.2f}" + ("" if keep else " (verworfen)")
                                        for w, c, keep in words))
        out(f"Befehl: {command.kind} {command.value}".rstrip() if command else "Befehl: – (nicht verstanden)")

    if wav:
        service = VoiceCommandService(lambda *_: None, recognizer, favorites=lambda: favorites)
        show(service, read_wav_16k(Path(wav)))
        return 0

    from carendmr.box.operation import BoxOperation

    operation = BoxOperation(project_root, say=lambda *_: None)
    service = VoiceCommandService(operation.record_microphone, recognizer,
                                  favorites=lambda: favorites,
                                  gain=lambda: operation.microphone_gain)
    try:
        while True:
            line = reader(f"Enter = {RECORD_SECONDS:.0f} s sprechen, q = Ende: ").strip().lower()
            if line == "q":
                return 0
            out("Jetzt sprechen …")
            audio = operation.record_microphone(threading.Event(), RECORD_SECONDS)
            show(service, audio, operation.microphone_gain)
    except (EOFError, KeyboardInterrupt):
        return 0
    finally:
        try:
            operation.close()
        except Exception:
            pass
