"""Lautstärke, Ansagen, Klang und Rauschfilter des DigiFunkPortable (0.2.1.439, Axel 26.12.2026).

Mit dem großen Lautsprecher und intaktem Verstärker-Eingang war es selbst auf Stufe 2 zu laut, die
Ansagen ließen sich nicht getrennt regeln, und die AGC schien der Lautstärke nicht zu folgen. Ursache:
Die Box verteilt 10 Stufen gleichmäßig auf 0–400 % – von 10 auf 5 ist nur −6 dB, unten fehlt eine
wirklich leise Stufe. Ansagen laufen auf eigener Spur mit fester Lautstärke und werden bei AGC sogar
auf 90 % Spitze hochgezogen (für Caren gewollt).

Nur im Portable, die Box bleibt unverändert:

- **20 Stufen zu je 2 dB** (``keypad.local.json`` → ``bedienung.lautstaerke_stufen`` = 20, die Box-Aktionen
  rechnen dann in 20-%-Schritten). Stufe 20 = bisherige Stufe 10 (Faktor 4,0), Stufe 1 = −38 dB.
  ``volume_factor`` macht daraus den Faktor; die AGC hängt wie bei der Box davor, also wird jede Stufe
  auch mit AGC gleich viel leiser. Beim ersten Start wird die gespeicherte Lautstärke so umgerechnet,
  dass es gleich laut bleibt (``migrate_volume``).
- **Ansagen laut** 1–10 zu je 3 dB (Vorgabe 5): Sprachansagen werden auf 90 % Spitze × Stufe gebracht,
  die Box-Anhebung entfällt für sie. Töne behalten ihre eigene Einstellung (leise/laut/aus).
- **Tiefen / Höhen** −6 … +6 dB wie am DigiFunk (Kuhschwanzfilter 300 Hz / 2 kHz, ``rx_output``).
- **Rauschfilter beim Senden** (WebRTC über ``livekit``, ``digifunk.tx_noise``), Vorgabe aus; ohne das
  Paket steht „nicht installiert“.
"""
from __future__ import annotations

import json
import logging
import math
import threading
from pathlib import Path

from .config import CONFIG_FILE

_log = logging.getLogger("carendmr.portable")

VOLUME_LEVELS = 20
VOLUME_STEP_DB = 2.0
MAX_FACTOR = 4.0                    # = Box MAX_VOLUME_FACTOR (Stufe 20 = bisher Stufe 10)
PERCENT_PER_LEVEL = 400 // VOLUME_LEVELS
ANNOUNCE_LEVELS = 10
ANNOUNCE_STEP_DB = 3.0
DEFAULT_ANNOUNCE_VOLUME = 5
ANNOUNCE_PEAK = 0.9                 # Spitze bei Stufe 10 (wie die Box-Anhebung)
TONE_CHOICES = (-6, -3, 0, 3, 6)            # bis 0.2.1.439 (gespeicherte Werte bleiben gültig)
TONE_STEP_DB, TONE_MAX_DB = 3, 12           # 0.2.1.441: ±12 dB in 3-dB-Schritten
BASS_HZ, TREBLE_HZ = 500.0, 2500.0          # 0.2.1.441: wo DMR-Sprache und kleiner Lautsprecher etwas hergeben
SCALE_KEY = "volume_scale_db"       # gesetzt = Lautstärke schon auf 2-dB-Stufen umgerechnet


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(path: Path, key: str, value) -> None:
    from .sound import save_key

    save_key(path, key, value)


def volume_level(percent: float) -> int:
    return max(0, min(VOLUME_LEVELS, int(round(float(percent) / PERCENT_PER_LEVEL))))


def volume_factor(percent: float) -> float:
    """Lautstärke in Prozent (Box: Stufe × 20) → Faktor, 2 dB je Stufe; 0 % = stumm."""
    level = volume_level(percent)
    if level <= 0:
        return 0.0
    return MAX_FACTOR * 10.0 ** (-(VOLUME_LEVELS - level) * VOLUME_STEP_DB / 20.0)


def level_for_old_percent(percent: float) -> int:
    """Bisherige Prozent (linear, Faktor = %/100) → Stufe mit etwa gleicher Lautstärke."""
    factor = float(percent) / 100.0
    if factor <= 0:
        return 1
    level = VOLUME_LEVELS + 20.0 * math.log10(factor / MAX_FACTOR) / VOLUME_STEP_DB
    return max(1, min(VOLUME_LEVELS, int(round(level))))


