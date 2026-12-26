"""Kopfloser Tastatur-Betrieb der Box: ``python main.py --box-keypad``.

Startet Empfang (Funkkern), die GPIO-Tasten und die Sprachansagen. Von Hand
gestartet; der Autostart beim Booten (systemd) kommt in 0.2.1.120.

Hardwarenah – wird nicht durch Unit-Tests abgedeckt; die Logik (Gesten, Aktionen,
Ansager, Konfiguration, Stimmenwahl) ist einzeln getestet. ``build_voice`` ist
bewusst hardwarefrei und mitgetestet.
"""
from __future__ import annotations

import logging
import logging.handlers
import os
import threading
import time
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.box.keypad")


def _setup_logging(project_root: Path) -> None:
    """Logging in Datei (logs/box_keypad.log, rotierend) und auf die Konsole/journal."""
    if _log.handlers:
        return
    _log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    try:
        logdir = Path(project_root) / "logs"
        logdir.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            logdir / "box_keypad.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(fmt)
        _log.addHandler(handler)
    except Exception:
        pass
    stream = logging.StreamHandler()
    stream.setFormatter(fmt)
    _log.addHandler(stream)

from .announce import Announcer, EspeakVoice, ResidentPiperVoice, Voice
from .config import TtsConfig, load_keypad_config
from .controller import KeypadController

TICK_INTERVAL = 0.02
# Beendet sich die Box im verwalteten Modus (Dienst-Wrapper) über die Aus-Taste,
# gibt sie diesen Code zurück; das Startscript spielt dann den Abschalt-Ton und
# fährt erst danach herunter.
SHUTDOWN_EXIT_CODE = 42


def play_shutdown_signal(project_root: Path) -> int:
    """Spielt den Abschalt-Ton (vom Dienst-Wrapper aufgerufen, nachdem die Box
    beendet ist). Gibt immer 0 zurück; ohne Audiogerät passiert nichts.

    Hier ist die Box-Software bereits beendet, die Karte also frei – deshalb
    direkt über ``sd.play`` (Standard-Player), nicht über den Mischer.
    """
    from .announce import default_player

    _make_shutdown_tone(default_player(None))()
    return 0


def build_voice(tts: TtsConfig, *, device_index: int | None = None,
                say: Callable[[str], None] = print, player=None) -> Voice:
    """Wählt Piper, wenn ein Stimmmodell vorliegt, sonst espeak-ng (Rückfall).

    ``player`` leitet die Ansage-Wiedergabe um (in der Box in den EINEN Mischer-
    Ausgang statt in einen eigenen ``sd.play``-Strom).
    """
    if tts.engine == "piper" and tts.piper_model:
        model = Path(tts.piper_model)
        if not model.is_file():
            say(f"Piper-Stimmmodell nicht gefunden ({model}) – nutze espeak-ng.")
        else:
            config = Path(tts.piper_config) if tts.piper_config else None
            try:
                # Modell einmal laden (resident); das ist zugleich der Selbsttest.
                resident = ResidentPiperVoice(model, config_path=config, player=player,
                                              device_index=device_index)
            except Exception as error:  # piper fehlt, Modell unlesbar, …
                say(f"Piper nicht ladbar – nutze espeak-ng. Grund: {error}")
            else:
                ok, error = resident.selftest()
                if ok:
                    say(f"Sprachausgabe: Piper ({model.name}, resident – Modell einmal geladen).")
                    return resident
                say(f"Piper-Selbsttest fehlgeschlagen – nutze espeak-ng. Grund: {error}")
    say("Sprachausgabe: espeak-ng.")
    return EspeakVoice(device_index=device_index, language=tts.espeak_language,
                       words_per_minute=tts.espeak_wpm, player=player)


def _scaled_player(play, gain: Callable[[], float]):
    """Spieler, der jeden Ton mit ``gain()`` abschwächt (0 oder weniger: Ton entfällt).

    ``play(samples, rate, stop, factor)`` – der Faktor wirkt im Mischer nach der Angleichung."""

    def player(samples, src_rate, stop) -> None:
        try:
            factor = float(gain())
        except Exception:
            factor = 1.0
        if factor <= 0.0:
            return
        play(samples, src_rate, stop, factor)
    return player


def _make_confirm_tone(play) -> Callable[[], None]:
    """Kurzer Doppel-Piep als Quittung (über den gemeinsamen Ausgang)."""

    def tone() -> None:
        try:
            import numpy as np

            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            beep = np.concatenate([make_tone(880, 0.08), make_tone(1175, 0.08)])
            play(beep, SAMPLE_RATE, threading.Event())
        except Exception:
            pass
    return tone


def _make_ptt_tone(play) -> Callable[[], None]:
    """Kurzer, klarer „jetzt sprechen"-Piep (spielt vor dem Öffnen des Mikrofons)."""

    def tone() -> None:
        try:
            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            beep = make_tone(1000, 0.14, amplitude=0.4)
            play(beep, SAMPLE_RATE, threading.Event())
        except Exception:
            pass
    return tone


