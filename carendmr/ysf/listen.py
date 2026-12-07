"""Konsolen-Empfang an einem YSF-Reflektor: ``python main.py --ysf-listen``.

Meldet sich an, sagt an, wer spricht, und gibt DN-Sprache (AMBE+2) über den
MD380-Decoder aus. VW (Vollrate, IMBE) wird erkannt und angesagt, aber noch
nicht abgespielt. Sendet nichts.
"""
from __future__ import annotations

import queue
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import protocol as p
from .client import DataReceived, Disconnected, Linked, YsfConnectionError, YsfReflectorClient
from .config import YsfConfig, YsfConfigError, load_ysf_config

SAMPLE_RATE = 8000
SAMPLES_PER_BLOCK = 160
TALKER_TIMEOUT_SECONDS = 1.5  # ohne Endekennung gilt der Durchgang danach als beendet


@dataclass
class YsfListenStats:
    talker_starts: int = 0
    voice_frames: int = 0
    decoded_blocks: int = 0
    concealed_blocks: int = 0
    fich_errors: int = 0
    decode_errors: int = 0
    unsupported_frames: int = 0
    talkers: list[str] = field(default_factory=list)
    disconnect_reason: str = ""
    # Prüfschritt DG-ID (0.2.1.292): Durchgänge je DG-ID aus dem FICH, Wechsel mitten im Durchgang
    dgids: dict[int, int] = field(default_factory=dict)
    dgid_changes: int = 0
    # Prüfschritt 2 (0.2.1.295): Raum aus den Funkdaten („79/DC6LP“, pYSFReflector3 ``prefix=1``)
    radio_rooms: dict[int, int] = field(default_factory=dict)   # Durchgänge je Raum aus den Funkdaten
    radio_without_room: int = 0          # Funkdaten lesbar, aber ohne Raum davor
    radio_unreadable: int = 0            # Durchgänge ganz ohne lesbare Funkdaten
    vd1_frames: int = 0                  # davon im V/D-Modus 1 (0.2.1.296)


_PLAYABLE = (p.DT_VD_MODE2, p.DT_VD_MODE1)    # DN: V/D 2 und (ab 0.2.1.296) V/D 1


_ROOM_PREFIX = re.compile(r"^\s*(\d{1,3})\s*/\s*(\S+)")


def room_prefix(text: str) -> tuple[int | None, str]:
    """„79/DC6LP“ → (79, "DC6LP"); ohne Raum davor → (None, Text)."""
    text = str(text or "").strip()
    match = _ROOM_PREFIX.match(text)
    if match and int(match.group(1)) <= 127:
        return int(match.group(1)), match.group(2)
    return None, text


def _ascii(raw: bytes) -> str:
    return "".join(chr(b) if 32 <= b < 127 else " " for b in raw).strip()


