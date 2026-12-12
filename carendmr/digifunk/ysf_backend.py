"""YSF/C4FM als Netz in DigiFunk (Qt-frei, 0.2.1.290, Konzept „Mehrere Netze“ b–c).

Ein YSF-Kanal ist ein **Reflektor** (5-stellige Nummer aus der Reflektorliste,
``carendmr/ysf/hosts.py``); ``Channel.talkgroup`` trägt die Nummer, Zeitschlitz und
Rufart haben bei YSF keine Bedeutung. Empfang und Senden im DN-Modus (Senden ab
0.2.1.291: Mikrofon und MD380-Encoder wie bei DMR, ``carendmr/ysf/transmit.py``).

- Ton über dieselbe DigiFunk-Ausgabe wie DMR (gewähltes Gerät, Lautstärke, Stumm,
  Ansagen), Lautstärke und Stumm gelten für beide Netze gemeinsam.
- Rufzeichen aus ``config/ysf.local.json``, sonst das eigene Rufzeichen der Station.
- DG-IDs (``options`` in ``ysf.local.json``) gelten nur für den dort eingetragenen
  Reflektor (gleiche Adresse und Port), z. B. YSF 26200 „DE-Deutschland“ mit „63“.
- Ab 0.2.1.302 bringt der Favorit seinen Raum mit (ab 0.2.1.303 genau einen, zum Hören
  und Senden). Er ersetzt ``options`` aus ``ysf.local.json``; PTT sendet mit seiner
  DG-ID. Favoriten ohne Raum verhalten sich wie bisher.
- Raumwechsel (0.2.1.303): Nach der Anmeldung in einem anderen Raum als zuletzt sendet
  DigiFunk einmal kurz Kopf und Ende ohne Sprache – wie der kurze PTT-Druck am
  Yaesu-Gerät, der bei pYSFReflector3 nur den Raum umschaltet und nicht ins Netz geht
  (Anleitung DL-Nordwest). Danach geht das nächste PTT gleich in den neuen Raum.
- Netzübergreifend (0.2.1.331, Axel 12.12.): Logbuch/QRZ.com (eigene Historie nach
  Rufzeichen, ``ysf_history``, ADIF als C4FM), Aufnahme und Mitschnitte (dieselben
  Bausteine wie DMR, Ton über ``RxTap``) und Sperrliste (Ton gesperrter Stationen stumm).
"""
from __future__ import annotations

import logging
import threading
import time
import zlib
from collections import deque
from pathlib import Path
from typing import Callable

from carendmr.digifunk.radio import Channel, Heard

_log = logging.getLogger("carendmr.digifunk")

DEFAULT_YSF_CHANNELS = ((26200, "DE-Deutschland", 2, "group"),)
RECENT_KEEP = 60
ROOM_KICK_GAP = 0.1            # Sekunden zwischen Kopf und Ende beim Raumumschalten


def ysf_source_id(callsign: str) -> int:
    """Feste, negative Kennung für ein YSF-Rufzeichen (Aufnahme/Mitschnitte zählen nach Quell-ID).

    Negativ, damit sie nie mit einer DMR-ID verwechselt wird.
    """
    call = str(callsign or "").strip().upper()
    return -(zlib.crc32(call.encode("utf-8")) & 0x7FFFFFFF) - 1 if call else 0


class YsfActivity:
    """Durchgang beginnt/endet – wie die Meldung des DMR-Kerns (für ``ClipRecorder``)."""

    def __init__(self, active: bool, source_id: int, talkgroup: int, stream_id=None) -> None:
        self.active = active
        self.source_id = source_id
        self.talkgroup = talkgroup
        self.stream_id = stream_id


class RxTap:
    """Tonausgabe des YSF-Empfangs mit Abzweig: Sperrliste (stumm), Aufnahme, Mitschnitte."""

    def __init__(self, output, backend: "YsfBackend") -> None:
        self._output = output
        self._backend = backend

    def start(self) -> None:
        starter = getattr(self._output, "start", None)
        if callable(starter):
            starter()

    def write(self, samples) -> None:
        backend = self._backend
        if backend.talker_blocked():
            self._output.write((0,) * len(samples))      # Takt halten, nichts hören
            return
        self._output.write(samples)
        backend.feed_pcm(samples)

    def close(self) -> None:
        self._output.close()

    def __getattr__(self, name):
        return getattr(self._output, name)


