"""Ansagen schaltbar und Verbindungstöne des DigiFunkPortable (0.2.1.400).

Das Handgerät ist für Sehende: Sprachansagen sind standardmäßig AUS (Wunsch Axel
20.12.2026) und lassen sich im Menü einschalten („Ansagen: Ein/Aus“, gespeichert in
``config/portable.local.json`` unter ``announcements``). Stattdessen kurze Töne:

- heller Doppelpiep, sobald die Verbindung zum Server steht (erstes Verbinden und
  nach einem Abriss wieder verbunden),
- tiefer Ton, wenn sie abreißt (Funkzustand ERROR, wie der Box-Verbindungswächter).

Ein gewollter Talkgroup-Wechsel löst keinen Ton aus. Die Box (``carendmr/box``) bleibt
unverändert: Die Stimme kommt über ``BoxHardware.voice``, die Töne über ``on_started``.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Callable

from .config import CONFIG_FILE

_log = logging.getLogger("carendmr.portable")

CHECK_INTERVAL = 1.0            # Sekunden zwischen zwei Blicken auf die Verbindung
TONE_RATE = 48000


class AnnounceSetting:
    """Ansagen ein/aus – liest beim Start, speichert beim Umschalten."""

    def __init__(self, project_root: Path, enabled: bool = False) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        self._enabled = bool(enabled)
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = bool(enabled)
            self._save()
        _log.info("Ansagen: %s", "ein" if self._enabled else "aus")

    def toggle(self) -> bool:
        self.set(not self._enabled)
        return self._enabled

    def _save(self) -> None:
        """Nur den Schlüssel ``announcements`` ändern, alle übrigen Einträge behalten."""
        data: dict = {}
        try:
            if self._path.is_file():
                loaded = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
        except (OSError, ValueError) as error:
            _log.warning("%s nicht lesbar (%s) – lege neu an", self._path.name, error)
        data["announcements"] = self._enabled
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(self._path)
        except OSError as error:
            _log.warning("Ansagen-Einstellung nicht gespeichert: %s", error)


class SwitchableVoice:
    """Stimme, die nur spricht, wenn die Ansagen eingeschaltet sind.

    Die echte Stimme (Piper/espeak) wird erst beim ersten Sprechen gebaut – bei
    ausgeschalteten Ansagen lädt der Zero 2 W also gar kein Sprachmodell."""

    def __init__(self, setting: AnnounceSetting, build: Callable[[], object]) -> None:
        self._setting = setting
        self._build = build
        self._voice = None
        self._lock = threading.Lock()

    def speak(self, text: str, stop: threading.Event) -> None:
        if not self._setting.enabled:
            _log.info("Ansage (aus): %s", text)
            return
        with self._lock:
            if self._voice is None:
                self._voice = self._build()
        self._voice.speak(text, stop)


def make_voice_factory(setting: AnnounceSetting):
    """``BoxHardware.voice``: ``factory(tts_config, player, say) -> Voice``."""

    def factory(tts_config, player, say):
        def build():
            from carendmr.box.keypad.runner import build_voice

            return build_voice(tts_config, device_index=None, say=say, player=player)
        return SwitchableVoice(setting, build)
    return factory


def connected_tone():
    """Heller Doppelpiep (zweimal 1320 Hz)."""
    import numpy as np

    from carendmr.box.selftest import make_tone

    beep = make_tone(1320, 0.07, sample_rate=TONE_RATE, amplitude=0.4)
    gap = np.zeros(int(TONE_RATE * 0.06), dtype="float32")
    return np.concatenate([beep, gap, beep])


def lost_tone():
    """Tiefer, längerer Ton (440 Hz)."""
    from carendmr.box.selftest import make_tone

    return make_tone(440, 0.4, sample_rate=TONE_RATE, amplitude=0.45)


class ConnectionTones:
    """Beobachtet die DMR-Verbindung und meldet Verbunden/Abgerissen per Ton.

    ``tick()`` wird regelmäßig gerufen. ``on_connected``/``on_lost`` spielen die Töne."""

    def __init__(self, operation, on_connected: Callable[[], None],
                 on_lost: Callable[[], None]) -> None:
        self._op = operation
        self._on_connected = on_connected
        self._on_lost = on_lost
        self._connected_once = False
        self._lost = False

    def tick(self) -> None:
        op = self._op
        if not getattr(op, "wants_connection", False) or getattr(op, "talkgroup", None) is None:
            # Gewollt getrennt (z. B. anderes Netz): kein Ton, beim Wiederverbinden neu melden.
            self._connected_once = False
            self._lost = False
            return
        try:
            state, _message = op.connection_state()
        except Exception:
            return
        if state == "connected":
            if not self._connected_once or self._lost:
                self._connected_once = True
                self._lost = False
                self._on_connected()
        elif state == "error" and not self._lost:
            self._lost = True
            self._on_lost()


def start_connection_tones(objects: dict, *, interval: float = CHECK_INTERVAL,
                           stop: threading.Event | None = None) -> threading.Thread | None:
    """``BoxHardware.on_started``: Töne über den Mischer der Box ausgeben."""
    operation = objects.get("operation")
    mixer = objects.get("mixer")
    if operation is None or mixer is None:
        return None

    def play(make) -> Callable[[], None]:
        def run() -> None:
            try:
                mixer.play_announcement(make(), TONE_RATE, stop=threading.Event(), block=True)
            except Exception as error:
                _log.warning("Ton nicht gespielt: %s", error)
        return lambda: threading.Thread(target=run, daemon=True).start()

    tones = ConnectionTones(operation, play(connected_tone), play(lost_tone))
    stop = stop or threading.Event()

    def loop() -> None:
        while not stop.wait(interval):
            try:
                tones.tick()
            except Exception as error:
                _log.warning("Verbindungstöne: %s", error)

    thread = threading.Thread(target=loop, name="Portable-Verbindungstoene", daemon=True)
    thread.start()
    return thread


__all__ = ["AnnounceSetting", "ConnectionTones", "SwitchableVoice", "make_voice_factory",
           "start_connection_tones", "connected_tone", "lost_tone"]
