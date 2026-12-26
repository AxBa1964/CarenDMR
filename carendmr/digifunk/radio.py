"""Funkbedienung von DigiFunk (Qt-frei, testbar).

Die Oberfläche spricht nur mit ``DigiFunkRadio``. Jedes Netz (zuerst DMR,
später FM, YSF …) ist ein austauschbarer Baustein mit derselben Schnittstelle
(``NetworkBackend``) – so kommen weitere Netze ohne Umbau der Oberfläche dazu
(Anforderung A4). Der DMR-Baustein nutzt die erprobte ``BoxOperation`` der Box
(nur importiert, Box-Code bleibt unverändert) und damit den gemeinsamen
Funkkern mit dem ``OperatingController``.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

from carendmr.digifunk.actions import HOTLIST_ACTIONS, Action

_log = logging.getLogger("carendmr.digifunk")

# Vorbelegung wie bei der Desktop-Ersteinrichtung (CLAUDE.md, „Ersteinrichtung“).
DEFAULT_CHANNELS = (
    (91, "World", 2, "group"),
    (9990, "Papagei", 2, "private"),
    (262, "Deutschland", 2, "group"),
    (2623, "NI/HB", 2, "group"),
)
VOLUME_MAX = 200
MIN_CALL_CHOICES = (0, 1, 2, 3)   # kurze Durchgänge ausblenden: unter … s, 0 = alle zeigen
RECENT_OVERFETCH = 6              # so viel mehr holen, wenn kurze Durchgänge ausgeblendet werden


def keep_heard(heard: "Heard", min_seconds: float) -> bool:
    """Durchgang zeigen? Unbekannte Länge wird immer gezeigt (0.2.1.244)."""
    return min_seconds <= 0 or heard.duration is None or heard.duration >= min_seconds


@dataclass(frozen=True)
class Channel:
    talkgroup: int
    name: str = ""
    timeslot: int = 2
    call_type: str = "group"
    # YSF: Raum (DG-ID) zum Hören und Senden und sein Name (0.2.1.302, ein Raum ab 0.2.1.303)
    room: int | None = None
    room_name: str = ""

    def label(self) -> str:
        return f"{self.talkgroup} {self.name}".strip()

    def key(self) -> tuple:
        """Kanal ohne Namen vergleichen; bei YSF gehört der Senderaum dazu."""
        return (self.talkgroup, self.timeslot, self.call_type, self.room)

    def renamed(self, name: str) -> "Channel":
        return replace(self, name=name)


def channel_from(item) -> Channel:
    """Favorit/Hotlist-Eintrag (Box- oder YSF-Format) → ``Channel`` mit Raum."""
    room = getattr(item, "room", None)
    return Channel(int(item.talkgroup), item.name, int(item.timeslot or 0) or 2, item.call_type or "group",
                   room=int(room) if room is not None else None,
                   room_name=str(getattr(item, "room_name", "") or ""))


@dataclass(frozen=True)
class Heard:
    callsign: str
    name: str = ""
    city: str = ""
    country: str = ""
    talkgroup: int = 0
    seconds: float = 0.0          # laufend: Dauer; zuletzt gehört: Alter in Sekunden
    duration: float | None = None  # zuletzt gehört: Länge des Durchgangs (None = unbekannt)
    source_id: int = 0             # DMR-ID (0 = unbekannt), für „schon gearbeitet?“ (0.2.1.249)
    room: int | None = None        # YSF: Raum (DG-ID) aus den Funkdaten, „76/DC6PZ“ (0.2.1.300)


@dataclass(frozen=True)
class RadioStatus:
    network: str = "dmr"
    state: str = "disconnected"    # disconnected/connecting/connected/transmitting/error
    message: str = ""
    channel: Channel | None = None
    channel_name: str = ""
    transmitting: bool = False
    current: Heard | None = None
    recent: tuple[Heard, ...] = field(default_factory=tuple)
    volume: int = 100
    muted: bool = False
    blocked: bool = False          # gesperrte Station sendet (Sperrliste, 0.2.1.257)


class NetworkBackend(Protocol):
    """Schnittstelle eines Netzes (DMR, später FM, YSF …)."""

    name: str

    def connect(self, channel: Channel) -> bool: ...
    def disconnect(self) -> None: ...
    def start_tx(self) -> bool: ...
    def stop_tx(self) -> None: ...
    def state(self) -> tuple[str, str]: ...
    def current(self) -> Heard | None: ...
    def recent(self, count: int) -> tuple[Heard, ...]: ...
    def volume(self) -> int: ...
    def set_volume(self, percent: int) -> int: ...
    def muted(self) -> bool: ...
    def set_muted(self, muted: bool) -> None: ...
    def channel_name(self, talkgroup: int) -> str: ...
    def close(self) -> None: ...


def _age_seconds(stamp: str, now: datetime | None = None) -> float:
    try:
        then = datetime.fromisoformat(str(stamp))
    except ValueError:
        return 0.0
    now = now or (datetime.now(then.tzinfo) if then.tzinfo else datetime.now())
    return max(0.0, (now - then).total_seconds())


def apply_saved_audio(project_root: Path, operation) -> bool:
    """Gespeicherte AGC und Lautstärke beim Start anwenden (Fehler 06.12.2026).

    Der Funkkern startet mit AGC aus; gespeichert ist der Wert in
    ``config/audio_send.local.json``. Die Box wendet ihn in ``box/keypad/runner.py``
    an – DigiFunk tut hier dasselbe (nur benutzen, Box unverändert). Erst AGC, dann
    Lautstärke: Das Speichern der Lautstärke schreibt die AGC mit.
    Ohne gespeicherte Datei bleibt alles bei der Vorgabe. True, wenn angewendet.
    """
    from carendmr.box.audio_settings import SETTINGS_FILE, BoxAudioSettings

    if not (Path(project_root) / "config" / SETTINGS_FILE).is_file():
        return False
    try:
        settings = BoxAudioSettings(project_root)
        agc, volume = settings.agc_enabled(), settings.output_volume_percent()
        operation.set_agc_enabled(agc)
        operation.set_output_volume_percent(volume)
    except Exception as error:   # Start nie daran scheitern lassen
        _log.warning("Audio-Einstellungen nicht angewendet: %s", error)
        return False
    _log.info("Audio-Einstellungen angewendet: AGC=%s, Lautstärke=%s %%", agc, volume)
    return True


def make_recorder(core, hub=None):
    """Aufzeichnung für Funkrunden an Empfang und Senden des Kerns hängen (0.2.1.248) oder None.

    DigiFunk nutzt die Desktop-Dienste nicht; die Beobachter des Kerns sind darum frei.
    Den Empfang verteilt ``RxHub`` (0.2.1.257) – gesperrte Stationen kommen nicht an.
    """
    try:
        from carendmr.digifunk.round_recorder import RoundRecorder

        recorder = RoundRecorder(Path(core.project_root))
        if hub is not None:     # Rufzeichen für die Textmarken (0.2.1.283); der Hub bekommt es später
            recorder.callsign_lookup = lambda dmr_id: (hub.callsign_lookup(dmr_id)
                                                       if hub.callsign_lookup is not None else "")
        listener = lambda source, talkgroup, _slot, _stream, samples, _errors=0: recorder.add_rx(  # noqa: E731
            talkgroup, samples, source)
        if hub is not None:
            hub.add_pcm_listener(listener)
        else:
            core.receive_service.set_decoded_pcm_callback(listener)
        core.audio_send_service.set_tx_pcm_observer(recorder.add_tx)
        return recorder
    except Exception as error:   # Aufzeichnung darf den Start nie verhindern
        _log.warning("Aufzeichnung nicht verfügbar: %s", error)
        return None


def make_clips(core, hub):
    """Mitschnitte je Durchgang (0.2.1.261) an den Empfangsverteiler hängen oder None."""
    try:
        from carendmr.digifunk.clips import ClipRecorder

        clips = ClipRecorder(Path(core.project_root), callsign_lookup=hub.callsign_lookup)
        hub.add_activity_listener(clips.on_activity)
        hub.add_pcm_listener(clips.on_pcm)
        return clips
    except Exception as error:   # Mitschnitte dürfen den Start nie verhindern
        _log.warning("Mitschnitte nicht verfügbar: %s", error)
        return None


def make_logbook(core):
    """Logbuch zum Funkkern (Empfangshistorie des Kerns) oder None."""
    try:
        from carendmr.digifunk.logbook import DigiLogbook

        return DigiLogbook(Path(core.project_root), core.receive_service.history)
    except Exception as error:   # Logbuch darf den Start nie verhindern
        _log.warning("Logbuch nicht verfügbar: %s", error)
        return None


class DmrBackend:
    """DMR über BrandMeister – dünne Hülle um ``BoxOperation``."""

    name = "dmr"

    def __init__(self, project_root: Path, *, operation=None, names=None, core=None) -> None:
        if operation is None:
            from carendmr.bootstrap import build_radio_core
            from carendmr.box.operation import BoxOperation

            core = core or build_radio_core(Path(project_root))
            operation = BoxOperation(Path(project_root), core=core,
                                     say=lambda text: _log.info("%s", text),
                                     announce_tx=False, announce_connect=False)
            apply_saved_audio(Path(project_root), operation)
            from carendmr.digifunk.connection import LINK_TIMEOUT_SECONDS

            # Zeitüberwachung: bleibt der Server stumm, meldet der Kern „Fehler“ (0.2.1.250)
            operation.set_link_timeout(LINK_TIMEOUT_SECONDS)
            from carendmr.digifunk.rx_output import install as install_rx_output

            install_rx_output(core)        # AGC passend zur Lautstärke (0.2.1.234)
        if names is None:
            from carendmr.digifunk.tg_names import TalkgroupBook

            names = TalkgroupBook(Path(project_root))      # lädt selbst (0.2.1.279)
        self._op = operation
        self._names = names
        self._core = core
        self.audio = None
        self.logbook = None
        self.recorder = None
        self.clips = None
        from carendmr.digifunk.rx_hub import RxHub

        self.rx_hub = RxHub()                               # Empfang verteilen, Sperrliste (0.2.1.257)
        self.private_calls = None                           # Ruf-Hinweis: Privatruf an mich (0.2.1.442)
        if core is not None:
            from carendmr.digifunk import rx_output
            from carendmr.digifunk.menu_services import AudioControls

            if self.rx_hub.install(core):
                contacts = getattr(core.receive_service, "contacts", None)
                if contacts is not None:
                    self.rx_hub.callsign_lookup = lambda dmr_id: getattr(
                        contacts.lookup(dmr_id), "callsign", "")
                rx_output.set_block_check(self.rx_hub.blocked_now)
            from carendmr.digifunk.private_call import IncomingPrivateCalls

            calls = IncomingPrivateCalls(lambda dmr_id: (self.rx_hub.callsign_lookup(dmr_id)
                                                         if self.rx_hub.callsign_lookup is not None else ""))
            if calls.install(core):
                self.private_calls = calls
            self.audio = AudioControls(core, operation)   # Menüseite „Audio“ (0.2.1.221)
            self.logbook = make_logbook(core)               # Menüseite „Logbuch“ (0.2.1.240)
            self.recorder = make_recorder(core, self.rx_hub)  # Funkrunden aufzeichnen (0.2.1.248)
            self.clips = make_clips(core, self.rx_hub)       # Mitschnitte (0.2.1.261)

    @property
    def core(self):
        """Funkkern (für die gemeinsame Tonausgabe des YSF-Netzes, 0.2.1.290) oder None."""
        return self._core

    def audio_send_service(self):
        """Sendeweg des Kerns (für die Rauschunterdrückung, 0.2.1.267) oder None."""
        return getattr(self._core, "audio_send_service", None)

    def link_client(self):
        """Offene BrandMeister-Verbindung (für die Ampel, 0.2.1.260) oder None."""
        service = getattr(self._core, "receive_service", None)
        return getattr(service, "session_client", None) if service is not None else None

    def receive_statistics(self):
        """Empfangsstatistik des Kerns (Sprachrahmen, verdeckte Rahmen) oder None."""
        service = getattr(self._core, "receive_service", None)
        try:
            return service.state_store.get().statistics if service is not None else None
        except Exception:
            return None

    def tx_limit_seconds(self) -> int:
        """Sendezeitlimit des Funkkerns in Sekunden (0 = unbegrenzt)."""
        service = getattr(self._core, "audio_send_service", None)
        return int(getattr(service, "tx_safety_limit_seconds", 0) or 0)

    def connect(self, channel: Channel) -> bool:
        return bool(self._op.connect(channel.talkgroup, channel.timeslot, channel.call_type))

    def disconnect(self) -> None:
        self._op.disconnect()

    def start_tx(self) -> bool:
        if not self._op.ready:
            return False
        self._op.start_tx()
        return bool(self._op.transmitting)

    def stop_tx(self) -> None:
        self._op.stop_tx()

    def state(self) -> tuple[str, str]:
        state, message = self._op.connection_state()
        if self._op.transmitting:
            state = "transmitting"
        return state or "disconnected", message

    def current(self) -> Heard | None:
        call = self._op.current_call()
        if call is None:
            return None
        contact = getattr(call, "contact", None)
        return Heard(
            callsign=getattr(contact, "callsign", "") or str(call.source_id),
            name=getattr(contact, "display_name", "") if contact else "",
            city=getattr(contact, "city", "") if contact else "",
            country=getattr(contact, "country", "") if contact else "",
            talkgroup=int(call.talkgroup),
            seconds=float(getattr(call, "elapsed_seconds", 0.0)),
            source_id=int(getattr(call, "source_id", 0) or 0),
        )

    def recent(self, count: int) -> tuple[Heard, ...]:
        entries = []
        for entry in self._op.recent_heard(count):
            entries.append(Heard(
                callsign=entry.callsign or str(entry.source_id),
                name=entry.name, city=entry.city, country=entry.country,
                talkgroup=int(entry.talkgroup), seconds=_age_seconds(entry.ended_at),
                duration=float(getattr(entry, "duration_seconds", 0.0) or 0.0),
                source_id=int(getattr(entry, "source_id", 0) or 0),
            ))
        return tuple(entries)

    def volume(self) -> int:
        return int(self._op.output_volume_percent)

    def set_volume(self, percent: int) -> int:
        return int(self._op.set_output_volume_percent(percent))

    def muted(self) -> bool:
        return bool(self._op.receive_muted)

    def set_muted(self, muted: bool) -> None:
        self._op.set_receive_muted(muted)

    @property
    def names(self):
        """TG-Namensliste (``TalkgroupBook``) – Laden und Knopf unter Einrichtung (0.2.1.279)."""
        return self._names

    def channel_name(self, talkgroup: int) -> str:
        try:
            return self._names.cached(talkgroup)
        except Exception:
            return ""

    def close(self) -> None:
        self._op.close()


class DigiFunkRadio:
    """Aktionen → Funk. Verbinden läuft im Hintergrund, die Oberfläche blockiert nie."""

    def __init__(self, backends: dict[str, NetworkBackend], *, favorites=None,
                 on_channel_changed: Callable[[str, Channel], None] | None = None,
                 run_async: Callable[[Callable[[], None]], None] | None = None,
                 blocklist=None) -> None:
        if not backends:
            raise ValueError("Mindestens ein Netz nötig.")
        self._backends = dict(backends)
        self.blocklist = blocklist                # Sperrliste (0.2.1.257) oder None
        for backend in self._backends.values():
            hub = getattr(backend, "rx_hub", None)
            if hub is not None:
                hub.blocklist = blocklist
            logbook = getattr(backend, "logbook", None)
            if logbook is not None and blocklist is not None:
                logbook.blocked = blocklist.blocked
            if hasattr(backend, "blocklist"):           # YSF: Ton gesperrter Stationen stumm (0.2.1.331)
                backend.blocklist = blocklist
        self.network = next(iter(self._backends))
        self._favorites = favorites
        self._on_channel_changed = on_channel_changed
        self._run_async = run_async or self._thread
        self.channel: Channel | None = None
        self._muted_volume: int | None = None
        self.min_call_seconds: float = 1.0      # kurze Durchgänge ausblenden (Einstellung)
        # Rückruf (0.2.1.245): Kanal vor dem ersten Rückruf; „zurück“ führt dorthin.
        self.return_channel: Channel | None = None
        self.return_network: str | None = None   # Netz des Rückwegs (0.2.1.290)

    @staticmethod
    def _thread(job: Callable[[], None]) -> None:
        threading.Thread(target=job, name="digifunk-radio", daemon=True).start()

    @property
    def backend(self) -> NetworkBackend:
        return self._backends[self.network]

    @property
    def networks(self) -> tuple[str, ...]:
        return tuple(self._backends)

    @property
    def favorites_service(self):
        """Gemeinsame Favoritenliste (für die Menüseite „Favoriten“)."""
        return self._favorites

    def audio_controls(self):
        """Audio-Einstellungen des aktuellen Netzes oder None."""
        return getattr(self.backend, "audio", None)

    def tx_limit_seconds(self) -> int:
        """Sendezeitlimit des aktuellen Netzes (0 = unbegrenzt oder unbekannt)."""
        getter = getattr(self.backend, "tx_limit_seconds", None)
        try:
            return int(getter()) if callable(getter) else 0
        except Exception:
            return 0

    def link_client(self):
        """Offene Serververbindung des aktuellen Netzes (Ampel) oder None."""
        getter = getattr(self.backend, "link_client", None)
        try:
            return getter() if callable(getter) else None
        except Exception:
            return None

    def receive_statistics(self):
        getter = getattr(self.backend, "receive_statistics", None)
        try:
            return getter() if callable(getter) else None
        except Exception:
            return None

    def take_private_calls(self) -> tuple:
        """Ruf-Hinweis (0.2.1.442): neue Privatrufe an die eigene ID (nur DMR), sonst leer."""
        calls = getattr(self._backends.get("dmr"), "private_calls", None)
        if calls is None:
            return ()
        found = calls.take()
        if self.blocklist is not None:
            found = tuple(c for c in found if not self.blocklist.blocked(c.source_id, c.callsign))
        return found if self.network == "dmr" else ()

    def logbook(self):
        """Logbuch des aktuellen Netzes (``DigiLogbook``) oder None."""
        return getattr(self.backend, "logbook", None)

    def all_logbooks(self) -> tuple:
        """Logbücher aller Netze (Einstellungen gelten überall, 0.2.1.331)."""
        return tuple(lb for lb in (getattr(b, "logbook", None) for b in self._backends.values())
                     if lb is not None)

    def recorder(self):
        """Aufzeichnung für Funkrunden (``RoundRecorder``) oder None."""
        return getattr(self.backend, "recorder", None)

    def clips(self):
        """Mitschnitte je Durchgang (``ClipRecorder``) oder None."""
        return getattr(self.backend, "clips", None)

    # ------------------------------------------------------------ Kanäle
    def favorites(self) -> tuple[Channel, ...]:
        channels = ()
        if self._favorites is not None:
            try:
                channels = tuple(channel_from(c) for c in self._favorites.favorites(self.network))
            except Exception as error:
                _log.warning("Favoriten nicht lesbar: %s", error)
        return channels or tuple(Channel(*item) for item in self.default_channels())

    def default_channels(self) -> tuple:
        """Vorbelegung des aktuellen Netzes (DMR: 91, 9990 …; YSF: 26200, 0.2.1.290)."""
        return tuple(getattr(self.backend, "default_channels", DEFAULT_CHANNELS) or DEFAULT_CHANNELS)

    def hotlist(self) -> tuple[Channel | None, ...]:
        slots: list[Channel | None] = [None] * 4
        if self._favorites is not None:
            try:
                for index, item in enumerate(self._favorites.hotlist(self.network)[:4]):
                    if item is not None:
                        slots[index] = channel_from(item)
            except Exception as error:
                _log.warning("Hotliste nicht lesbar: %s", error)
        if not any(slots):
            defaults = self.favorites()[:4]
            slots[:len(defaults)] = defaults
        return tuple(slots)

    def select(self, channel: Channel, *, temporary: bool = False, network: str | None = None) -> None:
        """Kanal wählen. ``temporary`` (Rückruf): nicht als letzten Kanal merken,
        Rückweg zum vorigen Kanal behalten; sonst gilt kein Rückweg mehr.
        ``network``: Kanal gehört zu diesem Netz (z. B. DMR-TG aus Spektrum/Rückruf, während
        YSF läuft) – dann vorher dorthin wechseln (0.2.1.290)."""
        previous, previous_network = self.channel, self.network
        back, back_network = self.return_channel, self.return_network
        if network is not None and network != self.network and network in self._backends:
            self.use_network(network, disconnect=True)
            self.return_channel, self.return_network = back, back_network
        if temporary:
            if self.return_channel is None and previous is not None:
                self.return_channel = previous
                self.return_network = previous_network
        else:
            self.return_channel = None
        if not channel.name:
            # Name einmal beim Wählen nachschlagen – nicht bei jeder Anzeige (0.2.1.216).
            try:
                name = self.backend.channel_name(channel.talkgroup)
            except Exception:
                name = ""
            if name:
                channel = channel.renamed(name)
        self.channel = channel
        if self._on_channel_changed is not None and not temporary:
            self._on_channel_changed(self.network, channel)
        backend = self.backend

        def job() -> None:
            try:
                backend.connect(channel)
            except Exception as error:
                _log.warning("Verbinden fehlgeschlagen (%s): %s", channel.talkgroup, error)

        self._run_async(job)

    def reconnect(self) -> bool:
        """Gewählten Kanal neu verbinden (Verbindungsüberwachung); blockiert – nur im Hintergrund."""
        channel = self.channel
        if channel is None:
            return False
        return bool(self.backend.connect(channel))

    def call_private(self, dmr_id: int, callsign: str = "", timeslot: int = 2) -> Channel:
        """Rückruf als Privatruf an eine DMR-ID; gesendet wird erst mit PTT."""
        if int(dmr_id) <= 0:
            raise ValueError("DMR-ID fehlt.")
        channel = Channel(int(dmr_id), callsign or str(dmr_id), timeslot if timeslot in (1, 2) else 2,
                          "private")
        self.select(channel, temporary=True, network="dmr")
        return channel

    def refresh_channel_name(self) -> None:
        """Nach dem Laden der TG-Liste: fehlenden Namen der aktuellen TG nachtragen (0.2.1.279)."""
        channel = self.channel
        if channel is None or channel.name or channel.call_type != "group":
            return
        try:
            name = self.backend.channel_name(channel.talkgroup)
        except Exception:
            name = ""
        if name and self.channel is channel:
            self.channel = channel.renamed(name)

    def visit_talkgroup(self, talkgroup: int, timeslot: int = 2) -> Channel:
        """Auf die TG einer gehörten Station wechseln – mit Rückweg wie beim Rückruf."""
        channel = Channel(int(talkgroup), "", timeslot if timeslot in (1, 2) else 2, "group")
        self.select(channel, temporary=True, network="dmr")     # TGs kommen aus DMR-Quellen
        return self.channel or channel

    def visit_room(self, room: int, room_name: str = "") -> Channel | None:
        """YSF: im selben Reflektor in einen anderen Raum wechseln – vorübergehend, mit Rückweg
        „zurück“; der Favorit bleibt unverändert (Wasserfall antippen, Axel 07.12., 0.2.1.303)."""
        current = self.channel
        if current is None:
            return None
        channel = replace(current, room=int(room), room_name=room_name)
        self.select(channel, temporary=True)
        return channel

    def return_to_previous(self) -> Channel | None:
        """Zurück zum Kanal vor dem Rückruf; None, wenn es keinen Rückweg gibt."""
        channel = self.return_channel
        if channel is None:
            return None
        self.select(channel, network=self.return_network)
        return channel

    def select_talkgroup(self, talkgroup: int) -> None:
        for channel in self.favorites():
            if channel.talkgroup == int(talkgroup):
                self.select(channel)
                return
        self.select(Channel(int(talkgroup), self.backend.channel_name(int(talkgroup))))

    def step_favorite(self, delta: int) -> None:
        channels = self.favorites()
        keys = [c.key() for c in channels]
        current = self.channel
        key = current.key() if current else None
        index = keys.index(key) if key in keys else -1
        self.select(channels[(index + delta) % len(channels)])

    # ------------------------------------------------------------- Senden
    def ptt_pressed(self) -> bool:
        try:
            return self.backend.start_tx()
        except Exception as error:
            _log.warning("Senden nicht gestartet: %s", error)
            return False

    def ptt_released(self) -> None:
        try:
            self.backend.stop_tx()
        except Exception as error:
            _log.warning("Senden nicht beendet: %s", error)

    # --------------------------------------------------------- Lautstärke
    def change_volume(self, delta: int) -> int:
        backend = self.backend
        if backend.muted():
            backend.set_muted(False)
        value = max(0, min(VOLUME_MAX, backend.volume() + int(delta)))
        return backend.set_volume(value)

    def set_volume(self, percent: int) -> int:
        """Lautstärke direkt setzen (Schieberegler); hebt Stumm auf wie +/−."""
        return self.change_volume(int(percent) - self.backend.volume())

    def toggle_mute(self) -> bool:
        backend = self.backend
        backend.set_muted(not backend.muted())
        return backend.muted()

    # ------------------------------------------------------------- Aktionen
    def perform(self, action: Action, *, volume_step: int = 10) -> bool:
        """Führt Funk-Aktionen aus; False = Sache der Oberfläche (Menü, Eingabe …)."""
        if action in HOTLIST_ACTIONS:
            channel = self.hotlist()[HOTLIST_ACTIONS.index(action)]
            if channel is not None:
                self.select(channel)
            return True
        if action is Action.VOLUME_UP:
            self.change_volume(volume_step)
            return True
        if action is Action.VOLUME_DOWN:
            self.change_volume(-volume_step)
            return True
        if action is Action.MUTE:
            self.toggle_mute()
            return True
        if action is Action.NEXT_FAVORITE:
            self.step_favorite(1)
            return True
        if action is Action.PREVIOUS_FAVORITE:
            self.step_favorite(-1)
            return True
        if action is Action.NONE:
            return True
        return False

    def switch_network(self) -> str:
        """Nächstes Netz; mit nur DMR bleibt alles, wie es ist."""
        names = self.networks
        if len(names) < 2:
            return self.network
        return self.use_network(names[(names.index(self.network) + 1) % len(names)], disconnect=True)

    def use_network(self, name: str, *, disconnect: bool = False) -> str:
        """Auf ein bestimmtes Netz stellen (Start: zuletzt benutztes Netz, 0.2.1.290).

        ``disconnect``: altes Netz trennen (gibt auch das Tongerät frei). Der Kanal
        gilt danach als nicht gewählt; einen Rückweg ins alte Netz gibt es nicht mehr.
        """
        if name not in self._backends or name == self.network:
            return self.network
        if disconnect:
            try:
                self.backend.disconnect()
            except Exception as error:
                _log.warning("Netz %s nicht getrennt: %s", self.network, error)
        self.network = name
        self.channel = None
        self.return_channel = None
        self.return_network = None
        return self.network

    # -------------------------------------------------------------- Status
    def status(self, recent_count: int = 5) -> RadioStatus:
        backend = self.backend
        try:
            state, message = backend.state()
        except Exception as error:
            state, message = "error", str(error)
        name = self.channel.name if self.channel is not None else ""

        def safe(getter, fallback):
            try:
                return getter()
            except Exception:
                return fallback

        current = safe(backend.current, None)
        blocked = current is not None and self.is_blocked(current)
        return RadioStatus(
            network=self.network,
            state=state,
            message=message,
            channel=self.channel,
            channel_name=name,
            transmitting=state == "transmitting",
            current=None if blocked else current,
            blocked=blocked,
            recent=safe(lambda: self.recent(recent_count), ()),
            volume=safe(backend.volume, 100),
            muted=safe(backend.muted, False),
        )

    def recent(self, count: int = 5) -> tuple[Heard, ...]:
        """Zuletzt gehört, ohne Durchgänge kürzer als ``min_call_seconds`` (Kerchunks)."""
        minimum = float(self.min_call_seconds or 0)
        if minimum <= 0 and not self.blocklist:
            return tuple(self.backend.recent(count))
        entries = self.backend.recent(count * RECENT_OVERFETCH)
        return tuple(h for h in entries
                     if keep_heard(h, minimum) and not self.is_blocked(h))[:count]

    def is_blocked(self, heard: Heard) -> bool:
        """Station auf der Sperrliste? (ID oder Rufzeichen)"""
        blocklist = self.blocklist
        if not blocklist:
            return False
        try:
            return bool(blocklist.blocked(heard.source_id, heard.callsign))
        except Exception:
            return False

    def close(self) -> None:
        for backend in self._backends.values():
            try:
                backend.close()
            except Exception as error:
                _log.warning("Netz %s nicht sauber beendet: %s", backend.name, error)


def back_label(channel: Channel | None) -> str:
    """Kanal für „zurück: …“ – Gruppe mit Name, Privatruf mit Rufzeichen."""
    if channel is None:
        return "–"
    if getattr(channel, "room", None) is not None:          # YSF: „26200 DE-Deutschland (Raum 63)“
        return f"{channel.label()} (Raum {channel.room})"
    return channel.label() if channel.call_type == "group" else (channel.name or str(channel.talkgroup))


def format_age(seconds: float, language: str = "de") -> str:
    from carendmr.digifunk.i18n import tr

    minutes = int(seconds // 60)
    return tr("just_now", language) if minutes < 1 else tr("minutes_ago", language, n=minutes)
