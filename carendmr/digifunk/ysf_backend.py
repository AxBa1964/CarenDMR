"""YSF/C4FM als Netz in DigiFunk (Qt-frei, 0.2.1.290, Konzept „Mehrere Netze“ b–c).

Ein YSF-Kanal ist ein **Reflektor** (5-stellige Nummer aus der Reflektorliste,
``carendmr/ysf/hosts.py``); ``Channel.talkgroup`` trägt die Nummer, Zeitschlitz und
Rufart haben bei YSF keine Bedeutung. Nur Empfang (DN-Modus) – Senden folgt später.

- Ton über dieselbe DigiFunk-Ausgabe wie DMR (gewähltes Gerät, Lautstärke, Stumm,
  Ansagen), Lautstärke und Stumm gelten für beide Netze gemeinsam.
- Rufzeichen aus ``config/ysf.local.json``, sonst das eigene Rufzeichen der Station.
- DG-IDs (``options`` in ``ysf.local.json``) gelten nur für den dort eingetragenen
  Reflektor (gleiche Adresse und Port), z. B. YSF 26200 „DE-Deutschland“ mit „63“.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

from carendmr.digifunk.radio import Channel, Heard

_log = logging.getLogger("carendmr.digifunk")

DEFAULT_YSF_CHANNELS = ((26200, "DE-Deutschland", 2, "group"),)
RECENT_KEEP = 60


class YsfBackend:
    """Netz-Baustein ``ysf`` mit der Schnittstelle ``NetworkBackend``."""

    name = "ysf"
    default_channels = DEFAULT_YSF_CHANNELS

    def __init__(self, project_root: Path, *, callsign: str, hosts, dmr=None,
                 decoder_factory: Callable[[], object] | None = None,
                 output_factory: Callable[[], object] | None = None,
                 receiver_factory=None, local_config=None,
                 clock: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time,
                 start_thread: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.project_root = Path(project_root)
        self.callsign = str(callsign).strip().upper()
        self.hosts = hosts
        self._dmr = dmr                     # Lautstärke/Stumm/Audio-Seite gemeinsam
        self.audio = getattr(dmr, "audio", None)
        self.logbook = None                 # Logbuch, Aufnahme, Mitschnitte: bisher nur DMR
        self.recorder = None
        self.clips = None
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
        self._recent: deque[tuple[str, int, float, float]] = deque(maxlen=RECENT_KEEP)
        self._generation = 0

    @staticmethod
    def _thread(job: Callable[[], None]) -> None:
        threading.Thread(target=job, name="digifunk-ysf", daemon=True).start()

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

    def _config_for(self, number: int):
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
        config = self._config_for(number)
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
            output = self._output_factory()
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
                self._state = ("connected", config.display_name)
        if stale:
            receiver.close()
            return False
        _log.info("YSF verbunden: %s (%s:%s) als %s", config.display_name, config.host,
                  config.port, self.callsign)
        self._start_thread(lambda: self._pump(receiver, generation))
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
        with self._lock:
            self._talker = talker
            self._talker_since = self._clock()

    def _talker_ended(self, talker: str, duration: float) -> None:
        number = int(self._channel.talkgroup) if self._channel is not None else 0
        with self._lock:
            self._talker = None
            self._recent.appendleft((talker, number, self._wall(), float(duration)))

    def _talker_ended_silently(self) -> None:
        with self._lock:
            self._talker = None

    def current(self) -> Heard | None:
        with self._lock:
            talker, since = self._talker, self._talker_since
            number = int(self._channel.talkgroup) if self._channel is not None else 0
        if talker is None:
            return None
        return Heard(callsign=talker, talkgroup=number, seconds=max(0.0, self._clock() - since))

    def recent(self, count: int) -> tuple[Heard, ...]:
        now = self._wall()
        with self._lock:
            items = list(self._recent)[:max(0, int(count))]
        return tuple(Heard(callsign=call, talkgroup=number, seconds=max(0.0, now - ended),
                           duration=duration) for call, number, ended, duration in items)

    # ------------------------------------------------------------- Rest
    def state(self) -> tuple[str, str]:
        with self._lock:
            return self._state

    def start_tx(self) -> bool:
        return False                         # Senden bei YSF kommt später (Schritt d)

    def stop_tx(self) -> None:
        return None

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