class YsfBackend:
    """Netz-Baustein ``ysf`` mit der Schnittstelle ``NetworkBackend``."""

    name = "ysf"
    default_channels = DEFAULT_YSF_CHANNELS

    def __init__(self, project_root: Path, *, callsign: str, hosts, dmr=None,
                 decoder_factory: Callable[[], object] | None = None,
                 output_factory: Callable[[], object] | None = None,
                 receiver_factory=None, local_config=None,
                 encoder_factory: Callable[[], object] | None = None,
                 capture_factory: Callable[[threading.Event], object] | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time,
                 start_thread: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.project_root = Path(project_root)
        self.callsign = str(callsign).strip().upper()
        self.hosts = hosts
        self._dmr = dmr                     # Lautstärke/Stumm/Audio-Seite gemeinsam
        self.audio = getattr(dmr, "audio", None)
        # Netzübergreifend (0.2.1.331): Aufnahme und Mitschnitte sind dieselben wie bei DMR
        self.recorder = getattr(dmr, "recorder", None)
        self.clips = getattr(dmr, "clips", None)
        self.blocklist = None               # setzt DigiFunkRadio (Sperrliste, gemeinsam)
        self._names: dict[int, str] = {}    # YSF-Quell-ID → Rufzeichen (Textmarken, Dateinamen)
        self._talker_blocked = False
        self.history = None
        self.logbook = None
        self._attach_lookups()
        try:
            from carendmr.digifunk.logbook import DigiLogbook
            from carendmr.digifunk.ysf_history import YsfHistory

            fallback = getattr(getattr(dmr, "logbook", None), "history", None)
            self.history = YsfHistory(self.project_root, fallback=fallback)
            self.logbook = DigiLogbook(self.project_root, self.history, network="ysf")
        except Exception as error:          # Logbuch darf YSF nie verhindern
            _log.warning("YSF-Logbuch nicht verfügbar: %s", error)
        self._decoder_factory = decoder_factory or self._default_decoder
        self._output_factory = output_factory or self._default_output
        if receiver_factory is None:
            from carendmr.ysf.listen import YsfReceiver

            receiver_factory = YsfReceiver
        self._receiver_factory = receiver_factory
        self._local = local_config
        self._clock = clock
        self._wall = wall
        self._start_thread = start_thread or self._thread
        self._lock = threading.Lock()
        self._receiver = None
        self._channel: Channel | None = None
        self._state = ("disconnected", "")
        self._talker: str | None = None
        self._talker_since = 0.0
        self._recent: deque[tuple[str, int, float, float, int | None]] = deque(maxlen=RECENT_KEEP)
        self._generation = 0
        self._config = None
        self._encoder_factory = encoder_factory or self._default_encoder
        self._capture_factory = capture_factory or self._default_capture
        self._tx_stop: threading.Event | None = None
        self._tx_thread: threading.Thread | None = None
        self.last_tx_frames = 0
        self.last_tx_error = ""
        self._kicked: dict[int, int] = {}     # Reflektor → Raum, in den zuletzt umgeschaltet wurde
        self.room_kicks = 0
        self._sleep = time.sleep

    @staticmethod
    def _thread(job: Callable[[], None]) -> None:
        threading.Thread(target=job, name="digifunk-ysf", daemon=True).start()

    # ------------------------------------------------------------- Abzweig (0.2.1.331)
    def _attach_lookups(self) -> None:
        """Rufzeichen-Suche von Aufnahme/Mitschnitten um die YSF-Kennungen erweitern."""
        for part in (self.recorder, self.clips):
            if part is None or getattr(part, "_ysf_wrapped", False):
                continue
            original = getattr(part, "callsign_lookup", None)
            names = self._names

            def lookup(source, _original=original, _names=names):
                try:
                    key = int(source or 0)
                except (TypeError, ValueError):
                    key = 0
                if key < 0:
                    return _names.get(key, "")
                return _original(source) if _original is not None else ""

            try:
                part.callsign_lookup = lookup
                part._ysf_wrapped = True
            except Exception:
                pass

    def talker_blocked(self) -> bool:
        return self._talker_blocked

    def _is_blocked(self, callsign: str) -> bool:
        blocklist = self.blocklist
        if not blocklist or not callsign:
            return False
        try:
            from carendmr.digifunk.ysf_history import base_callsign

            return bool(blocklist.blocked(0, base_callsign(callsign)))
        except Exception:
            return False

    def _number(self) -> int:
        return int(self._channel.talkgroup) if self._channel is not None else 0

    def feed_pcm(self, samples) -> None:
        """Empfangener Ton → Mitschnitte und Aufnahme (wie ``RxHub`` bei DMR)."""
        with self._lock:
            talker = self._talker
        source = ysf_source_id(talker) if talker else 0
        number = self._number()
        for call in (lambda: self.clips.on_pcm(source, number, 0, None, samples) if self.clips else None,
                     lambda: self.recorder.add_rx(number, samples, source) if self.recorder else None):
            try:
                call()
            except Exception as error:        # Abzweig darf den Empfang nie stören
                _log.info("YSF-Abzweig: %s", error)

    # ------------------------------------------------------------- Bausteine
    def _default_decoder(self):
        from carendmr.vocoder import Md380DynarmicReceiveVocoder

        return Md380DynarmicReceiveVocoder(self.project_root)

    def _default_output(self):
        core = getattr(self._dmr, "core", None)
        if core is not None:
            from carendmr.digifunk.rx_output import digifunk_output_factory

            service = core.receive_service
            return digifunk_output_factory(core.audio_send_service)(
                sample_rate=8000,
                muted=lambda: service.audio_output_muted,
                volume=lambda: service.output_volume_factor,
                agc_enabled=lambda: service.agc_enabled,
            )
        from carendmr.audio.selected_output import create_selected_pcm_output

        return create_selected_pcm_output(self.project_root, sample_rate=8000)

    def _default_encoder(self):
        core = getattr(self._dmr, "core", None)
        if core is None:
            raise RuntimeError("Kein Funkkern für den Sprach-Encoder.")
        return core.encoder_service.create_transmit_encoder()

    def _default_capture(self, stop: threading.Event):
        core = getattr(self._dmr, "core", None)
        if core is None:
            raise RuntimeError("Kein Funkkern für das Mikrofon.")
        audio = core.audio_send_service
        return audio.start_live_capture(stop, max_duration_seconds=audio.effective_tx_capture_limit_seconds)

    @staticmethod
    def channel_options(channel: Channel | None) -> str | None:
        """Raum des Favoriten als YSFO-Option („76“), None = kein eigener Raum."""
        room = getattr(channel, "room", None)
        return None if room is None else str(int(room))

    def _config_for(self, number: int, channel: Channel | None = None):
        from dataclasses import replace

        config = self._config_without_rooms(number)
        options = self.channel_options(channel)
        if config is None or options is None:
            return config
        return replace(config, options=options)

    def _config_without_rooms(self, number: int):
        from carendmr.ysf.config import YsfConfig

        host = self.hosts.lookup(number) if self.hosts is not None else None
        local = self._local
        if host is None:
            if local is None:
                return None
            name = local.reflector_name or f"YSF {number:05d}"
            return YsfConfig(callsign=self.callsign, host=local.host, port=local.port,
                             reflector_name=name, timeout_seconds=local.timeout_seconds,
                             options=local.options)
        options = ""
        timeout = 10.0
        if local is not None and local.host == host.host and local.port == host.port:
            options, timeout = local.options, local.timeout_seconds
        return YsfConfig(callsign=self.callsign, host=host.host, port=host.port,
                         reflector_name=host.name or f"YSF {number:05d}",
                         timeout_seconds=timeout, options=options)

    # ------------------------------------------------------------- Verbinden
    def connect(self, channel: Channel) -> bool:
        from carendmr.ysf.client import YsfConnectionError

        self.disconnect()
        number = int(channel.talkgroup)
        config = self._config_for(number, channel)
        with self._lock:
            self._generation += 1
            generation = self._generation
            self._channel = channel
            if config is None:
                self._state = ("error", f"Reflektor {number:05d} unbekannt – Reflektorliste laden.")
                return False
            self._state = ("connecting", config.display_name)
        decoder = output = None
        try:
            decoder = self._decoder_factory()
            output = RxTap(self._output_factory(), self)
            receiver = self._receiver_factory(
                config, decoder=decoder, output=output, say=lambda text: _log.info("YSF: %s", text),
                on_talker_start=self._talker_started, on_talker_end=self._talker_ended)
        except Exception as error:
            for part in (output, decoder):
                try:
                    if part is not None:
                        part.close()
                except Exception:
                    pass
            with self._lock:
                self._state = ("error", f"YSF nicht bereit: {error}")
            _log.warning("YSF nicht bereit: %s", error)
            return False
        try:
            receiver.start()
        except (YsfConnectionError, Exception) as error:
            try:
                receiver.close()
            except Exception:
                pass
            with self._lock:
                if generation == self._generation:
                    self._state = ("error", str(error))
            _log.warning("YSF-Verbindung fehlgeschlagen (%s): %s", number, error)
            return False
        with self._lock:
            if generation != self._generation:   # inzwischen getrennt oder anderer Kanal
                stale = True
            else:
                stale = False
                self._receiver = receiver
                self._config = config
                self._state = ("connected", config.display_name)
        if stale:
            receiver.close()
            return False
        _log.info("YSF verbunden: %s (%s:%s) als %s", config.display_name, config.host,
                  config.port, self.callsign)
        self._start_thread(lambda: self._pump(receiver, generation))
        self._switch_room(receiver, number, getattr(channel, "room", None))
        return True

    def _switch_room(self, receiver, number: int, room: int | None) -> bool:
        """Anderer Raum als zuletzt: einmal Kopf + Ende ohne Sprache senden (Raum umschalten)."""
        from carendmr.ysf.transmit import YsfFrameBuilder

        if room is None or self._kicked.get(number) == int(room):
            return False
        builder = YsfFrameBuilder(self.callsign, dgid=int(room))
        try:
            receiver.send(builder.header())
            self._sleep(ROOM_KICK_GAP)
            receiver.send(builder.terminator())
        except Exception as error:          # Umschalten darf das Verbinden nie scheitern lassen
            _log.warning("YSF-Raum %s nicht umgeschaltet: %s", room, error)
            return False
        self._kicked[number] = int(room)
        self.room_kicks += 1
        _log.info("YSF: Raum %s an %05d umgeschaltet (kurz Kopf und Ende, keine Sprache)", room, number)
        return True

    def _pump(self, receiver, generation: int) -> None:
        while True:
            with self._lock:
                if generation != self._generation or self._receiver is not receiver:
                    return
            if receiver.disconnected.is_set():
                reason = receiver.stats.disconnect_reason or "Verbindung beendet."
                with self._lock:
                    if self._receiver is receiver:
                        self._receiver = None
                        self._state = ("error", reason)
                try:
                    receiver.close()
                except Exception:
                    pass
                return
            try:
                receiver.process(0.2)
            except Exception as error:          # Empfang darf DigiFunk nie beenden
                _log.warning("YSF-Empfang: %s", error)
                time.sleep(0.2)

    def disconnect(self) -> None:
        self._end_tx(wait=True)
        with self._lock:
            self._generation += 1
            receiver, self._receiver = self._receiver, None
            self._state = ("disconnected", "")
        self._talker_ended_silently()
        if receiver is not None:
            try:
                receiver.close()
            except Exception as error:
                _log.warning("YSF nicht sauber getrennt: %s", error)

    # ------------------------------------------------------------- Sprecher
    def _talker_started(self, talker: str) -> None:
        blocked = self._is_blocked(talker)
        with self._lock:
            self._talker = talker
            self._talker_since = self._clock()
            self._talker_blocked = blocked
        if blocked or self.clips is None:
            return
        source = ysf_source_id(talker)
        self._names[source] = str(talker).strip().upper()
        try:
            self.clips.on_activity(YsfActivity(True, source, self._number()))
        except Exception as error:
            _log.info("YSF-Mitschnitt: %s", error)

    def _talker_ended(self, talker: str, duration: float) -> None:
        number = int(self._channel.talkgroup) if self._channel is not None else 0
        room = getattr(self._receiver, "last_radio_room", None)
        with self._lock:
            self._talker = None
            blocked = self._talker_blocked
            self._recent.appendleft((talker, number, self._wall(), float(duration), room))
        if self.clips is not None and not blocked:
            try:
                self.clips.on_activity(YsfActivity(False, ysf_source_id(talker), number))
            except Exception as error:
                _log.info("YSF-Mitschnitt: %s", error)
        if self.history is not None and not blocked:
            try:
                self.history.add_call(talker, reflector=number, duration=duration,
                                      room=room if isinstance(room, int) else None)
            except Exception as error:      # Historie darf den Empfang nie stören
                _log.warning("YSF-Historie: %s", error)

    def _room(self) -> int | None:
        """Raum des laufenden Durchgangs aus den Funkdaten („76/DC6PZ“), sonst None (0.2.1.300)."""
        room = getattr(self._receiver, "radio_room", None)
        return room if isinstance(room, int) else None

    def _talker_ended_silently(self) -> None:
        with self._lock:
            talker, self._talker = self._talker, None
        if talker and self.clips is not None:
            try:
                self.clips.on_activity(YsfActivity(False, ysf_source_id(talker), self._number()))
            except Exception:
                pass

    def current(self) -> Heard | None:
        with self._lock:
            talker, since = self._talker, self._talker_since
            number = int(self._channel.talkgroup) if self._channel is not None else 0
        if talker is None:
            return None
        return Heard(callsign=talker, talkgroup=number, seconds=max(0.0, self._clock() - since),
                     room=self._room())

    def recent(self, count: int) -> tuple[Heard, ...]:
        now = self._wall()
        with self._lock:
            items = list(self._recent)[:max(0, int(count))]
        return tuple(Heard(callsign=call, talkgroup=number, seconds=max(0.0, now - ended),
                           duration=duration, room=room) for call, number, ended, duration, room in items)

    # ------------------------------------------------------------- Rest
    @property
    def connected_reflector(self) -> tuple[int, str] | None:
        """(Reflektornummer, Optionen) der bestehenden Verbindung, sonst None (Spektrum, 0.2.1.294)."""
        with self._lock:
            if self._receiver is None or self._config is None or self._channel is None:
                return None
            return int(self._channel.talkgroup), str(self._config.options or "")

    def state(self) -> tuple[str, str]:
        with self._lock:
            if self._state[0] == "connected" and self._tx_thread is not None:
                return ("transmitting", self._state[1])
            return self._state

    # ------------------------------------------------------------- Senden
    @property
    def transmitting(self) -> bool:
        with self._lock:
            return self._tx_thread is not None

    def start_tx(self) -> bool:
        """PTT gedrückt: Kopf, dann Sprache im 100-ms-Takt, bis ``stop_tx`` (0.2.1.291)."""
        from carendmr.ysf.transmit import YsfFrameBuilder, home_dgid

        with self._lock:
            if self._tx_thread is not None:
                return True
            receiver, config = self._receiver, self._config
            if receiver is None or config is None or self._state[0] != "connected":
                return False
        stop = threading.Event()
        encoder = None
        try:
            encoder = self._encoder_factory()
            capture = self._capture_factory(stop)
        except Exception as error:
            stop.set()
            self.last_tx_error = str(error)
            _log.warning("YSF-Senden nicht gestartet: %s", error)
            if encoder is not None and hasattr(encoder, "close"):
                encoder.close()
            return False
        builder = YsfFrameBuilder(self.callsign, dgid=home_dgid(config.options))
        thread = threading.Thread(target=self._tx_run, args=(receiver, capture, encoder, builder),
                                  name="digifunk-ysf-tx", daemon=True)
        with self._lock:
            self._tx_stop, self._tx_thread = stop, thread
        _log.info("YSF senden: %s an %s (DG-ID %d)", self.callsign, config.display_name, builder.dgid)
        thread.start()
        return True

    def _tx_run(self, receiver, capture, encoder, builder) -> None:
        from carendmr.ysf.transmit import transmit

        frames = 0
        error = ""
        try:
            frames = transmit(capture.chunks(), encoder.encode_2450x1150, receiver.send, builder)
        except Exception as error_:          # Senden darf DigiFunk nie beenden
            error = str(error_) or type(error_).__name__
            _log.warning("YSF-Senden abgebrochen: %s", error)
        finally:
            try:
                if hasattr(encoder, "close"):
                    encoder.close()
            except Exception:
                pass
            self.last_tx_frames, self.last_tx_error = builder.voice_frames, error
            with self._lock:
                self._tx_thread = None
                self._tx_stop = None
            _log.info("YSF gesendet: %.1f s", builder.voice_frames * 0.1)

    def stop_tx(self) -> None:
        self._end_tx(wait=False)

    def _end_tx(self, *, wait: bool) -> None:
        with self._lock:
            stop, thread = self._tx_stop, self._tx_thread
        if stop is not None:
            stop.set()
        if wait and thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3.0)

    def tx_limit_seconds(self) -> int:
        """Sendezeitlimit wie bei DMR (gemeinsamer Sendeweg)."""
        getter = getattr(self._dmr, "tx_limit_seconds", None)
        try:
            return int(getter()) if callable(getter) else 0
        except Exception:
            return 0

    def audio_send_service(self):
        """Gemeinsamer Sendeweg (Rauschunterdrückung wie bei DMR)."""
        getter = getattr(self._dmr, "audio_send_service", None)
        return getter() if callable(getter) else None

    def volume(self) -> int:
        return int(self._dmr.volume()) if self._dmr is not None else 100

    def set_volume(self, percent: int) -> int:
        return int(self._dmr.set_volume(percent)) if self._dmr is not None else int(percent)

    def muted(self) -> bool:
        return bool(self._dmr.muted()) if self._dmr is not None else False

    def set_muted(self, muted: bool) -> None:
        if self._dmr is not None:
            self._dmr.set_muted(muted)

    @property
    def names(self):
        return None

    def channel_name(self, talkgroup: int) -> str:
        try:
            return self.hosts.cached(int(talkgroup)) if self.hosts is not None else ""
        except Exception:
            return ""

    def close(self) -> None:
        self.disconnect()


