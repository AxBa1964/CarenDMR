"""Hardware-Schicht des DigiFunkPortable für ``run_box_keypad`` (``BoxHardware``)."""
from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path
from typing import Callable

from carendmr.box.hardware import BoxHardware
from carendmr.box.keypad.controller import PTT

from .config import PortableConfig, load_portable_config
from .sound import AnnounceSetting, ToneSetting, make_connection_tones, make_voice_factory
from .system import ExitRequest

_log = logging.getLogger("carendmr.portable")
STOP_MESSAGE = "DigiFunkPortable beendet"
# Ansage beim Ausschalten (0.2.1.447) – statt des Box-Textes „Nach dem Ton können Sie den Strom ziehen“.
SHUTDOWN_MESSAGE = "Das Gerät fährt herunter. Nach dem Doppelton ausschalten."


class _NoButtons:
    def __init__(self, errors):
        self.errors = errors

    def close(self) -> None:
        pass


KEY_PREFIX = "key:"


class KeyRouter:
    """Verteilt GPIO-Ereignisse: PTT an den Box-Controller, die 9 Tasten über ihre
    Belegung an die Oberfläche (``PortableUi.key`` bzw. ``PortableUi.function``).

    Seit 0.2.1.444 (Axel 26.12.2026) erkennt ``keymap.KeyGestures`` kurz, lang und zusammen:
    kurz wirkt beim Loslassen als Druck der Aktion aus ``key_actions`` (wie bisher), lang und
    zusammen lösen die Funktion aus ``key_gestures`` aus. Die Oberfläche entsteht erst mit der
    Anzeige; bis dahin gehen kurze Drücke (Plätze, Lautstärke) direkt an den Controller."""

    def __init__(self, config: PortableConfig, clock: Callable[[], float] = time.monotonic) -> None:
        from .keymap import KeyGestures, clean_gestures

        self._actions = dict(config.key_actions)
        self._gestures = clean_gestures(config.key_gestures)
        self.feed_controller: Callable[[str, bool, float], None] | None = None
        self.ui = None
        self._clock = clock
        self._ticker = None
        self.keys = KeyGestures(self._short, self._long, self._combo, lambda: self._gestures)

    def feed(self, name: str, pressed: bool, now: float) -> None:
        if not name.startswith(KEY_PREFIX):
            if self.feed_controller is not None:
                self.feed_controller(name, pressed, now)
            return
        key_name = name[len(KEY_PREFIX):]
        _log.info("Taste %s %s", key_name, "gedrückt" if pressed else "los")
        if self.ui is not None and pressed:
            wake = getattr(self.ui, "wake_key", None)
            if callable(wake) and wake():       # Display war aus: dieser Druck weckt nur
                self._swallow = key_name
                return
        if not pressed and getattr(self, "_swallow", None) == key_name:
            self._swallow = None
            return
        if pressed:
            self.keys.press(key_name, now)
        else:
            self.keys.release(key_name, now)

    def tick(self, now: float | None = None) -> None:
        self.keys.tick(self._clock() if now is None else now)

    def start(self) -> None:
        """Lange Drücke zeitgenau erkennen (Hintergrund, alle 50 ms)."""
        if self._ticker is not None:
            return
        import threading

        def loop() -> None:
            while True:
                time.sleep(0.05)
                try:
                    self.tick()
                except Exception as error:      # Tasten dürfen nie ausfallen
                    _log.warning("Tasten: %s", error)
        self._ticker = threading.Thread(target=loop, name="portable-tasten", daemon=True)
        self._ticker.start()

    # ------------------------------------------------------------ Gesten
    def _short(self, key_name: str) -> None:
        action = self._actions.get(key_name, "none")
        # Außerhalb der Betriebsseite wählen F1–F4 immer die ersten vier Knöpfe/Zeilen,
        # auch wenn sie frei belegt sind (0.2.1.426).
        page = getattr(self.ui, "page", "main")
        if page != "main" and key_name in ("F1", "F2", "F3", "F4"):
            action = f"fav{key_name[1]}"
        _log.info("Taste %s kurz: %s", key_name, action)
        if action == "none":
            return
        if self.ui is not None:
            self.ui.key(action, True)
            self.ui.key(action, False)
            return
        from .ui import CONTROLLER_KEYS

        key = CONTROLLER_KEYS.get(action)
        if key is not None and self.feed_controller is not None:
            now = self._clock()
            self.feed_controller(key, True, now)
            self.feed_controller(key, False, now)

    def _long(self, key_name: str) -> None:
        from .keymap import LONG_SUFFIX

        function = self._gestures.get(key_name + LONG_SUFFIX, "none")
        _log.info("Taste %s lang: %s", key_name, function)
        slot = int(key_name[1]) if key_name in ("F1", "F2", "F3", "F4") else 0
        if self.ui is not None:
            self.ui.function(function, slot=slot)

    def _combo(self, name: str) -> None:
        function = self._gestures.get(name, "none")
        _log.info("Tasten %s zusammen: %s", name, function)
        if self.ui is not None:
            self.ui.function(function)


