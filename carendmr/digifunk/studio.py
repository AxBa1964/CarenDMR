"""DigiFunk Studio – Schnittstelle der Web-App (Qt-frei, Stufe 1 0.2.1.337, Stufe 2 0.2.1.338, Stufe 3 0.2.1.339).

Konzept: ``docs/digifunk/software/DIGIFUNK_WEBAPP_KONZEPT.md``. Läuft im Server der Web-Verwaltung
(``web.py``) und nutzt dessen Anmeldung, Sitzungen und Heimnetz-Sperre.

- ``/studio/…``: die Oberfläche (HTML/CSS/JS aus ``carendmr/digifunk/webapp``), ohne
  Build-Kette und ohne Internet; enthält keine Daten, darum ohne Anmeldung abrufbar.
- ``/api/v1/…``: JSON. Ändernde Aufrufe nur als POST mit ``Content-Type: application/json``
  und dem Sitzungs-Schlüssel im Kopf ``X-CSRF-Token`` (zusätzlich zum SameSite-Cookie).
- ``/api/v1/events``: Live-Zustand per Server-Sent Events (Standardbibliothek genügt).
- **Koppeln:** Das Gerät zeigt einen QR-Code mit einem sechsstelligen Einmal-Code (2 min
  gültig). Wer ihn scannt oder eintippt, ist angemeldet – ohne Kennwort. Fehlversuche
  zählen wie falsche Kennwörter (Sperre nach fünf).
- **Nie Senden:** Es gibt keinen Aufruf für PTT (Entscheidung Axel 12.12.2026).
- Kennwörter und Schlüssel kommen nie in den Browser.

Alles, was DigiFunk ändert, läuft über ``WebBridge.call`` im Qt-Thread. Stufe 2 (Pflege:
Leute, Stationen, WLAN, Tasten, Sicherung, Verlauf/Rückgängig) steht in ``studio_care``,
Stufe 3 (Logbuch, Statistik, Karte, Aufnahmen, Abgleich mit dem Desktop) in ``studio_desk``.

Karte: Die Kartenkacheln lädt der Browser direkt von OpenStreetMap (``OSM_TILES``, Freigabe
Axel 12.12.2026); DigiFunk selbst fragt dort nichts ab.
"""
from __future__ import annotations

import json
import logging
import mimetypes
import secrets
import threading
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

_log = logging.getLogger("carendmr.digifunk")

WEBAPP_DIR = Path(__file__).resolve().parent / "webapp"
ICONS_DIR = Path(__file__).resolve().parent / "icons"
API = "/api/v1"
PAIR_SECONDS = 120.0
PAIR_DIGITS = 6
EVENT_WAIT_SECONDS = 15.0          # spätestens dann ein Lebenszeichen an den Browser
MAX_EVENT_CLIENTS = 8
CSRF_HEADER = "x-csrf-token"
OSM_TILES = "https://tile.openstreetmap.org"
CSP = ("default-src 'self'; img-src 'self' data: " + OSM_TILES + "; style-src 'self'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
STATIC_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
                ".json": "application/json", ".png": "image/png", ".woff2": "font/woff2",
                ".webmanifest": "application/manifest+json"}
FAVORITE_ACTIONS = ("add", "remove", "order", "timeslot", "call_type", "hotlist", "clear_hotlist", "rename")

# Ein Studio für mehrere Geräte (0.2.1.440, Axel 26.12.2026): Jedes Gerät liefert das Studio selbst aus
# und meldet, welche Bereiche es hat. Ohne Angabe gilt DigiFunk mit allen Bereichen (wie bisher).
DIGIFUNK_FEATURES = ("cockpit", "gruppen", "logbuch", "runden", "funkfreunde", "ausguck", "aufnahmen",
                     "aktivitaet", "einstellungen", "tasten", "einrichtung", "sicherung", "pc", "verlauf",
                     "spektrum", "netze", "qso", "stationen", "beobachten")
