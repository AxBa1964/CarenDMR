"""Web-Verwaltung von DigiFunk (Qt-frei, Idee 17, 0.2.1.269).

Server, Anmeldung und Sitzungen für DigiFunk Studio (``studio.py``, ``webapp/``). Die frühere
klassische Web-Verwaltung (eigene HTML-Seiten) ist seit 0.2.1.343 ausgebaut – jede andere Adresse
führt ins Studio. Python-Standardbibliothek, kein Zusatzpaket.

Sicherheit (Konzept, Idee 17):
- Vorgabe **aus**; eingeschaltet wird am Gerät (Einstellungen → Web-Verwaltung),
  dort wird auch das Kennwort festgelegt – nie über das Netz.
- Nur aus dem Heimnetz: Anfragen von öffentlichen Adressen werden abgewiesen (403).
- Kennwort nur als PBKDF2-Hash (``config/digifunk_web.local.json``), Sitzung per
  Cookie (HttpOnly, SameSite=Strict), jede Änderung mit CSRF-Token. Kennwort-Prüfung
  und Sitzungen kommen aus der Box-Verwaltung (``box/web/auth.py``, nur benutzt).
- **Keine Zugangsdaten im Browser**: Hotspot-Kennwort, QRZ-Schlüssel o. Ä. werden
  weder gezeigt noch geändert.
- Unverschlüsselt (HTTP) wie die Box-Verwaltung – darum nur im eigenen Heimnetz.

Änderungen laufen über ``WebBridge.call`` im Qt-Thread von DigiFunk (die Oberfläche
holt sie bei jeder Aktualisierung ab) – nie gleichzeitig mit der Bedienung am Gerät.
"""
from __future__ import annotations

import http.cookies
import ipaddress
import logging
import queue
import socket
import threading
import urllib.parse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from carendmr.box.web.auth import AdminAuth, SessionStore

_log = logging.getLogger("carendmr.digifunk")

WEB_FILE = "digifunk_web.local.json"
DEFAULT_PORT = 8090
COOKIE = "digifunk_session"
MAX_BODY_BYTES = 64 * 1024
CALL_TIMEOUT = 5.0
MAX_FAILED_LOGINS = 5            # danach Anmeldung für LOCK_SECONDS gesperrt (gegen Raten)
LOCK_SECONDS = 60.0
STUDIO_PATH = "/studio/"                # Startseite: DigiFunk Studio (0.2.1.343)

class WebAuth(AdminAuth):
    """Kennwort der DigiFunk-Web-Verwaltung (eigene Datei, gleiches Verfahren wie die Box)."""

    def __init__(self, project_root: Path) -> None:
        super().__init__(project_root)
        self._path = Path(project_root) / "config" / WEB_FILE

    def clear(self) -> None:
        self._path.unlink(missing_ok=True)


def home_network(address: str) -> bool:
    """Heimnetz: private, Loopback- oder Link-lokale Adresse (IPv4/IPv6)."""
    try:
        ip = ipaddress.ip_address(str(address).split("%")[0])
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None) is not None:
        ip = ip.ipv4_mapped
    return ip.is_private or ip.is_loopback or ip.is_link_local


@dataclass
class Request:
    method: str
    path: str
    form: dict = field(default_factory=dict)
    cookies: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)     # Kleinbuchstaben (Studio, 0.2.1.337)
    body: bytes = b""
    query: str = ""


@dataclass
class Response:
    body: str | bytes = ""
    status: int = 200
    location: str | None = None
    set_cookie: str | None = None
    clear_cookie: bool = False
    content_type: str = "text/html; charset=utf-8"
    download_name: str | None = None
    headers: dict = field(default_factory=dict)
    # Live-Strom (Server-Sent Events, Studio): schreibt, bis der Browser geht
    stream: Callable[[Callable[[bytes], None]], None] | None = None
    # Datei stückweise senden, mit „Range“ (Aufnahmen im Studio abspielen, 0.2.1.339)
    file: Path | None = None


def byte_range(header: str, size: int) -> tuple[int | None, int]:
    """„bytes=100-199“ → (100, 199); ohne Kopf die ganze Datei; (None, 0) = nicht erfüllbar."""
    import re

    if size <= 0:
        return 0, -1
    match = re.fullmatch(r"\s*bytes=(\d*)-(\d*)\s*", header or "")
    if not header or match is None:
        return 0, size - 1
    first, last = match.groups()
    if not first and not last:
        return 0, size - 1
    if not first:                               # „bytes=-500“: die letzten 500 Byte
        return max(0, size - int(last)), size - 1
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start >= size or start > end:
        return None, 0
    return start, end