def gpio_map(config: PortableConfig) -> dict[str, int]:
    """PTT plus die 9 Tasten (``key:F1`` …) → GPIO."""
    result = {PTT: config.ptt_gpio}
    result.update({f"{KEY_PREFIX}{name}": pin for name, pin in config.key_gpios.items()})
    return result


def make_button_source(config: PortableConfig, gpio_factory=None, router: KeyRouter | None = None):
    """PTT und die 9 Tasten der Front am GPIO (die Box-Belegung kollidiert mit dem Display).

    Fehlt gpiozero/lgpio, läuft das Gerät trotzdem – Bedienung dann nur am Bildschirm."""
    router = router or KeyRouter(config)

    def factory(_box_gpio_map: dict[str, int], feed: Callable[[str, bool, float], None]):
        router.feed_controller = feed
        pins = gpio_map(config)
        try:
            if gpio_factory is None:
                from carendmr.box.keypad.gpio_source import GpioButtonSource as source
            else:
                source = gpio_factory
            return source(pins, router.feed)
        except Exception as error:
            _log.warning("Tasten am GPIO nicht verfügbar: %s", error)
            return _NoButtons([(name, pin, str(error)) for name, pin in pins.items()])
    return factory


def no_vibration(_gpio_pin: int):
    """Keine Vibration: GPIO7 der Box ist hier die Chip-Select-Leitung des Touch."""
    return (lambda: None), (lambda: None)


def _portable_wifi():
    """WLAN-Seiten nur, wenn NetworkManager (nmcli) da ist (0.2.1.423)."""
    from .wifi import PortableWifi

    wifi = PortableWifi()
    return wifi if wifi._wifi.available() else None


