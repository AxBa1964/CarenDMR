"""Logik hinter den Menüseiten von DigiFunk (Qt-frei, testbar).

- ``FavoritesEditor`` – Favoriten und Hotlist 1–4 (Datei der Box-Favoriten,
  ``BoxFavoritesService`` wird nur benutzt, nicht geändert)
- ``AudioControls``   – Mikrofon/Lautsprecher wählen, Pegel, AGC, Mikrofon-Verstärkung
- ``SystemPanel``     – Version, Gerätename, IP, Update, Neustart, Herunterfahren
- ``BackgroundJob``   – kleine Hintergrundarbeit, die die Oberfläche abfragt

Die Web-Verwaltung (Stufe 2) kann dieselben Klassen nutzen.
"""
from __future__ import annotations

import logging
import socket
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from carendmr.application.channel_rules import required_call_type
from carendmr.digifunk.radio import DEFAULT_CHANNELS, Channel, channel_from

_log = logging.getLogger("carendmr.digifunk")

HOTLIST_SLOTS = 4
UPDATE_BRANCH = "main"           # DigiFunk folgt main (Pi holt nur per git pull)
MIC_TEST_SECONDS = 15.0
MIC_GAIN_STEP_DB = 2.0
MIC_GAIN_MIN_DB = -20      # Grenzen wie AudioSendService (MIN/MAX_TX_INPUT_GAIN_DB)
MIC_GAIN_MAX_DB = 30       # 0.2.1.335 (vorher 24)
MIC_RJ45_DEFAULT_DB = 24   # Yaesu M-70 an der Soundkarte: +24 dB „gut“ (Axel 12.12.2026)


def clamp_mic_gain(value) -> float:
    try:
        db = float(value)
    except (TypeError, ValueError):
        db = float(MIC_RJ45_DEFAULT_DB)
    return max(float(MIC_GAIN_MIN_DB), min(float(MIC_GAIN_MAX_DB), db))


class MenuError(ValueError):
    """Klartext-Fehler für die Menüseiten."""


