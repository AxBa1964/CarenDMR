"""Protokoll-Monitor für den Test-SvxReflector: was geht über die Leitung.

Liest passiv mit (Linux-Raw-Socket ``AF_PACKET``, braucht ``CAP_NET_RAW``),
was auf Port 5300 zwischen Stationen und Reflektor läuft, und übersetzt es
in lesbare Zeilen: TCP-Nachrichten mit Namen und Feldern (Schlüssel und
HMAC werden nie angezeigt), UDP-Sprache je Durchgang zusammengefasst
(Pakete, Folgenummern, Größe, Rate). Greift nicht in den Verkehr ein.
Nur Python-Standardbibliothek. Wird vom Dashboard benutzt.
"""
from __future__ import annotations

import json
import socket
import struct
import threading
import time
from collections import deque
from dataclasses import dataclass, field

REFLECTOR_PORT = 5300
MAX_LINES = 300
MAX_FRAME = 32768

TCP_NAMES = {
    1: "Heartbeat", 5: "ProtoVer", 6: "ProtoVerDowngrade", 10: "AuthChallenge",
    11: "AuthResponse", 12: "AuthOk", 13: "Error", 100: "ServerInfo", 101: "NodeList",
    102: "NodeJoined", 103: "NodeLeft", 104: "TalkerStart", 105: "TalkerStop",
    106: "SelectTG", 107: "TgMonitor", 109: "RequestQsy", 110: "StateEvent",
    111: "NodeInfo", 112: "Signal", 113: "TxStatus",
}
UDP_NAMES = {1: "Heartbeat", 101: "Audio", 102: "FlushSamples", 103: "AllSamplesFlushed"}

ETH_P_ALL = 0x0003
PACKET_OUTGOING = 4


class _R:
    def __init__(self, data: bytes) -> None:
        self.data, self.pos = data, 0

    def take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise ValueError("zu kurz")
        chunk = self.data[self.pos:self.pos + n]
        self.pos += n
        return chunk

    def u16(self) -> int:
        return struct.unpack(">H", self.take(2))[0]

    def u32(self) -> int:
        return struct.unpack(">I", self.take(4))[0]

    def text(self) -> str:
        return self.take(self.u16()).decode("utf-8", errors="replace")

    def texts(self) -> list[str]:
        return [self.text() for _ in range(self.u16())]

    def left(self) -> int:
        return len(self.data) - self.pos


def decode_tcp(message: bytes) -> tuple[str, str, dict]:
    """(Name, Kurztext, Felder) einer TCP-Nachricht ohne Längenfeld."""
    r = _R(message)
    msg_type = r.u16()
    name = TCP_NAMES.get(msg_type, f"Typ {msg_type}")
    fields: dict = {}
    try:
        if msg_type in (5, 6):
            fields = {"version": f"{r.u16()}.{r.u16()}"}
        elif msg_type == 10:
            fields = {"challenge": f"({len(r.take(r.u16()))} Byte, nicht angezeigt)"}
        elif msg_type == 11:
            callsign = r.text()
            digest = r.take(r.u16())
            fields = {"callsign": callsign, "hmac": f"({len(digest)} Byte, nicht angezeigt)"}
        elif msg_type == 13:
            fields = {"meldung": r.text()}
        elif msg_type == 100:
            r.u16()
            fields = {"client_id": r.u16()}
            if r.left() >= 2:
                fields["stationen"] = r.texts()
            if r.left() >= 2:
                fields["codecs"] = r.texts()
        elif msg_type == 101:
            fields = {"stationen": r.texts()}
        elif msg_type in (102, 103):
            fields = {"callsign": r.text()}
        elif msg_type in (104, 105):
            if r.left() >= 6:
                fields = {"tg": r.u32(), "callsign": r.text()}
            else:
                fields = {"callsign": r.text()}
        elif msg_type in (106, 109):
            fields = {"tg": r.u32()}
        elif msg_type == 107:
            fields = {"tgs": [r.u32() for _ in range(r.u16())]}
        elif msg_type == 111:
            raw = r.text()
            try:
                info = json.loads(raw)
            except ValueError:
                info = raw
            fields = {"nodeinfo": info}
        elif r.left():
            fields = {"bytes": r.left()}
    except ValueError:
        fields = {"fehler": "unvollständig", "bytes": len(message)}
    short = ", ".join(
        f"{key}={value}" for key, value in fields.items() if key != "nodeinfo"
    )
    if "nodeinfo" in fields and isinstance(fields["nodeinfo"], dict):
        info = fields["nodeinfo"]
        short = ", ".join(f"{k}={info[k]}" for k in ("sw", "swVer", "callsign") if k in info) or "…"
    return name, short, fields


@dataclass
class AudioBurst:
    station: str
    direction: str
    first_seq: int
    last_seq: int
    packets: int = 1
    bytes_total: int = 0
    start: float = 0.0
    last: float = 0.0
    line: dict = field(default_factory=dict)


