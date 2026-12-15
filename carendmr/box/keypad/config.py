"""Tasten-Konfiguration der Box (GPIO-Zuordnung, Vibration, Lautstärke-Schritt, TTS).

Liest ``config/keypad.local.json`` (falls vorhanden) und mischt sie über die
eingebauten Vorgaben – die gemessene Zuordnung der gebauten Box. Robust: eine
fehlende oder kaputte Datei fällt auf die Vorgaben zurück.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .controller import FAV, INFO, LOUDER, NEXT, POWER, PREV, PTT, QUIETER, X

CONFIG_FILE = "keypad.local.json"

# Gemessene Zuordnung der gebauten Box (BCM-GPIO), siehe docs/box/CARENDMR_BOX_KONZEPT.md.
DEFAULT_GPIO: dict[str, int] = {
    PTT: 4,
    FAV[0]: 17, FAV[1]: 27, FAV[2]: 22, FAV[3]: 5,
    PREV: 6, NEXT: 13,
    LOUDER: 26, QUIETER: 12,
    INFO: 23, X: 25, POWER: 24,
}
DEFAULT_VIBRATION_GPIO = 7          # Pin 26; GPIO16 gehört dem Overlay googlevoicehat-soundcard
DEFAULT_VOLUME_STEP = 10


@dataclass(frozen=True)
class TtsConfig:
    engine: str = "piper"            # "piper" oder "espeak"
    piper_model: str = ""
    piper_config: str = ""
    espeak_language: str = "de"
    espeak_wpm: int = 160


@dataclass(frozen=True)
class VoiceConfig:
    """Spracherkennung (◀ + ▶ halten, 0.2.1.208), Abschnitt ``"sprache"``."""
    enabled: bool = True
    model: str = ""                 # leer = voices/vosk-model-small-de-0.15
    grammar: bool = True            # fester Wortschatz (treffsicherer)
    max_seconds: float = 6.0
    min_confidence: float = 0.45     # unsichere Wörter am Ende verwerfen (0.2.1.209)


TALKGROUP_MODES = ("name_nummer", "nummer", "name")
DEFAULT_VOLUME_LEVELS = 10


CALLSIGN_MODES = ("alphabet", "kurzform")
SECOND_NETWORKS = ("ysf", "fm", "aus")   # X doppelt: DMR ↔ zweites Netz (0.2.1.353)
CONTACT_UPDATE_CHOICES = (0, 7, 14, 30)


@dataclass(frozen=True)
class BehaviorConfig:
    """Anpassbare Bedienung/Ansagen (in der Web-Verwaltung einstellbar)."""
    signal_before_tx: bool = True          # kurzer „jetzt sprechen"-Piep
    signal_after_tx: bool = True           # Doppelton „zurück auf Empfang"
    talkgroup_announce: str = "name_nummer"  # name_nummer | nummer | name
    volume_levels: int = DEFAULT_VOLUME_LEVELS
    # Rufzeichen in Ansagen buchstabieren (NATO/ICAO) statt am Stück.
    callsign_phonetic: bool = True
    # Kontaktdaten automatisch aktualisieren: Intervall in Tagen (0 = nie).
    contact_update_days: int = 7
    # Zweites Netz für X doppelt (0.2.1.353): „ysf“ (Vorgabe), „fm“ oder „aus“.
    # FM bleibt eingebaut, ist aber ausgeblendet, bis es hier gewählt wird.
    second_network: str = "ysf"


@dataclass(frozen=True)
class KeypadConfig:
    gpio: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_GPIO))
    vibration_gpio: int = DEFAULT_VIBRATION_GPIO
    volume_step_percent: int = DEFAULT_VOLUME_STEP
    tts: TtsConfig = field(default_factory=TtsConfig)
    behavior: BehaviorConfig = field(default_factory=BehaviorConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)


def _load_raw(project_root: Path) -> dict:
    path = Path(project_root) / "config" / CONFIG_FILE
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def load_keypad_config(project_root: Path) -> KeypadConfig:
    raw = _load_raw(project_root)

    gpio = dict(DEFAULT_GPIO)
    for key, value in (raw.get("gpio") or {}).items():
        if key in DEFAULT_GPIO:
            try:
                gpio[key] = int(value)
            except (TypeError, ValueError):
                continue

    try:
        vibration = int(raw.get("vibration_gpio", DEFAULT_VIBRATION_GPIO))
    except (TypeError, ValueError):
        vibration = DEFAULT_VIBRATION_GPIO

    try:
        step = int(raw.get("volume_step_percent", DEFAULT_VOLUME_STEP))
    except (TypeError, ValueError):
        step = DEFAULT_VOLUME_STEP
    step = max(1, min(100, step))

    raw_tts = raw.get("tts") or {}
    try:
        wpm = int(raw_tts.get("espeak_wpm", 160))
    except (TypeError, ValueError):
        wpm = 160
    tts = TtsConfig(
        engine=str(raw_tts.get("engine", "piper")).lower(),
        piper_model=str(raw_tts.get("piper_model", "")),
        piper_config=str(raw_tts.get("piper_config", "")),
        espeak_language=str(raw_tts.get("espeak_language", "de")),
        espeak_wpm=max(80, min(400, wpm)),
    )

    raw_beh = raw.get("bedienung") or {}
    mode = str(raw_beh.get("talkgroup_ansage", "name_nummer")).lower()
    if mode not in TALKGROUP_MODES:
        mode = "name_nummer"
    try:
        levels = int(raw_beh.get("lautstaerke_stufen", DEFAULT_VOLUME_LEVELS))
    except (TypeError, ValueError):
        levels = DEFAULT_VOLUME_LEVELS
    levels = max(2, min(20, levels))
    callsign_mode = str(raw_beh.get("rufzeichen_ansage", "alphabet")).lower()
    if callsign_mode not in CALLSIGN_MODES:
        callsign_mode = "alphabet"
    try:
        update_days = int(raw_beh.get("kontakt_update_tage", 7))
    except (TypeError, ValueError):
        update_days = 7
    update_days = max(0, min(365, update_days))
    second = str(raw_beh.get("zweites_netz", "ysf")).lower()
    if second not in SECOND_NETWORKS:
        second = "ysf"
    behavior = BehaviorConfig(
        signal_before_tx=bool(raw_beh.get("signalton_vor_senden", True)),
        signal_after_tx=bool(raw_beh.get("doppelton_nach_senden", True)),
        talkgroup_announce=mode,
        volume_levels=levels,
        callsign_phonetic=(callsign_mode != "kurzform"),
        contact_update_days=update_days,
        second_network=second,
    )
    raw_voice = raw.get("sprache") if isinstance(raw.get("sprache"), dict) else {}
    try:
        max_seconds = float(raw_voice.get("max_sekunden", 6.0))
    except (TypeError, ValueError):
        max_seconds = 6.0
    try:
        min_conf = float(raw_voice.get("min_sicherheit", 0.45))
    except (TypeError, ValueError):
        min_conf = 0.45
    voice = VoiceConfig(
        enabled=bool(raw_voice.get("aktiv", True)),
        model=str(raw_voice.get("modell", "") or ""),
        grammar=bool(raw_voice.get("fester_wortschatz", True)),
        max_seconds=max(2.0, min(15.0, max_seconds)),
        min_confidence=max(0.0, min(1.0, min_conf)),
    )
    return KeypadConfig(gpio=gpio, vibration_gpio=vibration, volume_step_percent=step,
                        tts=tts, behavior=behavior, voice=voice)


def save_behavior(
    project_root: Path,
    *,
    signal_before_tx: bool,
    signal_after_tx: bool,
    talkgroup_announce: str,
    volume_levels,
    espeak_wpm,
    callsign_announce: str = "alphabet",
    contact_update_days=7,
    second_network: str = "ysf",
) -> None:
    """Schreibt die Bedien-Einstellungen in ``config/keypad.local.json`` und lässt
    die übrigen Teile (GPIO, Stimme, Vibration) unangetastet. Wirksam nach einem
    Neustart des Box-Dienstes.
    """
    if talkgroup_announce not in TALKGROUP_MODES:
        raise ValueError("Ungültiger Talkgroup-Ansage-Modus.")
    try:
        levels = int(volume_levels)
    except (TypeError, ValueError) as error:
        raise ValueError("Lautstärke-Stufen muss eine Zahl sein.") from error
    if not 2 <= levels <= 20:
        raise ValueError("Lautstärke-Stufen muss zwischen 2 und 20 liegen.")
    try:
        wpm = int(espeak_wpm)
    except (TypeError, ValueError) as error:
        raise ValueError("Das Ansagetempo muss eine Zahl sein.") from error
    if not 80 <= wpm <= 400:
        raise ValueError("Das Ansagetempo muss zwischen 80 und 400 liegen.")
    callsign_mode = str(callsign_announce).lower()
    if callsign_mode not in CALLSIGN_MODES:
        raise ValueError("Ungültige Rufzeichen-Ansage.")
    try:
        update_days = int(contact_update_days)
    except (TypeError, ValueError) as error:
        raise ValueError("Der Aktualisierungs-Rhythmus muss eine Zahl sein.") from error
    if update_days not in CONTACT_UPDATE_CHOICES:
        raise ValueError("Der Aktualisierungs-Rhythmus muss 0, 7, 14 oder 30 Tage sein.")

    second = str(second_network or "ysf").lower()
    if second not in SECOND_NETWORKS:
        raise ValueError("Ungültiges zweites Netz.")

    raw = _load_raw(project_root)
    raw["bedienung"] = {
        "signalton_vor_senden": bool(signal_before_tx),
        "doppelton_nach_senden": bool(signal_after_tx),
        "talkgroup_ansage": talkgroup_announce,
        "lautstaerke_stufen": levels,
        "rufzeichen_ansage": callsign_mode,
        "kontakt_update_tage": update_days,
        "zweites_netz": second,
    }
    tts = raw.get("tts") if isinstance(raw.get("tts"), dict) else {}
    tts["espeak_wpm"] = wpm
    raw["tts"] = tts

    path = Path(project_root) / "config" / CONFIG_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