# --------------------------------------------------------------- Favoriten
class FavoritesEditor:
    """Favoriten eines Netzes bearbeiten; ändert dieselbe Liste, die das Funkteil liest."""

    def __init__(self, service, network: str = "dmr",
                 name_lookup: Callable[[int], str] | None = None, *, defaults=None) -> None:
        self._service = service
        self.network = network
        self._name_lookup = name_lookup
        self._defaults = tuple(defaults) if defaults else DEFAULT_CHANNELS   # je Netz (0.2.1.290)

    def _box_channel(self, channel: Channel):
        if self.network == "ysf":                    # mit Senderaum und Mithör-Räumen (0.2.1.302)
            from carendmr.digifunk.net_favorites import YsfChannel

            return YsfChannel.of(channel)
        from carendmr.box.favorites import BoxChannel

        return BoxChannel(int(channel.talkgroup), channel.name, int(channel.timeslot), channel.call_type)

    @staticmethod
    def _channel(item) -> Channel:
        return channel_from(item)

    def favorites(self) -> tuple[Channel, ...]:
        return tuple(self._channel(item) for item in self._service.favorites(self.network))

    def hotlist(self) -> tuple[Channel | None, ...]:
        slots = [self._channel(item) if item is not None else None
                 for item in self._service.hotlist(self.network)[:HOTLIST_SLOTS]]
        return tuple(slots + [None] * (HOTLIST_SLOTS - len(slots)))

    def seed_defaults(self) -> bool:
        """Leere Liste → Vorbelegung (91, 9990 privat, 262, 2623) speichern, Hotlist 1–4.

        Bis dahin zeigt das Funkteil dieselben Kanäle nur als Vorgabe an; zum
        Bearbeiten müssen sie in der Datei stehen.
        """
        if self._service.favorites(self.network) or any(self._service.hotlist(self.network)):
            return False
        for index, item in enumerate(self._defaults[:HOTLIST_SLOTS]):
            self._service.add_favorite(self.network, self._box_channel(Channel(*item)))
            self._service.assign_hotlist(self.network, index + 1, index)
        for item in self._defaults[HOTLIST_SLOTS:]:
            self._service.add_favorite(self.network, self._box_channel(Channel(*item)))
        return True

    def _error(self, error: Exception) -> MenuError:
        return MenuError(str(error))

    def add(self, talkgroup: int, timeslot: int = 2, call_type: str = "group",
            name: str = "", *, room: int | None = None, room_name: str = "") -> Channel:
        """Neuer Favorit; 9990 (Papagei) wird automatisch Privatruf.

        YSF (0.2.1.302/303): ``talkgroup`` ist die Reflektornummer, dazu höchstens ein Raum
        (DG-ID); derselbe Reflektor darf mit anderem Raum mehrmals vorkommen.
        """
        talkgroup = int(talkgroup)
        if self.network != "ysf":
            call_type, _notice = required_call_type(talkgroup, call_type)
        if not name and self._name_lookup is not None:
            try:
                name = self._name_lookup(talkgroup) or ""
            except Exception:
                name = ""
        try:
            item = self._service.add_favorite(
                self.network, self._box_channel(Channel(talkgroup, name, timeslot, call_type, room=room,
                                                        room_name=room_name)))
        except ValueError as error:
            raise self._error(error) from error
        return self._channel(item)

    def _update(self, index: int, channel: Channel) -> Channel:
        old = self.favorites()[index]
        try:
            item = self._service.update_favorite(self.network, index, self._box_channel(channel))
        except ValueError as error:
            raise self._error(error) from error
        # Hotlist-Plätze sind Kopien – geänderten Favoriten dort mitziehen.
        for slot, entry in enumerate(self.hotlist(), start=1):
            if entry == old:
                self._service.assign_hotlist(self.network, slot, index)
        return self._channel(item)

    def set_room(self, index: int, room: int | None, room_name: str = "") -> Channel:
        """YSF: Raum eines Favoriten ändern (None = ohne Raum)."""
        from dataclasses import replace

        channel = self.favorites()[index]
        return self._update(index, replace(channel, room=room, room_name=room_name if room is not None else ""))

    def toggle_timeslot(self, index: int) -> Channel:
        channel = self.favorites()[index]
        return self._update(index, Channel(channel.talkgroup, channel.name,
                                           1 if channel.timeslot == 2 else 2, channel.call_type))

    def toggle_call_type(self, index: int) -> Channel:
        channel = self.favorites()[index]
        wanted = "private" if channel.call_type == "group" else "group"
        wanted, notice = required_call_type(channel.talkgroup, wanted)
        if wanted == channel.call_type and notice:
            raise MenuError(notice)
        return self._update(index, Channel(channel.talkgroup, channel.name, channel.timeslot, wanted))

    def remove(self, index: int) -> None:
        try:
            self._service.remove_favorite(self.network, index)
        except ValueError as error:
            raise self._error(error) from error

    def move(self, index: int, delta: int) -> int:
        count = len(self.favorites())
        self._service.move_favorite(self.network, index, delta)
        return max(0, min(index + delta, count - 1))

    def reorder(self, order: list[int]) -> None:
        """Neue Reihenfolge (Ziehen mit der Maus im Studio, 0.2.1.337); ``order`` = alte Indizes."""
        self._service.reorder(self.network, [int(i) for i in order])

    def rename(self, index: int, name: str) -> Channel:
        """Anzeigename eines Favoriten ändern (Studio, 0.2.1.337)."""
        from dataclasses import replace

        return self._update(index, replace(self.favorites()[index], name=" ".join(str(name).split())[:40]))

    def put_on_hotlist(self, slot: int, index: int) -> None:
        try:
            self._service.assign_hotlist(self.network, slot, index)
        except ValueError as error:
            raise self._error(error) from error

    def clear_hotlist(self, slot: int) -> None:
        try:
            self._service.clear_hotlist(self.network, slot)
        except ValueError as error:
            raise self._error(error) from error