class Monitor:
    """Sammelt die Leitungs-Zeilen (thread-sicher)."""

    def __init__(self, on_change=lambda: None) -> None:
        self.lock = threading.Lock()
        self.lines: deque[dict] = deque(maxlen=MAX_LINES)
        self.status = "aus"
        self.counters = {"tcp_in": 0, "tcp_out": 0, "udp_in": 0, "udp_out": 0}
        self._on_change = on_change
        self._streams: dict[tuple, bytearray] = {}
        self._next_seq: dict[tuple, int] = {}
        self._callsign_by_addr: dict[tuple, str] = {}
        self._callsign_by_id: dict[int, str] = {}
        self._pending_id: dict[tuple, int] = {}
        self._bursts: dict[tuple, AudioBurst] = {}

    # ------------------------------------------------------------ Hilfen
    def _station(self, client: tuple, client_id: int | None = None) -> str:
        if client in self._callsign_by_addr:
            return self._callsign_by_addr[client]
        if client_id is not None and client_id in self._callsign_by_id:
            return self._callsign_by_id[client_id]
        return f"{client[0]}:{client[1]}"

    def _add(self, when: float, proto: str, direction: str, station: str, name: str,
             text: str, size: int, fields: dict | None = None) -> dict:
        line = {"time": when, "proto": proto, "dir": direction, "station": station,
                "name": name, "text": text, "bytes": size}
        if fields:
            line["fields"] = fields
        self.lines.appendleft(line)
        return line

    # --------------------------------------------------------------- TCP
    def tcp_segment(self, src: tuple, dst: tuple, seq: int, payload: bytes, when: float,
                    syn: bool = False, fin: bool = False) -> None:
        inbound = dst[1] == REFLECTOR_PORT
        client = src if inbound else dst
        key = (src, dst)
        with self.lock:
            if syn:
                self._next_seq[key] = (seq + 1) & 0xFFFFFFFF
                self._streams[key] = bytearray()
                if inbound:
                    self._add(when, "TCP", "rein", self._station(client), "Verbindung",
                              "neue TCP-Verbindung", 0)
                return
            if fin and inbound:
                self._add(when, "TCP", "rein", self._station(client), "Trennen", "TCP-Verbindung beendet", 0)
            if not payload:
                return
            expected = self._next_seq.get(key)
            if expected is None:
                self._streams[key] = bytearray()  # mitten im Strom: Rahmen am Segmentanfang annehmen
            elif seq != expected:
                ahead = (seq - expected) & 0xFFFFFFFF
                if ahead > 0x80000000:  # Wiederholung schon gesehener Daten
                    overlap = (expected - seq) & 0xFFFFFFFF
                    if overlap >= len(payload):
                        return
                    payload = payload[overlap:]
                    seq = expected
                else:  # Lücke: neu aufsetzen
                    self._streams[key] = bytearray()
            self._next_seq[key] = (seq + len(payload)) & 0xFFFFFFFF
            buffer = self._streams.setdefault(key, bytearray())
            buffer.extend(payload)
            while len(buffer) >= 4:
                length = struct.unpack(">I", buffer[:4])[0]
                if length > MAX_FRAME:
                    buffer.clear()
                    break
                if len(buffer) < 4 + length:
                    break
                message = bytes(buffer[4:4 + length])
                del buffer[:4 + length]
                self._tcp_message(client, inbound, message, when)
        self._on_change()

    def _tcp_message(self, client: tuple, inbound: bool, message: bytes, when: float) -> None:
        name, text, fields = decode_tcp(message)
        if name == "AuthResponse" and inbound:
            self._callsign_by_addr[client] = fields.get("callsign", "?")
        if name == "ServerInfo" and not inbound and "client_id" in fields:
            callsign = self._callsign_by_addr.get(client)
            if callsign:
                self._callsign_by_id[fields["client_id"]] = callsign
        self.counters["tcp_in" if inbound else "tcp_out"] += 1
        self._add(when, "TCP", "rein" if inbound else "raus", self._station(client), name, text,
                  len(message) + 4, fields)

    # --------------------------------------------------------------- UDP
    def udp_datagram(self, src: tuple, dst: tuple, payload: bytes, when: float) -> None:
        inbound = dst[1] == REFLECTOR_PORT
        client = src if inbound else dst
        if len(payload) < 6:
            return
        msg_type, client_id, seq = struct.unpack(">HHH", payload[:6])
        with self.lock:
            self.counters["udp_in" if inbound else "udp_out"] += 1
            if client_id and client not in self._callsign_by_addr and client_id in self._callsign_by_id:
                self._callsign_by_addr[client] = self._callsign_by_id[client_id]
            station = self._station(client, client_id)
            direction = "rein" if inbound else "raus"
            name = UDP_NAMES.get(msg_type, f"Typ {msg_type}")
            key = (client, direction)
            if msg_type == 101:
                burst = self._bursts.get(key)
                if burst is None or when - burst.last > 1.0:
                    burst = AudioBurst(station, direction, seq, seq, 0, 0, when, when)
                    burst.line = self._add(when, "UDP", direction, station, "Audio", "", 0)
                    self._bursts[key] = burst
                burst.packets += 1
                burst.last_seq = seq
                burst.bytes_total += len(payload)
                burst.last = when
                self._update_burst(burst)
            else:
                if msg_type == 102 and key in self._bursts:
                    self._update_burst(self._bursts.pop(key), done=True)
                self._add(when, "UDP", direction, station, name, f"seq={seq}", len(payload))
        self._on_change()

    @staticmethod
    def _update_burst(burst: AudioBurst, done: bool = False) -> None:
        seconds = max(burst.last - burst.start, 0.001)
        rate = burst.packets / seconds if burst.packets > 1 else 0.0
        avg = burst.bytes_total / burst.packets if burst.packets else 0
        burst.line["text"] = (
            f"{burst.packets} Pakete, seq {burst.first_seq}–{burst.last_seq}, "
            f"Ø {avg:.0f} Byte, {rate:.0f}/s" + ("" if done else " (läuft)")
        )
        burst.line["bytes"] = burst.bytes_total

    def snapshot(self) -> dict:
        with self.lock:
            return {"status": self.status, "counters": dict(self.counters), "lines": [dict(l) for l in self.lines]}


