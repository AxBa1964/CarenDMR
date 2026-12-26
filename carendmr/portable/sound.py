"""Ansagen schaltbar und Verbindungstöne des DigiFunkPortable (0.2.1.400).

Das Handgerät ist für Sehende: Sprachansagen sind standardmäßig AUS (Wunsch Axel
20.12.2026) und lassen sich im Menü einschalten („Ansagen: Ein/Aus“, gespeichert in
``config/portable.local.json`` unter ``announcements``). Stattdessen kurze Töne:

- heller Doppelpiep, sobald die Verbindung zum Server steht (erstes Verbinden und
  nach einem Abriss wieder verbunden),
- tiefer Ton, wenn sie abreißt (Funkzustand ERROR, wie der Box-Verbindungswächter).

Seit 0.2.1.425 (Axel 25.12.2026) drei Stufen: **Aus** (Vorgabe), **Wesentlich** (nur „TG … bereit“ bzw.
„verbinde“ und Fehler wie WLAN/Internet weg, BrandMeister antwortet nicht) und **Alles** (wie die Box).
Gespeichert unter ``announce_level``; ``announcements`` (ein/aus) bleibt für ältere Stände erhalten.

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


ANNOUNCE_LEVELS = ("aus", "wesentlich", "alles")
ANNOUNCE_LABELS = {"aus": "Aus", "wesentlich": "Wesentlich", "alles": "Alles"}

# „Wesentlich“: Verbindung zur TG und Fehler. Alles andere (Lautstärke, Plätze, Blättern, wer spricht,
# Ziffern der TG-Eingabe, AGC …) schweigt.
_ESSENTIAL = ("bereit", "verbinde", "verbunden", "verbindung", "internet", "wlan", "brandmeister",
              "server", "nicht möglich", "abgelehnt", "fehl", "gestört", "herunter",
              "ruft dich")      # Ruf-Hinweis (0.2.1.443)


def is_essential(text: str) -> bool:
    low = str(text or "").lower()
    return any(word in low for word in _ESSENTIAL)


class AnnounceSetting:
    """Ansagen aus/wesentlich/alles – liest beim Start, speichert beim Umschalten."""

    def __init__(self, project_root: Path, enabled: bool = False, level: str | None = None) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        self._level = level if level in ANNOUNCE_LEVELS else ("alles" if enabled else "aus")
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self._level != "aus"

    @property
    def level(self) -> str:
        return self._level

    def allows(self, text: str) -> bool:
        return self._level == "alles" or (self._level == "wesentlich" and is_essential(text))

    def set(self, enabled: bool) -> None:
        self.set_level("alles" if enabled else "aus")

    def set_level(self, level: str) -> None:
        if level not in ANNOUNCE_LEVELS:
            return
        with self._lock:
            self._level = level
            self._save()
        _log.info("Ansagen: %s", level)

    def toggle(self) -> bool:
        self.set(not self.enabled)
        return self.enabled

    def cycle(self) -> str:
        """Aus → Wesentlich → Alles → Aus (Einstellungen → Klang)."""
        self.set_level(ANNOUNCE_LEVELS[(ANNOUNCE_LEVELS.index(self._level) + 1) % len(ANNOUNCE_LEVELS)])
        return self._level

    def _save(self) -> None:
        save_key(self._path, "announcements", self.enabled)
        save_key(self._path, "announce_level", self._level)


def save_key(path: Path, key: str, value) -> None:
    """Einen Schlüssel in ``portable.local.json`` ändern, alle übrigen Einträge behalten."""
    data: dict = {}
    try:
        if path.is_file():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
    except (OSError, ValueError) as error:
        _log.warning("%s nicht lesbar (%s) – lege neu an", path.name, error)
    data[key] = value
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError as error:
        _log.warning("Einstellung %s nicht gespeichert: %s", key, error)


# Töne beim Senden, Quittung und Verbindung (0.2.1.419, Axel 25.12.: „extrem laut“).
# Vorher spielten sie mit voller Stärke, unabhängig von der Lautstärke.
TONE_LEVELS = ("leise", "laut", "aus")
# 0.2.1.420: Faktor wirkt nach der Angleichung des Mischers (vorher hob die AGC „leise“ wieder
# auf volle Stärke, Spitze 0,72). „leise“ = 0,4 → Spitze ≈ 0,36, halb so laut wie gehört (Axel 25.12.).
TONE_GAIN = {"leise": 0.4, "laut": 1.0, "aus": 0.0}
DEFAULT_TONES = "leise"


class ToneSetting:
    """Töne leise/laut/aus – ``gain()`` ist ``BoxHardware.tone_gain``."""

    def __init__(self, project_root: Path, level: str = DEFAULT_TONES) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        self._level = level if level in TONE_LEVELS else DEFAULT_TONES

    @property
    def level(self) -> str:
        return self._level

    def gain(self) -> float:
        return TONE_GAIN[self._level]

    def cycle(self) -> str:
        """leise → laut → aus → leise; gespeichert."""
        self._level = TONE_LEVELS[(TONE_LEVELS.index(self._level) + 1) % len(TONE_LEVELS)]
        save_key(self._path, "tones", self._level)
        _log.info("Töne: %s", self._level)
        return self._level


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
        allows = getattr(self._setting, "allows", None)
        if not (allows(text) if callable(allows) else self._setting.enabled):
            _log.info("Ansage (%s): %s", getattr(self._setting, "level", "aus"), text)
            return
        with self._lock:
            if self._voice is None:
                self._voice = self._build()
        self._voice.speak(text, stop)


def make_voice_factory(setting: AnnounceSetting, extras=None):
    """``BoxHardware.voice``: ``factory(tts_config, player, say) -> Voice``.

    ``extras`` (``audio_levels.SoundExtras``, 0.2.1.439): Sprachansagen auf „Ansagen laut“ bringen."""

    def factory(tts_config, player, say):
        if extras is not None:
            from .audio_levels import speech_player

            player = speech_player(player, extras)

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
                           stop: threading.Event | None = None,
                           gain: Callable[[], float] | None = None) -> threading.Thread | None:
    """``BoxHardware.on_started``: Töne über den Mischer der Box ausgeben (mal ``gain()``)."""
    operation = objects.get("operation")
    mixer = objects.get("mixer")
    if operation is None or mixer is None:
        return None

    def play(make) -> Callable[[], None]:
        def run() -> None:
            factor = 1.0 if gain is None else float(gain())
            if factor <= 0.0:
                return
            try:
                mixer.play_announcement(make(), TONE_RATE, stop=threading.Event(), block=True,
                                        gain=factor)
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


def make_connection_tones(setting: "ToneSetting"):
    """``on_started`` mit Verbindungstönen in der Stärke von ``setting``."""
    return lambda objects: start_connection_tones(objects, gain=setting.gain)


__all__ = ["AnnounceSetting", "ToneSetting", "make_connection_tones", "save_key", "ConnectionTones", "SwitchableVoice", "make_voice_factory",
           "start_connection_tones", "connected_tone", "lost_tone"]
