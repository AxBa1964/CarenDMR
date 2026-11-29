"""Kopfloser Tastatur-Betrieb der Box: ``python main.py --box-keypad``.

Startet Empfang (Funkkern), die GPIO-Tasten und die Sprachansagen. Von Hand
gestartet; der Autostart beim Booten (systemd) kommt in 0.2.1.120.

Hardwarenah – wird nicht durch Unit-Tests abgedeckt; die Logik (Gesten, Aktionen,
Ansager, Konfiguration, Stimmenwahl) ist einzeln getestet. ``build_voice`` ist
bewusst hardwarefrei und mitgetestet.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from .announce import Announcer, EspeakVoice, PiperVoice, Voice
from .config import TtsConfig, load_keypad_config
from .controller import KeypadController

TICK_INTERVAL = 0.02


def build_voice(tts: TtsConfig, *, device_index: int | None = None,
                say: Callable[[str], None] = print) -> Voice:
    """Wählt Piper, wenn ein Stimmmodell vorliegt, sonst espeak-ng (Rückfall)."""
    if tts.engine == "piper" and tts.piper_model:
        model = Path(tts.piper_model)
        if model.is_file():
            config = Path(tts.piper_config) if tts.piper_config else None
            say(f"Sprachausgabe: Piper ({model.name}).")
            return PiperVoice(model, config_path=config, device_index=device_index)
        say("Piper-Stimmmodell nicht gefunden – nutze espeak-ng.")
    say("Sprachausgabe: espeak-ng.")
    return EspeakVoice(device_index=device_index, language=tts.espeak_language,
                       words_per_minute=tts.espeak_wpm)


def _make_confirm_tone(device_index: int | None) -> Callable[[], None]:
    """Kurzer Doppel-Piep als Quittung (über die USB-Soundkarte, mit Ratenanpassung)."""
    import threading

    def tone() -> None:
        try:
            import numpy as np

            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            from .announce import play_audio

            beep = np.concatenate([make_tone(880, 0.08), make_tone(1175, 0.08)])
            play_audio(beep, SAMPLE_RATE, device_index=device_index, stop=threading.Event())
        except Exception:
            pass
    return tone


def _make_ptt_tone(device_index: int | None) -> Callable[[], None]:
    """Kurzer, klarer „jetzt sprechen"-Piep (spielt vor dem Öffnen des Mikrofons)."""
    import threading

    def tone() -> None:
        try:
            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            from .announce import play_audio

            beep = make_tone(1000, 0.14, amplitude=0.4)
            play_audio(beep, SAMPLE_RATE, device_index=device_index, stop=threading.Event())
        except Exception:
            pass
    return tone


def _make_ptt_end_tone(device_index: int | None) -> Callable[[], None]:
    """Doppelton „zurück auf Empfang" (spielt nach dem Schließen des Mikrofons)."""
    import threading

    def tone() -> None:
        try:
            import numpy as np

            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            from .announce import play_audio

            # Zwei klar getrennte Töne (tiefer als der Start-Piep), damit man den
            # Doppelton deutlich als „zurück auf Empfang" erkennt.
            gap = np.zeros(int(SAMPLE_RATE * 0.11), dtype="float32")
            beep = np.concatenate([
                make_tone(620, 0.1, amplitude=0.45), gap,
                make_tone(620, 0.1, amplitude=0.45),
            ])
            play_audio(beep, SAMPLE_RATE, device_index=device_index, stop=threading.Event())
        except Exception:
            pass
    return tone


def _make_shutdown_tone(device_index: int | None) -> Callable[[], None]:
    """Deutlicher, absteigender Ton beim Herunterfahren (letztes hörbare Signal)."""
    import threading

    def tone() -> None:
        try:
            import numpy as np

            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            from .announce import play_audio

            gap = np.zeros(int(SAMPLE_RATE * 0.05), dtype="float32")
            beep = np.concatenate([
                make_tone(700, 0.12, amplitude=0.45), gap,
                make_tone(500, 0.12, amplitude=0.45), gap,
                make_tone(350, 0.18, amplitude=0.45),
            ])
            play_audio(beep, SAMPLE_RATE, device_index=device_index, stop=threading.Event())
        except Exception:
            pass
    return tone


def _make_vibration(gpio_pin: int) -> tuple[Callable[[], None], Callable[[], None]]:
    """Gibt (pulse, close) für das Vibrationsmodul zurück; leer, wenn kein GPIO."""
    try:
        from gpiozero import OutputDevice

        motor = OutputDevice(gpio_pin, active_high=True, initial_value=False)
    except Exception:
        return (lambda: None), (lambda: None)

    import threading

    def pulse() -> None:
        def run() -> None:
            try:
                motor.on()
                time.sleep(0.15)
                motor.off()
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def close() -> None:
        try:
            motor.close()
        except Exception:
            pass

    return pulse, close


