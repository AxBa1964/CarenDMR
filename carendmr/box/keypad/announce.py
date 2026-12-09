"""Sprachausgabe (Ansager) der Box-Tastatur.

Der ``Announcer`` spricht Texte nacheinander, lässt sich unterbrechen (jeder neue
Tastendruck stoppt die laufende Ansage) und kann einen Quittungston plus Vibration
auslösen. Die eigentliche Stimme liegt hinter der Schnittstelle ``Voice``:

- ``FakeVoice``   – sammelt nur die Texte (Tests, kein Audio)
- ``PiperVoice``  – neuronale TTS (natürliche Stimme), gewählt für die Box
- ``EspeakVoice`` – Rückfall über ``espeak-ng``, falls Piper/Modell fehlen

So fällt die Box nie stumm aus: ohne Piper spricht sie espeak-ng, im Test die
Fake-Stimme. Audio-, Piper- und espeak-Aufrufe werden erst zur Laufzeit importiert,
damit das Modul überall (auch ohne Soundkarte) ladbar und testbar bleibt.
"""
from __future__ import annotations

import logging
import queue
import threading
from pathlib import Path
from typing import Callable, Protocol

_log = logging.getLogger("carendmr.box.keypad")


class Voice(Protocol):
    def speak(self, text: str, stop: threading.Event) -> None: ...


class FakeVoice:
    """Stimme für Tests: merkt sich die gesprochenen Texte, spielt nichts ab."""

    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, stop: threading.Event) -> None:
        self.spoken.append(text)


def _resample(samples, src_rate: int, dst_rate: int):
    """Lineares Umrechnen der Abtastrate (für kurze Ansagen/Töne ausreichend)."""
    import numpy as np

    mono = np.asarray(samples, dtype="float32").reshape(-1)
    if src_rate == dst_rate or mono.size == 0:
        return mono
    count = max(1, int(round(mono.size * dst_rate / float(src_rate))))
    old = np.linspace(0.0, 1.0, mono.size, endpoint=False, dtype="float64")
    new = np.linspace(0.0, 1.0, count, endpoint=False, dtype="float64")
    return np.interp(new, old, mono).astype("float32")


def _device_samplerate(device_index: int | None, fallback: int) -> int:
    """Native Ausgaberate des Geräts (sonst ``fallback``)."""
    try:
        import sounddevice as sd

        info = sd.query_devices(device_index if device_index is not None else None, "output")
        rate = int(round(float(info["default_samplerate"])))
        return rate if rate > 0 else fallback
    except Exception:
        return fallback


def play_audio(samples, src_rate: int, *, device_index: int | None,
               stop: threading.Event) -> None:
    """Spielt Mono-Audio ab und passt die Rate an die Soundkarte an.

    Die USB-Soundkarte der Box unterstützt oft nur 48000 Hz; Sprachmodelle liefern
    aber z. B. 22050 Hz. Darum wird vor der Ausgabe auf die Geräterate umgerechnet,
    sonst scheitert das Öffnen des Ausgangs (ALSA/PortAudio).
    """
    import sounddevice as sd

    target = _device_samplerate(device_index, src_rate)
    audio = _resample(samples, src_rate, target)
    # Größerer Ausgabepuffer (latency="high") für die Ansagen: Beim Umschalten ist
    # der Pi kurz unter Last (trennen/verbinden/Codec) – ein großer Puffer verhindert,
    # dass die Ansage dabei stottert. Betrifft nur Ansagen/Töne, nicht den Empfang.
    try:
        sd.play(audio, target, device=device_index, latency="high")
    except TypeError:
        sd.play(audio, target, device=device_index)
    try:
        while sd.get_stream().active:
            if stop.is_set():
                sd.stop()
                return
            stop.wait(0.05)
    finally:
        sd.wait()


Player = Callable[[object, int, threading.Event], None]