# ---------------------------------------------------------- Hintergrund
class BackgroundJob:
    """Eine Arbeit im Hintergrund; die Oberfläche fragt ``take_result`` ab."""

    def __init__(self, run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        self._run_async = run_async or self._thread
        self._lock = threading.Lock()
        self._running = False
        self._done: tuple[str, Any, str] | None = None

    @staticmethod
    def _thread(job: Callable[[], None]) -> None:
        threading.Thread(target=job, name="digifunk-job", daemon=True).start()

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    def start(self, name: str, work: Callable[[], Any]) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True

        def job() -> None:
            result, error = None, ""
            try:
                result = work()
            except Exception as exc:  # Klartext an die Oberfläche, nie abstürzen
                _log.warning("%s fehlgeschlagen: %s", name, exc)
                error = str(exc) or exc.__class__.__name__
            with self._lock:
                self._running = False
                self._done = (name, result, error)

        self._run_async(job)
        return True

    def take_result(self) -> tuple[str, Any, str] | None:
        """(Name, Ergebnis, Fehlertext) einmal nach Abschluss, sonst None."""
        with self._lock:
            done, self._done = self._done, None
        return done


# ------------------------------------------------------------------ Audio
@dataclass(frozen=True)
class DeviceChoice:
    key: str
    name: str
    unsuitable: bool = False     # HDMI: kann das Tonformat nicht (Befund 04.12.)


def _is_hdmi(name: str) -> bool:
    return "hdmi" in name.casefold()


class AudioControls:
    """Audio-Einstellungen über den gemeinsamen Funkkern (nur benutzt, nicht geändert)."""

    def __init__(self, core, operation, *, run_async=None) -> None:
        self._core = core
        self._op = operation
        self._mic_level = 0.0
        self._mic_peak = 0.0
        self._mic_stop: threading.Event | None = None
        self._mic_job = BackgroundJob(run_async)
        self._rj45_active = False          # Relais angezogen → RJ45-Mikrofon (0.2.1.335)
        self._rj45_gain_db = float(MIC_RJ45_DEFAULT_DB)

    @property
    def _audio(self):
        return self._core.audio_send_service

    @property
    def _receive(self):
        return self._core.receive_service

    # Geräte
    def _devices(self, direction: str) -> tuple[DeviceChoice, ...]:
        from carendmr.audio.devices import AudioDirection

        manager = self._audio.manager
        if direction == "input":
            self._audio.microphones()  # scannt auch
        elif not manager.devices:
            manager.scan()
        kind = AudioDirection.INPUT if direction == "input" else AudioDirection.OUTPUT
        return tuple(DeviceChoice(d.stable_key, d.name, _is_hdmi(d.name))
                     for d in manager.list_devices(kind))

    def microphones(self) -> tuple[DeviceChoice, ...]:
        return self._devices("input")

    def speakers(self) -> tuple[DeviceChoice, ...]:
        return self._devices("output")

    def _resolved(self, direction: str):
        from carendmr.audio.devices import AudioDirection

        kind = AudioDirection.INPUT if direction == "input" else AudioDirection.OUTPUT
        try:
            return self._audio.manager.resolve(kind).device
        except Exception:
            return None

    def microphone_name(self) -> str:
        device = self._audio.selected_input or self._resolved("input")
        return device.name if device is not None else ""

    def speaker_name(self) -> str:
        device = self._resolved("output")
        return device.name if device is not None else ""

    def select_microphone(self, key: str) -> None:
        if self._mic_job.running:
            raise MenuError("Erst den Mikrofon-Test beenden.")
        try:
            self._audio.select_microphone(key)
        except ValueError as error:
            raise MenuError(str(error)) from error

    def select_speaker(self, key: str) -> None:
        """Gilt ab dem nächsten Empfang (das Ausgabegerät wird je Durchgang geöffnet)."""
        from carendmr.audio.devices import AudioDirection, match_device

        manager = self._audio.manager
        if not manager.devices:
            manager.scan()
        output = match_device(manager.list_devices(AudioDirection.OUTPUT), key)
        if output is None:
            raise MenuError("Der gewählte Lautsprecher ist nicht mehr verfügbar.")
        microphone = self._audio.selected_input or self._resolved("input")
        if microphone is None:
            raise MenuError("Kein Mikrofon gefunden – erst ein Mikrofon anschließen.")
        manager.save_selection(microphone, output)

    # Empfang
    def agc_enabled(self) -> bool:
        return bool(self._op.agc_enabled)

    def set_agc_enabled(self, enabled: bool) -> None:
        self._op.set_agc_enabled(bool(enabled), persist=True)

    def receive_level(self) -> float:
        try:
            return float(self._receive.output_level_percent)
        except Exception:
            return 0.0

    # Mikrofon
    def mic_gain_db(self) -> float:
        return float(self._audio.tx_input_gain_db)

    def set_mic_gain_db(self, value: float) -> float:
        """Mikrofon-Verstärkung direkt setzen (Schieberegler)."""
        return self.change_mic_gain_db(float(value) - self.mic_gain_db())

    def change_mic_gain_db(self, delta: float) -> float:
        """Pegel der eingebauten Kapsel (gespeichert); gilt nicht, solange RJ45 aktiv ist."""
        value = self._audio.set_tx_input_gain_db(self.mic_gain_db() + float(delta))
        self._audio.save_settings()
        return float(value)

    # RJ45-Mikrofon (0.2.1.335): eigener Pegel, nur bei angezogenem Relais
    @property
    def rj45_active(self) -> bool:
        return self._rj45_active

    def rj45_gain_db(self) -> float:
        return self._rj45_gain_db

    def set_rj45_gain_db(self, value: float) -> float:
        """RJ45-Pegel ändern (Speichern übernimmt die Seite in den DigiFunk-Einstellungen)."""
        self._rj45_gain_db = clamp_mic_gain(value)
        if self._rj45_active:
            self._audio.set_tx_input_gain_override_db(self._rj45_gain_db)
        return self._rj45_gain_db

    def use_rj45(self, active: bool, gain_db: float | None = None) -> None:
        """Relais an → RJ45-Pegel gilt; aus → wieder der gespeicherte Pegel der Kapsel."""
        if gain_db is not None:
            self._rj45_gain_db = clamp_mic_gain(gain_db)
        self._rj45_active = bool(active)
        self._audio.set_tx_input_gain_override_db(self._rj45_gain_db if self._rj45_active else None)

    @property
    def mic_test_running(self) -> bool:
        return self._mic_job.running

    @property
    def mic_level(self) -> float:
        return self._mic_level

    @property
    def mic_peak(self) -> float:
        return self._mic_peak

    def start_mic_test(self, seconds: float = MIC_TEST_SECONDS) -> bool:
        """Mikrofon-Pegel messen, ohne zu senden."""
        if self._op.transmitting:
            raise MenuError("Während des Sendens ist kein Mikrofon-Test möglich.")
        stop = threading.Event()
        self._mic_stop = stop
        self._mic_level = self._mic_peak = 0.0

        def level(value: float) -> None:
            self._mic_level = float(value)
            self._mic_peak = max(self._mic_peak, self._mic_level)

        def work() -> None:
            try:
                self._audio.monitor_microphone_until(stop, max_duration_seconds=float(seconds),
                                                     level_callback=level)
            finally:
                self._mic_level = 0.0

        return self._mic_job.start("Mikrofon-Test", work)

    def stop_mic_test(self) -> None:
        if self._mic_stop is not None:
            self._mic_stop.set()

    def take_mic_result(self):
        return self._mic_job.take_result()

    # Sprachassistent (0.2.1.235)
    def stream_microphone(self, stop: threading.Event, max_seconds: float,
                          on_block: Callable[[Any], None]) -> None:
        """Mikrofon (wie beim Senden, 16 kHz mono) bis ``stop`` – es wird NICHT gesendet.

        ``on_block`` bekommt Float-Blöcke (numpy, −1…1) mit der Mikrofon-Verstärkung
        der Audio-Seite; aufgerufen im Audio-Thread, also nur kurz arbeiten.
        """
        import numpy as np

        if self._op.transmitting:
            raise MenuError("Während des Sendens wird nicht zugehört.")
        if self._mic_job.running:
            raise MenuError("Erst den Mikrofon-Test beenden.")
        audio = self._audio
        device = audio.selected_input
        if device is None:
            audio.microphones()
            device = audio.selected_input
        if device is None:
            raise MenuError("Kein Mikrofon gewählt.")
        try:
            gain = float(audio.tx_input_gain_factor)
        except Exception:
            gain = 1.0

        def block(data) -> None:
            samples = np.asarray(data, dtype="float32")
            if samples.ndim > 1:
                samples = samples[:, 0]
            on_block(samples * gain)

        audio.backend.stream_input_blocks_until(
            input_index=device.index, stop_event=stop,
            max_duration_seconds=max(0.5, float(max_seconds)),
            sample_rate=audio.SAMPLE_RATE, channels=audio.CHANNELS,
            block_callback=block, level_callback=None)

    def speaker_index(self) -> int | None:
        device = self._resolved("output")
        return getattr(device, "index", None)


# ----------------------------------------------------------------- System
def host_name() -> str:
    try:
        return socket.gethostname()
    except OSError:
        return ""


def ip_address() -> str:
    """Eigene IP im Heimnetz (UDP-„Verbindung“ ohne Senden), sonst ""."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))  # Dokumentationsadresse, es geht nichts hinaus
            return probe.getsockname()[0]
    except OSError:
        return ""


DIGIFUNK_REQUIREMENTS = "requirements-digifunk.txt"


def digifunk_updater(project_root: Path, **kwargs):
    """Updater der Box, der nach jedem Update auch die DigiFunk-Pakete prüft (0.2.1.340).

    Der Box-Updater installiert nur ``requirements-box.txt`` nach. Darum fehlte am Pi
    nach dem Update auf 0.2.1.337 das Paket ``segno`` (kein QR-Code). Hier läuft nach
    jedem Update ``pip install -r requirements-digifunk.txt`` – sind alle Pakete da,
    dauert das nur Sekunden und braucht kein Netz. ``carendmr/box/`` bleibt unverändert.
    """
    import subprocess

    from carendmr.box.updater import PIP_TIMEOUT, BoxUpdater

    class DigiFunkUpdater(BoxUpdater):
        def _install_digifunk(self) -> str:
            if not (self.root / DIGIFUNK_REQUIREMENTS).is_file():
                return ""
            try:
                code, out, err = self._run([self._python, "-m", "pip", "install", "-r", DIGIFUNK_REQUIREMENTS],
                                           self.root, PIP_TIMEOUT)
            except (OSError, subprocess.TimeoutExpired) as error:
                code, out, err = 1, "", str(error)
            if code != 0:
                return ("Achtung: Die DigiFunk-Pakete konnten nicht nachinstalliert werden "
                        f"({(err or '').strip()[-200:]}).")
            return "DigiFunk-Pakete nachinstalliert." if "Successfully installed" in (out or "") else ""

        def install(self) -> str:
            text = super().install()
            if text.startswith("Update von"):
                extra = self._install_digifunk()
                text = f"{text} {extra}" if extra else text
            return text

    return DigiFunkUpdater(project_root, **kwargs)


class SystemPanel:
    """Update (Updater der Box, nur benutzt), Neustart und Herunterfahren (``digifunk.power``)."""

    def __init__(self, project_root: Path, *, updater=None, system=None, run_async=None) -> None:
        self.root = Path(project_root)
        if updater is None:
            updater = digifunk_updater(self.root, branch=UPDATE_BRANCH)
        if system is None:
            from carendmr.digifunk import power as system   # prüft das Ergebnis (0.2.1.253)
        self._updater = updater
        self._system = system
        self.job = BackgroundJob(run_async)
        self.update_info = None

    def check_update(self) -> bool:
        return self.job.start("check", self._updater.check)

    def install_update(self) -> bool:
        return self.job.start("install", self._updater.install)

    def take_result(self):
        done = self.job.take_result()
        if done is not None and done[0] == "check" and not done[2]:
            self.update_info = done[1]
        if done is not None and done[0] == "install" and not done[2]:
            self.update_info = None
        return done

    def reboot(self) -> str:
        try:
            return self._system.reboot()
        except RuntimeError as error:
            raise MenuError(str(error)) from error

    def shutdown(self) -> str:
        try:
            return self._system.shutdown()
        except RuntimeError as error:
            raise MenuError(str(error)) from error
