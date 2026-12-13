"""WLAN-Profile für DigiFunk (Qt-frei, Wunsch 12.12.2026, 0.2.1.336).

Die Station wandert mit: Zuhause, Handy-Hotspot, WLAN im Ortsverband. NetworkManager
merkt sich beliebig viele Netze und verbindet sich von selbst mit dem bekannten Netz,
das gerade erreichbar ist – bei mehreren mit der höchsten ``autoconnect-priority``.
Dieses Modul ist nur die Bedienung dafür (über ``nmcli``):

- Profilname (``connection.id``) = Anzeigename („Zuhause“, „Handy“, „OV C08“) –
  ohne eigene Datei, auch am Pi-Desktop so zu sehen.
- Rangfolge = ``autoconnect-priority``; Vorschlag beim Anlegen Zuhause → OV → Handy
  (Handy zuletzt: ein versehentlich eingeschalteter Hotspot zu Hause kostet keine
  Mobildaten).
- Kennwörter liegen nur bei NetworkManager (``/etc/NetworkManager/system-connections``,
  nur root lesbar); DigiFunk liest und zeigt sie nie.
- Ein neues Netz wird erst gespeichert, wenn die Testverbindung klappt.

Rechte: In der Desktop-Sitzung darf der angemeldete Benutzer nmcli normalerweise
über polkit ändern. Ob das am Pi ohne sudo geht, ist **nicht belegt** – deshalb
wiederholt der Runner einen abgelehnten Aufruf einmal mit ``sudo -n``.

Der WLAN-Einrichtungs-Hotspot der Box (Profil im Modus „ap“) wird nie angezeigt.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable, Sequence

IFACE = "wlan0"
WIFI_TYPE = "802-11-wireless"
COMMAND_TIMEOUT = 45          # „connection up“ wartet bis zu 30 s auf die Verbindung
CONNECT_WAIT = 30
_DENIED = ("not authorized", "insufficient privileges", "permission denied")
_UUID = re.compile(r"\(([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\)", re.IGNORECASE)

# Art des Netzes beim Anlegen → Vorgabe für Name und Rang (höher = bevorzugt)
KINDS = ("home", "club", "other", "phone")
KIND_PRIORITY = {"home": 40, "club": 30, "other": 20, "phone": 10}
KIND_LABEL = {
    "home": {"de": "Zuhause", "en": "Home"},
    "club": {"de": "OV", "en": "Club"},
    "other": {"de": "", "en": ""},          # Vorgabe = Netzname
    "phone": {"de": "Handy", "en": "Phone"},
}
PRIORITY_STEP = 10

# (returncode, stdout, stderr)
CommandResult = tuple[int, str, str]
Runner = Callable[[Sequence[str]], CommandResult]


class WifiError(RuntimeError):
    """Klartext für die Anzeige."""


def _default_runner(args: Sequence[str]) -> CommandResult:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=COMMAND_TIMEOUT)
    except subprocess.TimeoutExpired:
        return 124, "", "Zeitüberschreitung"
    return result.returncode, result.stdout or "", result.stderr or ""


def split_terse(line: str) -> list[str]:
    r"""Eine ``nmcli -t``-Zeile in Felder teilen; „\:“ und „\\“ sind geschützt."""
    fields, current, escaped = [], [], False
    for char in str(line):
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    fields.append("".join(current))
    return fields


_NETPLAN = re.compile(r"^netplan-[^-]+-(.+)$")


def display_name(name: str, ssid: str = "") -> str:
    """Anzeigename eines Profils (0.2.1.340).

    Richtet man das WLAN schon beim Bespielen der Karte ein (Raspberry Pi Imager),
    heißt das Profil „netplan-wlan0-Minimaus24“ – zu lang für die Anzeige (Pi 13.12.:
    „Zurück“ rutschte aus dem Bild). Solche technischen Namen zeigt DigiFunk als
    Netznamen; umbenennen geht mit „Ändern …“.
    """
    text = str(name or "")
    found = _NETPLAN.match(text)
    if found:
        return ssid or found.group(1)
    return text or ssid


def signal_bars(signal: int | None) -> str:
    """Signal 0–100 → „▂“ … „▂▄▆█“ (leer = kein WLAN)."""
    if signal is None:
        return ""
    level = 1 if signal < 35 else 2 if signal < 55 else 3 if signal < 75 else 4
    return "▂▄▆█"[:level]


def security_kind(security: str) -> str:
    """Scan-Feld SECURITY → ``open`` / ``psk`` / ``sae`` / ``enterprise``."""
    text = str(security or "").upper()
    if not text.strip() or text.strip() == "--":
        return "open"
    if "802.1X" in text or "EAP" in text:
        return "enterprise"
    if "WPA3" in text and "WPA2" not in text and "WPA1" not in text and "PSK" not in text:
        return "sae"
    return "psk"


@dataclass(frozen=True)
class WifiProfile:
    uuid: str
    name: str                 # Anzeigename = connection.id
    ssid: str
    priority: int = 0
    active: bool = False
    in_range: bool = False


@dataclass(frozen=True)
class WifiNetwork:
    ssid: str
    signal: int = 0
    security: str = "psk"     # open / psk / sae / enterprise
    active: bool = False
    known: bool = False


@dataclass(frozen=True)
class WifiState:
    connected: bool = False   # irgendein Netz (auch Kabel) verbunden
    ssid: str = ""
    signal: int | None = None
    profile: str = ""         # Anzeigename des aktiven WLAN-Profils


class WifiProfiles:
    """Dünne, testbare Hülle um ``nmcli`` für gespeicherte WLAN-Netze."""

    def __init__(self, *, runner: Runner | None = None, iface: str = IFACE,
                 which: Callable[[str], str | None] = shutil.which) -> None:
        self._runner = runner or _default_runner
        self._iface = iface
        self._which = which
        self._sudo = False        # nach einer Ablehnung gleich mit sudo -n

    def available(self) -> bool:
        return self._which("nmcli") is not None

    # ---------------------------------------------------------------- Aufrufe
    def _call(self, *args: str) -> str:
        """nmcli-Aufruf; abgelehnt → einmal mit ``sudo -n`` wiederholen."""
        command = ["nmcli", *args]
        try:
            code, out, err = self._runner((["sudo", "-n"] if self._sudo else []) + command)
            if code != 0 and not self._sudo and any(word in (err + out).lower() for word in _DENIED):
                code, out, err = self._runner(["sudo", "-n", *command])
                if code == 0:
                    self._sudo = True
        except FileNotFoundError:
            raise WifiError("nmcli fehlt – WLAN ist auf diesem Gerät nicht über NetworkManager eingerichtet.") \
                from None
        if code != 0:
            raise WifiError(self._clean(err or out) or f"nmcli-Fehler {code}")
        return out

    @staticmethod
    def _clean(text: str) -> str:
        lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
        message = lines[-1] if lines else ""
        return message.removeprefix("Error: ").strip()

    # ---------------------------------------------------------------- Abfragen
    def state(self) -> WifiState:
        """Zustand für die Statuszeile (WLAN-Name, Signal); Fehler → „nicht verbunden“."""
        try:
            general = self._call("-t", "-f", "STATE", "general").strip()
            ssid, signal = "", None
            for line in self._call("-t", "-f", "ACTIVE,SSID,SIGNAL", "device", "wifi").splitlines():
                fields = split_terse(line)
                if len(fields) >= 3 and fields[0] == "yes":
                    ssid = fields[1]
                    signal = int(fields[2]) if fields[2].isdigit() else None
                    break
            profile = next((display_name(p.name, ssid) for p in self._profile_rows() if p.active), "") if ssid else ""
        except WifiError:
            return WifiState()
        return WifiState(general.startswith("connected"), ssid, signal, profile)

    def _profile_rows(self) -> list[WifiProfile]:
        rows = []
        out = self._call("-t", "-f", "NAME,UUID,TYPE,AUTOCONNECT-PRIORITY,ACTIVE", "connection", "show")
        for line in out.splitlines():
            fields = split_terse(line)
            if len(fields) < 5 or fields[2] != WIFI_TYPE:
                continue
            priority = int(fields[3]) if fields[3].lstrip("-").isdigit() else 0
            rows.append(WifiProfile(fields[1], fields[0], "", priority, fields[4] == "yes"))
        return rows

    def _details(self, uuid: str) -> dict[str, str]:
        values = {}
        for line in self._call("-t", "-f", WIFI_TYPE, "connection", "show", "uuid", uuid).splitlines():
            key, sep, value = line.partition(":")
            if sep:
                values[key.strip()] = value.replace("\\:", ":").replace("\\\\", "\\").strip()
        return values

    def profiles(self, networks: Sequence[WifiNetwork] | None = None) -> list[WifiProfile]:
        """Gespeicherte WLAN-Netze, bevorzugtes zuerst (ohne Einrichtungs-Hotspot)."""
        seen = {n.ssid for n in networks} if networks is not None else set()
        result = []
        for row in self._profile_rows():
            details = self._details(row.uuid)
            if details.get(f"{WIFI_TYPE}.mode", "infrastructure") == "ap":
                continue                      # Hotspot der Box / „CarenDMR-Setup“
            ssid = details.get(f"{WIFI_TYPE}.ssid", "")
            result.append(WifiProfile(row.uuid, display_name(row.name, ssid), ssid, row.priority, row.active,
                                      row.active or ssid in seen))
        result.sort(key=lambda p: (-p.priority, p.name.lower()))
        return result

    def scan(self) -> list[WifiNetwork]:
        """Netze in Reichweite (frisch gesucht), stärkstes zuerst, ohne versteckte."""
        out = self._call("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list",
                         "ifname", self._iface, "--rescan", "yes")
        best: dict[str, WifiNetwork] = {}
        for line in out.splitlines():
            fields = split_terse(line)
            if len(fields) < 4 or not fields[1]:
                continue
            signal = int(fields[2]) if fields[2].isdigit() else 0
            network = WifiNetwork(fields[1], signal, security_kind(fields[3]), fields[0].strip() == "*")
            old = best.get(network.ssid)
            if old is None or network.signal > old.signal or network.active:
                best[network.ssid] = WifiNetwork(network.ssid, max(signal, old.signal if old else 0),
                                                 network.security, network.active or bool(old and old.active))
        known = {p.ssid for p in self.profiles(list(best.values()))}
        return sorted((WifiNetwork(n.ssid, n.signal, n.security, n.active, n.ssid in known)
                       for n in best.values()), key=lambda n: (-n.signal, n.ssid.lower()))

    # ---------------------------------------------------------------- Ändern
    def _up(self, uuid: str) -> None:
        self._call("-w", str(CONNECT_WAIT), "connection", "up", "uuid", uuid)

    def add(self, ssid: str, password: str, name: str, priority: int, *,
            security: str = "psk", hidden: bool = False) -> WifiProfile:
        """Neues Netz anlegen und testweise verbinden; klappt es nicht, wird es wieder gelöscht."""
        ssid = str(ssid or "").strip()
        name = str(name or "").strip() or ssid
        if not ssid:
            raise WifiError("Kein Netzname angegeben.")
        if security == "enterprise":
            raise WifiError("Netze mit Anmeldung per Benutzername (802.1X) gehen hier nicht – bitte am "
                            "Pi-Desktop einrichten.")
        if security != "open" and len(password) < 8:
            raise WifiError("Das WLAN-Kennwort hat mindestens 8 Zeichen.")
        if any(p.name == name for p in self._profile_rows()):
            raise WifiError(f"Den Namen „{name}“ gibt es schon.")
        args = ["connection", "add", "type", "wifi", "con-name", name, "ifname", self._iface,
                "ssid", ssid, "connection.autoconnect", "yes",
                "connection.autoconnect-priority", str(int(priority))]
        if hidden:
            args += ["802-11-wireless.hidden", "yes"]
        if security != "open":
            args += ["wifi-sec.key-mgmt", "sae" if security == "sae" else "wpa-psk", "wifi-sec.psk", password]
        match = _UUID.search(self._call(*args))
        uuid = match.group(1) if match else name
        try:
            self._up(uuid)
        except WifiError as error:
            self._delete_quiet(uuid)          # kein halbes Profil, das ständig scheitert
            raise WifiError(f"Verbinden mit „{ssid}“ fehlgeschlagen ({error}). Kennwort prüfen.") from None
        return WifiProfile(uuid, name, ssid, int(priority), True, True)

    def _delete_quiet(self, uuid: str) -> None:
        try:
            self._call("connection", "delete", "uuid", uuid)
        except WifiError:
            pass

    def connect(self, uuid: str) -> None:
        self._up(uuid)

    def rename(self, uuid: str, name: str) -> None:
        name = str(name or "").strip()
        if not name:
            raise WifiError("Der Name darf nicht leer sein.")
        if any(p.name == name and p.uuid != uuid for p in self._profile_rows()):
            raise WifiError(f"Den Namen „{name}“ gibt es schon.")
        self._call("connection", "modify", "uuid", uuid, "connection.id", name)

    def set_password(self, uuid: str, password: str, *, reconnect: bool = False) -> None:
        if len(password) < 8:
            raise WifiError("Das WLAN-Kennwort hat mindestens 8 Zeichen.")
        self._call("connection", "modify", "uuid", uuid, "wifi-sec.psk", password)
        if reconnect:
            self._up(uuid)

    def remove(self, uuid: str) -> None:
        self._call("connection", "delete", "uuid", uuid)

    def set_order(self, uuids: Sequence[str]) -> None:
        """Rangfolge neu: erstes Netz bekommt die höchste Priorität (nur geänderte schreiben)."""
        current = {p.uuid: p.priority for p in self._profile_rows()}
        count = len(uuids)
        for index, uuid in enumerate(uuids):
            priority = (count - index) * PRIORITY_STEP
            if current.get(uuid) != priority:
                self._call("connection", "modify", "uuid", uuid, "connection.autoconnect-priority", str(priority))


def kind_label(kind: str, language: str) -> str:
    texts = KIND_LABEL.get(kind, {})
    return texts.get(language, texts.get("de", ""))


def suggested_name(kind: str, ssid: str, language: str, taken: Sequence[str] = ()) -> str:
    """Vorschlag für den Anzeigenamen („Handy“, bei Doppel „Handy 2“)."""
    base = kind_label(kind, language) or ssid
    name, number = base, 2
    while name in taken:
        name = f"{base} {number}"
        number += 1
    return name


def move(uuids: Sequence[str], uuid: str, delta: int) -> list[str]:
    """Reihenfolge mit einem Netz um ``delta`` Plätze verschoben."""
    order = list(uuids)
    if uuid not in order:
        return order
    index = order.index(uuid)
    target = max(0, min(len(order) - 1, index + delta))
    order.insert(target, order.pop(index))
    return order