def default_player(device_index: int | None) -> Player:
    """Standard-Wiedergabe über ``sd.play`` (öffnet je Ansage kurz die Karte).

    Für Tests und Nutzung außerhalb der Box. In der Box wird stattdessen ein
    Player hereingereicht, der die Ansage in den EINEN Mischer-Ausgang schreibt,
    damit nicht zwei Ströme um die Soundkarte konkurrieren.
    """

    def play(samples: object, src_rate: int, stop: threading.Event) -> None:
        play_audio(samples, src_rate, device_index=device_index, stop=stop)

    return play


def _play_wav_bytes(wav_bytes: bytes, *, player: Player, stop: threading.Event) -> None:
    """Spielt WAV-Daten über ``player`` ab und bricht bei ``stop`` ab."""
    import io
    import wave

    import numpy as np

    with wave.open(io.BytesIO(wav_bytes), "rb") as wav:
        rate = wav.getframerate()
        channels = wav.getnchannels()
        frames = wav.readframes(wav.getnframes())
    audio = np.frombuffer(frames, dtype=np.int16).astype("float32") / 32768.0
    if channels > 1:
        # Nur den ersten Kanal verwenden (Ansagen sind mono).
        audio = audio.reshape(-1, channels)[:, 0]
    player(audio, rate, stop)


class EspeakVoice:
    """Rückfall-Stimme über ``espeak-ng`` (robust, etwas roboterhaft)."""

    def __init__(self, *, device_index: int | None = None, language: str = "de",
                 words_per_minute: int = 160, player: Player | None = None) -> None:
        self._device_index = device_index
        self._language = language
        self._wpm = int(words_per_minute)
        self._player = player or default_player(device_index)

    def speak(self, text: str, stop: threading.Event) -> None:
        import subprocess

        result = subprocess.run(
            ["espeak-ng", "--stdout", "-v", self._language, "-s", str(self._wpm), text],
            capture_output=True, check=True,
        )
        if not stop.is_set():
            _play_wav_bytes(result.stdout, player=self._player, stop=stop)


class PiperVoice:
    """Neuronale TTS über das ``piper``-Kommando und ein deutsches Stimmmodell.

    Erwartet Modell (``.onnx``) und daneben die Konfiguration (``.onnx.json``).
    Piper liest den Text von der Standardeingabe und schreibt WAV in eine Datei.
    """

    def __init__(self, model_path: Path, *, config_path: Path | None = None,
                 binary: str = "piper", device_index: int | None = None,
                 player: Player | None = None) -> None:
        self.model_path = Path(model_path)
        self.config_path = Path(config_path) if config_path else None
        self._binary = binary
        self._device_index = device_index
        self._player = player or default_player(device_index)

    def speak(self, text: str, stop: threading.Event) -> None:
        import subprocess
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
            command = [self._binary, "--model", str(self.model_path), "--output_file", tmp.name]
            if self.config_path is not None:
                command += ["--config", str(self.config_path)]
            subprocess.run(command, input=text.encode("utf-8"), capture_output=True, check=True)
            if stop.is_set():
                return
            wav_bytes = Path(tmp.name).read_bytes()
        _play_wav_bytes(wav_bytes, player=self._player, stop=stop)