def make_status_display(config: PortableConfig, setting: AnnounceSetting | None = None,
                        router: KeyRouter | None = None, tones: ToneSetting | None = None,
                        exit_request=None, operation_settings=None, rx_boost=None,
                        extras=None, stations=None, studio=None, recording=None):
    """Anzeige 480 × 320 (quer, gedreht um ``config.rotation``) plus Touch (gleiche Signatur wie die Box).

    ``studio`` (``studio.PortableStudio``, 0.2.1.440): DigiFunk Studio im Browser, wird hier an die
    Bausteine des laufenden Geräts angebunden."""

    def start(project_root: Path, actions, controller=None) -> Callable[[str], None]:
        if os.environ.get("CARENDMR_BOX_DISPLAY", "").strip() == "0":
            return lambda message="": None
        try:
            import PIL  # noqa: F401
        except ImportError:
            _log.info("Anzeige aus: Pillow fehlt (.venv/bin/pip install -r requirements-box.txt)")
            return lambda message="": None

        from carendmr.box.display.framebuffer import Framebuffer
        from carendmr.box.display.service import StatusDisplay
        from carendmr.box.display.status import collect_status
        from carendmr.box.keypad.status_info import box_status
        from carendmr.box.talkgroup_names import TalkgroupNames

        from .render import render_image, render_message, render_notice, to_panel
        from .touch import PortableTouchReader

        names = TalkgroupNames(project_root)
        cache = {"ip": "", "ip_at": -1e9, "fav_at": -1e9}

        def ip_address() -> str:
            now = time.monotonic()
            if now - cache["ip_at"] > 60.0:
                cache["ip"] = box_status().ip_address or ""
                cache["ip_at"] = now
            return cache["ip"]

        from .settings import PortableSettings
        from .ui import PortableUi, install_save_current

        from .internet import ConnectionInfo, InternetWatch, reconnect_dmr
        from .lte import PortableLte
        from .operation_settings import KeyAssignment
        from .system import PortableSystem

        # WLAN/LTE: Weg anzeigen, bei einem Wechsel DMR neu verbinden (0.2.1.421)
        internet = InternetWatch(reconnect_dmr(actions))
        if os.environ.get("CARENDMR_PORTABLE_INTERNET", "").strip() != "0":
            internet.start()

        if operation_settings is not None and operation_settings._actions is None:
            operation_settings._actions = actions
        from .touch_calibration import TouchCalibrator

        calibrator = TouchCalibrator(project_root, config.touch, config.rotation)   # 0.2.1.433
        from .settings import MicSettings
        from .stations import StationSettings

        if stations is not None:                # Freunde-Feed „nur WLAN“ braucht den Weg (0.2.1.439)
            stations.attach(actions)
            stations._internet = lambda: internet.path
        link_state = {"value": None}
        link = None
        try:
            from carendmr.digifunk.link_quality import LinkQuality

            def client():
                core = getattr(actions.operation, "_core", None)
                return getattr(getattr(core, "receive_service", None), "session_client", None)

            link = LinkQuality(client)
        except Exception as error:
            _log.info("Verbindungsampel nicht verfügbar: %s", error)
        from .qso import PortableQso
        from .stations import _history

        qso = PortableQso(project_root, history=lambda: _history(actions),        # QSO-Maske (0.2.1.441)
                          locator=stations.locator if stations is not None else None)
        from .ysf_pages import PortableYsf

        ysf = PortableYsf(project_root, actions)                                  # YSF-Seiten (0.2.1.445)
        if recording is not None:
            recording.who = lambda: _recording_who(actions)
            if stations is not None:
                recording.blocked = stations.speaker_blocked
        ui = None
        if controller is not None:
            install_save_current(actions)
            sound_settings = PortableSettings(actions, announce=setting, tones=tones, rx_boost=rx_boost,
                                              extras=extras)
            if operation_settings is not None:
                operation_settings.announce_row = sound_settings      # „Ansagen“ jetzt unter Betrieb
            connection = ConnectionInfo(internet)
            system = PortableSystem(project_root, exit_request)
            wifi = _portable_wifi()
            lte = PortableLte()
            keys = KeyAssignment(project_root, router)
            ui = PortableUi(actions, controller.feed, announce=setting,
                            settings=sound_settings,
                            mic=MicSettings(sound_settings),
                            stations=stations,
                            station_settings=StationSettings(stations) if stations is not None else None,
                            link=(lambda: link_state["value"]) if link is not None else None,
                            qso=qso,
                            internet=lambda: internet.path,
                            connection=connection,
                            system=system,
                            wifi=wifi,
                            lte=lte,
                            operation_settings=operation_settings,
                            keys=keys,
                            touch_cal=calibrator,
                            studio=studio,
                            recording=recording,
                            ysf=ysf)
            if router is not None:
                router.ui = ui
                router.start()
            if studio is not None:
                try:
                    studio.attach(actions, internet=internet, connection=connection, lte=lte, system=system,
                                  wifi=wifi, sound=sound_settings, operation=operation_settings, keys=keys,
                                  stations=stations)
                    studio.recording, studio.ysf = recording, ysf     # für die Studio-Seiten (0.2.1.445)
                except Exception as error:          # das Studio darf den Funk nie stören
                    _log.warning("Studio nicht angebunden: %s", error)

        cache["tick_at"] = -1e9

        def collect():
            now = time.monotonic()
            reload = now - cache["fav_at"] > 10.0
            if reload:
                cache["fav_at"] = now
            status = collect_status(actions, talkgroup_name=names.cached, ip_address=ip_address,
                                    reload_hotlist=reload)
            if now - cache["tick_at"] >= 3.0:        # Funkfreunde, QRZ-Ergebnis, Ampel (0.2.1.439)
                cache["tick_at"] = now
                if stations is not None:
                    try:
                        stations.tick()
                        stations.qrz_result()
                    except Exception as error:
                        _log.debug("Stationen: %s", error)
                if recording is not None:
                    try:
                        recording.tick()            # SD-Karte schützen (0.2.1.445)
                    except Exception as error:
                        _log.debug("Aufnahme: %s", error)
                if link is not None:
                    try:
                        from carendmr.digifunk.link_quality import short_text

                        report = link.report("connected" if status.ready else "disconnected")
                        link_state["value"] = (report.color, short_text(report))
                    except Exception:
                        link_state["value"] = None
            if ui is not None and (status.speaker is not None or status.transmitting):
                ui.note_activity()                  # Empfang/Senden: Display bleibt an
            return (status, ui.view()) if ui is not None else status

        device = config.device
        display = StatusDisplay(
            collect,
            framebuffer_factory=lambda: Framebuffer(device, Path("/sys/class/graphics") / device.name),
            connected=device.exists,
            render=lambda status, width, height: to_panel(render_image(status), config.rotation,
                                                          width, height),
        )
        display.start()
        _log.info("Anzeige: %s, quer, Drehung %s°", device, config.rotation)

        def prepare_farewell() -> None:            # Zeichen zum Ausschalten ablegen (0.2.1.447)
            try:
                from .farewell import prepare

                if device.exists():
                    prepare(project_root, Framebuffer(device, Path("/sys/class/graphics") / device.name),
                            config.rotation)
            except Exception as error:
                _log.warning("Zeichen zum Ausschalten: %s", error)
        threading.Thread(target=prepare_farewell, name="portable-ausschalten", daemon=True).start()

        touch = None
        if ui is not None and os.environ.get("CARENDMR_BOX_TOUCH", "").strip() != "0":
            touch = PortableTouchReader(config.touch, target=ui, rotation=config.rotation,
                                        on_raw=calibrator.raw)
            calibrator.set_apply(touch.set_calibration)
            touch.start()

        def stop(message: str = "") -> None:
            if recording is not None:
                recording.stop("Aufnahme beim Beenden gespeichert")   # Datei sauber abschließen
            internet.close()
            if stations is not None:
                stations.stop()
            if studio is not None:
                studio.close()
            if touch is not None:
                touch.close()
            display.close("")
            notice = ui.notice() if ui is not None else ""
            if message or notice:
                try:
                    fb = Framebuffer(device, Path("/sys/class/graphics") / device.name)
                    # 0.2.1.430: Die Meldung („Gerät fährt herunter …“) bleibt stehen, bis der
                    # Pi aus ist bzw. das Programm neu gezeichnet hat.
                    image = render_notice(notice) if notice else render_message(STOP_MESSAGE)
                    fb.show(to_panel(image, config.rotation, fb.width, fb.height))
                except Exception:
                    pass
        return stop
    return start


