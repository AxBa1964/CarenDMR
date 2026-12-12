"""Einstellungen von DigiFunk (Qt-frei): ``config/digifunk.local.json``."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

SETTINGS_FILE = "digifunk.local.json"
LANGUAGES = ("de", "en")
FEEDBACK_MODES = ("display", "speech", "both")
VOLUME_LIMIT = 400


@dataclass(frozen=True)
class LastChannel:
    network: str = "dmr"
    talkgroup: int = 0
    timeslot: int = 2
    call_type: str = "group"
    room: int | None = None        # YSF-Senderaum (0.2.1.302)


def _room(value) -> int | None:
    try:
        room = int(value)
    except (TypeError, ValueError):
        return None
    return room if 0 <= room <= 99 else None


@dataclass(frozen=True)
class DigiFunkSettings:
    language: str = "de"
    fullscreen: bool = True
    volume_step: int = 10
    last_channel: LastChannel = field(default_factory=LastChannel)
    # Menü → System → „Ersteinrichtung“: beim nächsten Start zeigen (0.2.1.223)
    setup_requested: bool = False
    # Drehregler: Richtung umkehren, falls rechts herum zurück blättert (0.2.1.225)
    knob_reverse: bool = False
    # Sprachassistent (0.2.1.235): aus bis eingeschaltet; Weckwort „Hey Digi“;
    # Quittung „display“ (Anzeige), „speech“ (Sprache) oder „both“.
    voice_enabled: bool = False
    voice_wake_word: bool = True
    voice_feedback: str = "display"
    # Weckwort auch während eines Empfangs (Echo-Unterdrückung + Absenken, 0.2.1.239)
    voice_echo: bool = True
    # Vorwarnung vor dem Sendezeitlimit in Sekunden, 0 = aus (0.2.1.243)
    tx_warning_seconds: int = 10
    # Kurze Durchgänge (Antasten) in „Zuletzt gehört“ und Logbuch ausblenden: unter … s, 0 = aus (0.2.1.244)
    min_call_seconds: int = 1
    # Klangregler für den Empfang in dB (Idee 7, 0.2.1.258)
    rx_bass_db: int = 0
    rx_treble_db: int = 0
    # Nachtbetrieb (Idee 8, 0.2.1.259): leiser und Display dimmen zwischen Beginn und Ende
    night_enabled: bool = False
    night_start: str = "22:00"
    night_end: str = "07:00"
    night_volume: int = 30
    night_dim: bool = True
    night_saved_volume: int = 0      # Tag-Lautstärke, solange die Nacht läuft (0 = keine)
    # Helligkeit der Gehäuse-LEDs in Prozent (PWM, 0.2.1.316); Stufen: panel.LED_BRIGHTNESS_CHOICES
    led_brightness: int = 100
    # Mikrofon-Pegel des RJ45-Mikrofons (Yaesu M-70/SSM-75E) in dB, gilt nur bei angezogenem
    # Relais; die eingebaute Kapsel behält ihren eigenen Pegel (0.2.1.335)
    mic_rj45_gain_db: int = 24
    # Mitschnitte je Durchgang (Idee 6, 0.2.1.261): Ringspeicher mit Löschfrist in Tagen
    clips_enabled: bool = True
    clips_days: int = 7
    # Automatischer Serverwechsel (Idee 5, 0.2.1.262): Vorgabe aus, bis der Pi-Test zeigt,
    # dass das Kennwort auf beiden Mastern gilt. server_home = eigener Server während des Ausweichens.
    server_auto: bool = False
    server_home: str = ""
    # Rufzeichen beobachten (Idee 3, 0.2.1.263): Last-Heard-Feed nur bei Einträgen in der Liste
    watch_enabled: bool = True
    # Aktivität/Wasserfall (Idee 12, 0.2.1.266): Feed ständig mitschreiben (Vorgabe aus), Zeitraum in Min.
    activity_always: bool = False
    # Rauschunterdrückung beim Senden (Idee 11, 0.2.1.267): WebRTC aus livekit, Vorgabe aus
    tx_noise: bool = False
    # Bluetooth-Headset (Idee 18, 0.2.1.268): Headset-Taste schaltet Senden um ("toggle") oder "off"
    headset_ptt: str = "off"
    # Web-Verwaltung im Heimnetz (Idee 17, 0.2.1.269), Vorgabe aus; Kennwort am Gerät
    web_enabled: bool = False
    waterfall_minutes: int = 30
    # Hauptansicht (0.2.1.278): unterer Block „recent“ (Zuletzt gehört) oder „spectrum“;
    # TGs des Spektrums, leer = Favoriten
    main_tab: str = "recent"
    spectrum_talkgroups: tuple[int, ...] = ()
    # TG-Wächter (0.2.1.286): TGs melden, Hauskanal (eine TG, dorthin springen), Meldung sprechen
    spectrum_alerts: tuple[int, ...] = ()
    spectrum_home: int = 0
    spectrum_alert_speech: bool = True
    spectrum_confirm: bool = True          # Balken antippen: erst fragen (0.2.1.287)


class SettingsStore:
    def __init__(self, project_root: Path) -> None:
        self.path = Path(project_root) / "config" / SETTINGS_FILE
        self.settings = self._load()

    def _load(self) -> DigiFunkSettings:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return DigiFunkSettings()
        if not isinstance(raw, dict):
            return DigiFunkSettings()
        base = DigiFunkSettings()
        language = raw.get("language")
        language = language if language in LANGUAGES else base.language
        try:
            step = min(50, max(1, int(raw.get("volume_step", base.volume_step))))
        except (TypeError, ValueError):
            step = base.volume_step
        channel = base.last_channel
        last = raw.get("last_channel")
        if isinstance(last, dict):
            try:
                channel = LastChannel(
                    network=str(last.get("network", "dmr")),
                    talkgroup=max(0, int(last.get("talkgroup", 0))),
                    timeslot=int(last.get("timeslot", 2)) if int(last.get("timeslot", 2)) in (1, 2) else 2,
                    call_type="private" if last.get("call_type") == "private" else "group",
                    room=_room(last.get("room")),
                )
            except (TypeError, ValueError):
                channel = base.last_channel
        from carendmr.digifunk.tx_warning import WARNING_CHOICES

        try:
            tx_warning = int(raw.get("tx_warning_seconds", base.tx_warning_seconds))
        except (TypeError, ValueError):
            tx_warning = base.tx_warning_seconds
        if tx_warning not in WARNING_CHOICES:
            tx_warning = base.tx_warning_seconds
        from carendmr.digifunk.radio import MIN_CALL_CHOICES

        try:
            min_call = int(raw.get("min_call_seconds", base.min_call_seconds))
        except (TypeError, ValueError):
            min_call = base.min_call_seconds
        if min_call not in MIN_CALL_CHOICES:
            min_call = base.min_call_seconds
        from carendmr.digifunk.rx_output import TONE_CHOICES

        def tone(name: str) -> int:
            try:
                value = int(raw.get(name, 0))
            except (TypeError, ValueError):
                return 0
            return value if value in TONE_CHOICES else 0

        from carendmr.digifunk.night import NIGHT_VOLUMES
        from carendmr.digifunk.rounds import RoundsError, parse_time

        def clock(name: str, default: str) -> str:
            try:
                return parse_time(str(raw.get(name, default))).strftime("%H:%M")
            except RoundsError:
                return default

        try:
            night_volume = int(raw.get("night_volume", base.night_volume))
        except (TypeError, ValueError):
            night_volume = base.night_volume
        if night_volume not in NIGHT_VOLUMES:
            night_volume = base.night_volume
        try:
            saved_volume = max(0, min(VOLUME_LIMIT, int(raw.get("night_saved_volume", 0) or 0)))
        except (TypeError, ValueError):
            saved_volume = 0
        from carendmr.digifunk.clips import RETENTION_CHOICES

        try:
            clips_days = int(raw.get("clips_days", base.clips_days))
        except (TypeError, ValueError):
            clips_days = base.clips_days
        if clips_days not in RETENTION_CHOICES:
            clips_days = base.clips_days
        home = raw.get("server_home")
        from carendmr.digifunk.panel import LED_BRIGHTNESS_CHOICES

        led_brightness = raw.get("led_brightness", base.led_brightness)
        if led_brightness not in LED_BRIGHTNESS_CHOICES:
            led_brightness = base.led_brightness
        from carendmr.digifunk.menu_services import MIC_GAIN_MAX_DB, MIC_GAIN_MIN_DB

        rj45 = raw.get("mic_rj45_gain_db", base.mic_rj45_gain_db)
        if isinstance(rj45, bool) or not isinstance(rj45, (int, float)):
            rj45 = base.mic_rj45_gain_db
        rj45 = int(round(max(MIC_GAIN_MIN_DB, min(MIC_GAIN_MAX_DB, rj45))))
        from carendmr.digifunk.spectrum import parse_talkgroups

        return DigiFunkSettings(main_tab="spectrum" if raw.get("main_tab") == "spectrum" else "recent",
                                spectrum_talkgroups=parse_talkgroups(raw.get("spectrum_talkgroups")),
                                spectrum_alerts=parse_talkgroups(raw.get("spectrum_alerts")),
                                spectrum_home=(parse_talkgroups([raw.get("spectrum_home")]) or (0,))[0],
                                spectrum_alert_speech=raw.get("spectrum_alert_speech") is not False,
                                spectrum_confirm=raw.get("spectrum_confirm") is not False,
                                server_auto=raw.get("server_auto") is True,
                                watch_enabled=raw.get("watch_enabled") is not False,
                                activity_always=raw.get("activity_always") is True,
                                tx_noise=raw.get("tx_noise") is True,
                                headset_ptt="toggle" if raw.get("headset_ptt") == "toggle" else "off",
                                web_enabled=raw.get("web_enabled") is True,
                                waterfall_minutes=raw.get("waterfall_minutes")
                                if raw.get("waterfall_minutes") in (10, 30, 60) else base.waterfall_minutes,
                                server_home=home.strip().lower() if isinstance(home, str) else "",
                                clips_enabled=raw.get("clips_enabled") is not False, clips_days=clips_days,
                                night_enabled=raw.get("night_enabled") is True,
                                night_start=clock("night_start", base.night_start),
                                night_end=clock("night_end", base.night_end),
                                night_volume=night_volume, night_dim=raw.get("night_dim") is not False,
                                night_saved_volume=saved_volume, led_brightness=led_brightness,
                                mic_rj45_gain_db=rj45,
                                language=language, tx_warning_seconds=tx_warning,
                                rx_bass_db=tone("rx_bass_db"), rx_treble_db=tone("rx_treble_db"),
                                min_call_seconds=min_call, fullscreen=bool(raw.get("fullscreen", True)),
                                volume_step=step, last_channel=channel,
                                setup_requested=raw.get("setup_requested") is True,
                                knob_reverse=raw.get("knob_reverse") is True,
                                voice_enabled=raw.get("voice_enabled") is True,
                                voice_wake_word=raw.get("voice_wake_word") is not False,
                                voice_echo=raw.get("voice_echo") is not False,
                                voice_feedback=raw.get("voice_feedback") if raw.get("voice_feedback")
                                in FEEDBACK_MODES else base.voice_feedback)

    def update(self, **changes) -> DigiFunkSettings:
        self.settings = replace(self.settings, **changes)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self.settings), ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(self.path)
        return self.settings