def _make_ptt_end_tone(play) -> Callable[[], None]:
    """Doppelton „zurück auf Empfang" (spielt nach dem Schließen des Mikrofons)."""

    def tone() -> None:
        try:
            import numpy as np

            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            # Zwei klar getrennte Töne (tiefer als der Start-Piep), damit man den
            # Doppelton deutlich als „zurück auf Empfang" erkennt.
            gap = np.zeros(int(SAMPLE_RATE * 0.11), dtype="float32")
            beep = np.concatenate([
                make_tone(620, 0.1, amplitude=0.45), gap,
                make_tone(620, 0.1, amplitude=0.45),
            ])
            play(beep, SAMPLE_RATE, threading.Event())
        except Exception:
            pass
    return tone


def _make_shutdown_tone(play) -> Callable[[], None]:
    """Deutlicher, absteigender Ton beim Herunterfahren (letztes hörbare Signal)."""

    def tone() -> None:
        try:
            import numpy as np

            from carendmr.box.selftest import SAMPLE_RATE, make_tone

            gap = np.zeros(int(SAMPLE_RATE * 0.05), dtype="float32")
            beep = np.concatenate([
                make_tone(700, 0.12, amplitude=0.45), gap,
                make_tone(500, 0.12, amplitude=0.45), gap,
                make_tone(350, 0.18, amplitude=0.45),
            ])
            play(beep, SAMPLE_RATE, threading.Event())
        except Exception:
            pass
    return tone


def _make_vibration(gpio_pin: int) -> tuple[Callable[[], None], Callable[[], None]]:
    """Gibt (pulse, close) für das Vibrationsmodul zurück; leer, wenn kein GPIO."""
    try:
        from gpiozero import OutputDevice

        motor = OutputDevice(gpio_pin, active_high=True, initial_value=False)
    except Exception as error:
        # Sonst fehlt die Vibration still (0.2.1.187: Meldung ins Journal).
        _log.warning("Vibration (GPIO%s) nicht verfügbar: %s", gpio_pin, error)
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


def _make_admin_starter(project_root: Path, say: Callable[[str], None], *, receive_service=None):
    """Liefert (start, close, attach): startet die Web-Verwaltung in einem Thread.

    Sie läuft über denselben Prozess neben dem Funk. ``start`` ist idempotent und
    gibt eine kurze Adresse für die Ansage zurück. ``receive_service`` wird an die
    Web-App gereicht, damit der Monitor den aktuellen Sprecher live zeigt.
    ``attach(rx)`` reicht den Empfangsdienst nach, wenn die Web-Verwaltung schon
    vor dem Funk lief (Box ohne DMR-Station, 0.2.1.188) – die Anmeldung im Browser
    bleibt dabei bestehen.
    """
    import threading

    from carendmr.box.web.server import DEFAULT_PORT, make_server

    from .status_info import box_status, spoken_ip

    state: dict[str, object] = {"server": None, "rx": receive_service, "maintenance": None}

    def start() -> str:
        if state["server"] is not None:
            return f"Läuft schon. Adresse carendmr-box.local, Port {DEFAULT_PORT}."
        server = make_server(project_root, port=DEFAULT_PORT,
                             receive_service=state["rx"],
                             maintenance=state["maintenance"])   # OSError → Aufrufer meldet
        threading.Thread(target=server.serve_forever, name="CarenDMR-BoxWeb", daemon=True).start()
        state["server"] = server
        say(f"Web-Verwaltung läuft: http://carendmr-box.local:{DEFAULT_PORT}")
        return admin_address()

    def admin_address() -> str:
        ip = box_status().ip_address
        where = f"Adresse carendmr-box.local, Port {DEFAULT_PORT}."
        return f"{where} IP {spoken_ip(ip)}." if ip else where

    def attach(rx=None, *, maintenance=None) -> None:
        if rx is not None:
            state["rx"] = rx
        if maintenance is not None:
            state["maintenance"] = maintenance
        server = state.get("server")
        if server is not None:
            try:
                if rx is not None:
                    server.box_app.attach_receive_service(rx)  # type: ignore[attr-defined]
                if maintenance is not None:
                    server.box_app.attach_maintenance(maintenance)  # type: ignore[attr-defined]
            except Exception:
                pass

    def close() -> None:
        server = state.get("server")
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
            state["server"] = None

    return start, close, attach


# Box ohne DMR-Station (0.2.1.188): Web-Verwaltung anbieten und warten.
STATION_POLL_SECONDS = 5.0
STATION_REMINDER_SECONDS = 600.0