DIGIFUNK_DEVICE = {"kind": "digifunk", "name": "DigiFunk", "features": list(DIGIFUNK_FEATURES),
                   "pair_hint": "Einstellungen → Einrichtung → „Handy oder PC koppeln“"}


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400, **extra) -> None:
        super().__init__(message)
        self.status = status
        self.extra = extra            # z. B. {"confirm": True}: Browser fragt nach


# ---------------------------------------------------------------- Koppeln
class PairingCodes:
    """Sechsstellige Einmal-Codes für die Anmeldung per QR-Code."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic, seconds: float = PAIR_SECONDS) -> None:
        self._clock = clock
        self._seconds = seconds
        self._lock = threading.Lock()
        self._codes: dict[str, float] = {}

    def create(self) -> str:
        with self._lock:
            self._expire()
            code = "".join(secrets.choice("0123456789") for _ in range(PAIR_DIGITS))
            self._codes[code] = self._clock() + self._seconds
            return code

    def remaining(self, code: str) -> float:
        with self._lock:
            return max(0.0, self._codes.get(code, 0.0) - self._clock())

    def consume(self, code: str) -> bool:
        code = "".join(ch for ch in str(code or "") if ch.isdigit())
        with self._lock:
            self._expire()
            return self._codes.pop(code, None) is not None if code else False

    def _expire(self) -> None:
        now = self._clock()
        for code in [c for c, until in self._codes.items() if until <= now]:
            del self._codes[code]


def pair_url(base: str, code: str) -> str:
    """Adresse im QR-Code: ``http://…:8090/studio/#pair=123456``."""
    return f"{base.rstrip('/')}/studio/#pair={code}"


def qr_matrix(text: str) -> list[list[bool]] | None:
    """QR-Code als Punktraster (mit Ruhezone) oder None, wenn ``segno`` fehlt."""
    try:
        import segno
    except ImportError:
        return None
    code = segno.make(text, error="m", micro=False)
    return [[bool(cell) for cell in row] for row in code.matrix_iter(scale=1, border=4)]


