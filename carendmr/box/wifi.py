"""WLAN-Onboarding der Box über NetworkManager (``nmcli``).

Stufe 1: Erkennung „kein WLAN", Einrichtungs-Hotspot starten/stoppen und die
passende Ansage. Alle ``nmcli``-Aufrufe laufen über einen injizierbaren Runner,
damit die Logik ohne echtes WLAN testbar ist. Noch NICHT automatisch beim Boot –
die Kommandos werden bewusst von Hand gestartet (gefahrlos):

    python main.py --box-wifi-status          nur anzeigen (ändert nichts)
    python main.py --box-wifi-hotspot         Einrichtungs-Hotspot öffnen
    python main.py --box-wifi-hotspot-stop    Hotspot wieder schließen

Raspberry Pi OS Bookworm nutzt NetworkManager; der Hotspot „shared" vergibt
10.42.0.1 als Adresse (dort läuft dann die Web-Verwaltung).
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Sequence

# WLAN-Datei auf der Boot-Partition (FAT, am Windows/Mac-PC editierbar). Beim Start
# gelesen → verbinden → danach gelöscht (Passwort nicht im Klartext lassen).
BOOT_WIFI_CANDIDATES = (
    "/boot/firmware/carendmr-wlan.txt",  # Raspberry Pi OS Bookworm
    "/boot/carendmr-wlan.txt",           # ältere Images
)

# Löschen der WLAN-Datei: Die Boot-Partition (FAT) gehört root, der Dienst läuft
# als normaler Benutzer → Rückfall über eine eng begrenzte sudo-Regel, die NUR
# „rm -f -- <genau diese Pfade>“ erlaubt (install_box_service.sh, 0.2.1.190).
RM_PATH = "/usr/bin/rm"
WIFI_FILE_NOT_DELETED = ("Die WLAN-Datei konnte nicht gelöscht werden. Bitte die Datei "
                         "carendmr-wlan.txt am PC von der Speicherkarte löschen.")

HOTSPOT_SSID = "CarenDMR-Setup"
HOTSPOT_PASSWORD = "carendmr"
HOTSPOT_IFACE = "wlan0"
HOTSPOT_CONNECTION = "Hotspot"   # Standardname, den nmcli dem Hotspot gibt
HOTSPOT_ADDRESS = "10.42.0.1"    # feste Adresse im NetworkManager-„shared"-Modus
HOTSPOT_PORT = 8080

# (returncode, stdout, stderr)
CommandResult = tuple[int, str, str]
Runner = Callable[[Sequence[str]], CommandResult]


def _default_runner(args: Sequence[str]) -> CommandResult:
    proc = subprocess.run(list(args), capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


class WifiError(RuntimeError):
    """nmcli-Aufruf fehlgeschlagen (Klartext für die Konsole/Ansage)."""


class WifiManager:
    """Dünne, testbare Hülle um ``nmcli``."""

    def __init__(self, *, runner: Runner | None = None, iface: str = HOTSPOT_IFACE) -> None:
        self._run = runner or _default_runner
        self._iface = iface

    # ----------------------------------------------------- Lesen (ohne Änderung)
    def is_connected(self) -> bool:
        """True, wenn NetworkManager irgendeine aktive Verbindung meldet."""
        try:
            code, out, _ = self._run(["nmcli", "-t", "-f", "STATE", "general"])
        except FileNotFoundError:
            return False
        if code != 0 or not out.strip():
            return False
        state = out.strip().splitlines()[0].strip().lower()
        return state.startswith("connected")

    def connectivity(self) -> str:
        """nmcli-Konnektivität: full / limited / portal / none / unknown."""
        try:
            code, out, _ = self._run(["nmcli", "networking", "connectivity"])
        except FileNotFoundError:
            return "unknown"
        return out.strip().splitlines()[0].strip().lower() if (code == 0 and out.strip()) else "unknown"

    def scan_ssids(self) -> list[str]:
        """Sichtbare WLAN-Namen (ohne Duplikate, leere raus)."""
        try:
            code, out, _ = self._run(["nmcli", "-t", "-f", "SSID", "device", "wifi", "list"])
        except FileNotFoundError:
            return []
        if code != 0:
            return []
        seen: list[str] = []
        for line in out.splitlines():
            ssid = line.strip()
            if ssid and ssid not in seen:
                seen.append(ssid)
        return seen

    def current_ssid(self) -> str:
        """SSID des aktuell verbundenen WLANs (leer, wenn keins)."""
        try:
            code, out, _ = self._run(["nmcli", "-t", "-f", "ACTIVE,SSID", "device", "wifi"])
        except FileNotFoundError:
            return ""
        if code != 0:
            return ""
        for line in out.splitlines():
            if line.startswith("yes:"):
                return line.split(":", 1)[1].strip()
        return ""

    def hotspot_active(self) -> bool:
        try:
            code, out, _ = self._run(["nmcli", "-t", "-f", "NAME", "connection", "show", "--active"])
        except FileNotFoundError:
            return False
        if code != 0:
            return False
        return any(line.strip() == HOTSPOT_CONNECTION for line in out.splitlines())

    # --------------------------------------------------------- Ändern (nmcli)
    def start_hotspot(self, ssid: str = HOTSPOT_SSID, password: str = HOTSPOT_PASSWORD) -> None:
        try:
            code, out, err = self._run([
                "sudo", "nmcli", "device", "wifi", "hotspot",
                "ifname", self._iface, "ssid", ssid, "password", password,
            ])
        except FileNotFoundError as error:
            raise WifiError("nmcli ist nicht installiert.") from error
        if code != 0:
            raise WifiError(err.strip() or out.strip() or f"nmcli-Fehler {code}")

    def stop_hotspot(self) -> None:
        try:
            code, out, err = self._run(["sudo", "nmcli", "connection", "down", HOTSPOT_CONNECTION])
        except FileNotFoundError as error:
            raise WifiError("nmcli ist nicht installiert.") from error
        if code != 0:
            raise WifiError(err.strip() or out.strip() or f"nmcli-Fehler {code}")

    def connect(self, ssid: str, password: str = "") -> None:
        """Verbindet mit einem WLAN über ein eigenes, eindeutiges NM-Profil.

        Statt ``nmcli device wifi connect`` (das je nach Scan/vorhandenem Profil
        „key-mgmt: property is missing" wirft) legen wir ein Profil
        ``carendmr-<SSID>`` mit **explizit** gesetzter Verschlüsselung an. So wird
        ein bestehendes Profil der SSID nie angefasst und die Verschlüsselungsart
        fehlt garantiert nicht. Offenes Netz (leeres Passwort) ohne Security.
        """
        con_name = f"carendmr-{ssid}"
        # Nur ein EIGENES, evtl. übrig gebliebenes Profil entfernen (nie ein fremdes).
        try:
            self._run(["sudo", "nmcli", "connection", "delete", con_name])  # Ergebnis egal
        except FileNotFoundError as error:
            raise WifiError("nmcli ist nicht installiert.") from error
        add = [
            "sudo", "nmcli", "connection", "add", "type", "wifi",
            "con-name", con_name, "ifname", self._iface, "ssid", ssid,
            "connection.autoconnect", "yes",
        ]
        if password:
            add += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password]
        code, out, err = self._run(add)
        if code != 0:
            raise WifiError(err.strip() or out.strip() or f"nmcli-Fehler {code}")
        code, out, err = self._run(["sudo", "nmcli", "connection", "up", con_name])
        if code != 0:
            # Kaputtes/halbes Profil wieder entfernen, damit es nicht ständig
            # fehlschlagend autoconnektet.
            self._run(["sudo", "nmcli", "connection", "delete", con_name])
            raise WifiError(err.strip() or out.strip() or f"nmcli-Fehler {code}")


def hotspot_announcement(ssid: str = HOTSPOT_SSID, password: str = HOTSPOT_PASSWORD,
                         *, address: str = HOTSPOT_ADDRESS, port: int = HOTSPOT_PORT) -> str:
    """Hörbare Anleitung, wenn kein WLAN da ist und der Hotspot läuft."""
    from carendmr.box.keypad.status_info import spoken_ip

    return (
        f"Kein WLAN gefunden. Ich öffne das Einrichtungs-Netz {ssid}. "
        f"Das Passwort ist {password}. Verbinde ein Handy oder einen Computer mit dem "
        f"Netz {ssid} und öffne im Browser die Adresse {spoken_ip(address)}, Port {port}."
    )


def _speak_best_effort(text: str) -> None:
    """Spricht den Text über espeak-ng, wenn möglich (Fehler werden ignoriert)."""
    try:
        subprocess.run(["espeak-ng", "-v", "de", text], capture_output=True, check=False)
    except Exception:
        pass


def run_wifi_status(project_root, *, manager: WifiManager | None = None,
                    out: Callable[[str], None] = print) -> int:
    """Nur anzeigen: verbunden? Konnektivität? sichtbare Netze? Ändert nichts."""
    wifi = manager or WifiManager()
    connected = wifi.is_connected()
    out(f"WLAN/Netz verbunden: {'ja' if connected else 'nein'}")
    out(f"Konnektivität: {wifi.connectivity()}")
    out(f"Hotspot aktiv: {'ja' if wifi.hotspot_active() else 'nein'}")
    ssids = wifi.scan_ssids()
    out("Sichtbare Netze: " + (", ".join(ssids) if ssids else "(keine gefunden)"))
    if not connected:
        out("Kein Netz aktiv – zum Einrichten: python main.py --box-wifi-hotspot")
    return 0


def run_start_hotspot(project_root, *, manager: WifiManager | None = None,
                      speak: Callable[[str], None] = _speak_best_effort,
                      out: Callable[[str], None] = print) -> int:
    wifi = manager or WifiManager()
    if wifi.is_connected():
        out("Es besteht bereits eine Netzverbindung. Hotspot wird NICHT geöffnet "
            "(sonst würde die bestehende Verbindung getrennt).")
        return 0
    try:
        wifi.start_hotspot()
    except WifiError as error:
        out(f"Hotspot konnte nicht geöffnet werden: {error}")
        return 2
    message = hotspot_announcement()
    out(message)
    out(f"Hotspot läuft. Netzname {HOTSPOT_SSID}, Passwort {HOTSPOT_PASSWORD}, "
        f"Adresse http://{HOTSPOT_ADDRESS}:{HOTSPOT_PORT}")
    speak(message)
    return 0


def run_stop_hotspot(project_root, *, manager: WifiManager | None = None,
                     out: Callable[[str], None] = print) -> int:
    wifi = manager or WifiManager()
    try:
        wifi.stop_hotspot()
    except WifiError as error:
        out(f"Hotspot konnte nicht geschlossen werden: {error}")
        return 2
    out("Hotspot geschlossen. NetworkManager verbindet sich wieder mit bekannten WLANs.")
    return 0


def parse_wifi_file(text: str) -> tuple[str, str] | None:
    """Liest SSID + Passwort aus der Boot-WLAN-Datei.

    Erlaubt sind ``SSID=...``/``PASSWORT=...`` (oder mit ``:``) in beliebiger
    Reihenfolge, oder einfach zwei Zeilen: erste = Netzname, zweite = Passwort.
    Gibt ``None`` zurück, wenn kein Netzname erkennbar ist. Passwort darf leer sein
    (offenes Netz).
    """
    data: dict[str, str] = {}
    bare: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        sep = "=" if "=" in line else (":" if ":" in line else "")
        if sep:
            key, value = line.split(sep, 1)
            data[key.strip().lower()] = value.strip()
        else:
            bare.append(line)

    def pick(keys, index):
        for key in keys:
            if data.get(key):
                return data[key]
        return bare[index] if len(bare) > index else ""

    ssid = pick(("ssid", "netz", "netzname", "wlan"), 0).strip().strip('"')
    password = pick(("password", "passwort", "psk", "key"), 1).strip().strip('"')
    if not ssid:
        return None
    return ssid, password


def remove_boot_wifi_file(path: Path, *, runner: Runner | None = None) -> bool:
    """Löscht die WLAN-Datei; True, wenn sie danach weg ist.

    Erst direkt; fehlt das Recht (FAT-Partition gehört root), dann ``sudo -n rm -f --``
    – aber nur für die festen Pfade aus ``BOOT_WIFI_CANDIDATES``, die die sudo-Regel
    genau so erlaubt. Nie ein anderer Pfad, nie interaktiv.
    """
    path = Path(path)
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return True
    except OSError:
        pass
    # Immer mit Schrägstrichen vergleichen: unter Windows (Tests) würde str()
    # Backslashes liefern; am Pi ist as_posix() == str().
    posix = path.as_posix()
    if posix not in BOOT_WIFI_CANDIDATES:
        return False
    run = runner or _default_runner
    try:
        code, _, _ = run(["sudo", "-n", RM_PATH, "-f", "--", posix])
    except (FileNotFoundError, OSError):
        return False
    return code == 0 and not path.exists()


def apply_boot_wifi_file(
    *,
    candidates: Sequence[str] | None = None,
    manager: WifiManager | None = None,
    speak: Callable[[str], None] = _speak_best_effort,
    out: Callable[[str], None] = print,
    runner: Runner | None = None,
) -> bool:
    """Liest – falls vorhanden – die Boot-WLAN-Datei und verbindet darüber.

    Rückgabe True, wenn verbunden wurde (Datei dann gelöscht). Keine Datei → False
    (stiller No-Op). Bei Fehler bleibt die Datei liegen (zum Korrigieren) und es
    wird eine Ansage gemacht. Verbindet nie, ohne dass eine Datei da ist.
    """
    paths = [Path(p) for p in (candidates if candidates is not None else BOOT_WIFI_CANDIDATES)]
    path = next((p for p in paths if p.is_file()), None)
    if path is None:
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        out(f"WLAN-Datei {path} nicht lesbar: {error}")
        return False
    parsed = parse_wifi_file(text)
    if parsed is None:
        msg = ("Die WLAN-Datei konnte nicht gelesen werden. Erwartet werden Netzname "
               "und Passwort.")
        out(msg)
        speak(msg)
        return False
    ssid, password = parsed
    wifi = manager or WifiManager()
    # Schon mit genau diesem Netz verbunden? Dann NICHT neu verbinden (kein Blip,
    # kein Doppelprofil) – der Zweck der Datei (online sein) ist bereits erfüllt.
    if wifi.current_ssid() == ssid:
        msg = f"Schon mit WLAN {ssid} verbunden."
        if not remove_boot_wifi_file(path, runner=runner):
            out(f"{WIFI_FILE_NOT_DELETED} ({path})")
            msg = f"{msg} {WIFI_FILE_NOT_DELETED}"
        out(msg)
        speak(msg)
        return True
    out(f"WLAN-Datei gefunden: verbinde mit „{ssid}“ …")
    try:
        wifi.connect(ssid, password)
    except WifiError as error:
        msg = (f"Das WLAN {ssid} konnte nicht verbunden werden. Bitte Netzname und "
               f"Passwort in der Datei prüfen.")
        out(f"{msg} ({error})")
        speak(msg)
        return False
    # Erfolg: Passwort nicht im Klartext auf der Karte lassen.
    msg = f"Mit WLAN {ssid} verbunden."
    if not remove_boot_wifi_file(path, runner=runner):
        out(f"{WIFI_FILE_NOT_DELETED} ({path})")
        msg = f"{msg} {WIFI_FILE_NOT_DELETED}"
    out(msg)
    speak(msg)
    return True


def run_apply_wifi_file(project_root, *, manager: WifiManager | None = None,
                        out: Callable[[str], None] = print) -> int:
    applied = apply_boot_wifi_file(manager=manager, out=out)
    if not applied:
        out("Keine anwendbare WLAN-Datei gefunden (oder Verbindung nicht möglich). "
            f"Lege zum Einrichten eine Datei an: {BOOT_WIFI_CANDIDATES[0]} "
            "mit zwei Zeilen – Netzname und Passwort.")
    return 0
