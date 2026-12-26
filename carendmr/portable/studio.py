"""DigiFunk Studio für das DigiFunkPortable (0.2.1.440, Axel 26.12.2026).

Entscheidung Axel 26.12.2026: **ein** Studio für beide Geräte. Das Studio läuft im Gerät selbst
(Web-Server und Seiten aus ``carendmr/digifunk``), jedes Gerät meldet seine Bereiche, oben im
Browser schaltet man zwischen DigiFunk und Portable um. Beide nutzen Port 8090 unter ihrer
eigenen Adresse (``digifunk.local`` / ``digifunk-portable.local``) und laufen gleichzeitig.

Was das Portable im Studio hat:

- **Cockpit**: wer spricht, zuletzt gehört, Kanal, TG wählen, Favoriten, Lautstärke in Stufen
  (wie die Tasten) und Stumm, Internet-Weg, Temperatur/Drosselung des Pi, Version.
- **Meine Gruppen**: dieselbe Favoritenliste wie am Gerät (``box_favorites.local.json``).
- **Einstellungen**: genau die Zeilen der Seiten Klang, Betrieb und Tasten F1–F4 am Gerät
  (``values()``/``change()`` der Quellen) – neue Zeilen erscheinen im Studio von selbst.
- **Gerät**: Verbindung, LTE/Internet-Modus und System (Update, Neustart) wie am Gerät.
- **Einrichtung**: WLAN-Profile (``wifi_profiles`` wie beim DigiFunk).
- **PC-Abgleich** und **Verlauf** (mit Rückgängig) wie beim DigiFunk.

Sicherheit (wie beim DigiFunk, dazu):

- Vorgabe **aus**; eingeschaltet wird am Gerät (Einstellungen → Studio), gespeichert unter
  ``studio`` in ``portable.local.json``.
- Anmelden mit dem Code vom Display (QR-Code) oder mit dem Kennwort der Box-Web-Verwaltung
  (Port 8080, dort festgelegt).
- Erreichbar **nur über WLAN oder den eigenen Hotspot**, nie über LTE (``ppp0``/``usb0``):
  Mobilfunkanbieter vergeben teils Adressen, die wie ein Heimnetz aussehen.
- Senden aus dem Browser gibt es nicht.

Änderungen aus dem Browser laufen nacheinander (``call`` mit Sperre); die Box-Aktionen sind
ohnehin für Aufrufe aus mehreren Fäden gebaut (Touch, Tasten, Anzeige).
"""
from __future__ import annotations

import logging
import re
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

from carendmr.box.web.auth import AdminAuth

from .config import CONFIG_FILE

_log = logging.getLogger("carendmr.portable")

STUDIO_KEY = "studio"                 # portable.local.json: Studio ein/aus (Vorgabe aus)
FEATURES = ("cockpit", "gruppen", "einstellungen", "tasten", "geraet", "einrichtung", "sicherung", "pc", "verlauf",
            "kennwort")
PEOPLE_FEATURES = ("logbuch", "funkfreunde", "ausguck")   # mit ``stations.PortableStations`` (Stufe 3)
DEVICE = {"kind": "portable", "name": "Portable", "features": list(FEATURES),
          "pair_hint": "Einstellungen → Studio → „Code zeigen“"}
def device_info_for(stations, *, ysf: bool = False, recording: bool = False) -> dict:
    """Gerätebeschreibung fürs Studio; Logbuch/Funkfreunde/Sperrliste nur mit ``stations``,
    Netzwahl mit YSF und Aufnahmen nur, wenn das Gerät sie hat (0.2.1.446)."""
    features = list(FEATURES) + (list(PEOPLE_FEATURES) if stations is not None else [])
    features += (["netze"] if ysf else []) + (["aufnahmen"] if recording else [])
    labels = {"ausguck": "Sperrliste"} if stations is not None else {}     # am Portable gibt es keinen Ausguck
    return {**DEVICE, "features": features, "labels": labels}


ALLOWED_INTERFACES = ("wlan", "eth", "end", "lo")     # WLAN, Hotspot (wlan0), Kabel, das Gerät selbst
INTERFACE_SECONDS = 30.0
PUBLISH_SECONDS = 1.0
NETWORK_WAIT = 15.0                   # so lange auf den Wechsel DMR ↔ YSF warten
SLOW_SECONDS = 30.0                   # Temperatur/Drosselung
RECENT_COUNT = 8
SKIP_ROWS = frozenset({"mictest", "locator", "qrzkey", "friends", "blocks"})   # nur am Gerät (sprechen, Tastatur) bzw. eigene Seite im Studio
JOURNAL_AREAS = {"settings": (CONFIG_FILE, "audio_send.local.json"), "dmr": ("box_favorites.local.json",),
                 "ysf": ("box_ysf_favorites.local.json",),
                 "friends": ("digifunk_funkfreunde.local.json",), "block": ("digifunk_sperrliste.local.json",)}