# ---------------------------------------------------------------- Live-Zustand
class StudioHub:
    """Letzter Zustand von DigiFunk (vom Qt-Thread veröffentlicht) für alle Browser."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._snapshot: dict = {}
        self._seq = 0
        self._closed = False
        self.clients = 0

    def publish(self, snapshot: dict) -> bool:
        """Neuen Zustand setzen; True = hat sich geändert."""
        with self._cond:
            if snapshot == self._snapshot:
                return False
            self._snapshot = snapshot
            self._seq += 1
            self._cond.notify_all()
            return True

    def latest(self) -> tuple[int, dict]:
        with self._cond:
            return self._seq, self._snapshot

    def wait(self, seq: int, timeout: float) -> tuple[int, dict] | None:
        """Auf einen neueren Zustand warten; None = Zeit um (Lebenszeichen senden)."""
        with self._cond:
            if not self._closed and self._seq == seq:
                self._cond.wait(timeout)
            if self._closed:
                raise ConnectionAbortedError("Studio beendet")
            if self._seq == seq:
                return None
            return self._seq, self._snapshot

    def close(self) -> None:
        with self._cond:
            self._closed = True
            self._cond.notify_all()

    def reopen(self) -> None:
        with self._cond:
            self._closed = False


# ---------------------------------------------------------------- Verbindung zu DigiFunk
@dataclass
class StudioBridge:
    """Was das Studio von DigiFunk braucht; ``call`` führt im Qt-Thread aus."""

    call: Callable[[Callable[[], Any]], Any]
    settings: Any                                           # SettingsStore
    apply_settings: Callable[[dict], None]                  # Nachziehen nach Änderung (Qt-Thread)
    favorites: Callable[[str], Any]                         # Netz → FavoritesEditor (Qt-Thread)
    networks: Callable[[], tuple]
    select: Callable[[str, int], None]                      # Netz, Favorit (Qt-Thread)
    tune: Callable[[int], None]                             # TG im aktuellen Netz (Qt-Thread)
    use_network: Callable[[str], None]                      # (Qt-Thread)
    set_volume: Callable[[int], int] | None = None
    set_muted: Callable[[bool], None] | None = None
    tg_search: Callable[[str], list] | None = None
    version: str = ""
    care: Any = None                                        # Stufe 2: ``studio_care.CareBridge``
    desk: Any = None                                        # Stufe 3: ``studio_desk.DeskBridge``
    more: Any = None                                        # Runden, Aktivität, QSO: ``studio_more.MoreBridge``
    # Andere Geräte (0.2.1.440, DigiFunkPortable): Beschreibung (Art, Name, Bereiche), eigene
    # Einstellungen statt des DigiFunk-Katalogs und Geräteseiten (Zeilen und Knöpfe wie am Gerät).
    device: dict | None = None
    settings_api: Any = None                                # describe(lang) / change(key, value) → Text
    device_api: Any = None                                  # cards() / action(name) → Text
    keys_api: Any = None                                    # describe() / assign(button, value) / reset() (0.2.1.441)


def device_info(bridge: StudioBridge | None) -> dict:
    """Was der Browser über das Gerät wissen darf (ohne Anmeldung: keine Daten, nur Art und Bereiche)."""
    device = dict(DIGIFUNK_DEVICE)
    if bridge is not None and bridge.device:
        device.update(bridge.device)
    device["features"] = list(device.get("features") or ())
    return device


def channel_dict(channel) -> dict | None:
    if channel is None:
        return None
    return {"talkgroup": int(channel.talkgroup), "name": channel.name, "timeslot": int(channel.timeslot),
            "call_type": channel.call_type, "room": channel.room, "room_name": channel.room_name,
            "label": channel.label()}


def heard_dict(heard) -> dict | None:
    if heard is None:
        return None
    return {"callsign": heard.callsign, "source_id": int(getattr(heard, "source_id", 0) or 0), "name": heard.name, "city": heard.city, "country": heard.country,
            "talkgroup": int(heard.talkgroup or 0), "seconds": round(float(heard.seconds or 0), 1),
            "duration": None if heard.duration is None else round(float(heard.duration), 1),
            "room": heard.room}


# ---------------------------------------------------------------- Schnittstelle
class StudioApi:
    def __init__(self, app, bridge: StudioBridge | None = None, *, hub: StudioHub | None = None,
                 pairing: PairingCodes | None = None, webapp_dir: Path = WEBAPP_DIR) -> None:
        self.app = app                       # DigiFunkWebApp: auth, sessions, Sperre
        self.bridge = bridge
        self.hub = hub or StudioHub()
        self.pairing = pairing or PairingCodes()
        self.webapp_dir = Path(webapp_dir)
        from carendmr.digifunk.studio_care import StudioCare
        from carendmr.digifunk.studio_desk import StudioDesk
        from carendmr.digifunk.studio_more import StudioMore

        self.care = StudioCare(self)
        self.desk = StudioDesk(self)
        self.more = StudioMore(self)

    # ------------------------------------------------------------ Verteilen
    def handles(self, path: str) -> bool:
        return path == "/studio" or path.startswith("/studio/") or path.startswith("/api/")

    def handle(self, request):
        from carendmr.digifunk.web import Response

        path = request.path
        if path == "/studio":
            return Response(location="/studio/")
        if path.startswith("/studio/"):
            return self._static(path[len("/studio/"):])
        try:
            return self._api(request, path[len(API):] if path.startswith(API + "/") else None)
        except ApiError as error:
            return self.json({"error": str(error), **error.extra}, status=error.status)
        except Exception as error:                       # Klartext statt Absturz
            _log.warning("Studio %s: %s", path, error)
            return self.json({"error": str(error) or error.__class__.__name__}, status=500)

    @staticmethod
    def json(data, *, status: int = 200, set_cookie: str | None = None, clear_cookie: bool = False):
        from carendmr.digifunk.web import Response

        return Response(json.dumps(data, ensure_ascii=False), status=status, set_cookie=set_cookie,
                        clear_cookie=clear_cookie, content_type="application/json; charset=utf-8",
                        headers={"Content-Security-Policy": CSP})

    def _static(self, name: str):
        from carendmr.digifunk.web import Response

        name = urllib.parse.unquote(name) or "index.html"
        if name.endswith("/"):
            name += "index.html"
        base = self.webapp_dir.resolve()
        if name.startswith("icons/") and name.endswith(".svg"):      # Symbole des Geräts mitbenutzen
            base, name = ICONS_DIR.resolve(), name[len("icons/"):]
        target = (base / name).resolve()
        if base not in target.parents or not target.is_file():
            return Response("Nicht gefunden.", status=404, content_type="text/plain; charset=utf-8")
        kind = STATIC_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0] \
            or "application/octet-stream"
        return Response(target.read_bytes(), content_type=kind, headers={"Content-Security-Policy": CSP})

    def _body(self, request) -> dict:
        if not str(request.headers.get("content-type", "")).startswith("application/json"):
            raise ApiError("JSON erwartet.", 415)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, ValueError):
            raise ApiError("Ungültige Daten.") from None
        if not isinstance(data, dict):
            raise ApiError("Ungültige Daten.")
        return data

    def _api(self, request, route: str | None):
        from carendmr.digifunk.web import COOKIE

        if route is None:
            raise ApiError("Unbekannte Adresse.", 404)
        auth, sessions = self.app.auth, self.app.sessions
        token = request.cookies.get(COOKIE)
        logged_in = sessions.is_valid(token)
        if route == "/session":
            return self.json({"configured": auth.is_configured(), "logged_in": logged_in,
                              "csrf": sessions.csrf_token(token) if logged_in else "",
                              "version": self.bridge.version if self.bridge else "",
                              "device": device_info(self.bridge)})
        if not auth.is_configured():
            raise ApiError("Die Web-Verwaltung hat noch kein Kennwort (am Gerät festlegen).", 503)
        if route in ("/login", "/pair"):
            if request.method != "POST":
                raise ApiError("POST erwartet.", 405)
            data = self._body(request)
            if route == "/login":
                ok, error = self.app.check_login(lambda: auth.verify(str(data.get("password", ""))))
            else:
                ok, error = self.app.check_login(lambda: self.pairing.consume(str(data.get("code", ""))),
                                                 wrong="Code falsch oder abgelaufen – am Gerät einen neuen zeigen.")
            if not ok:
                raise ApiError(error, 429 if "warten" in error else 403)
            new = sessions.create()
            return self.json({"logged_in": True, "csrf": sessions.csrf_token(new)}, set_cookie=new)
        if not logged_in:
            raise ApiError("Bitte anmelden.", 401)
        if request.method == "POST":
            if not sessions.check_csrf(token, request.headers.get(CSRF_HEADER)):
                raise ApiError("Sitzung abgelaufen – Seite neu laden.", 403)
            data = self._body(request) if route != "/logout" else {}
        else:
            data = {}
        if route == "/logout":
            sessions.destroy(token)
            return self.json({"logged_in": False}, clear_cookie=True)
        if route == "/password" and "kennwort" in device_info(self.bridge)["features"]:
            return self._password(request, data, token)
        if self.bridge is None:
            raise ApiError("DigiFunk ist nicht verbunden.", 503)
        handlers = {
            "/snapshot": self._snapshot, "/events": self._events, "/settings": self._settings,
            "/favorites": self._favorites, "/tune": self._tune, "/network": self._network,
            "/volume": self._volume, "/tg-search": self._tg_search, "/device": self._device,
            **self.care.routes(), **self.desk.routes(), **self.more.routes(),
        }
        if self.bridge.keys_api is not None:            # Tastenbild eines anderen Geräts (Portable)
            handlers["/keys"] = self._device_keys
        handler = handlers.get(route)
        if handler is None:
            raise ApiError("Unbekannte Adresse.", 404)
        return handler(request, data)

    # ------------------------------------------------------------ Live
    def _snapshot(self, request, data):
        return self.json(self.hub.latest()[1])

    def _events(self, request, data):
        from carendmr.digifunk.web import Response

        if self.hub.clients >= MAX_EVENT_CLIENTS:
            raise ApiError("Zu viele offene Browserfenster.", 429)

        def stream(write: Callable[[bytes], None]) -> None:
            self.hub.clients += 1
            try:
                seq, snapshot = self.hub.latest()
                write(event_bytes(snapshot))
                while True:
                    result = self.hub.wait(seq, EVENT_WAIT_SECONDS)
                    if result is None:
                        write(b": ping\n\n")
                        continue
                    seq, snapshot = result
                    write(event_bytes(snapshot))
            finally:
                self.hub.clients -= 1

        return Response(stream=stream, content_type="text/event-stream; charset=utf-8")

    # ------------------------------------------------------------ Einstellungen
    def _settings(self, request, data):
        if self.bridge.settings_api is not None:
            return self._device_settings(request, data)
        from carendmr.digifunk.settings_catalog import CatalogError, describe, entry, parse_value

        store = self.bridge.settings
        language = store.settings.language
        if request.method == "POST":
            changes = data.get("changes")
            if not isinstance(changes, dict) or not changes:
                raise ApiError("Keine Änderung.")
            parsed, old = {}, {}
            for key, value in changes.items():
                item = entry(str(key))
                if item is None or item.kind == "internal":
                    raise ApiError(f"Unbekannte Einstellung „{key}“.")
                try:
                    parsed[item.key] = parse_value(item, value, language)
                except CatalogError as error:
                    raise ApiError(str(error)) from None
                current = getattr(store.settings, item.key)
                old[item.key] = list(current) if isinstance(current, tuple) else current

            def apply() -> None:
                store.update(**parsed)
                self.bridge.apply_settings(parsed)

            change = self._journaled(("settings",), settings_text(parsed, language), apply)
            result = describe(store.settings, store.settings.language)
            result["previous"] = old
            result["change"] = change
            return self.json(result)
        return self.json(describe(store.settings, language))

    def _device_settings(self, request, data):
        """Einstellungen eines anderen Geräts (0.2.1.440): Zeilen wie am Gerät, Schritt oder Umschalten."""
        api = self.bridge.settings_api
        language = "de"
        if request.method == "POST":
            changes = data.get("changes")
            if not isinstance(changes, dict) or len(changes) != 1:
                raise ApiError("Bitte genau eine Einstellung ändern.")
            key, value = next(iter(changes.items()))
            holder: dict = {}

            def work() -> None:
                holder["text"] = api.change(str(key), value)

            try:
                change = self._journaled(tuple(getattr(api, "journal_areas", ("settings",))),
                                         lambda: holder.get("text", ""), work)
            except (KeyError, ValueError) as error:
                raise ApiError(str(error).strip("'\"") or "Wert nicht erlaubt.") from None
            result = self.bridge.call(lambda: api.describe(language))
            result["change"] = change
            return self.json(result)
        return self.json(self.bridge.call(lambda: api.describe(language)))

    def _password(self, request, data, token):
        """Kennwort fürs Studio im Browser festlegen (Portable, 0.2.1.444); beendet die anderen Anmeldungen."""
        if request.method != "POST":
            return self.json({"configured": bool(getattr(self.app.auth, "has_password", lambda: True)())})
        password = str(data.get("password", ""))
        try:
            self.app.auth.set_password(password)
        except ValueError as error:
            raise ApiError(str(error)) from None
        clear = getattr(self.app.sessions, "clear", None)
        if callable(clear):
            clear(keep=token)
        _log.info("Studio: Kennwort im Browser geändert")
        return self.json({"configured": True, "message": "Kennwort gespeichert – andere Anmeldungen sind beendet."})

    def _device_keys(self, request, data):
        """Tastenbild eines anderen Geräts (0.2.1.441): eine Belegung je Taste, feste Tasten grau."""
        api = self.bridge.keys_api
        change = None
        if request.method == "POST":
            action = str(data.get("action", ""))
            holder: dict = {}
            if action == "reset":
                def work() -> None:
                    holder["text"] = api.reset()
            elif action == "assign":
                button, value = str(data.get("button", ""))[:12], str(data.get("value", ""))[:20]
                press = str(data.get("press", "short"))[:8]

                def work() -> None:
                    holder["text"] = api.assign(button, value, press)
            else:
                raise ApiError("Unbekannte Aktion.")
            try:
                change = self._journaled(tuple(getattr(api, "journal_areas", ("settings",))),
                                         lambda: holder.get("text", ""), work)
            except (KeyError, ValueError) as error:
                raise ApiError(str(error).strip("'\"") or "Geht nicht.") from None
        result = self.bridge.call(api.describe)
        result["change"] = change
        return self.json(result)

    # ------------------------------------------------------------ Geräteseiten (0.2.1.440)
    def _device(self, request, data):
        api = self.bridge.device_api
        if api is None:
            raise ApiError("Diese Funktion ist hier nicht verfügbar.", 404)
        message = ""
        if request.method == "POST":
            action = str(data.get("action", ""))
            try:
                message = self.bridge.call(lambda: api.action(action)) or ""
            except (KeyError, ValueError) as error:
                raise ApiError(str(error).strip("'\"") or "Geht gerade nicht.") from None
        result = self.bridge.call(api.cards)
        return self.json({"cards": result, "message": message})

    # ------------------------------------------------------------ Gruppen
    def _network_name(self, value) -> str:
        networks = tuple(self.bridge.networks())
        name = str(value or (networks[0] if networks else "dmr")).lower()
        if name not in networks:
            raise ApiError(f"Netz „{name}“ gibt es hier nicht.")
        return name

    def _favorites(self, request, data):
        from carendmr.digifunk.menu_services import MenuError

        params = urllib.parse.parse_qs(request.query) if request.method == "GET" else {}
        network = self._network_name(data.get("network") or (params.get("network") or [""])[0])
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in FAVORITE_ACTIONS:
                raise ApiError("Unbekannte Aktion.")
            holder: dict = {}

            def work() -> None:
                holder["text"] = favorite_action(self.bridge.favorites(network), action, data)

            try:
                change = self._journaled((network,) if network in ("dmr", "ysf") else (),
                                         lambda: f"Gruppen {network.upper()}: {holder.get('text', '')}", work)
            except MenuError as error:
                raise ApiError(str(error)) from None
        else:
            change = None
        result = self.bridge.call(lambda: favorites_dict(self.bridge.favorites(network), network,
                                                         tuple(self.bridge.networks())))
        result["change"] = change
        return self.json(result)

    def _journaled(self, areas: tuple, text, work):
        """Änderung im Qt-Faden, mit Verlauf (Stufe 2), sofern es ein Journal gibt."""
        care = getattr(self.bridge, "care", None)
        if care is None or not areas:
            self.bridge.call(work)
            return None
        from carendmr.digifunk.studio_journal import entry_public

        _result, entry = self.bridge.call(lambda: care.journal.change(areas, text, work))
        return entry_public(care.journal, entry)

    def _tune(self, request, data):
        if request.method != "POST":
            raise ApiError("POST erwartet.", 405)
        if "index" in data:
            network = self._network_name(data.get("network"))
            index = _int(data.get("index"), "Favorit")
            self.bridge.call(lambda: self.bridge.select(network, index))
        else:
            talkgroup = _int(data.get("talkgroup"), "TG-Nummer")
            if not 0 < talkgroup < 100_000_000:
                raise ApiError("Bitte eine TG-Nummer eingeben.")
            self.bridge.call(lambda: self.bridge.tune(talkgroup))
        return self.json({"ok": True})

    def _network(self, request, data):
        if request.method != "POST":
            raise ApiError("POST erwartet.", 405)
        network = self._network_name(data.get("network"))
        self.bridge.call(lambda: self.bridge.use_network(network))
        return self.json({"ok": True, "network": network})

    def _volume(self, request, data):
        if request.method != "POST" or self.bridge.set_volume is None:
            raise ApiError("POST erwartet.", 405)
        result = {}
        if "muted" in data and self.bridge.set_muted is not None:
            muted = data.get("muted") is True
            self.bridge.call(lambda: self.bridge.set_muted(muted))
            result["muted"] = muted
        if "volume" in data:
            volume = _int(data.get("volume"), "Lautstärke")
            result["volume"] = self.bridge.call(lambda: self.bridge.set_volume(volume))
        return self.json(result)

    def _tg_search(self, request, data):
        params = urllib.parse.parse_qs(request.query)
        text = (params.get("q") or [""])[0]
        found = self.bridge.tg_search(text) if self.bridge.tg_search is not None else []
        return self.json({"results": [{"talkgroup": tg, "name": name} for tg, name in found]})


def _int(value, what: str) -> int:
    if isinstance(value, bool):
        raise ApiError(f"{what}: Zahl erwartet.")
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise ApiError(f"{what}: Zahl erwartet.") from None


def event_bytes(snapshot: dict) -> bytes:
    return ("event: state\ndata: " + json.dumps(snapshot, ensure_ascii=False) + "\n\n").encode("utf-8")


def favorites_dict(editor, network: str, networks: tuple) -> dict:
    favorites = editor.favorites()
    keys = [channel.key() for channel in favorites]
    hotlist = []
    for slot in editor.hotlist():
        hotlist.append(keys.index(slot.key()) if slot is not None and slot.key() in keys else None)
    return {"network": network, "networks": list(networks),
            "items": [channel_dict(channel) for channel in favorites], "hotlist": hotlist}


def settings_text(parsed: dict, language: str) -> str:
    """„Einstellung: Lautstärke-Schritt = 5“ für den Verlauf."""
    from carendmr.digifunk.settings_catalog import entry

    parts = []
    for key, value in parsed.items():
        item = entry(key)
        name = (item.en if language == "en" else item.de) if item is not None else key
        if isinstance(value, bool):
            shown = ("on" if value else "off") if language == "en" else ("ein" if value else "aus")
        elif item is not None and item.choices:
            shown = next(((c[2] if language == "en" else c[1]) for c in item.choices if c[0] == value), str(value))
        elif isinstance(value, (list, tuple)):
            shown = ", ".join(str(v) for v in value) or "–"
        else:
            shown = f"{value}{(' ' + item.unit) if item is not None and item.unit else ''}"
        parts.append(f"{name} = {shown}")
    return ("Settings: " if language == "en" else "Einstellung: ") + "; ".join(parts)


def favorite_action(editor, action: str, data: dict) -> str:
    """Eine Änderung an den Gruppen (Qt-Thread); Rückgabe: Text für den Verlauf."""
    favorites = editor.favorites()
    count = len(favorites)

    def index() -> int:
        value = _int(data.get("index"), "Favorit")
        if not 0 <= value < count:
            raise ApiError("Diesen Favoriten gibt es nicht mehr – Liste neu laden.", 409)
        return value

    if action == "add":
        talkgroup = _int(data.get("talkgroup"), "TG-Nummer")
        if talkgroup <= 0:
            raise ApiError("Bitte eine TG-Nummer eingeben.")
        timeslot = 1 if data.get("timeslot") == 1 else 2
        call_type = "private" if data.get("call_type") == "private" else "group"
        channel = editor.add(talkgroup, timeslot, call_type, str(data.get("name", "")).strip()[:40])
        return f"{channel.label()} hinzugefügt"
    if action == "remove":
        position = index()
        editor.remove(position)
        return f"{favorites[position].label()} gelöscht"
    if action == "order":
        order = data.get("order")
        if not isinstance(order, list) or sorted(order) != list(range(count)):
            raise ApiError("Reihenfolge passt nicht mehr – Liste neu laden.", 409)
        editor.reorder([int(i) for i in order])
        return "Reihenfolge geändert"
    if action == "timeslot":
        position = index()
        editor.toggle_timeslot(position)
        return f"{favorites[position].label()}: Zeitschlitz gewechselt"
    if action == "call_type":
        position = index()
        editor.toggle_call_type(position)
        return f"{favorites[position].label()}: Ruftyp gewechselt"
    if action == "rename":
        position = index()
        editor.rename(position, str(data.get("name", "")))
        return f"{favorites[position].label()} umbenannt"
    slot = _int(data.get("slot"), "Platz")
    if not 1 <= slot <= len(editor.hotlist()):
        raise ApiError("Platz 1 bis 4.")
    if action == "hotlist":
        position = index()
        editor.put_on_hotlist(slot, position)
        return f"FAV {slot} = {favorites[position].label()}"
    editor.clear_hotlist(slot)
    return f"FAV {slot} geleert"
