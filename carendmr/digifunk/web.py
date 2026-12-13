"""Web-Verwaltung von DigiFunk (Qt-frei, Idee 17, 0.2.1.269).

Kleine Verwaltung im Browser (Handy, PC) für das, was am 7-Zoll-Gerät mühsam ist:
Favoriten, Sperr- und Beobachtungsliste, einige Schalter, Logbuch herunterladen,
TG wählen. Python-Standardbibliothek, kein Zusatzpaket.

Sicherheit (Konzept, Idee 17):
- Vorgabe **aus**; eingeschaltet wird am Gerät (Einstellungen → Web-Verwaltung),
  dort wird auch das Kennwort festgelegt – nie über das Netz.
- Nur aus dem Heimnetz: Anfragen von öffentlichen Adressen werden abgewiesen (403).
- Kennwort nur als PBKDF2-Hash (``config/digifunk_web.local.json``), Sitzung per
  Cookie (HttpOnly, SameSite=Strict), jedes Formular mit CSRF-Token. Kennwort-Prüfung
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
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from carendmr.box.web.auth import AdminAuth, SessionStore
from carendmr.box.web.pages import _STYLE, _field, error_box, ok_box

_log = logging.getLogger("carendmr.digifunk")

WEB_FILE = "digifunk_web.local.json"
DEFAULT_PORT = 8090
COOKIE = "digifunk_session"
MAX_BODY_BYTES = 64 * 1024
CALL_TIMEOUT = 5.0
MAX_FAILED_LOGINS = 5            # danach Anmeldung für LOCK_SECONDS gesperrt (gegen Raten)
LOCK_SECONDS = 60.0
SWITCHES = (                                  # (Einstellung, Beschriftung) – nur harmlose Schalter
    ("watch_enabled", "Beobachtete Rufzeichen melden"),
    ("clips_enabled", "Mitschnitte je Durchgang"),
    ("tx_noise", "Sende-Rauschfilter"),
    ("activity_always", "Aktivität immer mitschreiben (Wasserfall)"),
    ("night_enabled", "Nachtbetrieb"),
)


def _masked_field(name: str, label: str, *, kind: str, hint: str = "") -> str:
    """Eingabefeld mit fester Form (0.2.1.271), ohne JavaScript.

    ``callsign``: wird beim Tippen groß angezeigt (CSS), das Handy schlägt Großbuchstaben
    vor, gespeichert wird groß. ``talkgroup``: Handy zeigt das Ziffernfeld, der Browser
    lässt nur Ziffern absenden.
    """
    if kind == "callsign":
        attrs = ('maxlength="10" pattern="[A-Za-z0-9\\/\\-]{3,10}" autocapitalize="characters" '
                 'autocomplete="off" autocorrect="off" spellcheck="false" '
                 'style="text-transform: uppercase" '
                 'title="Rufzeichen (z. B. DO4ADK) oder DMR-ID, nur Buchstaben und Ziffern"')
    elif kind == "talkgroup":
        attrs = 'maxlength="7" pattern="[0-9]{1,7}" inputmode="numeric" title="Nur Ziffern, z. B. 262"'
    else:
        raise ValueError(kind)
    hint_html = f' <span class="hint">{escape(hint)}</span>' if hint else ""
    return (f'<label for="{escape(name)}">{escape(label)}{hint_html}</label>\n'
            f'<input type="text" id="{escape(name)}" name="{escape(name)}" value="" required {attrs}>')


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


# ---------------------------------------------------------------- HTML
def page(title: str, body: str, *, nav: bool = True) -> str:
    navigation = ('<nav aria-label="Hauptmenü"><a href="/">Übersicht</a><a href="/favoriten">Favoriten</a>'
                  '<a href="/listen">Sperren und Beobachten</a><a href="/einstellungen">Einstellungen</a>'
                  '<a href="/logbuch">Logbuch</a><a href="/abmelden">Abmelden</a></nav>' if nav else "")
    return ("<!doctype html>\n<html lang=\"de\">\n<head>\n<meta charset=\"utf-8\">\n"
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{escape(title)} – DigiFunk</title>\n<style>{_STYLE}</style>\n</head>\n<body>\n"
            '<header class="topbar"><span class="brand">DigiFunk</span></header>\n'
            f"{navigation}\n<main>\n<h1>{escape(title)}</h1>\n{body}\n</main>\n</body>\n</html>\n")


def _form(action: str, csrf: str, inner: str, button: str) -> str:
    return (f'<form method="post" action="{escape(action)}">\n'
            f'<input type="hidden" name="csrf" value="{escape(csrf)}">\n{inner}\n'
            f'<button type="submit">{escape(button)}</button>\n</form>')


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
        self.sessions = sessions or SessionStore()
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
        if self.studio.handles(request.path):
            return self.studio.handle(request)
        token = request.cookies.get(COOKIE)
        path = request.path.rstrip("/") or "/"
        if not self.auth.is_configured():
            return Response(page("Nicht eingerichtet", "<p>Die Web-Verwaltung hat noch kein Kennwort. "
                                 "Bitte am Gerät unter Einstellungen → Web-Verwaltung festlegen.</p>",
                                 nav=False), status=503)
        if path == "/anmelden":
            return self._login(request)
        if not self.sessions.is_valid(token):
            return Response(self._login_page())
        if request.method == "POST" and not self.sessions.check_csrf(token, request.form.get("csrf")):
            return Response(page("Abgelehnt", error_box("Formular abgelaufen – Seite neu laden."), nav=True),
                            status=403)
        csrf = self.sessions.csrf_token(token) or ""
        routes = {"/": self._overview, "/favoriten": self._favorites, "/listen": self._lists,
                  "/einstellungen": self._settings, "/logbuch": self._logbook}
        if path == "/abmelden":
            self.sessions.destroy(token)
            return Response(location="/", clear_cookie=True)
        handler = routes.get(path)
        if handler is None:
            return Response(page("Nicht gefunden", "<p>Diese Seite gibt es nicht.</p>"), status=404)
        try:
            return handler(request, csrf)
        except Exception as error:                  # Klartext statt Absturz
            _log.warning("Web-Verwaltung %s: %s", path, error)
            return Response(page("Fehler", error_box(str(error) or error.__class__.__name__)), status=500)

    # ------------------------------------------------------------ Anmeldung
    @staticmethod
    def _login_page(error: str = "") -> str:
        body = (error_box(error) + "<p>Bitte mit dem Kennwort der Web-Verwaltung anmelden "
                "(festgelegt am Gerät).</p>\n<form method=\"post\" action=\"/anmelden\">\n"
                + _field("password", "Kennwort", kind="password", required=True)
                + '\n<button type="submit">Anmelden</button>\n</form>')
        return page("Anmelden", body, nav=False)

    def _login(self, request: Request) -> Response:
        if request.method != "POST":
            return Response(self._login_page())
        ok, error = self.check_login(lambda: self.auth.verify(request.form.get("password", "")))
        if not ok:
            return Response(self._login_page(error), status=429 if "warten" in error else 403)
        return Response(location="/", set_cookie=self.sessions.create())

    # ------------------------------------------------------------ Seiten
    def _overview(self, request: Request, csrf: str) -> Response:
        message = error = ""
        if request.method == "POST":
            text = request.form.get("talkgroup", "").strip()
            if not text.isdigit() or int(text) <= 0:
                error = "Bitte eine TG-Nummer eingeben."
            else:
                self.bridge.call(lambda: self.bridge.select_talkgroup(int(text)))
                message = f"TG {text} gewählt."
        status = self.bridge.call(self.bridge.status)
        items = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k, v in status.items())
        body = (error_box(error) + ok_box(message)
                + '<p><a href="/studio/">Zu DigiFunk Studio – die neue Oberfläche</a></p>\n'
                + f"<dl>{items}</dl>\n<h2>TG wählen</h2>\n"
                + _form("/", csrf, _masked_field("talkgroup", "TG-Nummer", kind="talkgroup"),
                        "Wählen"))
        return Response(page("Übersicht", body))

    def _favorites(self, request: Request, csrf: str) -> Response:
        editor_source = self.bridge.favorites
        message = error = ""
        if request.method == "POST":
            action = request.form.get("action", "")
            try:
                if action == "add":
                    text = request.form.get("talkgroup", "").strip()
                    if not text.isdigit():
                        raise ValueError("Bitte eine TG-Nummer eingeben.")
                    channel = self.bridge.call(lambda: editor_source().add(int(text)))
                    message = f"{channel.label()} hinzugefügt."
                elif action == "remove":
                    index = int(request.form.get("index", "-1"))
                    self.bridge.call(lambda: editor_source().remove(index))
                    message = "Favorit gelöscht."
            except (ValueError, RuntimeError) as exc:
                error = str(exc)
        channels = self.bridge.call(lambda: editor_source().favorites())
        rows = []
        for index, channel in enumerate(channels):
            kind = "privat" if channel.call_type == "private" else "Gruppe"
            rows.append(f"<li>{escape(channel.label())} · TS{channel.timeslot} · {kind} "
                        + _form("/favoriten", csrf, '<input type="hidden" name="action" value="remove">'
                                f'<input type="hidden" name="index" value="{index}">', "Löschen") + "</li>")
        body = (error_box(error) + ok_box(message) + "<ul>\n" + "\n".join(rows) + "\n</ul>\n"
                + "<h2>Neuer Favorit</h2>\n"
                + _form("/favoriten", csrf, '<input type="hidden" name="action" value="add">'
                        + _masked_field("talkgroup", "TG-Nummer", kind="talkgroup",
                                        hint="9990 wird automatisch Privatruf"), "Hinzufügen")
                + "<p class=\"hint\">Sortieren und FAV 1–4 am Gerät (Favoriten).</p>")
        return Response(page("Favoriten", body))

    def _lists(self, request: Request, csrf: str) -> Response:
        message = error = ""
        lists = {"sperre": (self.bridge.blocklist, "Sperrliste"),
                 "beobachten": (self.bridge.watchlist, "Beobachtungsliste")}
        if request.method == "POST":
            target, _label = lists.get(request.form.get("list", ""), (None, ""))
            try:
                if target is None:
                    raise ValueError("Unbekannte Liste.")
                if request.form.get("action") == "add":
                    entry = self.bridge.call(lambda: target.add_text(request.form.get("station", "")))
                    message = f"{entry.label()} eingetragen."
                else:
                    index = int(request.form.get("index", "-1"))
                    entry = self.bridge.call(lambda: target.remove(index))
                    message = f"{entry.label()} entfernt."
            except (ValueError, RuntimeError) as exc:
                error = str(exc)
        parts = [error_box(error), ok_box(message)]
        for key, (target, label) in lists.items():
            if target is None:
                continue
            entries = [e.label() for e in target.entries()]
            parts.append(f"<h2>{escape(label)}</h2>")
            rows = [f"<li>{escape(text)} " + _form(
                "/listen", csrf, f'<input type="hidden" name="list" value="{key}">'
                '<input type="hidden" name="action" value="remove">'
                f'<input type="hidden" name="index" value="{index}">', "Entfernen") + "</li>"
                for index, text in enumerate(entries)]
            parts.append("<ul>\n" + "\n".join(rows) + "\n</ul>" if rows else "<p>Leer.</p>")
            parts.append(_form("/listen", csrf, f'<input type="hidden" name="list" value="{key}">'
                               '<input type="hidden" name="action" value="add">'
                               + _masked_field(f"station_{key}", "Rufzeichen oder DMR-ID", kind="callsign")
                               .replace(f'name="station_{key}"', 'name="station"'), "Eintragen"))
        parts.append('<p class="hint">Sperrliste: nur an diesem Gerät stumm. Beobachten: Meldung, '
                     "sobald die Station irgendwo bei BrandMeister spricht.</p>")
        return Response(page("Sperren und Beobachten", "\n".join(p for p in parts if p)))

    def _settings(self, request: Request, csrf: str) -> Response:
        store = self.bridge.settings
        message = ""
        if request.method == "POST" and store is not None:
            changes = {name: request.form.get(name) == "1" for name, _label in SWITCHES}

            def apply() -> None:
                store.update(**changes)
                if self.bridge.on_settings is not None:
                    self.bridge.on_settings()

            self.bridge.call(apply)
            message = "Gespeichert."
        current = store.settings if store is not None else None
        boxes = []
        for name, label in SWITCHES:
            checked = " checked" if current is not None and getattr(current, name, False) else ""
            boxes.append(f'<label><input type="checkbox" name="{name}" value="1"{checked}> {escape(label)}</label>')
        body = (ok_box(message) + _form("/einstellungen", csrf, "\n".join(boxes), "Speichern")
                + '<p class="hint">Station, Kennwörter und Schlüssel nur am Gerät.</p>')
        return Response(page("Einstellungen", body))

    def _logbook(self, request: Request, csrf: str) -> Response:
        path = self.bridge.adif_path() if self.bridge.adif_path is not None else None
        if request.form.get("download") == "1":
            if path is None or not Path(path).is_file():
                return Response(page("Logbuch", error_box("Noch kein QSO geloggt.")), status=404)
            return Response(Path(path).read_bytes(), content_type="text/plain; charset=utf-8",
                            download_name=Path(path).name)
        exists = path is not None and Path(path).is_file()
        body = ('<p><a href="/logbuch?download=1">ADIF-Datei herunterladen</a></p>' if exists
                else "<p>Noch kein QSO geloggt.</p>")
        return Response(page("Logbuch", body))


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
            self.send_header("Set-Cookie", f"{COOKIE}={response.set_cookie}; Path=/; HttpOnly; SameSite=Strict")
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