def _recording_who(actions) -> tuple[str, int]:
    """(Station, TG/Reflektor) der gerade sprechenden Gegenstation für die Textmarken der Aufnahme."""
    operation = getattr(actions, "operation", None)
    talkgroup = int(getattr(operation, "talkgroup", 0) or 0)
    if str(getattr(actions, "network", "dmr")) == "ysf":
        talker = getattr(operation, "current_talker", None)
        return (str(talker() or "") if callable(talker) else ""), talkgroup
    call = operation.current_call() if operation is not None else None
    if call is None:
        return "", talkgroup
    contact = getattr(call, "contact", None)
    callsign = (getattr(contact, "callsign", "") or "").strip() if contact is not None else ""
    return callsign or str(getattr(call, "source_id", "") or ""), int(getattr(call, "talkgroup", talkgroup) or 0)


def make_on_started(project_root: Path, tones: ToneSetting, operation_settings, rx_boost=None,
                    extras=None, stations=None, recording=None):
    """Verbindungstöne wie bisher, dazu Vorwarnung vor Sendezeitende und Serverwechsel (0.2.1.426)."""
    connection_tones = make_connection_tones(tones)

    def on_started(objects: dict) -> None:
        connection_tones(objects)
        operation, mixer = objects.get("operation"), objects.get("mixer")
        if mixer is not None and rx_boost is not None:
            from .rx_boost import install_rx_boost

            try:
                # Empfang extra (0.2.1.434), 2-dB-Stufen, Tiefen/Höhen, Sperrliste (0.2.1.439)
                install_rx_boost(mixer, rx_boost, extras,
                                 blocked=stations.speaker_blocked if stations is not None else None)
            except Exception as error:
                _log.warning("Empfang extra nicht angebunden: %s", error)
        if mixer is not None and recording is not None:
            core = getattr(operation, "_core", None)
            try:                                            # Aufnahme beider Seiten (0.2.1.445)
                recording.install(mixer, getattr(core, "audio_send_service", None))
            except Exception as error:
                _log.warning("Aufnahme nicht angebunden: %s", error)
        if mixer is not None and extras is not None:
            from .audio_levels import install_speech_level

            install_speech_level(mixer)                     # Ansagen laut statt Box-Anhebung
        if operation is not None and extras is not None:
            from .audio_levels import install_tx_noise, migrate_volume

            try:
                install_tx_noise(operation, extras)         # Rauschfilter beim Senden
            except Exception as error:
                _log.warning("Rauschfilter nicht angebunden: %s", error)
            migrate_volume(project_root, operation)         # einmalig: gleich laut auf 20 Stufen
        if stations is not None:
            stations.attach(objects.get("actions"))
            if mixer is not None:
                def friend_tone(_hit) -> None:
                    import threading

                    from .sound import TONE_RATE, connected_tone

                    gain = tones.gain() or 0.4
                    threading.Thread(target=lambda: mixer.play_announcement(
                        connected_tone(), TONE_RATE, stop=threading.Event(), block=True, gain=gain),
                        daemon=True).start()
                stations.on_friend = friend_tone
            # Ruf-Hinweis (0.2.1.443): Privatruf an die eigene ID → Ton, Ansage, Seite „Anruf“
            try:
                if stations.install_private_calls(operation):
                    announcer = objects.get("announcer")

                    def private_call(call) -> None:
                        from carendmr.digifunk.private_call import question_text

                        if mixer is not None:
                            friend_tone(call)
                        if announcer is not None:
                            announcer.announce(question_text(call), interrupt=False)
                    stations.on_private = private_call
            except Exception as error:
                _log.warning("Ruf-Hinweis nicht angebunden: %s", error)
        if getattr(operation_settings, "_actions", None) is None:
            operation_settings._actions = objects.get("actions")
        if operation is None:
            return
        from .operation_settings import OperationWatch

        def warning_tone() -> None:
            if mixer is None:
                return
            from carendmr.digifunk.tx_warning import warning_tone_samples
            import threading

            from .sound import TONE_RATE

            gain = tones.gain() or 0.4          # Vorwarnung auch bei „Töne aus“ hörbar
            threading.Thread(target=lambda: mixer.play_announcement(
                warning_tone_samples(TONE_RATE), TONE_RATE, stop=threading.Event(), block=True,
                gain=gain), daemon=True).start()

        switcher = None
        try:
            from carendmr.digifunk.server_switch import ServerSwitch

            switcher = ServerSwitch(project_root, lambda: operation_settings, operation_settings.update)
            if switcher.restore_home():
                _log.info("Zurück zum eigenen BrandMeister-Server")
        except Exception as error:
            _log.warning("Serverwechsel nicht verfügbar: %s", error)
        OperationWatch(operation_settings, operation, tone=warning_tone, switcher=switcher).start()
    return on_started


