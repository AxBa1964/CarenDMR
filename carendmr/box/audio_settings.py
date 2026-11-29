"""Lautstärke und Mikrofonpegel der Box (schreibt ``config/audio_send.local.json``).

Nur die beiden Zahlen – ohne den vollen AudioSendService und ohne sounddevice,
damit die Web-App sie auch ohne laufenden Funk ändern kann. Dieselbe Datei liest
der Funkkern beim Start.
"""
from __future__ import annotations

import json
from pathlib import Path

MAX_OUTPUT_PERCENT = 400
MAX_MIC_PERCENT = 100
MIN_TX_GAIN_DB = -20
MAX_TX_GAIN_DB = 24
SETTINGS_FILE = "audio_send.local.json"


class BoxAudioSettingsError(ValueError):
    """Ungültiger Wert für Lautstärke oder Mikrofonpegel."""


class BoxAudioSettings:
    def __init__(self, project_root: Path) -> None:
        self._path = Path(project_root) / "config" / SETTINGS_FILE

    def _load(self) -> dict:
        if not self._path.is_file():
            return {}
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def output_volume_percent(self) -> int:
        return self._clamp(self._load().get("output_volume_percent", 100), MAX_OUTPUT_PERCENT)

    def microphone_gain_percent(self) -> int:
        return self._clamp(self._load().get("microphone_gain_percent", 100), MAX_MIC_PERCENT)

    def tx_input_gain_db(self) -> int:
        return self._clamp_db(self._load().get("tx_input_gain_db", 0))

    def agc_enabled(self) -> bool:
        """Automatische Lautstärke-Angleichung des Empfangs (Standard an)."""
        return bool(self._load().get("agc_enabled", True))

    def save(self, *, output_volume_percent: int, microphone_gain_percent: int,
             tx_input_gain_db: int = 0, agc_enabled: bool = True) -> None:
        data = self._load()
        data["output_volume_percent"] = self._require(output_volume_percent, "Die Lautstärke", MAX_OUTPUT_PERCENT)
        data["microphone_gain_percent"] = self._require(microphone_gain_percent, "Der Mikrofonpegel", MAX_MIC_PERCENT)
        data["tx_input_gain_db"] = self._require_db(tx_input_gain_db, "Die Mikrofon-Lautstärke")
        data["agc_enabled"] = bool(agc_enabled)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._path)

    @staticmethod
    def _clamp(value: object, maximum: int = MAX_OUTPUT_PERCENT) -> int:
        try:
            return max(0, min(maximum, int(round(float(value)))))
        except (TypeError, ValueError):
            return min(100, maximum)

    @staticmethod
    def _clamp_db(value: object) -> int:
        try:
            return max(MIN_TX_GAIN_DB, min(MAX_TX_GAIN_DB, int(round(float(value)))))
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _require_db(value: object, label: str) -> int:
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError) as error:
            raise BoxAudioSettingsError(f"{label} muss eine Zahl sein.") from error
        if not MIN_TX_GAIN_DB <= number <= MAX_TX_GAIN_DB:
            raise BoxAudioSettingsError(f"{label} muss zwischen {MIN_TX_GAIN_DB} und {MAX_TX_GAIN_DB} dB liegen.")
        return number

    @staticmethod
    def _require(value: object, label: str, maximum: int = MAX_OUTPUT_PERCENT) -> int:
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError) as error:
            raise BoxAudioSettingsError(f"{label} muss eine Zahl sein.") from error
        if not 0 <= number <= maximum:
            raise BoxAudioSettingsError(f"{label} muss zwischen 0 und {maximum} Prozent liegen.")
        return number
