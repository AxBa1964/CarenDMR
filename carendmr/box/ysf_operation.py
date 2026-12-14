"""YSF/C4FM in der Box – hören und senden (0.2.1.353).

``BoxYsfOperation`` bietet dieselben Methoden wie ``BoxFmOperation`` (``connect``,
``talkgroup``, ``ready``, Lautstärke …), damit Favoriten, Hotliste, „Wo bin ich“ und
„Wer war das“ im YSF-Netz genauso funktionieren wie bei DMR.

- Ein YSF-Kanal ist ein **Reflektor** (``talkgroup`` = Nummer, z. B. 26200) mit einem
  **Raum** (DG-ID, z. B. 63 „Deutschland“). Der Raum wird bei der Anmeldung als
  ``YSFO``-Option mitgeschickt; man hört dann nur diesen Raum (Multi-Stream-Reflektor).
- Reflektoradresse aus der Reflektorliste (``carendmr/ysf/hosts.py``, YSF_Hosts.txt);
  26200 ist auch ohne Liste bekannt.
- Rufzeichen: das der Station (Web-Verwaltung → DMR-Station).
- Ton im DN-Modus über denselben MD380-Decoder wie DMR und dieselbe Empfangs-Lane
  des Box-Mischers; Lautstärke, Stumm und AGC gelten für alle Netze gemeinsam.

- Senden im DN-Modus: Mikrofon und MD380-Encoder des Box-Funkkerns, Rahmen aus
  ``carendmr/ysf/transmit.py``, DG-ID = Raum des Favoriten, Sendezeitlimit wie bei DMR.
  Halbduplex: während des Sendens bleibt der Empfang stumm.
- Raumwechsel: Nach der Anmeldung in einem anderen Raum als zuletzt einmal kurz Kopf
  und Ende ohne Sprache – wie der kurze PTT-Druck am Yaesu-Gerät (pYSFReflector3).

Nur der gemeinsame Kern ``carendmr/ysf`` wird benutzt – DigiFunk war nur Vorbild.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable

_log = logging.getLogger("carendmr.box.ysf")

YSF_SAMPLE_RATE = 8000
ROOM_KICK_GAP = 0.1            # Sekunden zwischen Kopf und Ende beim Raumumschalten


class YsfUnavailable(RuntimeError):
    """YSF nicht möglich (Klartext für die Ansage)."""


class _MixerYsfOutput:
    """YSF-PCM (8 kHz, int16) in die Empfangs-Lane des Box-Mischers."""

    def __init__(self, mixer: Any) -> None:
        self._mixer = mixer
        self.blocked = False        # Halbduplex: True, solange die Box sendet

    def start(self) -> None:
        self._mixer.start()

    def write(self, samples) -> None:
        if self.blocked:
            return
        self._mixer.write_rx(samples, src_rate=YSF_SAMPLE_RATE)

    def block(self, blocked: bool) -> None:
        self.blocked = bool(blocked)
        if blocked:
            self._mixer.clear_rx()

    def close(self) -> None:
        self._mixer.clear_rx()


def spoken_reflector(number: int | None, room: int | None, room_name: str = "") -> str:
    """„Reflektor 26200, Raum 63 Deutschland“ – für Ansagen ohne Favoritennamen."""
    if number is None:
        return "Kein Reflektor verbunden"
    text = f"Reflektor {int(number)}"
    if room:
        text += f", Raum {int(room)}"
        if room_name:
            text += f" {room_name}"
    return text


class BoxYsfOperation:
    network = "ysf"
    call_type = "group"
    timeslot = None
    tx_blocked_reason = ""

    def __init__(self, callsign: str, *, dmr, output, decoder_factory: Callable[[], Any],
                 hosts=None, receiver_factory=None,
                 encoder_factory: Callable[[], Any] | None = None,
                 capture_factory: Callable[[threading.Event], Any] | None = None,
                 sleep: Callable[[float], None] = time.sleep,
                 on_disconnect: Callable[[str], None] | None = None,
                 phonetic: Callable[[], bool] | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self.callsign = str(callsign or "").strip().upper()
        self._dmr = dmr
        self._output = output
        self._decoder_factory = decoder_factory
        self._hosts = hosts
        if receiver_factory is None:
            from carendmr.ysf.listen import YsfReceiver as receiver_factory
        self._receiver_factory = receiver_factory
        self._on_disconnect = on_disconnect
        self._phonetic = phonetic
        self._clock = clock
        self._receiver = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.talkgroup: int | None = None
        self.room: int = 0
        self.reflector_name = ""
        self._last_talker = ""
        self._last_ended = 0.0
        self._encoder_factory = encoder_factory
        self._capture_factory = capture_factory
        self._sleep = sleep
        self._tx_thread: threading.Thread | None = None
        self._tx_stop: threading.Event | None = None
        self.last_tx_error = ""
        self.last_tx_frames = 0
        self._kicked: dict[int, int] = {}     # Reflektor → zuletzt umgeschalteter Raum

    # ------------------------------------------------------- Verbindung
    @property
    def ready(self) -> bool:
        receiver = self._receiver
        return receiver is not None and not receiver.disconnected.is_set()

    @property
    def not_ready_reason(self) -> str:
        return "Noch nicht mit dem YSF-Reflektor verbunden."

    def config_for(self, number: int, room: int = 0):
        """``YsfConfig`` für Reflektor ``number`` mit Raum ``room`` (wirft ``YsfUnavailable``)."""
        from carendmr.ysf.config import YsfConfig
        from carendmr.ysf.hosts import FALLBACK_HOSTS

        host = None
        if self._hosts is not None:
            try:
                host = self._hosts.lookup(int(number))
            except Exception:
                host = None
        if host is None:
            host = next((h for h in FALLBACK_HOSTS if h.number == int(number)), None)
        if host is None:
            raise YsfUnavailable(f"Reflektor {int(number)} ist unbekannt. Bitte später noch "
                                 "einmal versuchen, die Reflektorliste wird geladen.")
        if not self.callsign:
            raise YsfUnavailable("Für YSF fehlt das Rufzeichen. Bitte in der Web-Verwaltung "
                                 "unter DMR-Station eintragen.")
        return YsfConfig(callsign=self.callsign, host=host.host, port=host.port,
                         reflector_name=host.name or f"YSF {int(number)}",
                         options=str(int(room)) if room else "")

    def connect(self, talkgroup: int, timeslot: int | None = None, call_type: str = "",
                *, room: int | None = None, wait_seconds: float | None = None) -> bool:
        """(Neu) anmelden an Reflektor ``talkgroup``, Raum ``room``.

        Ohne ``room`` bleibt der bisherige Raum, wenn es derselbe Reflektor ist
        (Neu verbinden nach Hotspot/Fernwartung). Wirft ``YsfUnavailable``.
        """
        from carendmr.ysf.client import YsfConnectionError

        number = int(talkgroup)
        if room is None:
            room = self.room if self.talkgroup == number else 0
        room = int(room or 0)
        with self._lock:
            self._close_receiver()
            config = self.config_for(number, room)
            receiver = self._receiver_factory(
                config, decoder=self._decoder_factory(), output=self._output,
                say=lambda text: _log.info("YSF: %s", text),
                on_talker_end=self._talker_ended)
            try:
                receiver.start()
            except (YsfConnectionError, OSError) as error:
                try:
                    receiver.close()
                except Exception:
                    pass
                raise YsfUnavailable(f"YSF-Anmeldung fehlgeschlagen: {error}") from error
            self._receiver = receiver
            self.talkgroup = number
            self.room = room
            self.reflector_name = config.reflector_name
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._loop, args=(receiver, self._stop),
                                            name="CarenDMR-YSF", daemon=True)
            self._thread.start()
        _log.info("YSF verbunden: %s (%s:%s), Raum %s, als %s", config.reflector_name,
                  config.host, config.port, room or "–", self.callsign)
        self._switch_room(receiver, number, room)
        return True

    def _switch_room(self, receiver, number: int, room: int) -> bool:
        """Anderer Raum als zuletzt: einmal Kopf + Ende ohne Sprache (Raum umschalten)."""
        from carendmr.ysf.transmit import YsfFrameBuilder

        if not room or self._kicked.get(number) == int(room):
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
        _log.info("YSF: Raum %s an %s umgeschaltet (Kopf und Ende, keine Sprache)", room, number)
        return True

    def _talker_ended(self, talker: str, duration: float) -> None:
        if talker:
            self._last_talker = str(talker)
            self._last_ended = self._clock()

    def _loop(self, receiver, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                receiver.process(0.2)
            except Exception:
                _log.exception("YSF-Empfang")
                stop.wait(0.2)
            if receiver.disconnected.is_set():
                if not stop.is_set() and self._on_disconnect is not None:
                    self._on_disconnect(receiver.stats.disconnect_reason or "unbekannt")
                return

    def _close_receiver(self) -> None:
        self._stop.set()
        receiver, self._receiver = self._receiver, None
        if receiver is not None:
            try:
                receiver.close()
            except Exception:
                pass
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def disconnect(self) -> None:
        self._end_tx(wait=True)
        with self._lock:
            self._close_receiver()

    def close(self) -> None:
        self.disconnect()

    # ------------------------------------------------------------ Senden
    @property
    def transmitting(self) -> bool:
        return self._tx_thread is not None

    def _block_rx(self, blocked: bool) -> None:
        block = getattr(self._output, "block", None)
        if callable(block):
            try:
                block(blocked)
            except Exception:
                pass

    def start_tx(self) -> None:
        """PTT gedrückt: Kopf, dann Sprache im 100-ms-Takt, bis ``stop_tx``."""
        from carendmr.ysf.transmit import YsfFrameBuilder

        with self._lock:
            if self._tx_thread is not None:
                return
            receiver = self._receiver
            if receiver is None or receiver.disconnected.is_set():
                raise YsfUnavailable(self.not_ready_reason)
            if self._encoder_factory is None or self._capture_factory is None:
                raise YsfUnavailable("Senden im YSF-Netz ist auf dieser Box nicht eingerichtet.")
            stop = threading.Event()
            encoder = None
            try:
                encoder = self._encoder_factory()
                capture = self._capture_factory(stop)
            except Exception as error:
                stop.set()
                self.last_tx_error = str(error)
                if encoder is not None and hasattr(encoder, "close"):
                    try:
                        encoder.close()
                    except Exception:
                        pass
                raise YsfUnavailable(f"Senden nicht möglich: {error}") from error
            builder = YsfFrameBuilder(self.callsign, dgid=int(self.room or 0))
            self._block_rx(True)
            thread = threading.Thread(target=self._tx_run, args=(receiver, capture, encoder, builder),
                                      name="CarenDMR-YSF-TX", daemon=True)
            self._tx_stop, self._tx_thread = stop, thread
        _log.info("YSF senden: %s an %s, Raum %s", self.callsign, self.talkgroup, self.room or "–")
        thread.start()

    def _tx_run(self, receiver, capture, encoder, builder) -> None:
        from carendmr.ysf.transmit import transmit

        error = ""
        try:
            transmit(capture.chunks(), encoder.encode_2450x1150, receiver.send, builder)
        except Exception as error_:          # Senden darf die Box nie beenden
            error = str(error_) or type(error_).__name__
            _log.warning("YSF-Senden abgebrochen: %s", error)
        finally:
            try:
                if hasattr(encoder, "close"):
                    encoder.close()
            except Exception:
                pass
            self.last_tx_frames, self.last_tx_error = builder.voice_frames, error
            self._tx_thread = None
            self._tx_stop = None
            self._block_rx(False)
            _log.info("YSF gesendet: %.1f s", builder.voice_frames * 0.1)

    def stop_tx(self) -> None:
        self._end_tx(wait=True)

    def _end_tx(self, *, wait: bool) -> None:
        stop, thread = self._tx_stop, self._tx_thread
        if stop is not None:
            stop.set()
        if wait and thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3.0)

    # ------------------------------------------------------ Wer spricht
    def _spoken_call(self, callsign: str) -> str:
        from carendmr.box.keypad.actions import phonetic_callsign

        call = str(callsign or "").strip().upper()
        base = call.split("-")[0].split("/")[-1] or call   # „DO2MJ-APP“ → „DO2MJ“
        phonetic = True
        if self._phonetic is not None:
            try:
                phonetic = bool(self._phonetic())
            except Exception:
                phonetic = True
        return phonetic_callsign(base) if phonetic else base

    def spoken_talker(self) -> str:
        current = self.current_talker()
        if current:
            return f"Es spricht {self._spoken_call(current)}."
        if self._last_talker:
            from carendmr.box.keypad.actions import spoken_ago
            from datetime import datetime, timezone

            ago = ""
            if self._last_ended:
                ended = datetime.fromtimestamp(self._last_ended, tz=timezone.utc).isoformat()
                ago = spoken_ago(ended)
            return f"Zuletzt gehört: {self._spoken_call(self._last_talker)}{(', ' + ago) if ago else ''}."
        return "Noch keine Station gehört."

    def current_talker(self) -> str:
        """Rufzeichen der gerade sprechenden YSF-Station oder "" (Statusanzeige)."""
        receiver = self._receiver
        return str(getattr(receiver, "talker", "") or "") if receiver is not None else ""

    @property
    def last_talker(self) -> str:
        return self._last_talker

    def current_call(self):
        return None

    def last_heard(self):
        return None

    # ----------------------------------- gemeinsam mit DMR (eine Empfangs-Lane)
    @property
    def output_volume_percent(self) -> int:
        return self._dmr.output_volume_percent

    def set_output_volume_percent(self, percent: int) -> int:
        return self._dmr.set_output_volume_percent(percent)

    @property
    def receive_muted(self) -> bool:
        return self._dmr.receive_muted

    def set_receive_muted(self, muted: bool) -> None:
        self._dmr.set_receive_muted(muted)

    @property
    def agc_enabled(self) -> bool:
        return self._dmr.agc_enabled

    def set_agc_enabled(self, enabled: bool, *, persist: bool = False) -> None:
        self._dmr.set_agc_enabled(enabled, persist=persist)


def make_ysf_operation(project_root: Path, *, dmr, mixer, callsign: Callable[[], str],
                       on_disconnect: Callable[[str], None] | None = None,
                       phonetic: Callable[[], bool] | None = None,
                       hosts=None) -> BoxYsfOperation:
    """Baut den YSF-Empfang der Box (wirft ``YsfUnavailable``)."""
    from carendmr.vocoder import Md380DynarmicReceiveVocoder, VocoderUnavailableError

    project_root = Path(project_root)
    try:
        call = str(callsign() or "").strip().upper()
    except Exception:
        call = ""
    if not call:
        raise YsfUnavailable("Für YSF fehlt das Rufzeichen. Bitte in der Web-Verwaltung "
                             "unter DMR-Station eintragen.")

    def decoder():
        try:
            return Md380DynarmicReceiveVocoder(project_root)
        except VocoderUnavailableError as error:
            raise YsfUnavailable(f"Sprach-Codec für YSF nicht verfügbar: {error}") from error

    if hosts is None:
        from carendmr.ysf.hosts import YsfHostBook

        hosts = YsfHostBook(project_root)
        try:
            hosts.start_if_due()
        except Exception as error:
            _log.warning("YSF-Reflektorliste nicht geladen: %s", error)
    core = getattr(dmr, "_core", None)
    encoder_factory = capture_factory = None
    if core is not None:
        def encoder_factory():
            return core.encoder_service.create_transmit_encoder()

        def capture_factory(stop: threading.Event):
            audio = core.audio_send_service
            return audio.start_live_capture(
                stop, max_duration_seconds=audio.effective_tx_capture_limit_seconds)
    return BoxYsfOperation(call, dmr=dmr, output=_MixerYsfOutput(mixer), decoder_factory=decoder,
                           hosts=hosts, on_disconnect=on_disconnect, phonetic=phonetic,
                           encoder_factory=encoder_factory, capture_factory=capture_factory)