def portable_hardware(project_root: Path, config: PortableConfig | None = None,
                      exit_request: "ExitRequest | None" = None) -> BoxHardware:
    config = config or load_portable_config(project_root)
    setting = AnnounceSetting(project_root, config.announcements, config.announce_level)
    tones = ToneSetting(project_root, config.tones)
    router = KeyRouter(config)
    exit_request = exit_request or ExitRequest()
    from .operation_settings import OperationSettings

    operation_settings = OperationSettings(project_root)
    from .rx_boost import RxBoost, load_rx_extra_db

    rx_boost = RxBoost(project_root, load_rx_extra_db(project_root))
    from .audio_levels import SoundExtras, ensure_volume_levels
    from .stations import PortableStations

    ensure_volume_levels(project_root)              # 20 Stufen zu je 2 dB (0.2.1.439)
    extras = SoundExtras(project_root)
    stations = PortableStations(project_root)
    from .studio import PortableStudio

    studio = PortableStudio(project_root)              # DigiFunk Studio im Browser (0.2.1.440)
    from .recording import PortableRecording

    recording = PortableRecording(project_root)        # Aufnahme (0.2.1.445)
    return BoxHardware(
        button_source=make_button_source(config, router=router),
        vibration=no_vibration,
        voice=make_voice_factory(setting, extras),  # Ansagen schaltbar (Vorgabe aus), eigene Lautstärke
        status_display=make_status_display(config, setting, router, tones, exit_request,
                                           operation_settings, rx_boost, extras, stations, studio,
                                           recording),
        on_started=make_on_started(project_root, tones, operation_settings, rx_boost, extras,
                                   stations, recording),   # Töne, Vorwarnung, Klang, Rauschfilter, Aufnahme
        tone_gain=tones.gain,                       # PTT-/Quittungstöne leise/laut/aus (0.2.1.419)
        shutdown_message=SHUTDOWN_MESSAGE,          # eigene Ansage, kein Box-Text (0.2.1.447)
        remote_maintenance=False,   # keine Fernwartung (Tailscale) im ersten Schritt
        self_update=False,          # Update-Weg der Box (box-stabil) gilt hier nicht
        stop_event=exit_request.event,   # Update/Neustart aus Einstellungen → System (0.2.1.422)
    )


