"""Box-Betriebsart: DMR funken ohne Qt (``python main.py --box``).

Baut den vorhandenen Funkkern (`bootstrap.build_radio_core`) auf und bedient ihn
nur über den `OperatingController`. Empfang läuft automatisch, Senden über die
Tastatur (später über GPIO). Für den Papagei-Test: ``--box --tg 9990``.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Callable

from carendmr.application.channel_rules import required_call_type

READY_TIMEOUT_SECONDS = 20.0
_log = logging.getLogger("carendmr.box.keypad")


class BoxOperationError(RuntimeError):
    """Betrieb nicht möglich (Klartext für die Konsole)."""


class BoxOperation:
    """Dünne, testbare Hülle um den Funkkern für die Box."""

    def __init__(self, project_root: Path, *, core=None, say: Callable[[str], None] = print,
                 announce_tx: bool = True, announce_connect: bool = True) -> None:
        self.project_root = Path(project_root)
        if core is None:
            from carendmr.bootstrap import build_radio_core

            core = build_radio_core(self.project_root)
        self._core = core
        self.controller = core.controller
        self._say = say
        # Im Tastenbetrieb werden Sende-Ansagen abgeschaltet: Der Lautsprecher
        # darf während des Sendens nicht sprechen, sonst nimmt das Mikrofon die
        # Ansage mit auf. Die Rückmeldung übernimmt dort die Vibration.
        self._announce_tx = bool(announce_tx)
        # Im Tastenbetrieb macht die Tastatur die (kurzen) Verbindungs-Ansagen
        # selbst – die ausführlichen Meldungen des Funkkerns bleiben dann stumm,
        # damit sich nichts überlagert.
        self._announce_connect = bool(announce_connect)
        self._transmitting = False
        # Dauerhafte Stummschaltung des Empfangs durch den Nutzer (große Kreis-Taste);
        # getrennt vom kurzen Ducking während einer Ansage.
        self._receive_muted = False
        # Verbindungen serialisieren: Der Start-Connect und ein Tasten-Connect dürfen
        # nicht gleichzeitig laufen (sonst gerät die Zustandsmaschine durcheinander).
        self._connect_lock = threading.Lock()
        events = getattr(core, "events", None)
        if events is not None and hasattr(events, "subscribe"):
            try:
                events.subscribe(self._on_event)
            except Exception:
                pass
        self.talkgroup: int | None = None
        self.timeslot = 2
        self.call_type = "group"
        # Soll die Box mit DMR verbunden sein? (Wächter, 0.2.1.212) – aus nach
        # disconnect()/close(), z. B. beim Wechsel ins FM-Netz.
        self._wants_connection = False

    @property
    def transmitting(self) -> bool:
        return self._transmitting

    @property
    def ready(self) -> bool:
        return self._ready()

    @property
    def wants_connection(self) -> bool:
        return self._wants_connection

    def set_link_timeout(self, seconds: float | None) -> None:
        """Verbindungswächter im Empfang einschalten (0.2.1.212)."""
        try:
            self._core.receive_service.set_link_timeout(seconds)
        except Exception as error:
            _log.warning("Verbindungswächter nicht gesetzt: %s", error)

    def connection_state(self) -> tuple[str, str]:
        """(Funkzustand klein, z. B. „error“; letzte Meldung des Empfangs)."""
        try:
            state = self.controller.snapshot().state
            state = str(getattr(state, "value", state)).lower()
        except Exception:
            state = ""
        try:
            message = str(self._core.receive_service.state_store.get().message or "")
        except Exception:
            message = ""
        return state, message

    @property
    def not_ready_reason(self) -> str:
        """Ansage, warum nicht gesendet werden kann – mit Grund und Ort (0.2.1.212)."""
        from carendmr.box.connection_watch import explain_not_connected

        return explain_not_connected(*self.connection_state())

    def reconnect(self) -> bool:
        """Mit dem zuletzt gewählten Kanal neu verbinden (Wächter)."""
        if self.talkgroup is None:
            return False
        return self.connect(self.talkgroup, self.timeslot, self.call_type)

    def warm_up_microphone(self, seconds: float = 0.4) -> bool:
        """Mikrofon einmal kurz öffnen (gegen verlorene Wortanfänge beim ersten PTT)."""
        try:
            return bool(self._core.audio_send_service.warm_up_input(seconds))
        except Exception:
            return False

    def record_microphone(self, stop_event: threading.Event, max_seconds: float):
        """Nimmt für einen Sprachbefehl auf (0.2.1.208) – es wird NICHT gesendet.

        Gleiches Mikrofon und gleiche Rate (16 kHz mono) wie beim Senden; endet,
        wenn ``stop_event`` gesetzt ist oder ``max_seconds`` erreicht sind.
        Rückgabe: Float-Samples (numpy), ohne Gain.
        """
        import numpy as np

        if self._transmitting:
            raise BoxOperationError("Während des Sendens ist keine Spracheingabe möglich.")
        audio = self._core.audio_send_service
        device = audio.selected_input
        if device is None:
            audio.microphones()
            device = audio.selected_input
        if device is None:
            raise BoxOperationError("Kein Mikrofon gewählt.")
        blocks: list = []
        audio.backend.stream_input_blocks_until(
            input_index=device.index, stop_event=stop_event,
            max_duration_seconds=max(0.5, float(max_seconds)),
            sample_rate=audio.SAMPLE_RATE, channels=audio.CHANNELS,
            block_callback=blocks.append, level_callback=None,
        )
        if not blocks:
            return np.zeros(0, dtype="float32")
        data = np.concatenate([np.asarray(b, dtype="float32").reshape(len(b), -1)[:, 0]
                               for b in blocks])
        return data

    def stream_microphone(self, stop_event: threading.Event, max_seconds: float, block_callback) -> None:
        """Mikrofon blockweise an ``block_callback`` (16 kHz mono, float, ohne Gain).

        Für das FM-Senden gegen den Testreflektor (0.2.1.363); gleiches Mikrofon
        wie bei DMR. Endet bei ``stop_event`` oder nach ``max_seconds``.
        """
        audio = self._core.audio_send_service
        device = audio.selected_input
        if device is None:
            audio.microphones()
            device = audio.selected_input
        if device is None:
            raise BoxOperationError("Kein Mikrofon gewählt.")
        audio.backend.stream_input_blocks_until(
            input_index=device.index, stop_event=stop_event,
            max_duration_seconds=max(0.5, float(max_seconds)),
            sample_rate=audio.SAMPLE_RATE, channels=audio.CHANNELS,
            block_callback=lambda block: block_callback(_first_channel(block)),
            level_callback=None,
        )

    @property
    def microphone_gain(self) -> float:
        """Mikrofon-Verstärkung wie beim Senden („Mikrofon-Lautstärke (dB)“)."""
        try:
            return float(self._core.audio_send_service.tx_input_gain_factor)
        except Exception:
            return 1.0

    @property
    def output_volume_percent(self) -> int:
        try:
            return int(self._core.audio_send_service.output_volume_percent)
        except Exception:
            return 100

    def set_output_volume_percent(self, percent: int) -> int:
        """Setzt die Empfangslautstärke sofort wirksam und speichert sie."""
        audio = self._core.audio_send_service
        value = audio.set_output_volume_percent(percent)  # prüft 0–400
        try:
            self._core.receive_service.set_output_volume_percent(value)
        except Exception:
            pass
        # Der Audio-Dienst speichert auch „agc_enabled“: vorher mit dem Empfang
        # abgleichen, sonst überschreibt ein veralteter Wert die AGC (0.2.1.187).
        try:
            audio.set_agc_enabled(self.agc_enabled)
        except Exception:
            pass
        try:
            audio.save_settings()
        except Exception:
            pass
        return value

    @property
    def receive_muted(self) -> bool:
        return self._receive_muted

    def set_receive_muted(self, muted: bool) -> None:
        """Schaltet NUR die Empfangswiedergabe stumm (Ansagen bleiben hörbar).

        Nutzt die Nutzer-Stummschaltung des Empfangsdienstes (getrennt vom kurzen
        Ducking während einer Ansage), damit sie dauerhaft bleibt, bis sie wieder
        aufgehoben wird.
        """
        self._receive_muted = bool(muted)
        try:
            self._core.receive_service.set_user_muted(self._receive_muted)
        except Exception:
            pass

    @property
    def agc_enabled(self) -> bool:
        try:
            return bool(self._core.receive_service.agc_enabled)
        except Exception:
            return True

    def set_agc_enabled(self, enabled: bool, *, persist: bool = False) -> None:
        """Automatische Lautstärke-Angleichung des Empfangs ein/aus (sofort wirksam).

        Setzt den Wert im Empfangs- UND im Audio-Dienst (der Audio-Dienst schreibt
        ihn in ``audio_send.local.json``); mit ``persist`` wird sofort gespeichert,
        damit er einen Neustart übersteht.
        """
        try:
            self._core.receive_service.set_agc_enabled(bool(enabled))
        except Exception:
            pass
        audio = getattr(self._core, "audio_send_service", None)
        if audio is None:
            return
        try:
            audio.set_agc_enabled(bool(enabled))
        except Exception:
            pass
        if persist:
            audio.save_settings()

    def current_call(self):
        """Aktuell empfangener Sprechdurchgang (CurrentCall) oder None."""
        try:
            return self._core.receive_service.state_store.get().current_call
        except Exception:
            return None

    def last_heard(self):
        """Zuletzt beendeter Empfang (QsoHistoryEntry) oder None."""
        try:
            recent = self._core.receive_service.history.list_recent(1)
            return recent[0] if recent else None
        except Exception:
            return None

    def recent_heard(self, count: int = 5) -> tuple:
        """Zuletzt beendete Empfänge (QsoHistoryEntry), neueste zuerst."""
        try:
            return tuple(self._core.receive_service.history.list_recent(int(count)))
        except Exception:
            return ()

    def update_contacts(self) -> tuple[int, str]:
        """Lädt die RadioID-Kontaktdaten neu (Rufzeichen/Name/Land); (Anzahl, Datum)."""
        return self._core.receive_service.contacts.update()

    def _on_event(self, event) -> None:
        """Zeigt Fehler- und Warnmeldungen des Funkkerns in der Konsole."""
        level = getattr(getattr(event, "level", None), "name", "")
        message = getattr(event, "message", None) or str(event)
        if level in ("ERROR", "WARNING"):
            if not self._announce_connect:
                # Tastenbetrieb: nicht vorlesen – Grund und Ort sagt der
                # Verbindungswächter verständlich an (0.2.1.212).
                _log.warning("[%s] %s", level, message)
                return
            self._say(f"[{level}] {message}")

    def _ready(self) -> bool:
        try:
            return bool(self.controller.snapshot().can_transmit)
        except Exception:
            return False

    def connect(self, talkgroup: int, timeslot: int = 2, call_type: str = "group",
                *, wait_seconds: float | None = None) -> bool:
        # Nur eine Verbindung gleichzeitig (verhindert den Boot-Wettlauf zwischen
        # Start-Connect und Tasten-Connect).
        with self._connect_lock:
            self._wants_connection = True
            return self._connect_locked(talkgroup, timeslot, call_type, wait_seconds=wait_seconds)

    def _connect_locked(self, talkgroup: int, timeslot: int, call_type: str,
                        *, wait_seconds: float | None) -> bool:
        call_type, notice = required_call_type(int(talkgroup), call_type)
        _log.info("connect: TG=%s TS=%s %s", talkgroup, timeslot, call_type)
        # Laufende Sendung und Verbindung erst beenden: Die Zustandsmaschine
        # erlaubt keinen direkten Wechsel connected -> connecting (wie das
        # Hauptfenster: erst trennen, dann neu verbinden).
        if self._transmitting:
            self.stop_tx()
        if not getattr(self.controller.snapshot(), "can_edit_parameters", True):
            try:
                self.controller.disconnect(wait_timeout=6.0)
            except Exception as error:
                _log.warning("disconnect vor connect fehlgeschlagen: %s", error)
        self.controller.connect(int(talkgroup), int(timeslot), call_type)
        self.talkgroup, self.timeslot, self.call_type = int(talkgroup), int(timeslot), call_type
        if notice and self._announce_connect:
            self._say(notice)
        label = self._channel_label()
        # Die Anmeldung läuft im Hintergrund; auf Sendebereitschaft warten.
        timeout = READY_TIMEOUT_SECONDS if wait_seconds is None else wait_seconds
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._ready():
                _log.info("connect: bereit (TG=%s)", talkgroup)
                if self._announce_connect:
                    self._say(f"Verbunden: {label}. Empfang läuft, bereit zum Senden.")
                return True
            time.sleep(0.2)
        state_name = getattr(getattr(self.controller.snapshot(), "state", None), "name", "?")
        _log.warning("connect: nach %.0fs nicht verbunden (TG=%s), Zustand=%s",
                     timeout, talkgroup, state_name)
        if self._announce_connect:
            self._say(f"Mit {label} verbunden, aber die Funkverbindung ist noch nicht aktiv. "
                      "Prüfe Station, Server und Netz (Verbindungstest in der Web-Verwaltung). "
                      "Mit „s“ den Status ansehen.")
        return False

    def _channel_label(self) -> str:
        art = "Privatruf" if self.call_type == "private" else "Gruppenruf"
        return f"Talkgroup {self.talkgroup}, Zeitschlitz {self.timeslot}, {art}"

    def start_tx(self) -> None:
        if self._transmitting:
            return
        if not self._ready():
            if self._announce_tx:
                self._say("Senden geht erst, wenn die Verbindung aktiv ist. "
                          "Kurz warten, mit „s“ den Status prüfen und erneut Enter.")
            return
        self.controller.start_ptt()
        self._transmitting = True
        if self._announce_tx:
            self._say("Sendung läuft – jetzt sprechen.")

    def stop_tx(self) -> None:
        if not self._transmitting:
            return
        self.controller.stop_ptt()
        self._transmitting = False
        if self._announce_tx:
            self._say("Sendung beendet.")

    def toggle_tx(self) -> None:
        self.stop_tx() if self._transmitting else self.start_tx()

    def _statistics(self):
        try:
            return self._core.receive_service.state_store.get().statistics
        except Exception:
            return None

    def status(self) -> None:
        snapshot = self.controller.snapshot()
        state = getattr(snapshot.state, "name", str(snapshot.state))
        line = (f"Netz DMR, {self._channel_label()}, Zustand {state}, "
                f"{'sendet' if self._transmitting else 'empfängt'}.")
        stats = self._statistics()
        if stats is not None:
            line += (f" Empfang: {stats.datagrams} Datagramme, "
                     f"{stats.voice_bursts} Sprach-Bursts, "
                     f"{stats.decoded_codewords} dekodiert.")
        self._say(line)

    def disconnect(self) -> None:
        """DMR trennen, Talkgroup merken (Netzwechsel zu FM, 0.2.1.196)."""
        with self._connect_lock:
            self._wants_connection = False
            if self._transmitting:
                self.stop_tx()
            self.controller.disconnect(wait_timeout=6.0)

    def close(self) -> None:
        self._wants_connection = False
        try:
            if self._transmitting:
                self.stop_tx()
        finally:
            try:
                self.controller.disconnect(wait_timeout=5.0)
            except Exception:
                pass


def default_talkgroup(project_root: Path) -> int:
    from carendmr.config import ConfigError, load_config

    try:
        config = load_config(Path(project_root) / "config" / "config.json")
        return int(config["dmr"]["default_talkgroup"])
    except (ConfigError, KeyError, TypeError, ValueError):
        return 9990  # Papagei als sicherer Rückfall


HELP = (
    "Bedienung:\n"
    "  Enter oder t  = Senden ein/aus (dann sprechen)\n"
    "  Zahl          = Talkgroup wählen, z. B. 262  oder  9990 2 privat\n"
    "  s             = Status und Empfangs-Zähler\n"
    "  h             = diese Hilfe\n"
    "  q             = Ende"
)


def parse_channel(line: str) -> tuple[int, int, str]:
    """Zerlegt eine Eingabe wie „262 1 privat“ in (Talkgroup, Zeitschlitz, Rufart)."""
    parts = line.split()
    talkgroup = int(parts[0])
    timeslot = 2
    call_type = "group"
    for token in parts[1:]:
        value = token.strip().lower()
        if value in ("1", "2"):
            timeslot = int(value)
        elif value in ("privat", "private", "p"):
            call_type = "private"
        elif value in ("gruppe", "group", "g"):
            call_type = "group"
        else:
            raise ValueError(f"„{token}“ versteht die Box nicht. Erlaubt: 1, 2, gruppe, privat.")
    return talkgroup, timeslot, call_type


def run_box_operation(
    project_root: Path,
    *,
    talkgroup: int | None = None,
    reader: Callable[[], str] | None = None,
    say: Callable[[str], None] = print,
) -> int:
    """Konsolen-Betrieb. Rückgabe 0 = sauber beendet."""
    from carendmr.application.station_settings_service import StationSettingsService

    station = StationSettingsService(project_root)
    try:
        station.load()
    except Exception:
        say("Die DMR-Station ist noch nicht eingerichtet. "
            "Bitte zuerst in der Web-Verwaltung (python main.py --box-web) ausfüllen.")
        return 2

    try:
        operation = BoxOperation(project_root, say=say)
    except Exception as error:
        say(f"Funkkern konnte nicht gestartet werden: {error}")
        return 2

    target = int(talkgroup) if talkgroup else default_talkgroup(project_root)
    try:
        operation.connect(target)
    except Exception as error:
        say(f"Verbindung fehlgeschlagen: {error}")
        operation.close()
        return 2

    say(HELP)

    def prompt() -> str:
        marker = " SENDET" if operation.transmitting else ""
        return input(f"[TG {operation.talkgroup}{marker}] ")

    read = reader or prompt
    try:
        while True:
            try:
                line = read().strip()
            except (EOFError, KeyboardInterrupt):
                break
            low = line.lower()
            if low == "q":
                break
            try:
                if line == "" or low == "t":
                    operation.toggle_tx()
                elif low in ("s", "status"):
                    operation.status()
                elif low in ("h", "?", "hilfe", "help"):
                    say(HELP)
                elif line[:1].isdigit():
                    talkgroup, timeslot, call_type = parse_channel(line)
                    operation.connect(talkgroup, timeslot, call_type)
                else:
                    say("Nicht verstanden. " + HELP)
            except Exception as error:  # nie wegen eines Bedienfehlers abstürzen
                say(f"Fehler: {error}")
    finally:
        operation.close()
        say("Betrieb beendet.")
    return 0


def _first_channel(block):
    """Erster Kanal eines Eingangsblocks als flaches float-Array."""
    import numpy as np

    data = np.asarray(block, dtype="float32")
    return data.reshape(len(data), -1)[:, 0] if data.ndim > 1 else data
