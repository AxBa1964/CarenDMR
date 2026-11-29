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
from typing import Callable, Sequence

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