class WebBridge:
    """Verbindung zu DigiFunk: Arbeit im Qt-Thread ausführen, Zustand lesen."""

    def __init__(self, *, status: Callable[[], dict], favorites: Callable[[], Any],
                 select_talkgroup: Callable[[int], None], blocklist=None, watchlist=None,
                 settings=None, on_settings: Callable[[], None] | None = None,
                 adif_path: Callable[[], Path | None] | None = None) -> None:
        self.status = status
        self.favorites = favorites
        self.select_talkgroup = select_talkgroup
        self.blocklist = blocklist
        self.watchlist = watchlist
        self.settings = settings
        self.on_settings = on_settings
        self.adif_path = adif_path
        self._jobs: queue.Queue = queue.Queue()

    def call(self, work: Callable[[], Any], timeout: float = CALL_TIMEOUT) -> Any:
        """``work`` im Qt-Thread ausführen und auf das Ergebnis warten (Fehler kommen zurück)."""
        done = threading.Event()
        box: dict = {}
        self._jobs.put((work, done, box))
        if not done.wait(timeout):
            raise RuntimeError("DigiFunk antwortet gerade nicht – bitte noch einmal versuchen.")
        if "error" in box:
            raise box["error"]
        return box.get("result")

    def run_pending(self) -> int:
        """Von der Oberfläche regelmäßig aufgerufen (Qt-Thread)."""
        count = 0
        while True:
            try:
                work, done, box = self._jobs.get_nowait()
            except queue.Empty:
                return count
            try:
                box["result"] = work()
            except Exception as error:
                box["error"] = error
            done.set()
            count += 1


# ---------------------------------------------------------------- App
class DigiFunkWebApp:
    def __init__(self, project_root: Path, bridge: WebBridge, *, auth: WebAuth | None = None,
                 sessions: SessionStore | None = None, clock: Callable[[], float] | None = None) -> None:
        import time

        self._clock = clock or time.monotonic
        self._failed = 0
        self._locked_until = 0.0
        self.project_root = Path(project_root)
        self.bridge = bridge
        self.auth = auth or WebAuth(self.project_root)
        if sessions is None:                 # angemeldet bleiben, auch über einen Neustart (0.2.1.444)
            from carendmr.digifunk.web_sessions import PersistentSessionStore

            sessions = PersistentSessionStore(self.project_root)
        self.sessions = sessions
        # Nur über bestimmte eigene Schnittstellen erreichbar (DigiFunkPortable: WLAN/Hotspot, nie LTE,
        # 0.2.1.440). None = wie bisher über alle (DigiFunk).
        self.local_allowed: Callable[[str], bool] | None = None
        from carendmr.digifunk.studio import StudioApi

        self.studio = StudioApi(self)       # DigiFunk Studio (0.2.1.337), Brücke setzt DigiFunk

    def check_login(self, verify: Callable[[], bool], *, wrong: str = "Kennwort falsch.") -> tuple[bool, str]:
        """Anmeldung prüfen mit Sperre nach ``MAX_FAILED_LOGINS`` Fehlversuchen (Kennwort und Code)."""
        now = self._clock()
        if now < self._locked_until:
            return False, "Zu viele Fehlversuche – bitte eine Minute warten."
        if not verify():
            self._failed += 1
            if self._failed >= MAX_FAILED_LOGINS:
                self._failed = 0
                self._locked_until = now + LOCK_SECONDS
                _log.warning("Web-Verwaltung: %s Fehlversuche – Anmeldung kurz gesperrt", MAX_FAILED_LOGINS)
            return False, wrong
        self._failed = 0
        return True, ""

    def handle(self, request: Request) -> Response:
        """Alles läuft über DigiFunk Studio (0.2.1.343): jede andere Adresse – auch die der früheren
        klassischen Web-Verwaltung (``/``, ``/favoriten`` …) – führt ins Studio."""
        if self.studio.handles(request.path):
            return self.studio.handle(request)
        if request.method not in ("GET", "HEAD"):
            return Response("Nicht gefunden.", status=404, content_type="text/plain; charset=utf-8")
        return Response(location=STUDIO_PATH)