SHARED_LOGGERS = ("carendmr.portable", "carendmr.box.connection")


def share_logging(project_root: Path) -> None:
    """Meldungen des Portable (Wegwechsel WLAN/LTE, Neuanmeldung, LTE prüfen) und des Verbindungswächters
    landen wie die der Box in ``logs/box_keypad.log`` und im Journal (0.2.1.448; vorher gingen INFO-Zeilen
    verloren, weil nur der Box-Logger Ausgaben hatte)."""
    from carendmr.box.keypad import runner

    runner._setup_logging(project_root)
    for name in SHARED_LOGGERS:
        target = logging.getLogger(name)
        target.setLevel(logging.INFO)
        target.propagate = False
        for handler in runner._log.handlers:
            if handler not in target.handlers:
                target.addHandler(handler)


def run_portable(project_root: Path, *, say: Callable[[str], None] = print) -> int:
    from carendmr.box.keypad.runner import run_box_keypad

    share_logging(project_root)
    exit_request = ExitRequest()
    code = run_box_keypad(project_root, say=say, hardware=portable_hardware(project_root,
                                                                           exit_request=exit_request))
    # Neustart aus Einstellungen → System: 43 = Programm, 44 = Gerät (portable_run.sh)
    return exit_request.code if exit_request.code else code


