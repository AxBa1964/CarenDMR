"""UDP-Client für einen YSF-Reflektor: anmelden, Abfragen, Pakete empfangen.

Ablauf wie YSFGateway (G4KLX): Anmeldung mit drei ``YSFP``-Paketen, danach alle
5 s ein ``YSFP``; der Reflektor antwortet mit ``YSFP``. Kommt 120 s lang nichts
mehr, gilt die Verbindung als verloren. Abmelden mit drei ``YSFU``-Paketen.
Sind Optionen eingestellt (DG-IDs für Multi-Stream-Reflektoren), folgt jedem
``YSFP`` ein ``YSFO`` – wie ``CYSFNetwork::writePoll``. Sprache sendet ``send_data``
(DigiFunk, 0.2.1.291).
"""
from __future__ import annotations

import socket
import threading
import time
from dataclasses import dataclass
from typing import Callable

from . import protocol as p
from .config import YsfConfig

LOST_AFTER_SECONDS = 120.0  # wie m_lostTimer in YSFGateway
RECEIVE_BUFFER = 200


class YsfConnectionError(RuntimeError):
    """Der Reflektor ist nicht erreichbar oder antwortet nicht."""


@dataclass(frozen=True)
class Linked:
    host: str
    port: int


@dataclass(frozen=True)
class DataReceived:
    packet: p.YsfDataPacket


@dataclass(frozen=True)
class Disconnected:
    reason: str


class YsfReflectorClient:
    def __init__(self, config: YsfConfig, on_event: Callable[[object], None], *,
                 socket_factory=socket.socket, clock=time.monotonic) -> None:
        self.config = config
        self._on_event = on_event
        self._socket_factory = socket_factory
        self._clock = clock
        self._sock: socket.socket | None = None
        self._address: tuple | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_heard = 0.0
        self._last_poll = 0.0

    def connect(self) -> Linked:
        try:
            infos = socket.getaddrinfo(self.config.host, self.config.port,
                                       type=socket.SOCK_DGRAM)
        except OSError as error:
            raise YsfConnectionError(f"Adresse {self.config.host} nicht gefunden: {error}") from error
        family, _, _, _, address = infos[0]
        sock = self._socket_factory(family, socket.SOCK_DGRAM)
        sock.settimeout(0.5)
        self._sock = sock
        self._address = address
        poll = p.build_poll(self.config.callsign)
        options = self._options_packet()
        deadline = self._clock() + self.config.timeout_seconds
        next_send = 0.0
        while self._clock() < deadline:
            now = self._clock()
            if now >= next_send:
                for _ in range(3):
                    self._send(poll)
                if options:
                    self._send(options)
                next_send = now + p.POLL_INTERVAL_SECONDS
            data = self._receive()
            if data is not None and data[:4] == b"YSFP":
                self._last_heard = self._last_poll = self._clock()
                linked = Linked(self.config.host, self.config.port)
                self._on_event(linked)
                self._thread = threading.Thread(target=self._run, name="ysf-client", daemon=True)
                self._thread.start()
                return linked
        self._close_socket()
        raise YsfConnectionError(
            f"Der Reflektor {self.config.display_name} hat nicht geantwortet."
        )

    def send_data(self, packet: bytes) -> None:
        """Ein YSFD-Paket an den Reflektor (Senden, 0.2.1.291)."""
        if packet[:4] != b"YSFD" or len(packet) != p.DATA_PACKET_LENGTH:
            raise ValueError("Nur YSFD-Pakete mit 155 Byte.")
        self._send(packet)

    def _options_packet(self) -> bytes:
        return p.build_options(self.config.callsign, self.config.options) if self.config.options else b""

    def _send(self, data: bytes) -> None:
        if self._sock is not None and self._address is not None:
            try:
                self._sock.sendto(data, self._address)
            except OSError:
                pass

    def _receive(self) -> bytes | None:
        if self._sock is None:
            return None
        try:
            data, sender = self._sock.recvfrom(RECEIVE_BUFFER)
        except (socket.timeout, TimeoutError):
            return None
        except OSError:
            return None
        if self._address is not None and sender[:2] != tuple(self._address[:2]):
            return None  # fremder Absender (wie CUDPSocket::match)
        return data

    def _run(self) -> None:
        poll = p.build_poll(self.config.callsign)
        options = self._options_packet()
        reason = ""
        while not self._stop.is_set():
            now = self._clock()
            if now - self._last_poll >= p.POLL_INTERVAL_SECONDS:
                self._send(poll)
                if options:
                    self._send(options)
                self._last_poll = now
            if now - self._last_heard >= LOST_AFTER_SECONDS:
                reason = "Der Reflektor antwortet nicht mehr."
                break
            data = self._receive()
            if data is None:
                continue
            self._last_heard = self._clock()
            if data[:4] == b"YSFD":
                try:
                    packet = p.parse_data(data)
                except p.YsfProtocolError:
                    continue
                self._on_event(DataReceived(packet))
        if reason:
            self._on_event(Disconnected(reason))

    def _close_socket(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=2.0)
        if self._sock is not None and self._address is not None:
            unlink = p.build_unlink(self.config.callsign)
            for _ in range(3):
                self._send(unlink)
        self._close_socket()