# ---------------------------------------------------------------- Server
class _Handler(BaseHTTPRequestHandler):
    server_version = "DigiFunk"
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        if not home_network(self.client_address[0]):
            self._send(Response("Nur aus dem Heimnetz.", status=403, content_type="text/plain; charset=utf-8"))
            return
        allowed = getattr(self.server.digifunk_app, "local_allowed", None)  # type: ignore[attr-defined]
        if allowed is not None:
            try:
                local = self.connection.getsockname()[0]
                ok = bool(allowed(local))
            except Exception:
                ok = False
            if not ok:
                self._send(Response("Nur über WLAN oder den Hotspot des Geräts.", status=403,
                                    content_type="text/plain; charset=utf-8"))
                return
        parsed = urllib.parse.urlparse(self.path)
        body = b""
        content_type = self.headers.get("Content-Type", "") or ""
        if method == "POST":
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY_BYTES:
                self._send(Response("Zu viele Daten.", status=413, content_type="text/plain; charset=utf-8"))
                return
            body = self.rfile.read(length)
            raw = "" if content_type.startswith("application/json") else body.decode("utf-8", errors="replace")
        else:
            raw = parsed.query
        form = {k: v[-1] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}
        headers = {"content-type": content_type, "x-csrf-token": self.headers.get("X-CSRF-Token", "") or "",
                   "range": self.headers.get("Range", "") or ""}
        cookies = {}
        header = self.headers.get("Cookie")
        if header:
            jar = http.cookies.SimpleCookie()
            try:
                jar.load(header)
                cookies = {key: morsel.value for key, morsel in jar.items()}
            except http.cookies.CookieError:
                cookies = {}
        request = Request(method, parsed.path, form, cookies, headers, body, parsed.query)
        self._send(self.server.digifunk_app.handle(request))  # type: ignore[attr-defined]

    def _send(self, response: Response) -> None:
        if response.stream is not None:
            self._send_stream(response)
            return
        if response.file is not None:
            self._send_file(response)
            return
        body = response.body.encode("utf-8") if isinstance(response.body, str) else response.body
        if response.location is not None:
            self.send_response(303)
            self.send_header("Location", response.location)
            body = b""
        else:
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            if response.download_name:
                self.send_header("Content-Disposition", f'attachment; filename="{response.download_name}"')
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in response.headers.items():
            self.send_header(name, value)
        if response.set_cookie is not None:
            app = getattr(self.server, "digifunk_app", None)
            max_age = getattr(getattr(app, "sessions", None), "cookie_max_age", None)
            age = f"; Max-Age={max_age}" if max_age else ""
            self.send_header("Set-Cookie", f"{COOKIE}={response.set_cookie}; Path=/{age}; HttpOnly; SameSite=Strict")
        elif response.clear_cookie:
            self.send_header("Set-Cookie", f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _send_file(self, response: Response) -> None:
        """Datei in Stücken senden; „Range“ erlaubt Spulen im Browser (Studio-Aufnahmen)."""
        path = Path(response.file)
        try:
            size = path.stat().st_size
            handle = path.open("rb")
        except OSError:
            self._send(Response("Nicht gefunden.", status=404, content_type="text/plain; charset=utf-8"))
            return
        with handle:
            start, end = byte_range(self.headers.get("Range", "") or "", size)
            if start is None:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            partial = (start, end) != (0, size - 1) or bool(self.headers.get("Range"))
            self.send_response(206 if partial and size else 200)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Accept-Ranges", "bytes")
            if partial and size:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            length = max(0, end - start + 1) if size else 0
            self.send_header("Content-Length", str(length))
            if response.download_name:
                self.send_header("Content-Disposition", f'attachment; filename="{response.download_name}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.end_headers()
            handle.seek(start)
            try:
                while length > 0:
                    chunk = handle.read(min(65536, length))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    length -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                self.close_connection = True

    def _send_stream(self, response: Response) -> None:
        """Server-Sent Events (Studio): offen halten, bis der Browser geht oder DigiFunk endet."""
        self.send_response(200)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def write(data: bytes) -> None:
            self.wfile.write(data)
            self.wfile.flush()

        try:
            response.stream(write)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def log_message(self, *args) -> None:
        pass


class WebServer:
    """Startet/stoppt die Web-Verwaltung in einem eigenen Thread."""

    def __init__(self, app: DigiFunkWebApp, *, host: str = "0.0.0.0", port: int = DEFAULT_PORT) -> None:
        self.app = app
        self.host = host
        self.port = int(port)
        self._server: ThreadingHTTPServer | None = None
        self.error = ""

    @property
    def running(self) -> bool:
        return self._server is not None

    def start(self) -> bool:
        if self._server is not None:
            return True
        try:
            server = ThreadingHTTPServer((self.host, self.port), _Handler)
        except OSError as error:
            self.error = str(error)
            _log.warning("Web-Verwaltung startet nicht: %s", error)
            return False
        server.daemon_threads = True
        server.digifunk_app = self.app  # type: ignore[attr-defined]
        self.app.studio.hub.reopen()
        self._server = server
        self.port = server.server_address[1]
        self.error = ""
        threading.Thread(target=server.serve_forever, name="digifunk-web", daemon=True).start()
        _log.info("Web-Verwaltung läuft auf Port %s", self.port)
        return True

    def stop(self) -> None:
        server, self._server = self._server, None
        self.app.studio.hub.close()           # offene Live-Verbindungen beenden
        if server is not None:
            server.shutdown()
            server.server_close()


def addresses(port: int, mdns_name: str = "") -> list[str]:
    """Adressen für die Anzeige am Gerät (Name.local und IPv4 des Heimnetzes).

    ``mdns_name``: der Name, den avahi tatsächlich meldet (z. B. ``digifunk-2.local``
    nach einem Namenskonflikt, 0.2.1.340); leer = Gerätename.
    """
    found = [f"http://{mdns_name or socket.gethostname() + '.local'}:{port}"]
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.168.0.1", 9))        # kein Paket wird gesendet (UDP ohne Daten)
            ip = probe.getsockname()[0]
        finally:
            probe.close()
        if ip and not ip.startswith("127."):
            found.append(f"http://{ip}:{port}")
    except OSError:
        pass
    return found