def _make_admin_starter(project_root: Path, say: Callable[[str], None]):
    """Liefert (start, close): startet die Web-Verwaltung in einem Thread.

    Dank dmix läuft sie neben dem Funk. ``start`` ist idempotent und gibt eine
    kurze Adresse für die Ansage zurück.
    """
    import threading

    from carendmr.box.web.server import DEFAULT_PORT, make_server

    from .status_info import box_status, spoken_ip

    state: dict[str, object] = {"server": None}

    def start() -> str:
        if state["server"] is not None:
            return f"Läuft schon. Adresse carendmr-box.local, Port {DEFAULT_PORT}."
        server = make_server(project_root, port=DEFAULT_PORT)   # OSError → Aufrufer meldet
        threading.Thread(target=server.serve_forever, name="CarenDMR-BoxWeb", daemon=True).start()
        state["server"] = server
        say(f"Web-Verwaltung läuft: http://carendmr-box.local:{DEFAULT_PORT}")
        ip = box_status().ip_address
        where = f"Adresse carendmr-box.local, Port {DEFAULT_PORT}."
        return f"{where} IP {spoken_ip(ip)}." if ip else where

    def close() -> None:
        server = state.get("server")
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
            state["server"] = None

    return start, close


def run_box_keypad(project_root: Path, *, say: Callable[[str], None] = print) -> int:
    from carendmr.application.station_settings_service import StationSettingsService
    from carendmr.box import system_control
    from carendmr.box.favorites import BoxFavoritesService
    from carendmr.box.operation import BoxOperation, default_talkgroup

    from .actions import BoxKeypadActions
    from .gpio_source import GpioButtonSource

    station = StationSettingsService(project_root)
    try:
        station.load()
    except Exception:
        say("Die DMR-Station ist noch nicht eingerichtet. "
            "Bitte zuerst in der Web-Verwaltung (python main.py --box-web) ausfüllen.")
        return 2

    config = load_keypad_config(project_root)
    # Ansagen laufen über das ALSA-Standardgerät (device=None). So greift ein
    # eingerichtetes dmix und Ansage + Empfang teilen sich die Soundkarte. Ohne
    # dmix kann die Ansage nicht gleichzeitig mit dem Empfang spielen (ALSA lässt
    # pro Karte nur ein Programm) – siehe docs/CARENDMR_BOX_PI_EINRICHTUNG.md 8.4.
    device_index = None

    voice = build_voice(config.tts, device_index=device_index, say=say)
    vib_pulse, vib_close = _make_vibration(config.vibration_gpio)
    announcer = Announcer(voice, tone=_make_confirm_tone(device_index), vibration=vib_pulse)

    try:
        # Keine Sende-Ansagen (Lautsprecher darf beim Senden nicht sprechen) und
        # keine ausführlichen Verbindungs-Ansagen des Funkkerns – die Tastatur sagt
        # kurz selbst Bescheid, damit sich nichts überlagert.
        operation = BoxOperation(project_root, say=announcer.announce,
                                 announce_tx=False, announce_connect=False)
    except Exception as error:
        say(f"Funkkern konnte nicht gestartet werden: {error}")
        announcer.close()
        vib_close()
        return 2

    # Empfang während einer Ansage kurz stummschalten (Ducking), damit die Ansage
    # klar zu hören ist; danach wieder aufmachen.
    def duck(active: bool) -> None:
        try:
            # Während des Sendens kümmert sich der Halbduplex-Betrieb selbst um die
            # Stummschaltung – hier dann nicht eingreifen.
            if operation.transmitting:
                return
            rx = operation._core.receive_service
            rx.mute_audio_output() if active else rx.unmute_audio_output()
        except Exception:
            pass
    announcer.on_speaking = duck

    favorites = BoxFavoritesService(project_root)
    admin_start, admin_close = _make_admin_starter(project_root, say)
    actions = BoxKeypadActions(
        operation, favorites, announcer,
        volume_step_percent=config.volume_step_percent,
        shutdown_action=system_control.shutdown,
        vibrate=vib_pulse,
        ptt_tone=_make_ptt_tone(device_index),
        ptt_end_tone=_make_ptt_end_tone(device_index),
        signal_before_tx=config.behavior.signal_before_tx,
        signal_after_tx=config.behavior.signal_after_tx,
        talkgroup_mode=config.behavior.talkgroup_announce,
        volume_levels=config.behavior.volume_levels,
        admin_action=admin_start,
        duck=duck,
        shutdown_tone=_make_shutdown_tone(device_index),
    )
    controller = KeypadController(actions)

    try:
        source = GpioButtonSource(config.gpio, controller.feed)
    except Exception as error:
        say(f"GPIO-Tasten nicht verfügbar: {error}. "
            "Auf dem Pi installieren: .venv/bin/pip install gpiozero lgpio")
        operation.close()
        announcer.close()
        vib_close()
        return 2
    for name, pin, error in source.errors:
        say(f"Taste {name} (GPIO{pin}) konnte nicht belegt werden: {error}")

    # Begrüßung zuerst (Soundkarte noch frei), dann auf einer Start-Talkgroup
    # verbinden, damit sofort Empfang läuft.
    announcer.announce("Box bereit. Tasten sind aktiv.")
    # Mikrofon einmal aufwärmen, damit der erste PTT die ersten Wörter nicht verliert.
    try:
        operation.warm_up_microphone()
    except Exception:
        pass
    try:
        operation.connect(default_talkgroup(project_root))
    except Exception as error:
        say(f"Startverbindung fehlgeschlagen: {error}")

    say("CarenDMR-Box läuft (Tasten aktiv). Beenden mit Strg+C.")
    try:
        while True:
            controller.tick(time.monotonic())
            time.sleep(TICK_INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        source.close()
        admin_close()
        operation.close()
        announcer.close()
        vib_close()
        say("Box-Tastenbetrieb beendet.")
    return 0
