"""FM-Funknetz in der Box – nur Empfang (0.2.1.196).

``BoxFmOperation`` bietet dieselben Methoden, die die Tastatur-Aktionen an der
DMR-``BoxOperation`` benutzen (``connect``, ``talkgroup``, ``ready``, Lautstärke …),
damit Favoriten/Hotliste und „Wo bin ich“ im FM-Netz genauso funktionieren.
Lautstärke, Stummschaltung und AGC gelten für beide Netze gemeinsam: Der FM-Ton
läuft durch dieselbe Empfangs-Lane des Box-Mischers, deshalb werden diese Werte
an die DMR-Seite weitergereicht.

Senden ist gesperrt, bis CarenFM vom Betreiber freigegeben ist. Ausnahme ab 0.2.1.363: der
PC-Simulator mit einem Reflektor im Heimnetz (``transmitter_factory``, ``svxreflector/transmit.py``).

``BoxNetworkSwitcher`` wechselt DMR ↔ zweites Netz (Taste X doppelt, bis 0.2.1.200 X lang): erst
das eine Netz trennen, dann das andere verbinden; klappt es nicht, zurück zu DMR. Seit 0.2.1.353
ist das zweite Netz einstellbar (YSF als Vorgabe, FM ausgeblendet, Code bleibt).
"""
from __future__ import annotations

import logging
import threading
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable

_log = logging.getLogger("carendmr.box.fm")
# Messwerte je FM-Sendung (Simulator zeigt sie im Protokoll, 0.2.1.367).
_tx_log = logging.getLogger("carendmr.box.fm.tx")

TX_BLOCKED = ("Senden im FM-Funknetz ist noch nicht freigegeben. "
              "Zum Senden mit X doppelt zurück zu DMR wechseln.")
FM_SAMPLE_RATE = 16000


class FmUnavailable(RuntimeError):
    """FM-Empfang nicht möglich (Klartext für die Ansage)."""


class _MixerFmOutput:
    """FM-PCM (16 kHz, int16) in die Empfangs-Lane des Box-Mischers."""

    def __init__(self, mixer: Any) -> None:
        self._mixer = mixer

    def start(self) -> None:
        self._mixer.start()

    def write(self, samples) -> None:
        self._mixer.write_rx(samples, src_rate=FM_SAMPLE_RATE)

    def close(self) -> None:
        self._mixer.clear_rx()