def _fmt_seconds(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


class YsfReceiver:
    """Verbindet Client, Rahmen-Auswertung, Decoder und Ausgabe (ohne Konsole testbar)."""

    def __init__(self, config: YsfConfig, *, decoder, output,
                 say: Callable[[str], None] = print,
                 client_factory=YsfReflectorClient,
                 clock: Callable[[], float] = time.monotonic,
                 on_talker_start: Callable[[str], None] | None = None,
                 on_talker_end: Callable[[str, float], None] | None = None) -> None:
        self.config = config
        self.stats = YsfListenStats()
        self._decoder = decoder  # decode(9 Byte) -> PcmFrame
        self._output = output
        self._say = say
        self._clock = clock
        self._events: "queue.Queue[object]" = queue.Queue()
        self._client = client_factory(config, self._events.put)
        self._talker: str | None = None
        self._talker_since = 0.0
        self._last_frame = 0.0
        self._last_dt: int | None = None
        self._dgid: int | None = None
        self._radio_source: str | None = None     # Absender aus den Funkdaten des Durchgangs
        self._radio_room: int | None = None
        self.last_radio_room: int | None = None   # Raum des zuletzt beendeten Durchgangs (0.2.1.300)
        self._unsupported_said = False
        self._on_talker_start = on_talker_start   # DigiFunk: Anzeige „spricht“ (0.2.1.290)
        self._on_talker_end = on_talker_end
        self.disconnected = threading.Event()

    @property
    def talker(self) -> str | None:
        return self._talker

    @property
    def dgid(self) -> int | None:
        """DG-ID des laufenden Durchgangs (aus dem FICH) oder None."""
        return self._dgid

    @property
    def radio_room(self) -> int | None:
        """Raum aus den Funkdaten des laufenden Durchgangs („79/DC6LP“) oder None (0.2.1.295)."""
        return self._radio_room

    def start(self) -> Linked:
        linked = self._client.connect()
        self._output.start()
        return linked

    def process(self, timeout: float = 0.2) -> None:
        """Verarbeitet anstehende Ereignisse (im Haupt-Thread aufrufen)."""
        try:
            event = self._events.get(timeout=timeout)
        except queue.Empty:
            self._check_timeout()
            return
        self.handle(event)
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                break
            self.handle(event)
        self._check_timeout()

    def handle(self, event: object) -> None:
        if isinstance(event, Linked):
            self._say(f"Verbunden mit {self.config.display_name} als {self.config.callsign}.")
        elif isinstance(event, DataReceived):
            self._handle_packet(event.packet)
        elif isinstance(event, Disconnected):
            self._end_talker()
            self.stats.disconnect_reason = event.reason
            self._say(f"Verbindung beendet: {event.reason}")
            self.disconnected.set()

    def _handle_packet(self, packet: p.YsfDataPacket) -> None:
        now = self._clock()
        talker = packet.talker or "Unbekannt"
        if self._talker is not None and talker != self._talker:
            self._end_talker()
        fich = p.decode_fich(packet.frame)
        if fich is None:
            self.stats.fich_errors += 1
            if self._talker is not None and self._last_dt in _PLAYABLE:
                self._conceal(p.VOICE_BLOCKS_PER_FRAME)
                self._last_frame = now
            if packet.end_of_transmission:
                self._end_talker()
            return
        if fich.fi == p.FI_TEST:
            return
        if self._talker is None and fich.fi != p.FI_TERMINATOR and not packet.end_of_transmission:
            self._start_talker(talker, now, fich.dgid, packet.gateway)
        elif self._talker is not None and fich.fi != p.FI_TERMINATOR and fich.dgid != self._dgid:
            self.stats.dgid_changes += 1
            self._dgid = fich.dgid
            self._say(f"{self._talker}: DG-ID wechselt auf {fich.dgid}.")
        self._last_frame = now
        if self._talker is not None and self._radio_source is None:
            self._read_radio_source(packet.frame, fich)
        if fich.fi == p.FI_COMMUNICATIONS and self._talker is not None:
            self._last_dt = fich.dt
            if fich.dt in _PLAYABLE:
                self._play(packet.frame, fich.dt)
            else:
                self.stats.unsupported_frames += 1
                if not self._unsupported_said:
                    self._unsupported_said = True
                    name = p.DATA_TYPE_NAMES.get(fich.dt, str(fich.dt))
                    self._say(f"{self._talker} sendet im Modus {name} – das kann CarenDMR noch nicht abspielen.")
        if fich.fi == p.FI_TERMINATOR or packet.end_of_transmission:
            self._end_talker()

    def _read_radio_source(self, frame: bytes, fich) -> None:
        """Absender aus Kopf (CSD1, Zeichen 11–20) oder Sprachrahmen FN 1 (DN) lesen."""
        raw = None
        try:
            if fich.fi == p.FI_HEADER:
                data = p.read_header_data(frame)
                raw = data[0][10:20] if data is not None else None
            elif fich.fi == p.FI_COMMUNICATIONS and fich.dt == p.DT_VD_MODE2 and fich.fn == 1:
                raw = p.read_vd2_data(frame)
            elif fich.fi == p.FI_COMMUNICATIONS and fich.dt == p.DT_VD_MODE1 and fich.fn == 0:
                data = p.read_vd1_data(frame)            # FN 0: Ziel + Absender
                raw = data[10:20] if data is not None else None
        except Exception:
            raw = None
        if not raw:
            return
        text = _ascii(raw)
        if not text:
            return
        self._radio_source = text
        room, _call = room_prefix(text)
        self._radio_room = room
        if room is not None:
            self.stats.radio_rooms[room] = self.stats.radio_rooms.get(room, 0) + 1
            self._say(f"{self._talker}: Funkdaten „{text}“ – Raum {room}.")
        else:
            self.stats.radio_without_room += 1
            self._say(f"{self._talker}: Funkdaten „{text}“ – ohne Raum.")

    def _start_talker(self, talker: str, now: float, dgid: int = 0, gateway: str = "") -> None:
        self._talker = talker
        self._talker_since = now
        self._last_dt = None
        self._dgid = dgid
        self._radio_source = None
        self._radio_room = None
        self._unsupported_said = False
        self.stats.talker_starts += 1
        self.stats.talkers.append(talker)
        self.stats.dgids[dgid] = self.stats.dgids.get(dgid, 0) + 1
        via = f", über {gateway}" if gateway and gateway != talker else ""
        self._say(f"{talker} spricht (DG-ID {dgid}{via}).")
        if self._on_talker_start is not None:
            self._on_talker_start(talker)

    def _end_talker(self) -> None:
        if self._talker is None:
            return
        duration = max(0.0, self._last_frame - self._talker_since)
        self._say(f"{self._talker} fertig nach {_fmt_seconds(duration)} Sekunden.")
        talker, self._talker = self._talker, None
        self.last_radio_room = self._radio_room
        if self._radio_source is None:
            self.stats.radio_unreadable += 1
        self._dgid = None
        self._radio_room = None
        if self._on_talker_end is not None:
            self._on_talker_end(talker, duration)

    def _check_timeout(self) -> None:
        if self._talker is not None and self._clock() - self._last_frame >= TALKER_TIMEOUT_SECONDS:
            self._end_talker()

    def _play(self, frame: bytes, dt: int = p.DT_VD_MODE2) -> None:
        from carendmr.vocoder.base import VocoderDecodeError

        self.stats.voice_frames += 1
        if dt == p.DT_VD_MODE1:
            self.stats.vd1_frames += 1
            codewords = p.extract_vd1_voice(frame)
        else:
            codewords = p.extract_dn_voice(frame)
        for codeword in codewords:
            try:
                pcm = self._decoder.decode(codeword)
            except VocoderDecodeError:
                self.stats.decode_errors += 1
                self._conceal(1)
                continue
            self.stats.decoded_blocks += 1
            self._output.write(pcm.samples)

    def _conceal(self, blocks: int) -> None:
        for _ in range(blocks):
            self._output.write((0,) * SAMPLES_PER_BLOCK)
            self.stats.concealed_blocks += 1

    def send(self, packet: bytes) -> None:
        """YSFD-Paket über die bestehende Verbindung senden (DigiFunk, 0.2.1.291)."""
        self._client.send_data(packet)

    def close(self) -> None:
        self._client.close()
        try:
            self._output.close()
        finally:
            self._decoder.close()


def format_dgids(counts: dict[int, int]) -> str:
    """{76: 3, 79: 1} → „76×3, 79×1“; leer → „–“."""
    return ", ".join(f"{dgid}×{n}" for dgid, n in sorted(counts.items())) or "–"


def _say_with_time(text: str) -> None:
    """Konsole mit Uhrzeit – zum Vergleich mit dem Last Heard im Dashboard (0.2.1.292)."""
    print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)


