"""Sprachassistent von DigiFunk: Zuhören (Sprechtaste und Weckwort), Qt-frei.

Läuft in eigenen Threads und meldet Ergebnisse über ``take_events()``; die
Oberfläche fragt regelmäßig ab und führt Befehle im GUI-Thread aus.

- **Sprechtaste** (Aktion „Sprachbefehl“): Aufnahme bis zur Sprechpause
  (höchstens ``COMMAND_SECONDS``), dann Erkennung mit festem Wortschatz.
- **Weckwort** (Einstellung): Vosk hört frei mit und sucht „Hey Digi“ („heidi“).
  Folgt der Befehl im selben Satz, wird er gleich ausgeführt; sonst „Ich höre …“
  und der Befehl wird wie bei der Sprechtaste aufgenommen.
- **Nie beim Senden** (``busy``): Das Mikrofon wird dann geschlossen.
- **Während eines Empfangs** (0.2.1.239, wie im Auto): mit Echo-Unterdrückung
  (``echo.py``) hört das Weckwort weiter zu; spricht man, wird der Empfang abgesenkt
  (``rx_output.duck``). Ohne Echo-Unterdrückung pausiert das Weckwort beim Empfang;
  die Sprechtaste geht immer (sie senkt beim Aufnehmen ab).
- **Kurzer Ton** vor dem Aufnehmen eines Befehls (``beep``, „Ich höre …“).

Mikrofon (``stream``) und Erkennung (``engine``) sind einspritzbar: Tests laufen
ohne Audio und ohne Vosk.
"""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from carendmr.box.voice.commands import Command
from carendmr.box.voice.recognizer import (SAMPLE_RATE, RecognizerUnavailable, VoskRecognizer,
                                           resolve_model_path, to_pcm16)
from carendmr.digifunk import voice

_log = logging.getLogger("carendmr.digifunk.voice")

COMMAND_SECONDS = 5.0       # Sprechtaste / nach „Ich höre …“: höchstens so lange
START_TIMEOUT = 3.0         # so lange auf den Anfang des Befehls warten
END_SILENCE = 0.8           # Sprechpause = Ende des Befehls
SPEECH_RMS = 0.02           # Pegel (nach Mikrofon-Verstärkung), ab dem „gesprochen“ zählt
WAKE_STREAM_SECONDS = 60.0  # Mikrofon für das Weckwort je Durchgang so lange offen
WAKE_BUFFER_SECONDS = 8.0   # Audio des laufenden Satzes für die Befehlserkennung
IDLE_POLL = 0.2
DUCK_HOLD = 1.5             # so lange nach der letzten eigenen Sprache abgesenkt bleiben
DUCK_MIN_RMS = 0.02         # eigene Sprache (nach Echo-Unterdrückung) ab diesem Pegel …
DUCK_FLOOR_FACTOR = 3.0     # … und deutlich über dem Grundrauschen

# Ergebnis der Befehlserkennung
COMMAND = "command"
WAKE_ONLY = "wake_only"
NOTHING = "nothing"

# stream(stop, max_seconds, on_block) – wie ``AudioControls.stream_microphone``
StreamFunc = Callable[[threading.Event, float, Callable[[Any], None]], None]


@dataclass(frozen=True)
class VoiceEvent:
    kind: str                       # "listening", "command", "quiet" (nichts, still), "error"
    command: Command | None = None
    text: str = ""


class SilenceDetector:
    """Ende eines gesprochenen Befehls: erst Sprache, dann ``END_SILENCE`` Ruhe."""

    def __init__(self, *, threshold: float = SPEECH_RMS, end_silence: float = END_SILENCE,
                 start_timeout: float = START_TIMEOUT, max_seconds: float = COMMAND_SECONDS) -> None:
        self.threshold = threshold
        self.end_silence = end_silence
        self.start_timeout = start_timeout
        self.max_seconds = max_seconds
        self.elapsed = 0.0
        self.quiet = 0.0
        self.heard = False

    def feed(self, block) -> bool:
        """Block (Float) verarbeiten; True = Aufnahme beenden."""
        import numpy as np

        data = np.asarray(block, dtype="float32").reshape(-1)
        seconds = data.size / SAMPLE_RATE
        self.elapsed += seconds
        rms = float(np.sqrt(np.mean(np.square(data)))) if data.size else 0.0
        if rms >= self.threshold:
            self.heard = True
            self.quiet = 0.0
        else:
            self.quiet += seconds
        if self.elapsed >= self.max_seconds:
            return True
        if not self.heard:
            return self.elapsed >= self.start_timeout
        return self.quiet >= self.end_silence