def wait_for_station(
    load: Callable[[], object],
    *,
    start_admin: Callable[[], str],
    announce: Callable[[str], None],
    wait: Callable[[float], bool],
    poll_seconds: float = STATION_POLL_SECONDS,
    reminder_seconds: float = STATION_REMINDER_SECONDS,
) -> bool:
    """Wartet, bis die DMR-Station eingerichtet ist; die Web-Verwaltung läuft dabei.

    ``load`` wirft, solange keine Station gespeichert ist. ``wait(sekunden)`` gibt
    True zurück, wenn abgebrochen werden soll (Strg+C/Dienst-Ende). Ergebnis: True,
    sobald die Station geladen werden kann; False bei Abbruch. Die Ansage nennt die
    Adresse und wird alle ``reminder_seconds`` wiederholt.
    """
    try:
        load()
        return True
    except Exception:
        pass
    try:
        where = start_admin()
    except Exception as error:
        _log.warning("Web-Verwaltung ohne Station nicht gestartet: %s", error)
        where = ""
    text = ("Die DMR-Station ist noch nicht eingerichtet. Bitte in der Web-Verwaltung "
            "unter Station eintragen. " + where).strip()
    since_reminder = reminder_seconds  # sofort einmal ansagen
    while True:
        if since_reminder >= reminder_seconds:
            announce(text)
            since_reminder = 0.0
        if wait(poll_seconds):
            return False
        since_reminder += poll_seconds
        try:
            load()
        except Exception:
            continue
        announce("Die DMR-Station ist eingerichtet. Die Box startet.")
        return True


def _make_voice_service(project_root: Path, voice_config, dmr_operation, actions_ref: dict):
    """Spracherkennung (◀ + ▶ halten, 0.2.1.208) – oder None, wenn ausgeschaltet.

    Fehlen Vosk oder das Modell, wird der Dienst trotzdem gebaut: Der Tastengriff
    sagt dann den Grund an („… nicht eingerichtet …“). Das Modell wird im
    Hintergrund vorgeladen, damit der erste Befehl nicht warten muss.
    """
    if not voice_config.enabled:
        return None
    from carendmr.box.voice.recognizer import VoskRecognizer, resolve_model_path
    from carendmr.box.voice.service import VoiceCommandService

    recognizer = VoskRecognizer(resolve_model_path(project_root, voice_config.model),
                                use_grammar=voice_config.grammar,
                                min_confidence=voice_config.min_confidence)

    def preload() -> None:
        try:
            recognizer.load()
            _log.info("Spracherkennung bereit")
        except Exception as error:
            _log.info("Spracherkennung nicht verfügbar: %s", error)

    threading.Thread(target=preload, daemon=True, name="box-voice-load").start()

    def record(stop, max_seconds):
        # Immer das DMR-Mikrofon (BoxOperation); im FM-Netz gleiche Hardware.
        return dmr_operation.record_microphone(stop, max_seconds)

    def favorites():
        actions = actions_ref.get("actions")
        return actions.voice_favorites() if actions is not None else []

    def gain():
        return dmr_operation.microphone_gain

    def confirm_words():
        actions = actions_ref.get("actions")
        return bool(actions is not None and actions.update_pending)

    return VoiceCommandService(record, recognizer, favorites=favorites, gain=gain,
                               confirm_words=confirm_words,
                               max_seconds=voice_config.max_seconds)


# Update-Ansage beim Start (0.2.1.213): höchstens so lange warten, bis sie
# ausgesprochen ist, dann erst verbinden.
UPDATE_ANNOUNCE_WAIT = 60.0
# Verbindungswächter (0.2.1.212): Prüfabstand und Zeit ohne Antwort vom Server.
WATCH_INTERVAL = 2.0
LINK_TIMEOUT_SECONDS = 30.0


def _make_update_offer(project_root: Path, announcer):
    """``UpdateOffer`` der Box: nach „Ja“ erst ausreden lassen, dann Dienst neu starten."""
    from carendmr.box import system_control
    from carendmr.box.update_offer import UpdateOffer

    def restart() -> None:
        def run() -> None:
            deadline = time.monotonic() + 30.0
            while announcer.busy and time.monotonic() < deadline:
                time.sleep(0.2)
            time.sleep(1.0)
            try:
                system_control.restart_service()
            except Exception as error:
                _log.warning("Neustart nach Update fehlgeschlagen: %s", error)
                announcer.announce("Bitte die Box einmal neu starten.", interrupt=False)

        threading.Thread(target=run, daemon=True, name="box-update-restart").start()

    return UpdateOffer(project_root=project_root, restart=restart)


def announce_update_before_connect(update_offer, announcer, *,
                                   max_wait: float = UPDATE_ANNOUNCE_WAIT,
                                   sleep: Callable[[float], None] = time.sleep,
                                   clock: Callable[[], float] = time.monotonic) -> bool:
    """Beim Start VOR dem Verbinden nach einem Update sehen (0.2.1.213).

    Gibt es eins, wird es angesagt und abgewartet, bis die Ansage vorbei ist –
    erst danach läuft der Empfang. Ohne Update oder ohne Internet (kurze
    Zeitgrenze) geht es sofort weiter. Gewartet wird nicht auf Carens Antwort:
    „Ja“ geht noch 5 Minuten lang, auch während des Empfangs.
    """
    text = update_offer.check(quiet=True, quick=True)
    if not text:
        return False
    announcer.announce(text, interrupt=False)
    deadline = clock() + max_wait
    while announcer.busy and clock() < deadline:
        sleep(0.2)
    return True