class ResidentPiperVoice:
    """Piper mit EINMALIGEM Modell-Laden – schnell bei jeder Ansage.

    Nutzt die Python-API von ``piper`` (``PiperVoice.load`` → ``synthesize``) und
    hält das ONNX-Modell dauerhaft im Speicher. Vorher startete die Box bei JEDER
    Ansage einen neuen ``piper``-Prozess, der das 63-MB-Modell jedes Mal neu lud
    (allein ~1,5 s auf dem Pi). Resident fällt dieses Laden weg; es bleibt nur die
    eigentliche Synthese.

    ``loader`` ist einspritzbar (Tests): eine Funktion ``pfad -> Stimme`` mit einer
    Methode ``synthesize(text)``, die ``AudioChunk``-Objekte liefert (``sample_rate``
    und ``audio_float_array``). Standard ist ``piper.PiperVoice.load``.
    """

    def __init__(self, model_path: Path, *, config_path: Path | None = None,
                 player: Player | None = None, device_index: int | None = None,
                 loader: Callable[[str], object] | None = None) -> None:
        self.model_path = Path(model_path)
        # Die ``.onnx.json``-Konfiguration findet Piper selbst neben dem Modell;
        # config_path wird nur zur Schnittstellen-Gleichheit angenommen.
        self.config_path = Path(config_path) if config_path else None
        self._player = player or default_player(device_index)
        self._lock = threading.Lock()
        if loader is None:
            from piper import PiperVoice as _PiperVoice  # erst zur Laufzeit

            loader = _PiperVoice.load
        # Laden kann ~1,5 s dauern – bewusst einmalig beim Aufbau.
        self._voice = loader(str(self.model_path))

    def _synthesize(self, text: str) -> list:
        # Eine ONNX-Session ist nicht für parallele Aufrufe gedacht – serialisieren.
        with self._lock:
            return list(self._voice.synthesize(text))

    def selftest(self) -> tuple[bool, str]:
        """Einmal kurz synthetisieren, um Modell/API zu bestätigen (sonst espeak)."""
        try:
            chunks = self._synthesize("Test")
        except Exception as error:
            return False, f"{type(error).__name__}: {error}"
        if not chunks:
            return False, "keine Audiodaten"
        try:
            size = int(chunks[0].audio_int16_array.size)
        except Exception:
            size = len(getattr(chunks[0], "audio_int16_bytes", b""))
        return (size > 0, "" if size > 0 else "leeres Audio")

    def speak(self, text: str, stop: threading.Event) -> None:
        if stop.is_set():
            return
        try:
            chunks = self._synthesize(text)
        except Exception as error:
            # Nie stumm scheitern lassen, ohne Spur: ins Log, dann weiter.
            _log.warning("Piper-Synthese fehlgeschlagen: %s", error)
            return
        if stop.is_set() or not chunks:
            return
        import numpy as np

        rate = int(getattr(chunks[0], "sample_rate", 22050))
        arrays = [chunk.audio_float_array for chunk in chunks]
        audio = arrays[0] if len(arrays) == 1 else np.concatenate(arrays)
        self._player(audio, rate, stop)


class _TaggedText(str):
    """Ansage-Text mit Kennung (z. B. „hilfe"), damit man erkennt, ob sie noch läuft."""

    tag: str = ""