STATE_TEXT = {"connected": "verbunden", "transmitting": "sendet", "connecting": "verbindet …",
              "disconnected": "getrennt"}
INTERNET_COLORS = {"WLAN": "#5dade2", "LTE": "#e67e22", "Hotspot": "#5dade2"}

Runner = Callable[[Sequence[str]], tuple[int, str]]


def _run(args: Sequence[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)
    return result.returncode, result.stdout or ""


# ---------------------------------------------------------------- nur WLAN/Hotspot
_ADDR = re.compile(r"^\d+:\s+(\S+)\s+inet6?\s+([0-9a-fA-F.:]+)")


def interface_addresses(runner: Runner | None = None) -> dict[str, str]:
    """Eigene Adresse → Schnittstelle (``ip -o addr show``)."""
    code, out = (runner or _run)(["ip", "-o", "addr", "show"])
    found: dict[str, str] = {}
    if code != 0:
        return found
    for line in out.splitlines():
        match = _ADDR.match(line.strip())
        if match:
            found[match.group(2).lower()] = match.group(1).split("@")[0]
    return found


class LocalInterfaces:
    """Erlaubt Verbindungen nur, wenn sie über WLAN/Hotspot (oder Kabel) ankommen."""

    def __init__(self, runner: Runner | None = None, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._runner = runner
        self._clock = clock
        self._map: dict[str, str] = {}
        self._at = -1e9
        self._lock = threading.Lock()

    def interface(self, address: str) -> str:
        address = str(address).split("%")[0].lower()
        if address.startswith("::ffff:"):
            address = address[7:]
        with self._lock:
            if address not in self._map or self._clock() - self._at > INTERFACE_SECONDS:
                self._map = interface_addresses(self._runner)
                self._at = self._clock()
            return self._map.get(address, "")

    def allowed(self, address: str) -> bool:
        name = self.interface(address)
        return bool(name) and name.startswith(ALLOWED_INTERFACES)


STUDIO_PASSWORD_FILE = "portable_studio.local.json"


class PortableAuth(AdminAuth):
    """Eigenes Kennwort fürs Studio (0.2.1.444, PBKDF2-Hash in ``config/portable_studio.local.json``).

    Solange keins festgelegt ist, gilt wie bisher das der Box-Web-Verwaltung (``box_admin.local.json``).
    Koppeln per Code vom Display geht immer – auch ganz ohne Kennwort."""

    def __init__(self, project_root: Path) -> None:
        super().__init__(project_root)
        self._box = AdminAuth(project_root)
        self._path = Path(project_root) / "config" / STUDIO_PASSWORD_FILE

    def is_configured(self) -> bool:
        return True

    def has_password(self) -> bool:
        return self._path.is_file() or self._box.is_configured()

    def verify(self, password: str) -> bool:
        if self._path.is_file():
            return super().verify(password)
        return self._box.verify(password)


# ---------------------------------------------------------------- Einstellungen
class SettingsApi:
    """Einstellungen des Portable: die Zeilen der Geräteseiten (Klang, Betrieb, Tasten F1–F4).

    ``groups``: (Schlüssel, Überschrift, Quelle, Zeilen) – die Quelle hat ``values()`` und
    ``change(key, step)`` wie am Gerät, Zeilen sind (Schlüssel, Beschriftung, „step“/„toggle“)."""

    journal_areas = ("settings",)

    def __init__(self, groups: Sequence[tuple[str, str, Any, Callable[[], tuple]]]) -> None:
        self._groups = [g for g in groups if g[2] is not None]

    def _rows(self, rows_of) -> tuple:
        try:
            return tuple(r for r in rows_of() if r[0] not in SKIP_ROWS)
        except Exception:
            return ()

    @staticmethod
    def _values(source) -> dict:
        try:
            return {key: (text, bool(active)) for key, text, active in source.values()}
        except Exception as error:
            _log.warning("Studio-Einstellungen: %s", error)
            return {}

    def describe(self, language: str = "de") -> dict:
        groups = []
        for key, label, source, rows_of in self._groups:
            values = self._values(source)
            items = []
            for row, row_label, kind in self._rows(rows_of):
                text, active = values.get(row, ("?", False))
                items.append({"key": f"{key}.{row}", "kind": "step" if kind == "step" else "cycle",
                              "label": row_label, "hint": "", "value": str(text), "active": active,
                              "choices": [], "min": 0, "max": 0, "step": 1, "unit": "",
                              "readonly": False, "restart": False})
            if items:
                groups.append({"key": key, "label": label, "items": items})
        return {"groups": groups}

    def change(self, key: str, value) -> str:
        group, _sep, row = str(key).partition(".")
        for gkey, label, source, rows_of in self._groups:
            if gkey != group:
                continue
            for rkey, row_label, kind in self._rows(rows_of):
                if rkey != row:
                    continue
                if kind == "step":
                    if value not in (1, -1) or isinstance(value, bool):
                        raise ValueError(f"„{row_label}“: nur einen Schritt (+1 oder −1).")
                    source.change(rkey, int(value))
                else:
                    source.change(rkey, 0)
                text = self._values(source).get(rkey, ("?", False))[0]
                return f"Einstellung: {row_label} = {text}"
        raise ValueError(f"Unbekannte Einstellung „{key}“.")


# ---------------------------------------------------------------- Geräteseiten
class DeviceApi:
    """Bereich „Gerät“ im Studio: dieselben Zeilen und Knöpfe wie die Seiten Verbindung, LTE, System."""

    def __init__(self, *, studio_lines: Callable[[], tuple] | None = None, connection=None, lte=None,
                 system=None) -> None:
        self._studio_lines = studio_lines
        self._connection = connection
        self._lte = lte
        self._system = system

    @staticmethod
    def _lines(source) -> list:
        try:
            return [[str(a), str(b)] for a, b in source.lines()]
        except Exception as error:
            _log.warning("Studio-Geräteseite: %s", error)
            return []

    def cards(self) -> list[dict]:
        cards = []
        if self._connection is not None:
            cards.append({"key": "net", "title": "Verbindung", "lines": self._lines(self._connection), "buttons": []})
        lte = self._lte
        if lte is not None:
            from .lte import CONFIRM_MODES, HOTSPOT, MODES

            ready = bool(getattr(lte, "installed", False)) and not getattr(lte, "busy", False)
            confirm = {HOTSPOT: "Hotspot einschalten? Das WLAN wird getrennt – das Studio ist danach nur über "
                                "den Hotspot des Portable erreichbar."}
            buttons = [{"action": f"lte:{mode}", "label": label, "enabled": ready,
                        "active": getattr(lte, "mode", "") == mode,
                        "confirm": confirm.get(mode, "Nur LTE? Das WLAN wird getrennt – das Studio ist danach "
                                                     "nicht mehr erreichbar.") if mode in CONFIRM_MODES else ""}
                       for mode, label in MODES]
            message = getattr(lte, "message", "") or ("" if lte.installed else "LTE ist noch nicht eingerichtet "
                                                                              "(Anleitung Abschnitt 9).")
            cards.append({"key": "lte", "title": "LTE und Internet", "lines": self._lines(lte), "buttons": buttons,
                          "message": message})
        system = self._system
        if system is not None:
            busy = bool(getattr(system, "busy", False))
            buttons = [
                {"action": "system:check", "label": "Update suchen", "enabled": not busy},
                {"action": "system:install", "label": "Update einspielen",
                 "enabled": bool(getattr(system, "update_ready", False)) and not busy,
                 "confirm": "Update einspielen? Das Programm startet danach neu."},
                {"action": "system:restart", "label": "Programm neu starten", "enabled": not busy,
                 "confirm": "Programm neu starten? Der Funk ist etwa 20 Sekunden weg."},
                {"action": "system:reboot", "label": "Gerät neu starten", "enabled": not busy,
                 "confirm": "Gerät neu starten? Das dauert etwa eine Minute."},
            ]
            cards.append({"key": "system", "title": "System", "lines": self._lines(system), "buttons": buttons,
                          "message": ""})
        if self._studio_lines is not None:
            cards.append({"key": "studio", "title": "Studio", "lines": [[a, b] for a, b in self._studio_lines()],
                          "buttons": [], "message": "Ausschalten und neue Codes nur am Gerät."})
        return cards

    def action(self, name: str) -> str:
        kind, _sep, what = str(name).partition(":")
        if kind == "lte" and self._lte is not None:
            from .lte import MODES

            if what not in dict(MODES):
                raise ValueError("Unbekannter Modus.")
            if not self._lte.set_mode(what):
                raise ValueError("LTE ist gerade beschäftigt – gleich noch einmal.")
            return f"Internet-Modus: {dict(MODES)[what]}"
        system = self._system
        if kind == "system" and system is not None:
            if what == "check":
                system.check_update()
                return "Suche Update …"
            if what == "install":
                if not system.install_update():
                    raise ValueError("Erst nach einem Update suchen.")
                return "Update wird eingespielt – das Portable startet danach neu."
            if what == "restart":
                threading.Timer(1.5, system.restart_app).start()      # Antwort geht vorher raus
                return "Programm startet neu – gleich wieder da …"
            if what == "reboot":
                threading.Timer(1.5, system.reboot).start()
                return "Gerät startet neu – etwa eine Minute …"
        raise ValueError("Unbekannte Aktion.")


# ---------------------------------------------------------------- Zustand
def _seconds_since(iso: str, now: datetime | None = None) -> float:
    try:
        moment = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return 0.0
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0.0, ((now or datetime.now(timezone.utc)) - moment).total_seconds())


def heard_entry(entry, now: datetime | None = None) -> dict:
    """QsoHistoryEntry → Zeile „Zuletzt gehört“ (Format wie ``studio.heard_dict``)."""
    callsign = (getattr(entry, "callsign", "") or "").strip()
    duration = getattr(entry, "duration_seconds", None)
    return {"callsign": callsign or f"ID {int(getattr(entry, 'source_id', 0) or 0)}",
            "source_id": int(getattr(entry, "source_id", 0) or 0),
            "name": (getattr(entry, "name", "") or "").strip(), "city": (getattr(entry, "city", "") or "").strip(),
            "country": (getattr(entry, "country", "") or "").strip(),
            "talkgroup": int(getattr(entry, "talkgroup", 0) or 0),
            "seconds": round(_seconds_since(getattr(entry, "ended_at", ""), now), 1),
            "duration": None if duration is None else round(float(duration), 1), "room": None}


def current_call(call) -> dict | None:
    if call is None:
        return None
    contact = getattr(call, "contact", None)
    source_id = int(getattr(call, "source_id", 0) or 0)
    callsign = (getattr(contact, "callsign", "") or "").strip() if contact else ""
    return {"callsign": callsign or f"ID {source_id}", "source_id": source_id,
            "name": (getattr(contact, "display_name", "") or "").strip() if contact else "",
            "city": (getattr(contact, "city", "") or "").strip() if contact else "",
            "country": (getattr(contact, "country", "") or "").strip() if contact else "",
            "talkgroup": int(getattr(call, "talkgroup", 0) or 0),
            "seconds": round(float(getattr(call, "elapsed_seconds", 0.0) or 0.0), 1), "duration": None,
            "room": None}


def cpu_temperature(path: Path = Path("/sys/class/thermal/thermal_zone0/temp")) -> float | None:
    try:
        return int(path.read_text(encoding="ascii").strip()) / 1000.0
    except (OSError, ValueError):
        return None


def throttled_text(runner: Runner | None = None) -> str:
    """``vcgencmd get_throttled`` → Klartext (Unterspannung/gedrosselt jetzt oder seit dem Start)."""
    code, out = (runner or _run)(["vcgencmd", "get_throttled"])
    match = re.search(r"0x([0-9a-fA-F]+)", out) if code == 0 else None
    if match is None:
        return ""
    value = int(match.group(1), 16)
    now = []
    if value & 0x1:
        now.append("Unterspannung")
    if value & 0x6:
        now.append("gedrosselt")
    if now:
        return " und ".join(now) + " – jetzt"
    if value & 0x10000:
        return "ok (seit dem Start einmal Unterspannung)"
    if value & 0x60000:
        return "ok (seit dem Start einmal gedrosselt)"
    return "ok"


# ---------------------------------------------------------------- Studio
class PortableStudio:
    def __init__(self, project_root: Path, *, port: int | None = None, runner: Runner | None = None,
                 clock: Callable[[], float] = time.monotonic, hostname: Callable[[], str] = socket.gethostname) -> None:
        from carendmr.digifunk.web import DEFAULT_PORT, DigiFunkWebApp, WebBridge, WebServer

        self.root = Path(project_root)
        self._runner = runner
        self._clock = clock
        self._hostname = hostname
        self._lock = threading.RLock()
        self.app = DigiFunkWebApp(self.root, WebBridge(status=dict, favorites=lambda: None,
                                                       select_talkgroup=lambda tg: None),
                                  auth=PortableAuth(self.root))
        self.interfaces = LocalInterfaces(runner)
        self.app.local_allowed = self.interfaces.allowed
        self.server = WebServer(self.app, port=DEFAULT_PORT if port is None else port)
        self.enabled = self._load_enabled()
        self.actions = None
        self.internet = None              # InternetWatch (Weg WLAN/LTE)
        self.connection = None
        self.journal = None
        self._station = ""
        self._slow: dict = {"at": -1e9, "temp": None, "throttled": ""}
        self._pair: tuple[str, float] = ("", -1e9)
        self._publisher: threading.Thread | None = None
        self._stop = threading.Event()
        self._names = None
        self._backup = None
        self._recording = None                   # recording.PortableRecording (hardware setzt es, 0.2.1.445)
        self._ysf = None                         # ysf_pages.PortableYsf
        self._stations = None
        self._sleep = time.sleep
        self._auto_day = ""                      # tägliche Sicherung (wie DigiFunk), 0.2.1.441

    # ------------------------------------------------------------ ein/aus
    def _config_path(self) -> Path:
        return self.root / "config" / CONFIG_FILE

    def _load_enabled(self) -> bool:
        import json

        try:
            data = json.loads(self._config_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return isinstance(data, dict) and data.get(STUDIO_KEY) is True

    @property
    def running(self) -> bool:
        return self.server.running

    def set_enabled(self, enabled: bool) -> bool:
        """Am Gerät ein- oder ausschalten (gespeichert). Rückgabe: läuft jetzt."""
        from .sound import save_key

        self.enabled = bool(enabled)
        save_key(self._config_path(), STUDIO_KEY, self.enabled)
        if self.enabled:
            self.start()
        else:
            self.stop()
        _log.info("Studio %s", "eingeschaltet" if self.enabled else "ausgeschaltet")
        return self.running

    def toggle(self) -> bool:
        return self.set_enabled(not self.enabled)

    def start(self) -> bool:
        if self.app.studio.bridge is None:
            return False
        if not self.server.start():
            return False
        if self._publisher is None or not self._publisher.is_alive():
            self._stop.clear()
            self._publisher = threading.Thread(target=self._publish_loop, name="portable-studio", daemon=True)
            self._publisher.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        self.server.stop()

    def close(self) -> None:
        self.stop()

    # ------------------------------------------------------------ Koppeln (Display)
    def address(self) -> str:
        return f"http://{self._hostname()}.local:{self.server.port}"

    def ip_address(self) -> str:
        """Adresse über WLAN bzw. Hotspot (beides ``wlan0``) – nie die LTE-Adresse."""
        from .internet import ipv4_of

        ip = ipv4_of("wlan0", self._runner)
        return f"http://{ip}:{self.server.port}" if ip else ""

    def set_password(self, password: str) -> None:
        """Kennwort fürs Studio (am Gerät über die Tastatur); beendet alle Anmeldungen im Browser."""
        self.app.auth.set_password(password)
        clear = getattr(self.app.sessions, "clear", None)
        if callable(clear):
            clear()
        _log.info("Studio: Kennwort am Gerät geändert")

    def pair(self) -> str:
        """Neuer Einmal-Code (2 min)."""
        code = self.app.studio.pairing.create()
        self._pair = (code, self._clock())
        return code

    def pair_state(self) -> tuple[str, int]:
        """(Code, Sekunden übrig) oder ("", 0)."""
        code, _at = self._pair
        if not code:
            return "", 0
        left = int(self.app.studio.pairing.remaining(code))
        if left <= 0:
            self._pair = ("", -1e9)
            return "", 0
        return code, left

    def pair_url(self, code: str) -> str:
        """Adresse im QR-Code: lieber die IP (Handys finden ``.local`` nicht immer, z. B. am Hotspot)."""
        from carendmr.digifunk.studio import pair_url

        return pair_url(self.ip_address() or self.address(), code)

    def lines(self) -> tuple[tuple[str, str], ...]:
        """Zeilen der Seite Studio am Gerät und im Browser."""
        address = self.address().replace("http://", "")
        state = ("Ein" if self.running else "Ein, startet nicht: " + (self.server.error or "?")[:20]) \
            if self.enabled else "Aus"
        login = "Code oder Kennwort" if self.app.auth.has_password() else "Code (kein Kennwort)"
        return (("Studio", state), ("Adresse", address), ("Anmelden", login))

    # ------------------------------------------------------------ Anbinden
    def attach(self, actions, *, internet=None, connection=None, lte=None, system=None, wifi=None,
               sound=None, operation=None, keys=None, stations=None) -> None:
        """Bausteine des laufenden Portable anbinden (aus ``hardware.make_status_display``).

        ``stations`` (``stations.PortableStations``): Funkfreunde, Sperrliste, Logbuch, QRZ.com –
        dann zeigt das Studio auch Logbuch (mit ADIF), Funkfreunde und Sperrliste."""
        from carendmr.digifunk.studio import StudioBridge
        from carendmr.version import __version__

        from . import pages

        self.actions = actions
        self._stations = stations
        self.internet = internet
        self.connection = connection
        try:
            from carendmr.application.station_settings_service import StationSettingsService

            self._station = StationSettingsService(self.root).station_callsign()
        except Exception:
            self._station = ""
        mic = None
        if sound is not None:
            from .settings import MicSettings

            mic = MicSettings(sound)
        station_settings = None
        if stations is not None:
            from .stations import StationSettings

            station_settings = StationSettings(stations)
        settings_api = SettingsApi((
            ("sound", "Klang", sound, lambda: pages.page_rows(pages.SOUND)),
            ("mic", "Mikrofon", mic, lambda: pages.page_rows(pages.MIC)),
            ("station", "Station und QRZ.com", station_settings, lambda: pages.page_rows(pages.STATION_SET)),
            ("operation", "Betrieb", operation, lambda: pages.page_rows(pages.OPERATION)),
            ("keys", "Tasten F1–F4", keys, lambda: pages.page_rows(pages.KEYS)),
        ))
        device_api = DeviceApi(studio_lines=self.lines, connection=connection, lte=lte, system=system)
        self.app.studio.bridge = StudioBridge(
            call=self.call, settings=None, apply_settings=lambda changes: None,
            favorites=self.favorites_editor, networks=self.networks, select=self.select, tune=self.tune,
            use_network=self.use_network, set_volume=self.set_volume, set_muted=self.set_muted,
            tg_search=self.tg_search, version=__version__, care=self._care_bridge(wifi, system, stations),
            desk=self._desk_bridge(stations), device=self._device(), settings_api=settings_api,
            device_api=device_api, keys_api=self._keys_api(keys))
        if self.enabled:
            if self.start():
                _log.info("Studio läuft: %s", self.address())
            else:
                _log.warning("Studio startet nicht: %s", self.server.error)

    def _keys_api(self, keys):
        if keys is None:
            return None
        from .studio_care import KeysApi

        return KeysApi(keys)

    def backup_service(self):
        """Pakete und Gerätesicherung (``Pakete/`` im Datenordner, wie beim DigiFunk)."""
        if self._backup is None:
            from .studio_care import PortableBackup

            self._backup = PortableBackup(self.root, self._favorites_service())
        return self._backup

    def _desk_bridge(self, stations):
        """Logbuch mit ADIF-Download (dieselbe ADIF-Datei wie am Gerät)."""
        from carendmr.digifunk.studio_desk import DeskBridge

        def logbooks() -> tuple:
            book = stations.logbook if stations is not None else None
            return (book,) if book is not None else ()

        def recorder():
            return getattr(self._recording, "recorder", None)

        return DeskBridge(root=self.root, logbooks=logbooks, recorder=recorder)

    def _care_bridge(self, wifi, system, stations=None):
        from carendmr.digifunk.studio_care import CareBridge
        from carendmr.digifunk.studio_journal import ChangeJournal

        self.journal = ChangeJournal(self.root, areas=JOURNAL_AREAS)

        def radio_busy() -> str:
            operation = getattr(self.actions, "operation", None)
            if getattr(operation, "transmitting", False):
                return "transmitting"
            if getattr(operation, "talkgroup", None) is not None:
                return "connected"
            return ""

        def restart() -> None:
            if system is not None:
                threading.Timer(1.5, system.restart_app).start()

        profiles = getattr(wifi, "_wifi", None) if wifi is not None else None
        people = {}
        if stations is not None:
            people = {"friends": stations.friends, "block": stations.blocklist, "sync_people": stations.sync}
        return CareBridge(journal=self.journal, reload=lambda areas: "settings" in set(areas),
                          wifi=profiles, radio_busy=radio_busy, restart=restart if system is not None else None,
                          packages=self.backup_service, **people)

    def call(self, work: Callable[[], Any]) -> Any:
        with self._lock:
            return work()

    # ------------------------------------------------------------ Funk
    def _favorites_service(self):
        service = getattr(self.actions, "_fav", None)
        if service is None:
            from carendmr.box.ysf_favorites import BoxFavorites

            service = BoxFavorites(self.root)
        try:
            service.load()
        except Exception:
            pass
        return service

    def _names_book(self):
        if self._names is None:
            from carendmr.digifunk.tg_names import TalkgroupBook

            self._names = TalkgroupBook(self.root)
        return self._names

    def _name_of(self, talkgroup: int) -> str:
        try:
            return self._names_book().cached(int(talkgroup)) or ""
        except Exception:
            return ""

    # ------------------------------------------------------------ Aufnahme und YSF (vom Gerät, 0.2.1.446)
    def _device(self) -> dict:
        return device_info_for(self._stations, ysf=self._ysf is not None, recording=self._recording is not None)

    def _refresh_device(self) -> None:
        bridge = self.app.studio.bridge
        if bridge is not None:
            bridge.device = self._device()

    @property
    def recording(self):
        return self._recording

    @recording.setter
    def recording(self, value) -> None:
        self._recording = value
        self._refresh_device()

    @property
    def ysf(self):
        return self._ysf

    @ysf.setter
    def ysf(self, value) -> None:
        self._ysf = value
        self._refresh_device()

    # ------------------------------------------------------------ Netze (YSF seit 0.2.1.446)
    def networks(self) -> tuple:
        return ("dmr", "ysf") if self.ysf is not None else ("dmr",)

    def network(self) -> str:
        name = str(getattr(self.actions, "network", "dmr") or "dmr")
        return name if name in self.networks() else "dmr"

    def _ensure_network(self, network: str) -> bool:
        """Ins gewünschte Netz wechseln (wie X doppelt an der Box) und warten; False = klappte nicht."""
        if self.network() == network:
            return True
        switch = getattr(self.actions, "switch_network", None)
        if not callable(switch):
            return False
        switch()
        for _ in range(int(NETWORK_WAIT / 0.25)):
            if self.network() == network:
                return True
            self._sleep(0.25)
        _log.warning("Studio: Netzwechsel nach %s klappte nicht", network)
        return False

    def use_network(self, network: str) -> None:
        if network not in self.networks():
            raise ValueError(f"Netz „{network}“ gibt es hier nicht.")
        if network != self.network():
            threading.Thread(target=lambda: self._ensure_network(network), name="studio-net", daemon=True).start()

    def favorites_editor(self, network: str = "dmr"):
        from carendmr.digifunk.menu_services import FavoritesEditor

        if network not in self.networks():
            raise ValueError("Am Portable gibt es nur DMR." if network == "ysf" else f"Netz „{network}“ gibt es nicht.")
        lookup = self._name_of if network == "dmr" else None
        return FavoritesEditor(self._favorites_service(), network, lookup)

    def _unmute(self) -> None:
        clear = getattr(self.actions, "clear_receive_mute", None)
        if callable(clear):
            clear()

    def select(self, network: str, index: int) -> None:
        channels = self.favorites_editor(network).favorites()
        if not 0 <= index < len(channels):
            raise ValueError("Diesen Favoriten gibt es nicht mehr.")
        actions = self.actions

        def job() -> None:
            if not self._ensure_network(network):
                return
            self._unmute()
            actions._browse_index = index
            actions.select_browsed()

        threading.Thread(target=job, name="studio-select", daemon=True).start()

    def tune(self, talkgroup: int) -> None:
        if self.network() == "ysf" and self.ysf is not None:          # Nummer = YSF-Reflektor, ohne Raum
            self.ysf.connect(int(talkgroup), self.ysf.name_of(int(talkgroup)), 0)
            return
        self._unmute()
        threading.Thread(target=lambda: self.actions.tg_entry_finish(str(int(talkgroup))),
                         name="studio-tune", daemon=True).start()

    def set_volume(self, level: int) -> int:
        _level, levels = self.actions.volume_level()
        level = max(1, min(int(levels), int(level)))
        self.actions.set_volume_level(level)
        return level

    def set_muted(self, muted: bool) -> None:
        operation = self.actions.operation
        if bool(operation.receive_muted) != bool(muted):
            operation.set_receive_muted(bool(muted))

    def tg_search(self, text: str) -> list:
        try:
            return self._names_book().search(text)
        except Exception:
            return []

    # ------------------------------------------------------------ Live
    def _revisions(self) -> dict:
        config = self.root / "config"
        revisions = {}
        for key, names in JOURNAL_AREAS.items():
            stamp = 0
            for name in names:
                try:
                    stamp = max(stamp, (config / name).stat().st_mtime_ns)
                except OSError:
                    pass
            revisions[key] = stamp
        return revisions

    def _slow_facts(self) -> tuple[float | None, str]:
        now = self._clock()
        if now - self._slow["at"] >= SLOW_SECONDS:
            self._slow = {"at": now, "temp": cpu_temperature(), "throttled": throttled_text(self._runner)}
        return self._slow["temp"], self._slow["throttled"]

    def snapshot(self) -> dict:
        from carendmr.version import __version__

        actions = self.actions
        operation = getattr(actions, "operation", None)
        revisions = self._revisions()
        network = self.network()
        snapshot: dict = {"version": __version__, "station": self._station, "networks": list(self.networks()),
                          "network": network, "rev": revisions, "device": "portable"}
        if operation is not None:
            talkgroup = getattr(operation, "talkgroup", None)
            transmitting = bool(getattr(operation, "transmitting", False))
            ready = bool(getattr(operation, "ready", False))
            state = ("transmitting" if transmitting else "connected" if ready
                     else "disconnected" if talkgroup is None else "connecting")
            channel = None
            if talkgroup is not None and network == "ysf":
                name = self.ysf.name_of(int(talkgroup)) if self.ysf is not None else ""
                room = getattr(operation, "room", None)
                channel = {"talkgroup": int(talkgroup), "name": name, "timeslot": 0, "call_type": "group",
                           "room": int(room) if room else None, "room_name": "",
                           "label": f"YSF {talkgroup}" + (f" {name}" if name else "")}
            elif talkgroup is not None:
                name = ""
                try:
                    name = actions.favorite_name(talkgroup) or ""
                except Exception:
                    pass
                name = name or self._name_of(int(talkgroup))
                call_type = getattr(operation, "call_type", "group") or "group"
                timeslot = int(getattr(operation, "timeslot", None) or 2)
                label = f"TG {talkgroup}" + (f" {name}" if name else "")
                channel = {"talkgroup": int(talkgroup), "name": name, "timeslot": timeslot, "call_type": call_type,
                           "room": None, "room_name": "", "label": label}
            try:
                current = current_call(operation.current_call())
            except Exception:
                current = None
            try:
                now = datetime.now(timezone.utc)
                recent = [heard_entry(e, now) for e in operation.recent_heard(RECENT_COUNT)]
            except Exception:
                recent = []
            try:
                level, levels = actions.volume_level()
            except Exception:
                level, levels = 0, 10
            snapshot.update({"state": state, "state_text": STATE_TEXT[state], "message": "",
                             "channel": channel, "transmitting": transmitting,
                             "current": None if transmitting else current, "recent": recent,
                             "volume": int(level), "volume_levels": int(levels),
                             "muted": bool(getattr(operation, "receive_muted", False)), "blocked": False})
        path = str(getattr(self.internet, "path", "") or "")
        snapshot["internet"] = {"text": f"Internet über {path}" if path and path != "offline" else "kein Internet",
                                "color": INTERNET_COLORS.get(path, "#888")}
        temp, throttled = self._slow_facts()
        facts = [["Station", self._station or "–"], ["Zustand", snapshot.get("state_text", "–")],
                 ["Internet", path or "–"]]
        if temp is not None:
            facts.append(["Pi", f"{temp:.0f} °C" + (f" · {throttled}" if throttled else "")])
        facts.append(["Version", __version__])
        snapshot["facts"] = facts
        journal = self.journal
        if journal is not None:
            last = journal.last()
            revisions["history"] = last["id"] if last else 0
            snapshot["last_change"] = last
        return snapshot

    def publish(self) -> None:
        try:
            if self.journal is not None:
                with self._lock:
                    self.journal.scan("de")            # Änderungen am Gerät in den Verlauf
            self.app.studio.hub.publish(self.snapshot())
        except Exception as error:               # das Studio darf den Funk nie stören
            _log.warning("Studio-Zustand: %s", error)
        self._auto_backup()

    def _auto_backup(self) -> None:
        """Einmal am Tag eine Gerätesicherung nach ``Pakete/Automatisch`` (7 werden behalten)."""
        today = datetime.now().strftime("%Y-%m-%d")
        if self._auto_day == today or self.actions is None:
            return
        self._auto_day = today
        try:
            service = self.backup_service()
            if service.last_auto_day() != today:
                with self._lock:
                    service.auto_backup()
        except Exception as error:
            _log.warning("Automatische Sicherung: %s", error)

    def _publish_loop(self) -> None:
        while not self._stop.wait(PUBLISH_SECONDS):
            if self.server.running:
                self.publish()