def run_ysf_listen(project_root: Path, *, seconds: float | None = None) -> int:
    """Konsolen-Ablauf. Rückgabe 0 = Verbindung ohne Fehler beendet."""
    from carendmr.audio.pcm_output import PcmOutputError
    from carendmr.audio.selected_output import create_selected_pcm_output
    from carendmr.vocoder import Md380DynarmicReceiveVocoder, VocoderUnavailableError

    try:
        config = load_ysf_config(project_root)
    except YsfConfigError as error:
        print(str(error))
        return 2
    try:
        decoder = Md380DynarmicReceiveVocoder(project_root)
    except VocoderUnavailableError as error:
        print(f"Sprach-Codec nicht verfügbar: {error}")
        return 2

    # Gewähltes Gerät mit dessen eigener Rate wie bei DMR (Fehler 07.12.2026, Pi/ALSA)
    output = create_selected_pcm_output(project_root, sample_rate=SAMPLE_RATE)
    receiver = YsfReceiver(config, decoder=decoder, output=output, say=_say_with_time)
    options = f", DG-IDs {config.options}" if config.options else ", ohne DG-IDs"
    print(f"Verbinde mit {config.display_name} ({config.host}:{config.port}) als {config.callsign}{options} …")
    print("Nur Empfang – es wird nichts gesendet. Ende mit Strg+C.")
    try:
        receiver.start()
    except YsfConnectionError as error:
        print(f"Verbindung fehlgeschlagen: {error}")
        receiver.close()
        return 2
    except PcmOutputError as error:
        print(f"Audioausgabe nicht möglich: {error}")
        receiver.close()
        return 2

    deadline = time.monotonic() + seconds if seconds else None
    try:
        while not receiver.disconnected.is_set():
            if deadline is not None and time.monotonic() >= deadline:
                break
            receiver.process(0.2)
    except KeyboardInterrupt:
        print("Abbruch mit Strg+C.")
    finally:
        receiver.close()

    stats = receiver.stats
    print("-" * 40)
    print(f"Sprechende Stationen : {stats.talker_starts}")
    print(f"DN-Sprachrahmen      : {stats.voice_frames}")
    print(f"davon V/D-Modus 1    : {stats.vd1_frames}")
    print(f"Verschleierte Blöcke : {stats.concealed_blocks}")
    print(f"FICH-Fehler          : {stats.fich_errors}")
    print(f"Dekodierfehler       : {stats.decode_errors}")
    print(f"VW/andere Rahmen     : {stats.unsupported_frames}")
    print(f"DG-IDs (Durchgänge)  : {format_dgids(stats.dgids)}")
    print(f"DG-ID-Wechsel        : {stats.dgid_changes}")
    print(f"Raum aus Funkdaten   : {format_dgids(stats.radio_rooms)}")
    print(f"Funkdaten ohne Raum  : {stats.radio_without_room}")
    print(f"Funkdaten unlesbar   : {stats.radio_unreadable}")
    return 0 if not stats.disconnect_reason else 1