class Announcer:
    """Spricht Texte nacheinander; jeder neue Text unterbricht den laufenden.

    ``synchronous=True`` spricht sofort im aufrufenden Thread (für Tests). Sonst
    arbeitet ein Hintergrund-Thread die Warteschlange ab.
    """

    def __init__(self, voice: Voice, *, synchronous: bool = False,
                 tone: Callable[[], None] | None = None,
                 vibration: Callable[[], None] | None = None,
                 on_speaking: Callable[[bool], None] | None = None) -> None:
        self._voice = voice
        self._tone = tone
        self._vibration = vibration
        # Wird mit True unmittelbar vor und mit False nach jeder Ansage gerufen,
        # z. B. um den Empfang während der Ansage kurz stummzuschalten (Ducking).
        self.on_speaking = on_speaking
        self._last_text = ""
        self._synchronous = synchronous
        self._speaking = False
        self._current_tag = ""
        self._stop = threading.Event()
        if synchronous:
            self._queue = None
            self._thread = None
        else:
            self._queue: queue.Queue[str] = queue.Queue()
            self._thread = threading.Thread(target=self._run, name="CarenDMR-Ansager", daemon=True)
            self._thread.start()

    def announce(self, text: str, *, interrupt: bool = True) -> None:
        if not text:
            return
        self._last_text = text
        if self._synchronous:
            self._stop.clear()
            self._speak(text)
            return
        if interrupt:
            self._stop.set()
            self._drain()
        self._queue.put(text)

    def announce_sequence(self, texts, *, tag: str) -> None:
        """Mehrere Ansagen am Stück (z. B. die Tastenhilfe), unterbricht Laufendes.

        Jeder Teil trägt ``tag``; ``tag_active(tag)`` sagt, ob davon noch etwas
        gesprochen wird oder wartet.
        """
        parts = [t for t in texts if t]
        for index, text in enumerate(parts):
            item = _TaggedText(text)
            item.tag = tag
            if self._synchronous:
                self._last_text = text
                self._stop.clear()
                self._speak(item)
                continue
            if index == 0:
                self._stop.set()
                self._drain()
            self._last_text = text
            self._queue.put(item)

    def tag_active(self, tag: str) -> bool:
        if self._speaking and self._current_tag == tag:
            return True
        if self._queue is None:
            return False
        with self._queue.mutex:
            return any(getattr(item, "tag", "") == tag for item in self._queue.queue)

    @property
    def busy(self) -> bool:
        """True, solange gesprochen wird oder noch eine Ansage wartet."""
        if self._speaking:
            return True
        # unfinished_tasks: eingereiht und noch nicht fertig gesprochen (auch im
        # Moment zwischen Herausnehmen und Sprechbeginn).
        return self._queue is not None and self._queue.unfinished_tasks > 0

    def repeat(self) -> None:
        if self._last_text:
            self.announce(self._last_text)

    def say_blocking(self, text: str) -> None:
        """Spricht einen Text zu Ende, bevor die Methode zurückkehrt.

        Für das Herunterfahren: Die Ansage muss fertig sein, bevor der Pi
        ausgeht – sonst wird sie vom Abschalten unterbrochen.
        """
        if not text:
            return
        self._last_text = text
        self.silence()  # laufende Ansage stoppen, Warteschlange leeren
        if not self._synchronous:
            import time
            time.sleep(0.12)  # kurz, bis die abgebrochene Wiedergabe das Gerät freigibt
        stop = threading.Event()
        if self.on_speaking is not None:
            try:
                self.on_speaking(True)
            except Exception:
                pass
        try:
            self._voice.speak(text, stop)
        except Exception:
            pass
        finally:
            if self.on_speaking is not None:
                try:
                    self.on_speaking(False)
                except Exception:
                    pass

    def silence(self) -> None:
        """Stoppt eine laufende Ansage und leert die Warteschlange (ohne zu sprechen).

        Für PTT: vor dem Senden muss der Lautsprecher still sein, sonst nimmt das
        Mikrofon die Ansage mit auf.
        """
        self._stop.set()
        if not self._synchronous:
            self._drain()

    def confirm(self) -> None:
        """Kurzer Quittungston und Vibration (z. B. Favorit gespeichert)."""
        for action in (self._tone, self._vibration):
            if action is not None:
                try:
                    action()
                except Exception:
                    pass

    def _drain(self) -> None:
        try:
            while True:
                self._queue.get_nowait()
                self._queue.task_done()
        except queue.Empty:
            pass

    def _run(self) -> None:
        while True:
            text = self._queue.get()
            try:
                if text is None:
                    return
                self._stop.clear()
                self._speak(text)
            finally:
                self._queue.task_done()

    def _speak(self, text: str) -> None:
        self._current_tag = getattr(text, "tag", "")
        self._speaking = True
        try:
            self._speak_now(str(text))
        finally:
            self._speaking = False
            self._current_tag = ""

    def _speak_now(self, text: str) -> None:
        if self.on_speaking is not None:
            try:
                self.on_speaking(True)
            except Exception:
                pass
        try:
            self._voice.speak(text, self._stop)
        except Exception:
            # Eine fehlgeschlagene Ansage darf den Betrieb nie anhalten.
            pass
        finally:
            if self.on_speaking is not None:
                try:
                    self.on_speaking(False)
                except Exception:
                    pass

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._queue.put(None)
