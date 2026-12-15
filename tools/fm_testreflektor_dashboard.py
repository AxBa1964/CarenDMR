"""Dashboard für den eigenen Test-SvxReflector (docs/kern/FM_TESTREFLEKTOR.md).

Zeigt im Browser, was im Testreflektor passiert: verbundene Stationen mit
Talkgroup, Software und Protokoll, wer gerade spricht (Eingang) und wer das
hört (Ausgang), eine Last-Heard-Liste, die letzten Meldungen aus dem Log und –
mit ``CAP_NET_RAW`` – was über die Leitung geht (``fm_testreflektor_mitschnitt``).

Datenquellen nur lokal: die Status-Schnittstelle des svxreflector
(``http://127.0.0.1:8095/status``, JSON) und – falls lesbar – sein Log
``/var/log/svxreflector``. Nur lesen, nichts am Reflektor ändern.
Nur Python-Standardbibliothek; läuft mit dem System-Python des Pi.

    cd ~/CarenDMR
    python3 tools/fm_testreflektor_dashboard.py          # http://digifunk.local:8096
"""
from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
import time
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.fm_testreflektor_mitschnitt import Monitor, capture  # noqa: E402

DEFAULT_PORT = 8096  # 8080/8090 gehören DigiFunk, 8095 ist der Reflektor-Status
STATUS_URL = "http://127.0.0.1:8095/status"
LOG_FILE = "/var/log/svxreflector"
POLL_SECONDS = 1.0
MAX_HEARD = 100
MAX_EVENTS = 200
MAX_LOG_LINES = 100


def _now() -> float:
    return time.time()


@dataclass
class Heard:
    callsign: str
    talkgroup: int
    start: float
    end: float | None = None
    listeners: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        end = self.end
        return {
            "callsign": self.callsign,
            "talkgroup": self.talkgroup,
            "start": self.start,
            "end": end,
            "seconds": round((end or _now()) - self.start, 1),
            "listeners": self.listeners,
            "active": end is None,
        }


def listeners_for(nodes: dict, talker: str, talkgroup: int) -> list[str]:
    """Stationen, die den Sprecher hören: gleiche TG oder TG mitgehört."""
    result = []
    for callsign, node in nodes.items():
        if callsign == talker:
            continue
        if node.get("tg") == talkgroup or talkgroup in (node.get("monitoredTGs") or []):
            result.append(callsign)
    return sorted(result)


def node_summary(callsign: str, node: dict) -> dict:
    proto = node.get("protoVer") or {}
    software = " ".join(str(node.get(key, "")).strip() for key in ("sw", "swVer")).strip()
    return {
        "callsign": callsign,
        "tg": node.get("tg", 0),
        "monitoredTGs": list(node.get("monitoredTGs") or []),
        "isTalker": bool(node.get("isTalker")),
        "software": software or "–",
        "role": str(node.get("Funktion", "")),
        "protocol": f"{proto.get('majorVer', '?')}.{proto.get('minorVer', '?')}",
        "info": {
            key: value for key, value in node.items()
            if key not in {"tg", "monitoredTGs", "isTalker", "protoVer", "restrictedTG", "qth"}
        },
    }


class DashboardState:
    """Wertet aufeinanderfolgende /status-Antworten aus (ohne Netzwerk testbar)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.nodes: dict[str, dict] = {}
        self.heard: deque[Heard] = deque(maxlen=MAX_HEARD)
        self.events: deque[dict] = deque(maxlen=MAX_EVENTS)
        self.log_lines: deque[str] = deque(maxlen=MAX_LOG_LINES)
        self.reflector_ok = False
        self.reflector_error = ""
        self.updated = 0.0
        self._active: dict[str, Heard] = {}
        self._first = True

    def _event(self, text: str, when: float) -> None:
        self.events.appendleft({"time": when, "text": text})

    def update(self, status: dict, when: float | None = None) -> bool:
        """Neuer Status; Rückgabe True, wenn sich etwas geändert hat."""
        when = _now() if when is None else when
        nodes = status.get("nodes") or {}
        changed = False
        with self.lock:
            old = self.nodes
            if not self.reflector_ok:
                self.reflector_ok, self.reflector_error, changed = True, "", True
            if not self._first:
                for callsign in sorted(set(nodes) - set(old)):
                    tg = nodes[callsign].get("tg", 0)
                    self._event(f"{callsign} verbunden (TG {tg})", when)
                for callsign in sorted(set(old) - set(nodes)):
                    self._event(f"{callsign} getrennt", when)
                for callsign in sorted(set(nodes) & set(old)):
                    before, after = old[callsign].get("tg", 0), nodes[callsign].get("tg", 0)
                    if before != after:
                        self._event(f"{callsign} wechselt TG {before} → {after}", when)
            for callsign, node in nodes.items():
                if node.get("isTalker") and callsign not in self._active:
                    tg = int(node.get("tg", 0))
                    entry = Heard(callsign, tg, when, listeners=listeners_for(nodes, callsign, tg))
                    self._active[callsign] = entry
                    self.heard.appendleft(entry)
                    self._event(f"{callsign} spricht auf TG {tg}", when)
                    changed = True
                elif node.get("isTalker"):
                    entry = self._active[callsign]
                    entry.listeners = listeners_for(nodes, callsign, entry.talkgroup)
            for callsign in list(self._active):
                if not (nodes.get(callsign) or {}).get("isTalker"):
                    entry = self._active.pop(callsign)
                    entry.end = when
                    self._event(f"{callsign} fertig nach {entry.end - entry.start:.1f} s".replace(".", ","), when)
                    changed = True
            if nodes != old:
                changed = True
            self.nodes = nodes
            self.updated = when
            self._first = False
        return changed

    def failed(self, error: str) -> bool:
        with self.lock:
            changed = self.reflector_ok or self.reflector_error != error
            if self.reflector_ok:
                self._event(f"Reflektor nicht erreichbar: {error}", _now())
            self.reflector_ok, self.reflector_error = False, error
            return changed

    def add_log_line(self, line: str) -> None:
        with self.lock:
            self.log_lines.appendleft(line.rstrip())

    def snapshot(self) -> dict:
        with self.lock:
            talkers = [entry.as_dict() for entry in self._active.values()]
            return {
                "updated": self.updated,
                "reflector_ok": self.reflector_ok,
                "reflector_error": self.reflector_error,
                "nodes": [node_summary(c, n) for c, n in sorted(self.nodes.items())],
                "talkers": talkers,
                "heard": [entry.as_dict() for entry in self.heard],
                "events": list(self.events),
                "log": list(self.log_lines),
            }


class Broadcaster:
    """Server-Sent Events: jede Änderung geht sofort an alle offenen Browser."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queues: list[queue.Queue] = []

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=10)
        with self._lock:
            self._queues.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._queues:
                self._queues.remove(q)

    def publish(self) -> None:
        with self._lock:
            for q in self._queues:
                try:
                    q.put_nowait(True)
                except queue.Full:
                    pass