class DigiFunkRecognizer(VoskRecognizer):
    """Vosk-Erkennung der Box (ein Modell für beides) plus freies Mithören."""

    def free_stream(self):
        """Erkenner ohne festen Wortschatz, mit Sicherheit je Wort."""
        self.load()
        rec = self._module().KaldiRecognizer(self._model, SAMPLE_RATE)
        try:
            rec.SetWords(True)
        except Exception:
            pass
        return rec


def result_words(raw: str) -> list[tuple[str, float]]:
    try:
        result = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return []
    words = result.get("result")
    if isinstance(words, list) and words:
        return [(str(w.get("word", "")), float(w.get("conf", 1.0))) for w in words]
    return [(w, 1.0) for w in str(result.get("text", "")).split()]


class VoiceAssistant:
    """Sprechtaste und Weckwort; Ergebnisse über ``take_events()``."""

    def __init__(self, stream: StreamFunc, engine, *, settings: Callable[[], Any],
                 busy: Callable[[], bool] = lambda: False,
                 favorites: Callable[[], list[tuple[str, str]]] = lambda: [],
                 receiving: Callable[[], bool] = lambda: False,
                 echo=None, beep: Callable[[], None] | None = None,
                 duck: Callable[[float], None] | None = None) -> None:
        self._stream = stream
        self._receiving = receiving
        self._echo = echo
        self._beep = beep
        if duck is None:
            from carendmr.digifunk.rx_output import duck
        self._duck = duck
        self._noise_floor = 0.01
        self.ducked = 0                          # Zähler (Sprachtest/Tests)
        self._engine = engine
        self._settings = settings
        self._busy = busy
        self._favorites = favorites
        self._events: queue.Queue[VoiceEvent] = queue.Queue()
        self._lock = threading.Lock()
        self._closed = threading.Event()
        self._paused = threading.Event()
        self._working = threading.Event()        # Sprechtaste/Befehl läuft
        self._mic_stop: threading.Event | None = None
        self._mic_free = threading.Event()       # Weckwort-Mikrofon geschlossen
        self._mic_free.set()
        self._wake_thread: threading.Thread | None = None
        self._loaded = False
        self.error = ""
        # Für den Sprachtest (--digifunk-sprachtest) und das Protokoll:
        self.on_sentence: Callable[[list[tuple[str, float]], bool, float], None] | None = None
        self.level_peak = 0.0                    # höchster Pegel seit dem letzten Abholen
        self._blocked_logged: bool | None = None

    # ------------------------------------------------------------- Zustand
    @property
    def enabled(self) -> bool:
        return bool(getattr(self._settings(), "voice_enabled", False))

    @property
    def wake_enabled(self) -> bool:
        s = self._settings()
        return bool(getattr(s, "voice_enabled", False) and getattr(s, "voice_wake_word", False))

    @property
    def ready(self) -> bool:
        return self._loaded

    @property
    def echo_available(self) -> bool:
        return self._echo is not None

    @property
    def echo_enabled(self) -> bool:
        """Beim Empfang zuhören (Einstellung) und Echo-Unterdrückung vorhanden."""
        return self._echo is not None and bool(getattr(self._settings(), "voice_echo", True))

    def _is_receiving(self) -> bool:
        try:
            return bool(self._receiving())
        except Exception:
            return False

    def _wake_paused(self) -> bool:
        """Weckwort aus: gesperrt, oder Empfang ohne Echo-Unterdrückung."""
        return self._blocked() or (self._is_receiving() and not self.echo_enabled)

    def _clean(self, data):
        """Mikrofon-Block durch die Echo-Unterdrückung (wenn eingeschaltet)."""
        if self.echo_enabled:
            try:
                return self._echo.process(data)
            except Exception as error:
                _log.warning("Echo-Unterdrückung abgeschaltet: %s", error)
                self._echo = None
        return data

    def _own_speech(self, data) -> bool:
        """Eigene Sprache beim Empfang? Dann absenken. Pegel nach Echo-Unterdrückung."""
        import numpy as np

        if data.size == 0:
            return False
        rms = float(np.sqrt(np.mean(np.square(data))))
        speech = rms >= max(DUCK_MIN_RMS, self._noise_floor * DUCK_FLOOR_FACTOR)
        if not speech:                            # Grundrauschen langsam nachführen
            self._noise_floor += (rms - self._noise_floor) * 0.02
        return speech
    def _blocked(self) -> bool:
        try:
            busy = bool(self._busy())
        except Exception:
            busy = True
        return busy or self._paused.is_set() or self._closed.is_set()

    def take_events(self) -> list[VoiceEvent]:
        events = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except queue.Empty:
                return events

    def _emit(self, kind: str, command: Command | None = None, text: str = "") -> None:
        self._events.put(VoiceEvent(kind, command, text))

    # ---------------------------------------------------------- Steuerung
    def apply_settings(self) -> None:
        """Weckwort-Thread starten, wenn eingeschaltet (er beendet sich selbst bei aus)."""
        if not self.enabled or self._closed.is_set():
            self._stop_mic()
            return
        with self._lock:
            if self._wake_thread is None or not self._wake_thread.is_alive():
                self._wake_thread = threading.Thread(target=self._run, daemon=True,
                                                     name="digifunk-voice")
                self._wake_thread.start()

    def pause(self) -> None:
        """Sofort aufhören zuzuhören (PTT gedrückt)."""
        self._paused.set()
        self._stop_mic()

    def resume(self) -> None:
        self._paused.clear()

    def close(self) -> None:
        self._closed.set()
        self._stop_mic()

    def _stop_mic(self) -> None:
        stop = self._mic_stop
        if stop is not None:
            stop.set()

    def push_to_talk(self) -> bool:
        """Sprechtaste: einen Befehl aufnehmen. False, wenn gerade nicht möglich."""
        if not self.enabled or self._blocked() or self._working.is_set():
            return False
        self._working.set()
        self._stop_mic()                          # Weckwort-Mikrofon freigeben

        def work() -> None:
            try:
                self._load()
                self._mic_free.wait(timeout=2.0)  # ein Gerät nur einmal öffnen
                self._emit("listening")
                self._listen_command()
            except Exception as error:
                self._report(error)
            finally:
                self._working.clear()

        threading.Thread(target=work, daemon=True, name="digifunk-voice-key").start()
        return True

    # ----------------------------------------------------------- Abläufe
    def _load(self) -> None:
        if not self._loaded:
            self._engine.load()
            self._loaded = True
            self.error = ""

    def _report(self, error: Exception) -> None:
        self.error = str(error)
        _log.warning("Sprachassistent: %s", error)
        self._emit("error", text=str(error))

    def _record(self, detector: SilenceDetector):
        """Aufnahme bis der Detektor endet oder Empfang/Senden beginnt."""
        import numpy as np

        blocks: list = []
        raw: list = []
        stop = threading.Event()
        self._mic_stop = stop

        if self._echo is not None:
            self._echo_reset()

        def on_block(block) -> None:
            if self._is_receiving():
                self._duck(0.6)                   # beim Aufnehmen Empfang leise (0.2.1.239)
                raw.append(np.asarray(block, dtype="float32").reshape(-1))
                block = self._clean(block)
            blocks.append(block)
            if detector.feed(block) or self._blocked():
                stop.set()

        try:
            self._stream(stop, detector.max_seconds + 0.5, on_block)
        finally:
            if self._mic_stop is stop:
                self._mic_stop = None
        if not blocks or not detector.heard or self._blocked():
            return None
        audio = [np.concatenate([np.asarray(b, dtype="float32").reshape(-1) for b in blocks])]
        if raw:
            audio.append(np.concatenate(raw))     # beim Empfang auch das Mikrofon roh
        return audio

    def _listen_command(self, *, quiet: bool = False) -> None:
        """Befehl aufnehmen und erkennen. ``quiet`` (nach dem Weckwort): Nichts
        Verstandenes meldet „quiet“ statt „Nicht verstanden“ (keine Störmeldung bei
        Fehlauslösung, 0.2.1.237)."""
        if self._beep is not None:
            try:
                self._beep()                      # kurzer Ton: jetzt sprechen (0.2.1.239)
            except Exception as error:
                _log.warning("Ton nicht gespielt: %s", error)
        audio = self._record(SilenceDetector())
        if audio is None:
            self._emit("quiet" if quiet else "command", None, "")
            return
        if self._recognize_command(*audio) != COMMAND:
            self._emit("quiet" if quiet else "command", None, "")

    def _recognize_command(self, *audios, need_digi: bool = False,
                           receiving: bool = False) -> str:
        """Befehl mit festem Wortschatz erkennen; ein erkannter Befehl wird gemeldet.

        ``audios``: der Satz, beim Empfang zuerst nach der Echo-Unterdrückung, dann roh –
        der erste mit gültigem Befehl gilt (Probe 06.12.: beim Gleichzeitig-Sprechen ist
        mal das eine, mal das andere besser).
        ``need_digi``: Satz kam nur über „eigene Stimme beim Empfang“ (ohne erkennbares
        Weckwort) – dann muss die Befehlserkennung „hey digi“ hören, sonst wird verworfen.
        ``receiving``: Beim Empfang genügt „hey digi“ für „Ich höre …“ (der Rest des Satzes
        ging oft im Funk unter); den Befehl spricht man dann nach dem Ton bei leisem Empfang.
        Rückgabe: ``COMMAND`` (gemeldet), ``WAKE_ONLY`` (nur „Hey Digi“) oder ``NOTHING``.
        """
        favorites = self._safe_favorites()
        vocabulary = voice.vocabulary([name for name, _ in favorites])
        texts = []
        for audio in audios:
            if texts and not texts[0].strip():
                break    # bereinigt nichts gehört: Rohes wäre nur Funk-Rest (Probe 06.12.)
            text = self._engine.recognize(to_pcm16(audio), vocabulary)
            command = voice.parse(text, favorites)
            _log.info("Sprachbefehl: %r → %s", text, command.kind if command else "–")
            texts.append(text)
            if need_digi and not voice.has_wake_phrase(text):
                continue
            if command is not None:
                self._emit("command", command, text)
                return COMMAND
        if receiving and any(voice.has_wake_phrase(text) for text in texts):
            return WAKE_ONLY
        if need_digi:
            return NOTHING
        # „Hey Digi“ allein nur, wenn auch der feste Wortschatz „digi“ hört (0.2.1.238):
        # sonst würde jedes Geräusch wie „a d“ ein „Ich höre …“ auslösen.
        return WAKE_ONLY if any(voice.only_wake_word(text) for text in texts) else NOTHING

    def _safe_favorites(self) -> list[tuple[str, str]]:
        try:
            return list(self._favorites())
        except Exception:
            return []

    def _run(self) -> None:
        """Weckwort-Schleife: läuft, solange der Assistent eingeschaltet ist."""
        try:
            self._load()
        except Exception as error:
            self._report(error)
            return
        _log.info("Sprachassistent bereit (Weckwort %s)", "ein" if self.wake_enabled else "aus")
        while not self._closed.is_set() and self.enabled:
            blocked = self._blocked()
            if blocked != self._blocked_logged:
                self._blocked_logged = blocked
                _log.info("Weckwort: %s", "pausiert (Empfang, Senden, Quittung oder Mikrofon-Test)"
                          if blocked else "hört zu")
            if not self.wake_enabled or self._wake_paused() or self._working.is_set():
                time.sleep(IDLE_POLL)
                continue
            try:
                found = self._wait_for_wake_word()
            except Exception as error:
                self._report(error)
                time.sleep(5.0)                   # Mikrofon weg o. ä.: nicht im Kreis drehen
                continue
            if found is None:
                continue
            audios, need_digi, receiving = found
            self._working.set()
            try:
                # Weckwort-Kandidat: erst ein Befehl (oder „Hey Digi“ allein) bestätigt ihn.
                result = self._recognize_command(*audios, need_digi=need_digi,
                                                 receiving=receiving)
                if result == WAKE_ONLY:
                    self._emit("listening")
                    self._listen_command(quiet=True)
                elif result == NOTHING:
                    _log.info("Weckwort-Kandidat ohne Befehl verworfen")
            except Exception as error:
                self._report(error)
            finally:
                self._working.clear()

    def _echo_reset(self) -> None:
        reset = getattr(self._echo, "reset_reference", None)
        if callable(reset):
            reset()

    def _wait_for_wake_word(self):
        """Mikrofon offen halten, bis das Weckwort fällt.

        Rückgabe: ``(Audios des Satzes, need_digi, receiving)`` oder None. Audios: bereinigt,
        beim Empfang dazu roh. ``need_digi``: Der Satz fiel nur durch eigene Sprache beim
        Empfang auf (Weckwort selbst nicht erkannt). ``receiving``: eigene Sprache beim Empfang.
        """
        import numpy as np

        rec = self._engine.free_stream()
        blocks: queue.Queue = queue.Queue()
        stop = threading.Event()
        self._mic_stop = stop
        failure: list[Exception] = []

        def run_stream() -> None:
            try:
                self._stream(stop, WAKE_STREAM_SECONDS, blocks.put)
            except Exception as error:
                failure.append(error)
            finally:
                stop.set()
                self._mic_free.set()

        thread = threading.Thread(target=run_stream, daemon=True, name="digifunk-voice-mic")
        self._mic_free.clear()
        if self._echo is not None:
            self._echo_reset()                    # Bezug ab jetzt im Gleichschritt
        thread.start()
        sentence: list = []
        raw_sentence: list = []
        kept = 0
        own_speech = False
        limit = int(WAKE_BUFFER_SECONDS * SAMPLE_RATE)
        try:
            while True:
                if self._wake_paused() or self._working.is_set() or not self.wake_enabled:
                    stop.set()
                try:
                    block = blocks.get(timeout=IDLE_POLL)
                except queue.Empty:
                    if stop.is_set() and not thread.is_alive():
                        break
                    continue
                data = np.asarray(block, dtype="float32").reshape(-1)
                receiving = self._is_receiving()
                if receiving:
                    raw_sentence.append(data)
                data = np.asarray(self._clean(data), dtype="float32").reshape(-1)
                if receiving and self._own_speech(data):
                    if not own_speech:
                        _log.info("Absenken: eigene Sprache beim Empfang")
                        self.ducked += 1
                    own_speech = True
                    self._duck(DUCK_HOLD)
                if data.size:
                    self.level_peak = max(self.level_peak, float(np.max(np.abs(data))))
                sentence.append(data)
                kept += data.size
                while kept - sentence[0].size >= limit:
                    kept -= sentence.pop(0).size
                while sum(b.size for b in raw_sentence) > limit + data.size:
                    raw_sentence.pop(0)
                pcm = (np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
                if rec.AcceptWaveform(pcm):
                    words = result_words(rec.Result())
                    candidate = voice.wake_candidate(words)
                    wake = candidate or (own_speech and bool(words))
                    if words:
                        # Nur DEBUG: Gespräche im Raum gehören nicht ins Protokoll.
                        _log.debug("Gehört: %s (Weckwort: %s)", " ".join(w for w, _ in words),
                                  "ja" if wake else "nein")
                    if self.on_sentence is not None:
                        peak = max((float(np.max(np.abs(b))) for b in sentence if b.size), default=0.0)
                        self.on_sentence(words, wake, peak)
                    if wake:
                        _log.info("Weckwort-Kandidat gehört%s", "" if candidate else " (beim Empfang)")
                        stop.set()
                        audios = [np.concatenate(sentence)]
                        if raw_sentence:
                            audios.append(np.concatenate(raw_sentence))
                        return audios, not candidate, own_speech
                    sentence, raw_sentence, kept = [], [], 0
                    own_speech = False
        finally:
            stop.set()
            thread.join(timeout=2.0)
            if self._mic_stop is stop:
                self._mic_stop = None
        if failure:
            raise failure[0]
        return None


BEEP_SECONDS = 0.12
BEEP_HZ = 880.0
BEEP_LEVEL = 0.5


class SpeechFeedback:
    """Quittung per Sprache (Piper, sonst espeak-ng) auf dem gewählten Lautsprecher.

    Spricht in einem eigenen Thread; ``speaking`` hält das Weckwort solange an,
    damit der Assistent sich nicht selbst hört.
    """

    PIPER_MODEL = "voices/de_DE-thorsten-medium.onnx"

    def __init__(self, project_root: Path, speaker_index: Callable[[], int | None],
                 *, factory: Callable[[str, int | None], Any] | None = None) -> None:
        self._root = Path(project_root)
        self._speaker_index = speaker_index
        self._factory = factory or self._build
        self._voices: dict[str, Any] = {}
        self._speaking = threading.Event()
        self._lock = threading.Lock()

    @property
    def speaking(self) -> bool:
        return self._speaking.is_set()

    def _build(self, language: str, device_index: int | None):
        from carendmr.box.keypad.config import TtsConfig
        from carendmr.box.keypad.runner import build_voice

        model = self._root / self.PIPER_MODEL
        if language == "de" and model.is_file():
            config = TtsConfig(engine="piper", piper_model=str(model),
                               piper_config=str(model) + ".json")
        else:
            config = TtsConfig(engine="espeak", espeak_language=language)
        return build_voice(config, device_index=device_index, say=lambda text: _log.info("%s", text),
                           player=self.play)

    def play(self, samples, src_rate: int, stop: threading.Event) -> None:
        """Ansage abspielen: in den offenen Empfangs-Ausgang (Verbindung steht),
        sonst direkt auf den Lautsprecher (0.2.1.238). Kehrt nach dem Abspielen zurück."""
        from carendmr.digifunk.rx_output import active_output

        output = active_output()
        if output is None:
            from carendmr.box.keypad.announce import play_audio

            play_audio(samples, src_rate, device_index=self._speaker_index(), stop=stop)
            return
        from carendmr.digifunk.rx_output import duck

        seconds = output.announce(samples, src_rate)
        duck(seconds + 0.3)                       # Empfang leiser, solange gesprochen wird
        end = time.monotonic() + seconds + 0.2
        while time.monotonic() < end and not stop.is_set():
            time.sleep(0.05)

    def beep(self) -> None:
        """Kurzer Ton „Ich höre …“ (0,12 s, 880 Hz); kehrt nach dem Abspielen zurück."""
        import numpy as np

        rate = 16_000
        t = np.arange(int(rate * BEEP_SECONDS)) / rate
        fade = np.minimum(1.0, np.minimum(t, BEEP_SECONDS - t) / 0.01)
        tone = (BEEP_LEVEL * np.sin(2 * np.pi * BEEP_HZ * t) * fade).astype("float32")
        self.play(tone, rate, threading.Event())

    def say(self, text: str, language: str = "de") -> None:
        if not text:
            return
        self._speaking.set()

        def work() -> None:
            try:
                with self._lock:
                    speaker = self._voices.get(language)
                    if speaker is None:
                        speaker = self._voices[language] = self._factory(language, self._speaker_index())
                    speaker.speak(voice.spoken(text), threading.Event())
            except Exception as error:
                _log.warning("Quittung nicht gesprochen: %s", error)
            finally:
                self._speaking.clear()

        threading.Thread(target=work, daemon=True, name="digifunk-voice-say").start()


def build_assistant(project_root: Path, audio_controls, *, settings: Callable[[], Any],
                    busy: Callable[[], bool], favorites,
                    receiving: Callable[[], bool] = lambda: False,
                    beep: Callable[[], None] | None = None) -> VoiceAssistant | None:
    """Assistent für DigiFunk bauen; None ohne Audio (z. B. ohne Funkkern).

    Mit ``livekit`` bekommt er die Echo-Unterdrückung; der Empfangs-Ausgang liefert
    ihr den abgespielten Ton als Bezug.
    """
    if audio_controls is None:
        return None
    from carendmr.digifunk import echo as echo_module
    from carendmr.digifunk.rx_output import set_reference_sink

    engine = DigiFunkRecognizer(resolve_model_path(Path(project_root)))
    canceller = echo_module.create()
    if canceller is not None:
        set_reference_sink(canceller.push_reference)
        _log.info("Echo-Unterdrückung bereit (Weckwort auch beim Empfang)")
    else:
        _log.info("Echo-Unterdrückung nicht verfügbar (Paket livekit fehlt) – "
                  "Weckwort pausiert beim Empfang")
    return VoiceAssistant(audio_controls.stream_microphone, engine, settings=settings,
                          busy=busy, favorites=favorites, receiving=receiving,
                          echo=canceller, beep=beep)


__all__ = ["VoiceAssistant", "VoiceEvent", "SpeechFeedback", "SilenceDetector", "DigiFunkRecognizer",
           "RecognizerUnavailable", "build_assistant", "result_words"]
