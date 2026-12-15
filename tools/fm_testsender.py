"""Testsender für den eigenen Test-SvxReflector (docs/kern/FM_TESTREFLEKTOR.md).

Meldet sich als zweite Station an (Vorgabe DK7EE-SENDER), wählt TG 20 und
sendet Pieptöne (Opus, 16 kHz, 20-ms-Rahmen), damit ``--fm-listen`` etwas zu
hören hat. Sendet nur an Reflektoren im Heimnetz (private Adressen oder
localhost) – nie ins echte FM-Funknetz.

    cd ~/CarenDMR
    .venv/bin/python tools/fm_testsender.py
    .venv/bin/python tools/fm_testsender.py --durchgaenge 5 --pause 10
"""
from __future__ import annotations

import argparse
import ipaddress
import math
import socket
import sys
import time
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from carendmr.svxreflector import protocol as p  # noqa: E402
from carendmr.svxreflector.client import FmConnectionError, SvxReflectorClient  # noqa: E402
from carendmr.svxreflector.config import FmConfigError, load_fm_config  # noqa: E402

DEFAULT_CONFIG = "config/fm_testreflektor.local.json"
FRAME_SECONDS = p.AUDIO_FRAME_SAMPLES / p.AUDIO_SAMPLE_RATE  # 0,02 s
TONE_HZ = 800.0
AMPLITUDE = 6000  # etwa -15 dBFS, eher leise


class TestSenderError(RuntimeError):
    """Senden ist nicht erlaubt oder nicht möglich."""


def ensure_home_network(host: str) -> None:
    """Nur private Adressen oder localhost – schützt das echte FM-Funknetz."""
    if "fm-funknetz" in host.casefold():
        raise TestSenderError("Der Testsender sendet nie ins FM-Funknetz.")
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as error:
        raise TestSenderError(f"{host} ist nicht auflösbar: {error}") from error
    for info in infos:
        address = ipaddress.ip_address(info[4][0].split("%")[0])
        if not (address.is_private or address.is_loopback or address.is_link_local):
            raise TestSenderError(
                f"{host} ({address}) liegt nicht im Heimnetz – der Testsender sendet nur "
                "an den eigenen Testreflektor."
            )


def beep_frames(beeps: int = 3, beep_seconds: float = 0.5, gap_seconds: float = 0.5) -> list[list[int]]:
    """PCM-Rahmen (je 320 Abtastwerte): Ton, Pause, Ton, …"""
    frames: list[list[int]] = []
    tone = round(beep_seconds / FRAME_SECONDS)
    gap = round(gap_seconds / FRAME_SECONDS)
    n = 0
    for index in range(beeps):
        for _ in range(tone):
            frame = []
            for _ in range(p.AUDIO_FRAME_SAMPLES):
                frame.append(int(AMPLITUDE * math.sin(2 * math.pi * TONE_HZ * n / p.AUDIO_SAMPLE_RATE)))
                n += 1
            frames.append(frame)
        if index < beeps - 1:
            frames.extend([0] * p.AUDIO_FRAME_SAMPLES for _ in range(gap))
    return frames


class TestSender(SvxReflectorClient):
    """Client mit Sendeweg – nur für den Testreflektor."""

    def send_audio(self, opus_frame: bytes) -> None:
        self._send_udp(p.UDP_AUDIO, opus_frame)

    def flush_audio(self) -> None:
        self._send_udp(p.UDP_FLUSH_SAMPLES)


def transmit(sender: TestSender, encoder, frames: list[list[int]]) -> None:
    start = time.monotonic()
    for index, frame in enumerate(frames):
        sender.send_audio(encoder.encode(frame))
        delay = start + (index + 1) * FRAME_SECONDS - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    sender.flush_audio()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pieptöne an den eigenen Test-SvxReflector senden.")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help=f"Zugangsdatei (Vorgabe {DEFAULT_CONFIG})")
    parser.add_argument("--callsign", default="DK7EE-SENDER", help="Rufzeichen des Senders")
    parser.add_argument("--tg", type=int, default=20, help="Talkgroup (Vorgabe 20)")
    parser.add_argument("--durchgaenge", type=int, default=3, help="Anzahl Durchgänge (1–100)")
    parser.add_argument("--pause", type=float, default=5.0, help="Sekunden zwischen den Durchgängen")
    args = parser.parse_args(argv)
    if not 1 <= args.durchgaenge <= 100 or not 1.0 <= args.pause <= 300.0:
        print("--durchgaenge 1–100, --pause 1–300 Sekunden.")
        return 2

    try:
        config = load_fm_config(PROJECT_ROOT, Path(args.config))
        config = replace(config, callsign=args.callsign.strip().upper(), talkgroup=args.tg)
        config.validate()
        ensure_home_network(config.host)
    except (FmConfigError, TestSenderError) as error:
        print(str(error))
        return 2

    from carendmr.app_paths import native_dir
    from carendmr.svxreflector.opus import OpusEncoder, OpusError, OpusUnavailableError

    try:
        encoder = OpusEncoder(p.AUDIO_SAMPLE_RATE, native_dir=native_dir(PROJECT_ROOT))
    except (OpusUnavailableError, OpusError) as error:
        print(str(error))
        return 2

    sender = TestSender(config, lambda event: None)
    print(f"Verbinde mit {config.host}:{config.port} als {config.callsign}, TG {config.talkgroup} …")
    try:
        sender.connect()
        time.sleep(1.0)
        frames = beep_frames()
        for number in range(1, args.durchgaenge + 1):
            print(f"Durchgang {number}/{args.durchgaenge}: drei Pieptöne")
            transmit(sender, encoder, frames)
            if number < args.durchgaenge:
                time.sleep(args.pause)
    except FmConnectionError as error:
        print(f"Fehlgeschlagen: {error}")
        return 1
    except KeyboardInterrupt:
        print("Abbruch mit Strg+C.")
    finally:
        sender.close()
        encoder.close()
    print("Fertig.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