def own_callsign(project_root: Path) -> str:
    """Rufzeichen für YSF: ``ysf.local.json``, sonst Station (BrandMeister-Einstellung)."""
    try:
        from carendmr.ysf.config import load_ysf_config

        return load_ysf_config(project_root).callsign
    except Exception:
        pass
    try:
        from carendmr.brandmeister.config import BrandMeisterConfigStore

        store = BrandMeisterConfigStore(Path(project_root) / "config" / "brandmeister.local.json")
        return str(store.load().callsign or "").strip().upper()
    except Exception:
        return ""


def make_ysf_backend(project_root: Path, dmr=None, *, hosts=None) -> YsfBackend | None:
    """YSF-Netz für DigiFunk oder None (ohne Rufzeichen bleibt es bei DMR allein)."""
    callsign = own_callsign(project_root)
    if not callsign:
        _log.info("YSF nicht verfügbar: kein Rufzeichen")
        return None
    local = None
    try:
        from carendmr.ysf.config import load_ysf_config

        local = load_ysf_config(project_root)
    except Exception:
        pass
    if hosts is None:
        from carendmr.ysf.hosts import YsfHostBook

        hosts = YsfHostBook(project_root)
        hosts.start_if_due()
    return YsfBackend(project_root, callsign=callsign, hosts=hosts, dmr=dmr, local_config=local)