# --------------------------------------------------------- Mitschnitt
def parse_frame(frame: bytes, has_ethernet: bool = True):
    """Ethernet/IP/TCP|UDP zerlegen; Rückgabe (proto, src, dst, seq, flags, payload) oder None."""
    offset = 0
    ethertype = 0x0800
    if has_ethernet:
        if len(frame) < 14:
            return None
        ethertype = struct.unpack(">H", frame[12:14])[0]
        offset = 14
        if ethertype == 0x8100 and len(frame) >= 18:  # VLAN
            ethertype = struct.unpack(">H", frame[16:18])[0]
            offset = 18
    if ethertype == 0x0800:
        if len(frame) < offset + 20:
            return None
        ihl = (frame[offset] & 0x0F) * 4
        total = struct.unpack(">H", frame[offset + 2:offset + 4])[0]
        proto = frame[offset + 9]
        src_ip = socket.inet_ntop(socket.AF_INET, frame[offset + 12:offset + 16])
        dst_ip = socket.inet_ntop(socket.AF_INET, frame[offset + 16:offset + 20])
        end = offset + total if total else len(frame)
        offset += ihl
    elif ethertype == 0x86DD:
        if len(frame) < offset + 40:
            return None
        plen = struct.unpack(">H", frame[offset + 4:offset + 6])[0]
        proto = frame[offset + 6]
        src_ip = socket.inet_ntop(socket.AF_INET6, frame[offset + 8:offset + 24])
        dst_ip = socket.inet_ntop(socket.AF_INET6, frame[offset + 24:offset + 40])
        offset += 40
        end = offset + plen
    else:
        return None
    segment = frame[offset:end]
    if proto == 6 and len(segment) >= 20:
        sport, dport, seq = struct.unpack(">HHI", segment[:8])
        data_off = (segment[12] >> 4) * 4
        flags = segment[13]
        return ("TCP", (src_ip, sport), (dst_ip, dport), seq, flags, segment[data_off:])
    if proto == 17 and len(segment) >= 8:
        sport, dport = struct.unpack(">HH", segment[:4])
        return ("UDP", (src_ip, sport), (dst_ip, dport), 0, 0, segment[8:])
    return None


def capture(monitor: Monitor, stop: threading.Event, port: int = REFLECTOR_PORT) -> None:
    """Liest mit, bis ``stop`` gesetzt ist. Ohne Rechte: Status sagt warum."""
    try:
        sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(ETH_P_ALL))
    except (PermissionError, AttributeError, OSError) as error:
        monitor.status = f"Mitschnitt nicht möglich: {error} (braucht CAP_NET_RAW)"
        monitor._on_change()
        return
    sock.settimeout(0.5)
    monitor.status = f"liest mit auf Port {port}"
    monitor._on_change()
    try:
        while not stop.is_set():
            try:
                frame, address = sock.recvfrom(65535)
            except socket.timeout:
                continue
            ifname, pkttype = address[0], address[2]
            if ifname == "lo" and pkttype == PACKET_OUTGOING:
                continue  # auf lo kommt jedes Paket zweimal
            parsed = parse_frame(frame)
            if parsed is None:
                continue
            proto, src, dst, seq, flags, payload = parsed
            if port not in (src[1], dst[1]):
                continue
            now = time.time()
            if proto == "TCP":
                monitor.tcp_segment(src, dst, seq, payload, now, syn=bool(flags & 0x02), fin=bool(flags & 0x01))
            else:
                monitor.udp_datagram(src, dst, payload, now)
    finally:
        sock.close()
