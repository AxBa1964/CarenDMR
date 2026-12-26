"""Empfang extra: mehr Lautstärke für den kleinen Lautsprecher (0.2.1.434, Axel 26.12.2026).

Bei Stufe 10/10, AGC an und voll aufgedrehtem PAM8302 war es Axel zu leise. Stufen 0, +3, +6 dB
(Vorgabe +3), gespeichert als ``rx_extra_db`` in ``portable.local.json``.

Umsetzung nur im Portable, der Box-Mischer (``carendmr/box/audio_output.py``) bleibt unverändert: Seine
Empfangsbearbeitung ``_process_rx`` wird für dieses eine Mischer-Objekt ersetzt. Bei 0 dB läuft die
Box-Methode unverändert. Sonst gleiche AGC und Lautstärke wie die Box, dazu

- ein Tiefenfilter (Butterworth 2. Ordnung, 300 Hz): der kleine Lautsprecher gibt die Bässe nicht
  wieder, sie kosten nur Aussteuerung – ohne sie klingt Sprache bei gleicher Spitze lauter;
- die Extra-Verstärkung VOR dem weichen Begrenzer der Box (``soft_limit``), also kein hartes
  Übersteuern. Mehr als +6 dB nicht: danach arbeitet der Begrenzer ständig, es klingt gequetscht.

Quittungstöne und Ansagen laufen über die eigene Ansage-Spur des Mischers und bleiben unverändert.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path

from .config import CONFIG_FILE

_log = logging.getLogger("carendmr.portable")

RX_EXTRA_LEVELS = (0, 3, 6)
DEFAULT_RX_EXTRA_DB = 3
HIGHPASS_HZ = 300.0


def db_factor(db: float) -> float:
    return 10.0 ** (float(db) / 20.0)


class RxBoost:
    """Einstellung „Empfang extra“ (0/+3/+6 dB)."""

    def __init__(self, project_root: Path, db: int = DEFAULT_RX_EXTRA_DB) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        self.db = int(db) if int(db) in RX_EXTRA_LEVELS else DEFAULT_RX_EXTRA_DB

    @property
    def factor(self) -> float:
        return db_factor(self.db)

    def label(self) -> str:
        return "Aus" if self.db == 0 else f"+{self.db} dB"

    def cycle(self) -> int:
        """0 → +3 → +6 → 0; gespeichert."""
        from .sound import save_key

        self.db = RX_EXTRA_LEVELS[(RX_EXTRA_LEVELS.index(self.db) + 1) % len(RX_EXTRA_LEVELS)]
        save_key(self._path, "rx_extra_db", self.db)
        _log.info("Empfang extra: %+d dB", self.db)
        return self.db


def load_rx_extra_db(project_root: Path) -> int:
    import json

    path = Path(project_root) / "config" / CONFIG_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        value = int(data.get("rx_extra_db", DEFAULT_RX_EXTRA_DB))
    except (OSError, ValueError, TypeError, AttributeError):
        value = DEFAULT_RX_EXTRA_DB
    return value if value in RX_EXTRA_LEVELS else DEFAULT_RX_EXTRA_DB


class _Highpass:
    """Tiefenfilter mit Zustand über die Blöcke hinweg (scipy, sonst ohne Filter)."""

    def __init__(self) -> None:
        self._rate = 0
        self._sos = None
        self._zi = None
        self._lock = threading.Lock()

    def __call__(self, values, rate: int):
        import numpy as np

        with self._lock:
            if rate != self._rate:
                self._rate = rate
                try:
                    from scipy.signal import butter, sosfilt_zi

                    self._sos = butter(2, HIGHPASS_HZ, btype="highpass", fs=float(rate), output="sos")
                    self._zi = sosfilt_zi(self._sos) * 0.0
                except Exception as error:          # scipy fehlt → ohne Filter
                    _log.info("Tiefenfilter nicht verfügbar: %s", error)
                    self._sos = None
            if self._sos is None or not values.size:
                return values
            from scipy.signal import sosfilt

            out, self._zi = sosfilt(self._sos, values.astype(np.float64), zi=self._zi)
            return out.astype(np.float32)


def install_rx_boost(mixer, boost: RxBoost, extras=None, blocked=None) -> bool:
    """Ersetzt ``mixer._process_rx`` (nur dieses Objekt). False, wenn der Mischer nicht passt.

    Seit 0.2.1.439 immer (nicht nur bei „Empfang extra“): Lautstärke in 2-dB-Stufen
    (``audio_levels.volume_factor``), Tiefen/Höhen (``extras``) und Sperrliste (``blocked()`` True →
    Stille). AGC wie die Box; die Lautstärke wirkt danach, also gleich viel je Stufe mit und ohne AGC."""
    original = getattr(mixer, "_process_rx", None)
    if not callable(original):
        return False
    from carendmr.box import audio_output as box_audio

    from .audio_levels import ShelfFilter, volume_factor

    highpass = _Highpass()
    shelf = ShelfFilter(extras) if extras is not None else None

    def process_rx(values):
        import numpy as np

        if blocked is not None and values.size:
            try:
                if blocked():
                    return np.zeros_like(values)
            except Exception:
                pass
        rate = int(getattr(mixer, "_out_rate", 0) or 48000)
        if boost.db > 0:
            values = highpass(values, rate)
        if mixer._rx_agc_enabled() and values.size:
            rms = float(np.sqrt(np.mean(values * values)))
            if rms < 80.0:
                target = mixer._agc_gain
            else:
                target = max(box_audio.AGC_MIN_GAIN, min(box_audio.AGC_MAX_GAIN, box_audio.AGC_TARGET_RMS / rms))
            step = box_audio.AGC_DECAY if target < mixer._agc_gain else box_audio.AGC_ATTACK
            mixer._agc_gain += (target - mixer._agc_gain) * step
        else:
            mixer._agc_gain += (1.0 - mixer._agc_gain) * 0.05
        factor = volume_factor(float(mixer._rx_volume()) * 100.0)
        if mixer._rx_agc_enabled():
            factor *= box_audio.AGC_VOLUME_SCALE
        gained = values * (mixer._agc_gain * factor * boost.factor)
        if shelf is not None:               # 0.2.1.441: hinter der AGC, sonst gleicht sie es wieder aus
            gained = shelf(gained, rate)
        gained = box_audio.soft_limit(gained)
        if mixer._rx_level_callback is not None:
            peak = float(np.max(np.abs(gained))) / 32767.0 * 100.0 if gained.size else 0.0
            mixer._rx_level_callback(max(0.0, min(100.0, peak)))
        return gained

    mixer._process_rx = process_rx
    _log.info("Empfang angebunden (Empfang extra %s, 2-dB-Stufen)", boost.label())
    return True