def ensure_volume_levels(project_root: Path) -> None:
    """``keypad.local.json`` → ``bedienung.lautstaerke_stufen`` = 20 (Box-Aktionen rechnen damit)."""
    from carendmr.box.keypad.config import CONFIG_FILE as KEYPAD_FILE

    path = Path(project_root) / "config" / KEYPAD_FILE
    data = _load(path)
    behavior = data.get("bedienung") if isinstance(data.get("bedienung"), dict) else {}
    if behavior.get("lautstaerke_stufen") == VOLUME_LEVELS:
        return
    behavior["lautstaerke_stufen"] = VOLUME_LEVELS
    data["bedienung"] = behavior
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _log.info("Lautstärke: %s Stufen zu je %.0f dB", VOLUME_LEVELS, VOLUME_STEP_DB)
    except OSError as error:
        _log.warning("Lautstärke-Stufen nicht gespeichert: %s", error)


def migrate_volume(project_root: Path, operation) -> int | None:
    """Einmalig: gespeicherte Lautstärke auf die neuen Stufen umrechnen (gleich laut). Neue Stufe oder None."""
    path = Path(project_root) / "config" / CONFIG_FILE
    if _load(path).get(SCALE_KEY):
        return None
    try:
        old = float(operation.output_volume_percent)
        level = level_for_old_percent(old)
        operation.set_output_volume_percent(level * PERCENT_PER_LEVEL)
    except Exception as error:
        _log.warning("Lautstärke nicht umgerechnet: %s", error)
        return None
    _save(path, SCALE_KEY, VOLUME_STEP_DB)
    _log.info("Lautstärke umgerechnet: %.0f %% → Stufe %s/%s", old, level, VOLUME_LEVELS)
    return level


class SoundExtras:
    """Ansagen laut, Tiefen, Höhen, Rauschfilter – gespeichert in ``portable.local.json``."""

    def __init__(self, project_root: Path) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        data = _load(self._path)
        self.announce_volume = self._int(data.get("announce_volume"), DEFAULT_ANNOUNCE_VOLUME, 1, ANNOUNCE_LEVELS)
        self.bass = self._tone(data.get("rx_bass_db", 0))
        self.treble = self._tone(data.get("rx_treble_db", 0))
        self.tx_noise = data.get("tx_noise") is True
        self.noise_available: bool | None = None       # None = noch nicht geprüft

    @staticmethod
    def _tone(value) -> int:
        try:
            value = int(value)
        except (TypeError, ValueError):
            return 0
        return value if -TONE_MAX_DB <= value <= TONE_MAX_DB and value % TONE_STEP_DB == 0 else 0

    @staticmethod
    def _int(value, default: int, low: int, high: int) -> int:
        try:
            value = int(value)
        except (TypeError, ValueError):
            return default
        return value if low <= value <= high else default

    # ----------------------------------------------------------- Ansagen
    def announce_peak(self) -> float:
        return ANNOUNCE_PEAK * 10.0 ** (-(ANNOUNCE_LEVELS - self.announce_volume) * ANNOUNCE_STEP_DB / 20.0)

    def step_announce(self, step: int) -> int:
        self.announce_volume = max(1, min(ANNOUNCE_LEVELS, self.announce_volume + (1 if step > 0 else -1)))
        _save(self._path, "announce_volume", self.announce_volume)
        return self.announce_volume

    # ----------------------------------------------------------- Klang
    def cycle_tone(self, which: str) -> int:
        """Wie bis 0.2.1.439: eine Stufe höher, nach +12 wieder −12."""
        current = self.bass if which == "bass" else self.treble
        value = current + TONE_STEP_DB if current < TONE_MAX_DB else -TONE_MAX_DB
        return self._set_tone(which, value)

    def step_tone(self, which: str, step: int) -> int:
        """Tiefen/Höhen um 3 dB ändern (0.2.1.441: − und + auf der Seite Klang)."""
        current = self.bass if which == "bass" else self.treble
        value = max(-TONE_MAX_DB, min(TONE_MAX_DB, current + (TONE_STEP_DB if step > 0 else -TONE_STEP_DB)))
        return self._set_tone(which, value)

    def _set_tone(self, which: str, value: int) -> int:
        if which == "bass":
            self.bass = value
            _save(self._path, "rx_bass_db", value)
        else:
            self.treble = value
            _save(self._path, "rx_treble_db", value)
        return value

    @staticmethod
    def tone_label(value: int) -> str:
        return f"{value:+d} dB" if value else "0 dB"

    # ----------------------------------------------------------- Rauschfilter
    def toggle_noise(self) -> bool:
        self.tx_noise = not self.tx_noise
        _save(self._path, "tx_noise", self.tx_noise)
        return self.tx_noise

    def noise_label(self) -> str:
        if self.noise_available is False:
            return "nicht installiert"
        return "Ein" if self.tx_noise else "Aus"