def run_box_keypad(project_root: Path, *, say: Callable[[str], None] = print,
                   hardware=None) -> int:
    """Box-Tastenbetrieb. ``hardware`` (``BoxHardware``) ersetzt die Pi-Bausteine,
    z. B. im PC-Simulator (0.2.1.363); ohne Angabe gilt unverändert der Pi."""
    from carendmr.application.station_settings_service import StationSettingsService
    from carendmr.box import system_control
    from carendmr.box.hardware import PI_HARDWARE, NoTailscale
    from carendmr.box.operation import BoxOperation, default_talkgroup

    from .actions import BoxKeypadActions
    from .gpio_source import GpioButtonSource

    hw = hardware or PI_HARDWARE
    _setup_logging(project_root)
    _log.info("Box-Tastenbetrieb startet%s", "" if hardware is None else " (andere Hardware-Schicht)")

    # WLAN-Ansagen (Onboarding/Datei) mit der schönen Stimme (Piper) sprechen, nicht
    # mit dem roboterhaften espeak. Die Stimme wird nur bei Bedarf geladen (auf
    # normalen Boots ohne WLAN-Meldung fällt kein Ladeaufwand an); der gemeinsame
    # Mixer existiert hier noch nicht, daher über den Standard-Player (sd.play) –
    # zu diesem Zeitpunkt läuft noch keine zweite Audioausgabe, also kein Konflikt.
    _wlan_voice: dict = {}

    def wlan_announce(text: str) -> None:
        if "voice" not in _wlan_voice:
            try:
                _wlan_voice["voice"] = build_voice(
                    load_keypad_config(project_root).tts, say=lambda *_: None)
            except Exception:
                _wlan_voice["voice"] = None
        voice = _wlan_voice["voice"]
        if voice is not None:
            try:
                voice.speak(text, threading.Event())
                return
            except Exception:
                pass
        from carendmr.box.wifi import _speak_best_effort
        _speak_best_effort(text)

    # Nur auf der echten Box (im Simulator aus, 0.2.1.363).
    if hw.network_setup:
        # Sicherheitsnetz / Onboarding: Liegt eine WLAN-Datei auf der Boot-Partition
        # (am PC editierbar), damit verbinden und die Datei löschen. Läuft vor allem
        # anderen, blockiert nie.
        try:
            from carendmr.box.wifi import apply_boot_wifi_file

            apply_boot_wifi_file(speak=wlan_announce, out=lambda m: _log.info("WLAN-Datei: %s", m))
        except Exception as error:
            _log.warning("WLAN-Datei konnte nicht angewendet werden: %s", error)

        # Automatisches WLAN-Onboarding: ist nach kurzer Wartezeit kein WLAN da, öffnet
        # die Box den Einrichtungs-Hotspot + Setup-Seite und wartet, bis verbunden ist.
        # Blockiert nur bei fehlendem WLAN; mit WLAN kehrt es sofort zurück.
        try:
            from carendmr.box.onboarding import run_box_onboarding

            run_box_onboarding(project_root, announce=wlan_announce,
                               out=lambda m: _log.info("Onboarding: %s", m))
        except Exception as error:
            _log.warning("WLAN-Onboarding übersprungen: %s", error)

    # Web-Verwaltung früh anlegen: Fehlt die DMR-Station (frische Karte), läuft sie
    # schon jetzt, damit man die Station im Browser eintragen kann (0.2.1.188).
    admin_start, admin_close, admin_attach = _make_admin_starter(project_root, say)
    station = StationSettingsService(project_root)
    stop_waiting = threading.Event()

    def _wait(seconds: float) -> bool:
        try:
            if hw.stop_event is not None:
                return hw.stop_event.wait(seconds)
            return stop_waiting.wait(seconds)
        except KeyboardInterrupt:
            return True

    try:
        # Nur FM (Simulator für Prüfer ohne DMR-Zugang): keine DMR-Station nötig.
        if not hw.start_in_second_network:
            station.load()
    except Exception:
        _log.warning("DMR-Station nicht eingerichtet – Web-Verwaltung läuft, warte")
        say("Die DMR-Station ist noch nicht eingerichtet. Web-Verwaltung: "
            "http://carendmr-box.local:8080 → Station.")
        if not wait_for_station(station.load, start_admin=admin_start,
                                announce=wlan_announce, wait=_wait):
            admin_close()
            return 0

    config = load_keypad_config(project_root)

    # EIN Ausgabe-Besitzer der Soundkarte (wie der stabile PC-Pfad: ein Strom, selbst
    # gemischt). Empfang UND Ansagen/Töne laufen durch denselben Strom – so
    # konkurrieren nicht zwei ALSA-Clients um die Karte (kein dmix-Gezerre mehr,
    # das den Empfang verzerrte oder die Ansage stottern ließ). Gerät/Rate werden
    # unten aus demselben Ausgang übernommen, den der Funkkern ohnehin wählt.
    from carendmr.box.audio_output import BoxMixerOutput

    mixer = BoxMixerOutput()

    def box_player(samples, src_rate, stop) -> None:
        # Ansage/Ton in die Ansage-Lane schreiben und blockierend abspielen (wie
        # früher sd.wait): so arbeitet der Ansager seine Texte nacheinander ab.
        mixer.play_announcement(samples, src_rate, stop=stop, block=True)

    # Töne (Quittung, PTT, Abschalten) laufen über ``tone_player``. Ohne ``tone_gain``
    # ist das genau ``box_player`` – das Verhalten bleibt dann unverändert.
    tone_player = box_player if hw.tone_gain is None else _scaled_player(
        lambda samples, rate, stop, factor: mixer.play_announcement(
            samples, rate, stop=stop, block=True, gain=factor),
        hw.tone_gain)

    if hw.voice is not None:
        voice = hw.voice(config.tts, box_player, say)
    else:
        voice = build_voice(config.tts, device_index=None, say=say, player=box_player)
    vib_pulse, vib_close = (hw.vibration or _make_vibration)(config.vibration_gpio)
    announcer = Announcer(voice, tone=_make_confirm_tone(tone_player), vibration=vib_pulse)

    try:
        # Keine Sende-Ansagen (Lautsprecher darf beim Senden nicht sprechen) und
        # keine ausführlichen Verbindungs-Ansagen des Funkkerns – die Tastatur sagt
        # kurz selbst Bescheid, damit sich nichts überlagert.
        operation = BoxOperation(project_root, say=announcer.announce,
                                 announce_tx=False, announce_connect=False)
        operation.set_link_timeout(LINK_TIMEOUT_SECONDS)
    except Exception as error:
        say(f"Funkkern konnte nicht gestartet werden: {error}")
        announcer.close()
        vib_close()
        admin_close()
        return 2

    # Den EINEN Ausgang auf dasselbe Gerät/dieselbe Rate stellen, die der Funkkern
    # für den Empfang wählt (``create_pcm_output``), dann RX in die RX-Lane dieses
    # Ausgangs leiten und den Strom öffnen – vor der Begrüßung, damit sie hörbar ist.
    try:
        rx_service = operation._core.receive_service
        probe = operation._core.audio_send_service.create_pcm_output()
        mixer.configure_device(
            getattr(probe, "_output_device_index", None),
            getattr(probe, "_output_sample_rate", None),
        )
        mixer.attach_receive_service(rx_service)
        rx_service.set_output_factory(mixer.rx_output_factory())
        mixer.start()
    except Exception as error:
        say(f"Audio-Ausgang konnte nicht geöffnet werden: {error}")
        operation.close()
        announcer.close()
        vib_close()
        admin_close()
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

    # Gespeicherte Empfangs-Einstellungen beim Start anwenden, damit sie einen
    # Neustart überleben: AGC (an/aus) UND die Empfangslautstärke. Der Mixer liest
    # beides live aus dem Empfangsdienst; ohne diese Zeilen stünde nach dem Booten
    # wieder der Standard (AGC an, Lautstärke 100 %).
    try:
        from carendmr.box.audio_settings import BoxAudioSettings

        settings = BoxAudioSettings(project_root)
        operation.set_agc_enabled(settings.agc_enabled())
        operation.set_output_volume_percent(settings.output_volume_percent())
        _log.info("Audio-Einstellungen angewendet: AGC=%s, Lautstärke=%s%%",
                  settings.agc_enabled(), settings.output_volume_percent())
    except Exception as error:
        _log.warning("Audio-Einstellungen nicht angewendet: %s", error)

    # Verwalteter Modus (vom Dienst-Wrapper gesetzt): Die Box fährt NICHT selbst
    # herunter, sondern beendet sich sauber; das Startscript spielt dann den
    # Abschalt-Ton und fährt erst danach den Pi herunter – so kommt der Ton
    # zuverlässig, nachdem die Box-Software beendet ist.
    managed = os.environ.get("CARENDMR_BOX_MANAGED") == "1"
    shutdown_requested = threading.Event()
    if hw.shutdown is not None:
        # Andere Hardware-Schicht (Simulator): eigenes „Ausschalten“, Ton wie an der Box.
        from .actions import DEFAULT_SHUTDOWN_MESSAGE
        shutdown_action = hw.shutdown
        shutdown_tone = _make_shutdown_tone(tone_player)
        shutdown_message = DEFAULT_SHUTDOWN_MESSAGE
    elif managed:
        shutdown_action: Callable[[], None] = shutdown_requested.set
        shutdown_tone = None  # übernimmt das Startscript nach dem Beenden
        # Das Startscript sichert die Daten (sync) VOR dem Ton – nach dem Ton darf
        # der Strom gezogen werden, auch wenn die grüne Lampe noch blinkt.
        shutdown_message = ("Die Box wird heruntergefahren. Nach dem Ton können Sie "
                            "den Strom ziehen.")
        if hw.shutdown_message:                # eigener Text (anderes Gerät, 0.2.1.447)
            shutdown_message = hw.shutdown_message
    else:
        shutdown_action = system_control.shutdown
        shutdown_tone = _make_shutdown_tone(tone_player)
        from .actions import DEFAULT_SHUTDOWN_MESSAGE
        shutdown_message = DEFAULT_SHUTDOWN_MESSAGE

    # DMR/FM wie bisher, YSF in eigener Datei (0.2.1.353).
    from carendmr.box.ysf_favorites import BoxFavorites

    favorites = BoxFavorites(project_root)
    admin_attach(operation._core.receive_service)

    # Info + Kreis zusammen: WLAN-Einrichtungs-Hotspot (0.2.1.189). Die Setup-Seite
    # braucht Port 8080 → Web-Verwaltung so lange aus; danach wieder an und die
    # Talkgroup neu verbinden (die Funkverbindung ist durch den Hotspot weg).
    from .hotspot import KeypadHotspot

    def _reconnect_radio(why: str) -> None:
        try:
            active = switcher.operation   # DMR, YSF oder FM, je nach aktivem Netz
            if active.talkgroup is None:
                active.connect(default_talkgroup(project_root))
            else:
                active.connect(active.talkgroup, active.timeslot or 2, active.call_type)
        except Exception as error:
            _log.warning("Neu verbinden nach %s fehlgeschlagen: %s", why, error)

    def _after_hotspot() -> None:
        try:
            from carendmr.box.onboarding import wait_for_connection
            from carendmr.box.wifi import WifiManager

            wait_for_connection(WifiManager(), timeout=30.0)
        except Exception:
            pass
        try:
            admin_start()
        except Exception as error:
            _log.warning("Web-Verwaltung nach Hotspot nicht gestartet: %s", error)
        _reconnect_radio("Hotspot")

    hotspot = KeypadHotspot(project_root, announce=announcer.announce,
                            before=admin_close, after=_after_hotspot)

    # X doppelt: Netz DMR ↔ FM-Funknetz (0.2.1.196, FM nur Empfang). Der FM-Ton läuft
    # durch dieselbe Empfangs-Lane des Mischers wie DMR.
    from carendmr.box.fm_operation import BoxNetworkSwitcher, make_fm_operation
    from carendmr.box.talkgroup_names import TalkgroupNames

    actions_ref: dict = {}

    def _fm_lost(reason: str) -> None:
        _log.warning("FM-Verbindung beendet: %s", reason)
        result = switcher.fm_lost()
        actions = actions_ref.get("actions")
        if result is not None and actions is not None:
            actions.set_network(result[0], result[1])
            announcer.announce(result[2])

    # Zweites Netz einstellbar (0.2.1.353): YSF (Vorgabe), FM (ausgeblendet) oder keins.
    from carendmr.box.ysf_operation import make_ysf_operation

    def _ysf_lost(reason: str) -> None:
        _log.warning("YSF-Verbindung beendet: %s", reason)
        result = switcher.ysf_lost()
        actions = actions_ref.get("actions")
        if result is not None and actions is not None:
            actions.set_network(result[0], result[1])
            announcer.announce(result[2])

    def _second_network() -> str:
        if hw.second_network is not None:
            return hw.second_network
        return load_keypad_config(project_root).behavior.second_network

    def _ysf_default() -> tuple[int, int]:
        """Erster YSF-Platz der Hotliste, sonst erster Favorit, sonst 26200 Raum 63."""
        try:
            favorites.load()
            for channel in tuple(favorites.hotlist("ysf")) + tuple(favorites.favorites("ysf")):
                if channel is not None:
                    return int(channel.talkgroup), int(channel.room or 0)
        except Exception as error:
            _log.warning("YSF-Favoriten nicht gelesen: %s", error)
        return 26200, 63

    def _ysf_spoken(reflector: int, room: int) -> str:
        for channel in favorites.favorites("ysf"):
            if int(channel.talkgroup) == int(reflector) and int(channel.room or 0) == int(room):
                name = (channel.name or "").strip()
                if name:
                    return f"{name}, Raum {room}" if room else name
        return ""

    switcher = BoxNetworkSwitcher(
        operation,
        lambda: make_fm_operation(project_root, dmr=operation, mixer=mixer, on_disconnect=_fm_lost,
                                  config_path=hw.fm_config_path, transmit=hw.fm_transmit),
        dmr_default_talkgroup=lambda: default_talkgroup(project_root),
        ysf_factory=lambda: make_ysf_operation(
            project_root, dmr=operation, mixer=mixer, callsign=station.station_callsign,
            on_disconnect=_ysf_lost,
            phonetic=lambda: load_keypad_config(project_root).behavior.callsign_phonetic),
        second_network=_second_network,
        ysf_default=_ysf_default,
        ysf_spoken=_ysf_spoken,
    )
    # Platz 4 + Kreis 3 s: Fernwartung über Tailscale (0.2.1.310). Funk so lange aus;
    # danach die zuletzt gewählte Talkgroup neu verbinden.
    from carendmr.box.remote_maintenance import RemoteMaintenance

    def _radio_off() -> None:
        active = switcher.operation
        if hasattr(active, "disconnect"):
            active.disconnect()
        else:
            active.close()

    maintenance = RemoteMaintenance(announce=announcer.announce, before=_radio_off,
                                    after=lambda: _reconnect_radio("Fernwartung"),
                                    tailscale=None if hw.remote_maintenance else NoTailscale())
    admin_attach(maintenance=maintenance)
    # Wartung überlebt keinen Neustart: Tailscale beim Start sicher aus.
    threading.Thread(target=maintenance.ensure_closed, name="CarenDMR-Fernwartung-Aus",
                     daemon=True).start()
    voice_service = _make_voice_service(project_root, config.voice, operation, actions_ref)
    update_offer = _make_update_offer(project_root, announcer) if hw.self_update else None
    actions = BoxKeypadActions(
        operation, favorites, announcer,
        volume_step_percent=config.volume_step_percent,
        shutdown_action=shutdown_action,
        vibrate=vib_pulse,
        ptt_tone=_make_ptt_tone(tone_player),
        ptt_end_tone=_make_ptt_end_tone(tone_player),
        signal_before_tx=config.behavior.signal_before_tx,
        signal_after_tx=config.behavior.signal_after_tx,
        talkgroup_mode=config.behavior.talkgroup_announce,
        volume_levels=config.behavior.volume_levels,
        admin_action=admin_start,
        duck=duck,
        shutdown_tone=shutdown_tone,
        shutdown_message=shutdown_message,
        # Bedienung live aus der Datei lesen: Web-Änderungen wirken sofort.
        behavior_provider=lambda: load_keypad_config(project_root).behavior,
        wifi_setup_action=hotspot.toggle if hw.network_setup else None,
        reboot_action=system_control.reboot if hw.reboot else None,
        network_switch=switcher.toggle,
        talkgroup_name=TalkgroupNames(project_root).lookup,
        voice=voice_service,
        updates=update_offer,
        maintenance=maintenance,
        # Info lang: Rufzeichen der Station mit ansagen (0.2.1.352).
        callsign_provider=station.station_callsign,
        second_network=_second_network,
    )
    actions_ref["actions"] = actions
    controller = KeypadController(actions)

    # Statusanzeige auf einem HDMI-Display (0.2.1.204, für Sehende). Ohne Display
    # oder ohne Pillow bleibt sie still aus; der Funk ist davon nie betroffen.
    try:
        if hw.status_display is not None:
            start_status_display = hw.status_display
        else:
            from carendmr.box.display.service import start_status_display

        stop_display = start_status_display(project_root, actions, controller)
    except Exception as error:
        _log.warning("Statusanzeige nicht gestartet: %s", error)
        stop_display = lambda message="": None  # noqa: E731

    try:
        source = (hw.button_source or GpioButtonSource)(config.gpio, controller.feed)
    except Exception as error:
        say(f"GPIO-Tasten nicht verfügbar: {error}. "
            "Auf dem Pi installieren: .venv/bin/pip install gpiozero lgpio")
        stop_display("")
        operation.close()
        announcer.close()
        mixer.close()
        vib_close()
        admin_close()
        return 2
    for name, pin, error in source.errors:
        say(f"Taste {name} (GPIO{pin}) konnte nicht belegt werden: {error}")

    # Web-Verwaltung sofort starten – immer im Browser erreichbar (ohne Affengriff);
    # der Dreifachklick sagt dann nur noch die Adresse an.
    try:
        admin_start()
    except Exception as error:
        say(f"Web-Verwaltung nicht gestartet: {error}")

    # Begrüßung (über den gemeinsamen Ausgang), dann auf einer Start-Talkgroup
    # verbinden, damit sofort Empfang läuft.
    announcer.announce("Box bereit. Tasten sind aktiv.")
    # Erst nach einem Update sehen und es ansagen, dann verbinden (0.2.1.213):
    # sonst spräche die Update-Ansage in den schon laufenden Empfang. Nur mit
    # Spracherkennung (Bestätigung per „Ja“).
    if voice_service is not None and update_offer is not None:
        try:
            announce_update_before_connect(update_offer, announcer)
        except Exception as error:
            _log.warning("Update-Prüfung beim Start: %s", error)
    # Mikrofon einmal aufwärmen, damit der erste PTT die ersten Wörter nicht verliert.
    try:
        operation.warm_up_microphone()
    except Exception:
        pass
    if hw.start_in_second_network:
        # Direkt im zweiten Netz starten (Simulator „nur FM“): DMR bleibt getrennt.
        try:
            network, active, text = switcher.toggle()
            actions.set_network(network, active)
            announcer.announce(text)
        except Exception as error:
            _log.exception("Start im zweiten Netz fehlgeschlagen")
            say(f"Start im zweiten Netz fehlgeschlagen: {error}")
    else:
        try:
            operation.connect(default_talkgroup(project_root))
        except Exception as error:
            _log.exception("Startverbindung fehlgeschlagen")
            say(f"Startverbindung fehlgeschlagen: {error}")

    # Kontaktdaten bei Bedarf automatisch (im Hintergrund) aktualisieren – blockiert
    # den Funk nie. Rhythmus aus der Bedienung (Standard wöchentlich; 0 = aus).
    def _contact_autoupdate() -> None:
        from carendmr.box.keypad.contact_update import contact_update_due

        # Kurzer Vorlauf, damit Begrüßung und Verbindung zuerst fertig sind.
        if shutdown_requested.wait(15):
            return
        while not shutdown_requested.is_set():
            try:
                days = load_keypad_config(project_root).behavior.contact_update_days
                if days > 0:
                    info = operation._core.receive_service.contacts.info()
                    if contact_update_due(info.updated_at, days):
                        announcer.announce("Ich lade die Kontaktdaten, das kann einen Moment dauern.")
                        try:
                            operation.update_contacts()
                            announcer.announce("Kontaktdaten sind geladen.")
                        except Exception as error:
                            _log.warning("Kontakt-Update fehlgeschlagen: %s", error)
                            announcer.announce(
                                "Die Kontaktdaten konnten nicht geladen werden. Der Kontakt-Server "
                                "ist nicht erreichbar. Ich arbeite mit dem bisherigen Stand weiter.")
            except Exception as error:
                _log.warning("Kontakt-Update-Prüfung fehlgeschlagen: %s", error)
            # Einmal täglich erneut prüfen (für Boxen, die lange laufen).
            shutdown_requested.wait(24 * 3600)

    threading.Thread(target=_contact_autoupdate, name="CarenDMR-KontaktUpdate",
                     daemon=True).start()

    # Verbindungswächter (0.2.1.212): verlorene DMR-Verbindung mit Grund ansagen
    # und selbst neu verbinden; „Wieder verbunden“, sobald es klappt.
    from carendmr.box.connection_watch import ConnectionWatcher

    def _watch_label() -> str:
        talkgroup = operation.talkgroup
        if talkgroup is None:
            return ""
        name = TalkgroupNames(project_root).lookup(int(talkgroup))
        return f"{name}, {talkgroup}" if name else f"Talkgroup {talkgroup}"

    watcher = ConnectionWatcher(
        operation, lambda text: announcer.announce(text, interrupt=False), label=_watch_label)

    def _watch_connection() -> None:
        while not shutdown_requested.wait(WATCH_INTERVAL):
            try:
                watcher.tick()
            except Exception as error:
                _log.warning("Verbindungswächter: %s", error)

    threading.Thread(target=_watch_connection, name="CarenDMR-Verbindungswaechter",
                     daemon=True).start()

    if hw.on_started is not None:
        try:
            hw.on_started({"actions": actions, "controller": controller, "operation": operation,
                           "switcher": switcher, "announcer": announcer, "mixer": mixer})
        except Exception as error:
            _log.warning("Hardware-Schicht nicht angebunden: %s", error)

    stop_external = hw.stop_event
    say("CarenDMR-Box läuft (Tasten aktiv). Beenden mit Strg+C.")
    try:
        while not shutdown_requested.is_set() and not (
                stop_external is not None and stop_external.is_set()):
            controller.tick(time.monotonic())
            maintenance.tick()
            time.sleep(TICK_INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        power_off = shutdown_requested.is_set()
        if stop_external is not None:
            # Von außen beendet (Simulator): Hintergrund-Threads (Wächter, Kontakte)
            # mit beenden; auf dem Pi (ohne stop_event) bleibt alles wie bisher.
            shutdown_requested.set()
        stop_display("CarenDMR-Box beendet")
        source.close()
        admin_close()
        switcher.close()
        operation.close()
        announcer.close()
        mixer.close()
        vib_close()
        say("Box-Tastenbetrieb beendet.")
    # Im verwalteten Modus über die Aus-Taste beendet → Startscript übernimmt.
    return SHUTDOWN_EXIT_CODE if power_off else 0