def poll_status(state: DashboardState, hub: Broadcaster, url: str, stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            with urllib.request.urlopen(url, timeout=2.0) as response:
                status = json.loads(response.read().decode("utf-8"))
            changed = state.update(status)
        except (OSError, ValueError) as error:
            changed = state.failed(str(error))
        if changed:
            hub.publish()
        stop.wait(POLL_SECONDS)


def follow_log(state: DashboardState, hub: Broadcaster, path: Path, stop: threading.Event) -> None:
    """Liest das Reflektor-Log mit (wie tail -F); fehlt es, wird es übersprungen."""
    handle = None
    inode = None
    while not stop.is_set():
        try:
            if handle is None:
                handle = path.open("r", encoding="utf-8", errors="replace")
                inode = path.stat().st_ino
                lines = handle.readlines()[-MAX_LOG_LINES:]
                for line in lines:
                    state.add_log_line(line)
                if lines:
                    hub.publish()
            line = handle.readline()
            if line:
                state.add_log_line(line)
                hub.publish()
                continue
            if path.stat().st_ino != inode:  # logrotate
                handle.close()
                handle = None
        except OSError:
            if handle is not None:
                handle.close()
            handle = None
            stop.wait(10.0)
        stop.wait(0.5)


PAGE = Path(__file__).with_name("fm_testreflektor_dashboard.html")


def make_handler(state: DashboardState, hub: Broadcaster, monitor: Monitor | None = None):
    def full_snapshot() -> dict:
        data = state.snapshot()
        data["wire"] = monitor.snapshot() if monitor else {"status": "aus", "counters": {}, "lines": [], "passes": []}
        return data

    class Handler(BaseHTTPRequestHandler):
        server_version = "CarenFM-Testdashboard"

        def log_message(self, format, *args):  # noqa: A002 - ruhig bleiben
            pass

        def _send(self, code: int, content_type: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if self.path in ("/", "/index.html"):
                self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
            elif self.path == "/api/state":
                body = json.dumps(full_snapshot(), ensure_ascii=False).encode("utf-8")
                self._send(200, "application/json; charset=utf-8", body)
            elif self.path == "/api/durchgaenge.csv":
                text = monitor.passes_csv() if monitor else "keine Daten\n"
                self._send(200, "text/csv; charset=utf-8", ("\ufeff" + text).encode("utf-8"))
            elif self.path == "/events":
                self._events()
            else:
                self._send(404, "text/plain; charset=utf-8", b"Nicht gefunden")

        def _events(self) -> None:
            q = hub.subscribe()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    data = json.dumps(full_snapshot(), ensure_ascii=False)
                    self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    try:
                        q.get(timeout=5.0)  # spätestens alle 5 s (Dauer der Durchgänge)
                        time.sleep(0.25)  # Sprache: 50 Pakete/s – höchstens 4 Updates/s
                        while True:
                            q.get_nowait()
                    except queue.Empty:
                        pass
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                hub.unsubscribe(q)

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dashboard für den eigenen Test-SvxReflector.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Port (Vorgabe {DEFAULT_PORT})")
    parser.add_argument("--status-url", default=STATUS_URL, help=f"Status-Schnittstelle (Vorgabe {STATUS_URL})")
    parser.add_argument("--log", default=LOG_FILE, help=f"Reflektor-Log (Vorgabe {LOG_FILE})")
    parser.add_argument("--ohne-mitschnitt", action="store_true", help="Leitung nicht mitlesen")
    args = parser.parse_args(argv)
    if args.port in (8080, 8090, 8095) or not 1024 <= args.port <= 65535:
        print("Port 8080/8090 gehören DigiFunk, 8095 dem Reflektor; Port 1024–65535 wählen.")
        return 2

    state, hub, stop = DashboardState(), Broadcaster(), threading.Event()
    for target, extra in ((poll_status, args.status_url), (follow_log, Path(args.log))):
        threading.Thread(target=target, args=(state, hub, extra, stop), daemon=True).start()
    monitor = Monitor(hub.publish)
    if not args.ohne_mitschnitt:
        threading.Thread(target=capture, args=(monitor, stop), daemon=True).start()
    server = ThreadingHTTPServer(("", args.port), make_handler(state, hub, monitor))
    server.daemon_threads = True
    print(f"Dashboard: http://0.0.0.0:{args.port}/  (Status {args.status_url}, Log {args.log})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