class BoxFmOperation:
    network = "fm"
    call_type = "group"
    timeslot = None
    transmitting = False
    tx_blocked_reason = TX_BLOCKED

    def __init__(self, config, *, dmr, output, decoder_factory: Callable[[], Any],
                 receiver_factory=None, on_disconnect: Callable[[str], None] | None = None,
                 transmitter_factory: Callable[[Any], Any] | None = None) -> None:
        self._config = config
        self._dmr = dmr
        self._output = output
        self._decoder_factory = decoder_factory
        if receiver_factory is None:
            from carendmr.svxreflector.listen import FmReceiver as receiver_factory
        self._receiver_factory = receiver_factory
        self._on_disconnect = on_disconnect
        self._receiver = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.talkgroup: int | None = None
        self._last_talker = ""
        # Senden nur mit Sendeweg (Simulator gegen den Testreflektor, 0.2.1.363);
        # ohne bleibt FM wie bisher nur Empfang.
        self._transmitter_factory = transmitter_factory
        self._transmitter = None
        if transmitter_factory is not None:
            self.tx_blocked_reason = ""

    # ------------------------------------------------------- Verbindung
    @property
    def ready(self) -> bool:
        receiver = self._receiver
        return receiver is not None and not receiver.disconnected.is_set()

    def connect(self, talkgroup: int, timeslot: int = 2, call_type: str = "group",
                *, wait_seconds: float | None = None) -> bool:
        """(Neu) anmelden auf ``talkgroup``. Wirft ``FmUnavailable`` bei Fehlschlag."""
        from carendmr.svxreflector.client import FmConnectionError

        self.stop_tx()
        with self._lock:
            self._close_receiver()
            config = replace(self._config, talkgroup=int(talkgroup))
            receiver = self._receiver_factory(
                config, decoder=self._decoder_factory(), output=self._output,
                say=lambda text: _log.info("FM: %s", text))
            try:
                receiver.start()
            except FmConnectionError as error:
                try:
                    receiver.close()
                except Exception:
                    pass
                raise FmUnavailable(f"FM-Anmeldung fehlgeschlagen: {error}") from error
            self._receiver = receiver
            self.talkgroup = int(talkgroup)
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._loop, args=(receiver, self._stop),
                                            name="CarenDMR-FM", daemon=True)
            self._thread.start()
        return True

    def _loop(self, receiver, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                receiver.process(0.2)
            except Exception:
                _log.exception("FM-Empfang")
            talker = getattr(receiver, "_talker", None)
            if talker:
                self._last_talker = talker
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

    def close(self) -> None:
        self.stop_tx()
        with self._lock:
            self._close_receiver()

    # ------------------------------------------------------------ Senden
    @property
    def transmitting(self) -> bool:
        transmitter = self._transmitter
        return transmitter is not None and transmitter.active

    def start_tx(self) -> None:
        if self._transmitter_factory is None:
            raise FmUnavailable(TX_BLOCKED)
        if self.transmitting:
            return
        receiver = self._receiver
        if receiver is None or not self.ready:
            raise FmUnavailable("Nicht mit dem FM-Netz verbunden.")
        self._transmitter = self._transmitter_factory(receiver)
        self._transmitter.start()

    def stop_tx(self) -> None:
        transmitter, self._transmitter = self._transmitter, None
        if transmitter is not None:
            transmitter.stop()

    # ------------------------------------------------------ Wer spricht
    def spoken_talker(self) -> str:
        receiver = self._receiver
        current = getattr(receiver, "_talker", None) if receiver is not None else None
        if current:
            return f"Es spricht {current}."
        if self._last_talker:
            return f"Zuletzt gehört: {self._last_talker}."
        return "Noch keine Station gehört."

    def current_talker(self) -> str:
        """Rufzeichen der gerade sprechenden FM-Station oder "" (Statusanzeige)."""
        receiver = self._receiver
        return str(getattr(receiver, "_talker", "") or "") if receiver is not None else ""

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


def make_fm_operation(project_root: Path, *, dmr, mixer,
                      on_disconnect: Callable[[str], None] | None = None,
                      config_path: Path | None = None,
                      transmit: bool = False) -> BoxFmOperation:
    """Baut den FM-Empfang aus der gespeicherten Konfiguration (wirft ``FmUnavailable``).

    ``config_path`` wählt eine andere Zugangsdatei (Simulator: Testreflektor, 0.2.1.363).
    ``transmit`` (nur Simulator): Senden erlauben – aber nur, wenn der Reflektor im
    Heimnetz liegt; sonst bleibt FM nur Empfang."""
    from carendmr.app_paths import native_dir
    from carendmr.svxreflector.config import FmConfigError, load_fm_config
    from carendmr.svxreflector.opus import OpusDecoder, OpusError, OpusUnavailableError

    try:
        config = load_fm_config(project_root, config_path)
    except FmConfigError as error:
        if config_path is not None:
            raise FmUnavailable(f"FM-Zugangsdatei nicht nutzbar: {error}") from error
        raise FmUnavailable("Das FM-Funknetz ist noch nicht eingerichtet. Bitte in der "
                            "Web-Verwaltung unter FM-Funknetz eintragen.") from error
    native = native_dir(project_root)

    def decoder():
        return OpusDecoder(FM_SAMPLE_RATE, native_dir=native)

    try:
        decoder().close()  # Opus vorhanden? (libopus)
    except (OpusUnavailableError, OpusError) as error:
        raise FmUnavailable("Für das FM-Funknetz fehlt die Opus-Bibliothek. Auf dem Pi: "
                            "sudo apt install libopus0.") from error
    transmitter = (_home_transmitter_factory(config, dmr, native, project_root=project_root)
                   if transmit else None)
    operation = BoxFmOperation(config, dmr=dmr, output=_MixerFmOutput(mixer),
                               decoder_factory=decoder, on_disconnect=on_disconnect,
                               transmitter_factory=transmitter)
    if transmit and transmitter is None:
        # Simulator: Grund ansagen, warum der Testreflektor nicht als Heimnetz gilt.
        operation.tx_blocked_reason = (f"Senden gesperrt: {config.host} gilt nicht als Heimnetz. "
                                       "Gesendet wird nur zum eigenen Testreflektor.")
    return operation


TX_CSV = Path("logs") / "fm_tx_messwerte.csv"


def _home_transmitter_factory(config, dmr, native, *, project_root: Path | None = None):
    """Sendeweg zum Testreflektor – None (nur Empfang), wenn nicht im Heimnetz."""
    from carendmr.svxreflector.opus import OpusEncoder, OpusError, OpusUnavailableError
    from carendmr.svxreflector.transmit import (
        FmTransmitError,
        FmTransmitter,
        append_report_csv,
        ensure_home_network,
    )

    try:
        ensure_home_network(config.host)
    except FmTransmitError as error:
        _log.warning("FM-Senden bleibt gesperrt: %s", error)
        return None

    def factory(receiver):
        def report(result) -> None:
            _tx_log.info("%s", result.text())
            if project_root is None:
                return
            client = getattr(receiver, "_client", None)
            try:
                # Gleiche Spalten wie der Dashboard-Export (Prüfprotokoll).
                append_report_csv(Path(project_root) / TX_CSV, result, station=config.callsign,
                                  talkgroup=getattr(client, "talkgroup", config.talkgroup))
            except OSError as error:
                _log.warning("Messwerte nicht gespeichert: %s", error)

        try:
            encoder = OpusEncoder(FM_SAMPLE_RATE, native_dir=native)
        except (OpusUnavailableError, OpusError) as error:
            raise FmUnavailable(f"Opus-Encoder fehlt: {error}") from error
        return FmTransmitter(send_audio=receiver.send_audio, flush_audio=receiver.flush_audio,
                             encoder=encoder, microphone=dmr.stream_microphone,
                             gain=lambda: dmr.microphone_gain,
                             on_report=report)
    return factory


class BoxNetworkSwitcher:
    """X doppelt: DMR ↔ zweites Netz. Liefert nach dem Wechsel (Netz, Operation, Ansage).

    Das zweite Netz ist einstellbar (Web-Verwaltung → Bedienung, 0.2.1.353): YSF
    (Vorgabe), FM-Funknetz oder keins. FM bleibt eingebaut, ist aber ausgeblendet,
    bis es wieder gewählt wird. Ohne ``second_network`` gilt wie bisher FM.
    """

    def __init__(self, dmr, fm_factory: Callable[[], Any], *,
                 dmr_default_talkgroup: Callable[[], int],
                 ysf_factory: Callable[[], Any] | None = None,
                 second_network: Callable[[], str] | None = None,
                 ysf_default: Callable[[], tuple[int, int]] | None = None,
                 ysf_spoken: Callable[[int, int], str] | None = None) -> None:
        self._dmr = dmr
        self._fm_factory = fm_factory
        self._ysf_factory = ysf_factory
        self._second = second_network
        self._ysf_default = ysf_default
        self._ysf_spoken = ysf_spoken
        self._dmr_default = dmr_default_talkgroup
        self._fm = None
        self._ysf = None
        self.network = "dmr"
        self._lock = threading.Lock()

    @property
    def operation(self):
        if self.network == "fm" and self._fm is not None:
            return self._fm
        if self.network == "ysf" and self._ysf is not None:
            return self._ysf
        return self._dmr

    def second_network(self) -> str:
        """„ysf“, „fm“ oder „aus“ – live aus der Einstellung."""
        if self._second is None:
            return "fm"
        try:
            value = str(self._second() or "").lower()
        except Exception:
            value = "ysf"
        if value == "ysf" and self._ysf_factory is None:
            return "aus"
        return value if value in ("ysf", "fm", "aus") else "ysf"

    def toggle(self) -> tuple[str, Any, str]:
        with self._lock:
            if self.network != "dmr":
                return self._to_dmr("Netz DMR")
            target = self.second_network()
            if target == "ysf":
                return self._to_ysf()
            if target == "fm":
                return self._to_fm()
            return "dmr", self._dmr, "Kein zweites Funknetz eingestellt. Netz DMR."

    def _to_fm(self) -> tuple[str, Any, str]:
        try:
            if self._fm is None:
                self._fm = self._fm_factory()
        except FmUnavailable as error:
            return "dmr", self._dmr, str(error)
        talkgroup = self._fm.talkgroup or self._fm._config.talkgroup
        try:
            self._dmr.disconnect()
        except Exception as error:
            _log.warning("DMR trennen vor FM: %s", error)
        try:
            self._fm.connect(talkgroup)
        except FmUnavailable as error:
            self._reconnect_dmr()
            return "dmr", self._dmr, f"{error} Zurück zu DMR."
        self.network = "fm"
        only_rx = " Nur Empfang." if getattr(self._fm, "tx_blocked_reason", "") else ""
        return "fm", self._fm, f"Netz FM-Funknetz, Talkgroup {talkgroup}.{only_rx}"

    def _to_ysf(self) -> tuple[str, Any, str]:
        from carendmr.box.ysf_operation import YsfUnavailable, spoken_reflector

        try:
            if self._ysf is None:
                self._ysf = self._ysf_factory()
        except YsfUnavailable as error:
            return "dmr", self._dmr, str(error)
        if self._ysf.talkgroup is not None:
            reflector, room = int(self._ysf.talkgroup), int(self._ysf.room or 0)
        elif self._ysf_default is not None:
            reflector, room = self._ysf_default()
        else:
            reflector, room = 26200, 0
        try:
            self._dmr.disconnect()
        except Exception as error:
            _log.warning("DMR trennen vor YSF: %s", error)
        try:
            self._ysf.connect(reflector, room=room)
        except YsfUnavailable as error:
            self._reconnect_dmr()
            return "dmr", self._dmr, f"{error} Zurück zu DMR."
        except Exception as error:      # Netzwechsel darf die Box nie ohne Funk lassen
            _log.exception("YSF verbinden")
            self._reconnect_dmr()
            return "dmr", self._dmr, f"YSF nicht möglich: {error}. Zurück zu DMR."
        self.network = "ysf"
        where = ""
        if self._ysf_spoken is not None:
            try:
                where = self._ysf_spoken(reflector, room) or ""
            except Exception:
                where = ""
        return "ysf", self._ysf, f"Netz YSF, {where or spoken_reflector(reflector, room)}."

    def _to_dmr(self, text: str) -> tuple[str, Any, str]:
        if self._fm is not None:
            self._fm.close()
        if self._ysf is not None:
            self._ysf.close()
        self.network = "dmr"
        self._reconnect_dmr()
        tg = self._dmr.talkgroup
        return "dmr", self._dmr, f"{text}, Talkgroup {tg}." if tg is not None else f"{text}."

    def fm_lost(self) -> tuple[str, Any, str] | None:
        """FM-Verbindung abgerissen → zurück zu DMR (vom Empfangs-Thread gemeldet)."""
        with self._lock:
            if self.network != "fm":
                return None
            return self._to_dmr("FM-Verbindung beendet. Netz DMR")

    def ysf_lost(self) -> tuple[str, Any, str] | None:
        """YSF-Verbindung abgerissen → zurück zu DMR (vom Empfangs-Thread gemeldet)."""
        with self._lock:
            if self.network != "ysf":
                return None
            return self._to_dmr("YSF-Verbindung beendet. Netz DMR")

    def _reconnect_dmr(self) -> None:
        tg = self._dmr.talkgroup
        try:
            if tg is None:
                self._dmr.connect(self._dmr_default())
            else:
                self._dmr.connect(tg, self._dmr.timeslot, self._dmr.call_type)
        except Exception as error:
            _log.warning("DMR neu verbinden: %s", error)

    def close(self) -> None:
        if self._fm is not None:
            self._fm.close()
        if self._ysf is not None:
            self._ysf.close()