def _show_test_screen(config: PortableConfig, say: Callable[[str], None]) -> None:
    """Zeichnet die Bedienoberfläche mit Beispielwerten, damit man Felder gezielt trifft."""
    try:
        from carendmr.box.display.framebuffer import Framebuffer
        from carendmr.box.display.status import DisplayStatus, HotSlot

        from .render import render_image, to_panel

        status = DisplayStatus(talkgroup=262, talkgroup_name="Touch-Test", ready=True,
                               clock=time.strftime("%H:%M"), volume_level=5,
                               hotlist=tuple(HotSlot(i) for i in range(1, 5)))
        device = config.device
        fb = Framebuffer(device, Path("/sys/class/graphics") / device.name)
        fb.show(to_panel(render_image(status), config.rotation, fb.width, fb.height))
        say(f"Testbild auf {device} gezeichnet (quer, Drehung {config.rotation}°).")
    except Exception as error:
        say(f"Testbild nicht gezeichnet: {error}")


def run_touch_test(project_root: Path, *, say: Callable[[str], None] = print,
                   seconds: float | None = None) -> int:
    """Touch prüfen: zeigt je Fingerdruck Bildschirm-Punkt und Knopf (Strg+C beendet)."""
    import threading

    from .render import key_at
    from .touch import PortableTouchReader

    config = load_portable_config(project_root)
    say(f"Touch-Test, Kalibrierung: {config.touch}")
    _show_test_screen(config, say)
    say("Bitte die Felder auf dem Display antippen (z. B. 1, 4, TG eingeben, Zuletzt gehört). Strg+C beendet.")

    def feed(key: str, pressed: bool, _now: float) -> None:
        if pressed:
            say(f"gedrückt: {key}")

    reader = PortableTouchReader(config.touch, feed, rotation=config.rotation,
                                 on_raw=lambda rx, ry: say(f"roh X={rx} Y={ry}"))
    original_press = reader.keys.press

    def press(x: float, y: float) -> None:
        say(f"Punkt x={x:.0f} y={y:.0f} → {key_at(x, y) or 'kein Feld'}")
        original_press(x, y)
    reader.keys.press = press
    reader.start()
    stop = threading.Event()
    try:
        stop.wait(seconds)
    except KeyboardInterrupt:
        pass
    finally:
        reader.close()
    return 0


def run_rotate(project_root: Path, *, say: Callable[[str], None] = print) -> int:
    """Querbild um 180° drehen (90° ↔ 270°), danach das Testbild zeigen."""
    from .config import set_rotation

    rotation = set_rotation(project_root)
    say(f"Drehung jetzt {rotation}°. Gilt ab dem nächsten Start von --portable.")
    _show_test_screen(load_portable_config(project_root), say)
    return 0


def run_key_test(project_root: Path, *, say: Callable[[str], None] = print,
                 seconds: float | None = None, gpio_factory=None) -> int:
    """Tasten prüfen: meldet je Druck Taste, GPIO und Aktion (Strg+C beendet)."""
    import threading

    config = load_portable_config(project_root)
    pins = gpio_map(config)
    say("Tasten-Test: " + ", ".join(f"{n.replace(KEY_PREFIX, '')}=GPIO{p}" for n, p in pins.items()))

    def feed(name: str, pressed: bool, _now: float) -> None:
        key = name.replace(KEY_PREFIX, "")
        action = "senden" if name == PTT else config.key_actions.get(key, "none")
        say(f"{key} (GPIO{pins.get(name, '?')}, {action}) {'gedrückt' if pressed else 'los'}")

    try:
        if gpio_factory is None:
            from carendmr.box.keypad.gpio_source import GpioButtonSource as source
        else:
            source = gpio_factory
        buttons = source(pins, feed)
    except Exception as error:
        say(f"GPIO nicht verfügbar: {error}")
        return 1
    for name, pin, error in getattr(buttons, "errors", []):
        say(f"{name} GPIO{pin} nicht belegbar: {error}")
    stop = threading.Event()
    try:
        stop.wait(seconds)
    except KeyboardInterrupt:
        pass
    finally:
        buttons.close()
    return 0