# --------------------------------------------------------------- Ansagen-Spur
_speech = threading.local()


def speech_player(player, extras: SoundExtras):
    """Box-Player für Sprachansagen: auf „Ansagen laut“ bringen, ohne Box-Anhebung."""

    def play(samples, src_rate, stop) -> None:
        import numpy as np

        data = np.asarray(samples, dtype=np.float32).reshape(-1)
        peak = float(np.max(np.abs(data))) if data.size else 0.0
        if peak > 1e-4:
            data = data * (extras.announce_peak() / peak)
        _speech.active = True
        try:
            player(data, src_rate, stop)
        finally:
            _speech.active = False
    return play


def install_speech_level(mixer) -> bool:
    """Die Box hebt Ansagen bei AGC auf 90 % Spitze – für Sprache (schon geregelt) nicht mehr."""
    original = getattr(mixer, "_level_announcement", None)
    if not callable(original):
        return False

    def level(arr):
        if getattr(_speech, "active", False):
            return arr
        return original(arr)
    mixer._level_announcement = level
    return True


class ShelfFilter:
    """Tiefen/Höhen bei beliebiger Rate mit Gedächtnis (Kuhschwanz 500 Hz / 2,5 kHz, 0.2.1.441)."""

    def __init__(self, extras: SoundExtras) -> None:
        self._extras = extras
        self._key: tuple | None = None
        self._sos = None
        self._zi = None
        self._lock = threading.Lock()

    def __call__(self, values, rate: int):
        setting = (self._extras.bass, self._extras.treble)
        if setting == (0, 0) or not getattr(values, "size", 0):
            return values
        import numpy as np

        from carendmr.digifunk.rx_output import shelf_coefficients

        with self._lock:
            key = (setting, int(rate))
            if key != self._key:
                rows = []
                for kind, frequency, gain in (("low", BASS_HZ, setting[0]), ("high", TREBLE_HZ, setting[1])):
                    if gain:
                        b, a = shelf_coefficients(kind, frequency, gain, int(rate))
                        rows.append([*b, *a])
                self._sos = np.asarray(rows, dtype="float64")
                self._zi = np.zeros((len(rows), 2))
                self._key = key
            try:
                from scipy.signal import sosfilt
            except ImportError:
                return values
            out, self._zi = sosfilt(self._sos, values.astype(np.float64), zi=self._zi)
            return out.astype(np.float32)


def install_tx_noise(operation, extras: SoundExtras) -> bool:
    """Rauschfilter an das Mikrofon des Sendewegs hängen (wirkt ab der nächsten PTT)."""
    from carendmr.digifunk import tx_noise

    extras.noise_available = tx_noise.available()
    if not extras.noise_available:
        _log.info("Rauschfilter: Paket livekit fehlt (.venv/bin/pip install livekit)")
        return False
    audio = getattr(getattr(operation, "_core", None), "audio_send_service", None)
    if audio is None:
        return False
    # 0.2.1.441 (Axel: abgehackt mit Filter): Filter sieht das Signal NACH der Mikrofonverstärkung
    # (sonst hält er leise Silben für Rauschen), ohne eingebauten Tiefenschnitt, mit Rechenzeit-Schutz.
    gain = lambda: float(getattr(audio, "tx_input_gain_factor", 1.0) or 1.0)    # noqa: E731
    return tx_noise.TxNoiseFilter(lambda: extras.tx_noise,
                                  factory=lambda: tx_noise.NoiseSuppressor(high_pass=False),
                                  gain=gain, max_load=TX_NOISE_MAX_LOAD).install(audio)


TX_NOISE_MAX_LOAD = 0.5      # Filter darf höchstens die Hälfte der Blockdauer rechnen
