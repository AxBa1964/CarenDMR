"""Status-Angaben der Box für die Ansagen „Wo bin ich" und „voller Status".

Liest Version, IP-Adresse, WLAN-Name und Web-Adresse. Die Kommandos sind
injizierbar, damit das ohne echten Pi testbar ist.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from carendmr.version import __version__

WEB_ADDRESS = "carendmr-box.local, Port 8080"

# Ein Kommando-Runner liefert die (getrimmte) Ausgabe oder "" bei Fehler.
Runner = Callable[[list[str]], str]


def spoken_ip(ip: str) -> str:
    """IP-Adresse hörbar machen: Punkte als „Punkt" ansagen, Blöcke als Zahlen.

    „192.168.178.2" → „192 Punkt 168 Punkt 178 Punkt 2".
    """
    return " Punkt ".join(ip.split(".")) if ip else ip


def _default_runner(command: list[str]) -> str:
    import subprocess

    try:
        # UTF-8 fest (Pi-Ausgabe ist UTF-8); am Windows-PC (Simulator) kommt die
        # Fehlermeldung von ``hostname`` in der OEM-Codepage – nie abstürzen.
        result = subprocess.run(command, capture_output=True, text=True, timeout=5.0,
                                encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return ""
    return (result.stdout or "").strip()


@dataclass(frozen=True)
class BoxStatus:
    version: str
    ip_address: str
    wifi_name: str
    web_address: str = WEB_ADDRESS

    def spoken(self) -> str:
        ip = spoken_ip(self.ip_address) or "unbekannt"
        wifi = self.wifi_name or "unbekannt"
        return (f"Version {self.version}. WLAN {wifi}. "
                f"IP-Adresse {ip}. Web-Verwaltung {self.web_address}.")


def _is_ip(text: str) -> bool:
    import ipaddress

    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def box_status(*, runner: Runner | None = None) -> BoxStatus:
    run = runner or _default_runner
    # Nur echte Adressen übernehmen: am Windows-PC (Simulator) antwortet
    # ``hostname -I`` mit einer Fehlermeldung statt einer IP (0.2.1.363).
    ip = [token for token in run(["hostname", "-I"]).split() if _is_ip(token)]
    wifi = run(["iwgetid", "-r"])
    return BoxStatus(
        version=__version__,
        ip_address=ip[0] if ip else "",
        wifi_name=wifi,
    )
