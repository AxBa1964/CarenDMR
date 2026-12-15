"""Echo (Papagei) für den eigenen Test-SvxReflector (docs/kern/FM_TESTREFLEKTOR.md).

Meldet sich als ``DK7EE-ECHO`` auf TG 9990 an, nimmt jede Sendung auf und
spielt sie nach dem Ende unverändert zurück (dieselben Opus-Pakete, kein
Umkodieren). Höchstens 60 Sekunden je Durchgang. Sendet nur an Reflektoren im
Heimnetz – nie ins FM-Funknetz. Läuft als Dienst ``carendmr-fm-echo``.

    cd ~/CarenDMR
    python3 tools/fm_testecho.py
"""
from __future__ import annotations

import argparse
import queue
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from carendmr.svxreflector import protocol as p  # noqa: E402
from carendmr.svxreflector.client import (  # noqa: E402
    AudioFlushed,
    AudioPacket,
    Disconnected,
    FmConnectionError,
)
from carendmr.svxreflector.config import FmConfigError, load_fm_config  # noqa: E402
from tools.fm_testsender import (  # noqa: E402
    DEFAULT_CONFIG,
    FRAME_SECONDS,
    TestSender,
    TestSenderError,
    ensure_home_network,
)

ECHO_CALLSIGN = "DK7EE-ECHO"
ECHO_TALKGROUP = 9990
MAX_FRAMES = int(60 / FRAME_SECONDS)  # 60 s
REPLAY_DELAY_SECONDS = 1.0
END_GRACE_SECONDS = 0.5  # letzte UDP-Pakete nach „Talker stop“ abwarten
RECONNECT_SECONDS = 10.0


class EchoStation:
    """Aufnehmen und Zurückspielen – ohne Netzwerk testbar.

    ``send_audio(opus)`` und ``flush()`` schicken die Wiedergabe,
    ``sleep(seconds)`` taktet sie (in Tests ersetzbar).
    """

    def __init__(self, callsign: str, talkgroup: int, send_audio, flush, sleep=time.sleep,
                 say=print) -> None:
        self.callsign = callsign
        self.talkgroup = talkgroup
        self._send_audio = send_audio
        self._flush = flush
        self._sleep = sleep
        self._say = say
        self._frames: list[bytes] = []
        self._recording_from: str | None = None
        self._playing = False
        self.replays = 0

    def on_event(self, event) -> str | None:
        """Ereignis verarbeiten; Rückgabe ``"end"``, wenn eine Aufnahme fertig ist."""
        if isinstance(event, p.TalkerStart):
            if event.talkgroup == self.talkgroup and event.callsign != self.callsign and not self._playing:
                self._recording_from = event.callsign
                self._frames = []
                self._say(f"Aufnahme von {event.callsign} …")
        elif isinstance(event, AudioPacket):
            if self._recording_from and len(self._frames) < MAX_FRAMES:
                self._frames.append(event.opus)
        elif isinstance(event, (p.TalkerStop, AudioFlushed)):
            if self._recording_from and (
                isinstance(event, AudioFlushed) or event.callsign == self._recording_from
            ):
                return "end"
        return None

    def finish_and_replay(self) -> int:
        """Aufnahme abschließen und zurückspielen; Rückgabe = gesendete Pakete."""
        frames, caller = self._frames, self._recording_from
        self._frames, self._recording_from = [], None
        if not frames or caller is None:
            return 0
        self._playing = True
        try:
            self._say(f"Spiele {len(frames) * FRAME_SECONDS:.1f} s von {caller} zurück".replace(".", ","))
            self._sleep(REPLAY_DELAY_SECONDS)
            start = time.monotonic()
            for index, frame in enumerate(frames):
                self._send_audio(frame)
                delay = start + (index + 1) * FRAME_SECONDS - time.monotonic()
                if delay > 0:
                    self._sleep(delay)
            self._flush()
            self.replays += 1
        finally:
            self._playing = False
        return len(frames)


class EchoSender(TestSender):
    def announce(self) -> None:
        """Eigene Nodeinfo, damit das Dashboard das Echo als solches zeigt."""
        self._send(p.encode_node_info({
            "sw": self.config.software_name,
            "swVer": __import__("carendmr").__version__,
            "callsign": self.config.callsign,
            "Funktion": f"Echo TG {self.config.talkgroup} (Testreflektor)",
        }))


def run_once(config) -> str:
    events: queue.Queue = queue.Queue()
    sender = EchoSender(config, events.put)
    station = EchoStation(config.callsign, config.talkgroup, sender.send_audio, sender.flush_audio)
    sender.connect()
    sender.announce()
    print(f"Echo bereit: {config.callsign} auf TG {config.talkgroup} ({config.host}:{config.port})", flush=True)
    end_at: float | None = None
    try:
        while True:
            try:
                event = events.get(timeout=0.1)
            except queue.Empty:
                event = None
            if isinstance(event, Disconnected):
                return event.reason
            if event is not None and station.on_event(event) == "end" and end_at is None:
                end_at = time.monotonic() + END_GRACE_SECONDS
            if end_at is not None and time.monotonic() >= end_at:
                # Pakete, die bis jetzt noch eingetroffen sind, gehören dazu
                while True:
                    try:
                        late = events.get_nowait()
                    except queue.Empty:
                        break
                    if isinstance(late, AudioPacket):
                        station.on_event(late)
                    elif isinstance(late, Disconnected):
                        return late.reason
                end_at = None
                threading.Thread(target=station.finish_and_replay, daemon=True).start()
    finally:
        sender.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Echo (Papagei) für den eigenen Test-SvxReflector.")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help=f"Zugangsdatei (Vorgabe {DEFAULT_CONFIG})")
    parser.add_argument("--callsign", default=ECHO_CALLSIGN, help=f"Rufzeichen (Vorgabe {ECHO_CALLSIGN})")
    parser.add_argument("--tg", type=int, default=ECHO_TALKGROUP, help=f"Talkgroup (Vorgabe {ECHO_TALKGROUP})")
    args = parser.parse_args(argv)
    try:
        config = load_fm_config(PROJECT_ROOT, Path(args.config))
        config = replace(config, callsign=args.callsign.strip().upper(), talkgroup=args.tg)
        config.validate()
        ensure_home_network(config.host)
    except (FmConfigError, TestSenderError) as error:
        print(str(error))
        return 2
    try:
        while True:
            try:
                reason = run_once(config)
                print(f"Verbindung getrennt: {reason}", flush=True)
            except FmConnectionError as error:
                print(f"Verbindung fehlgeschlagen: {error}", flush=True)
            time.sleep(RECONNECT_SECONDS)
    except KeyboardInterrupt:
        print("Echo beendet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
