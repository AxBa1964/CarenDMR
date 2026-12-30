"""LTE-Seite des DigiFunkPortable: Internet-Modus und LTE-Zustand (0.2.1.424, Axel 25.12.2026).

Drei Modi, einstellbar am Gerät (Einstellungen → Verbindung → LTE …):

- **Automatisch** (Vorgabe): LTE-Dienst läuft mit, WLAN an – ein bekanntes WLAN hat Vorrang
  (Metrik 600 gegen 900, siehe ``internet.py``).
- **Nur WLAN**: LTE-Dienst aus (spart Mobildaten und Strom).
- **Nur LTE**: WLAN-Funk aus, LTE an. Achtung: trennt SSH über WLAN – deshalb zweimal tippen.

Der Modus steckt im System selbst und überlebt einen Neustart: LTE über ``systemctl enable/disable``
des Dienstes ``carendmr-lte``, WLAN über ``nmcli radio wifi`` (NetworkManager merkt es sich). Die nötigen
Rechte richtet ``install_portable_internet.sh`` ein (sudoers nur für diese Befehle).

Empfangsstärke und Anbieter lassen sich nicht laufend abfragen, solange pppd die serielle Schnittstelle
belegt (das Modul hat nur diesen einen Anschluss). Seit 0.2.1.448 zeigt die Zeile „Empfang“ den Wert der
letzten Einwahl oder von „LTE prüfen“ (``lte_signal.py``), mit USB-Kabel live.

Seit 0.2.1.435 (Pi 4, vorbereitet für das USB-Kabel):

- **LTE über USB**: Ist ``usb0`` verbunden (Profil ``carendmr-lte-usb``), zeigt der Zustand „über USB“ und
  die Datenmenge von usb0. „Nur WLAN“ trennt auch usb0, die anderen Modi lassen es zu.
- **Hotspot** (vierter Modus, zweimal tippen): WLAN wird Zugangspunkt (Profil ``carendmr-hotspot``),
  Internet über LTE. Solange er läuft, ist das Gerät in keinem anderen WLAN; ein anderer Modus oder
  ein Neustart beendet ihn (das Profil startet nie von selbst). Netzname und Kennwort stehen auf der Seite.
"""
from __future__ import annotations

import logging
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Sequence

_log = logging.getLogger("carendmr.portable")

SERVICE = "carendmr-lte"
CHATSCRIPT = Path("/etc/chatscripts/carendmr-lte")
STATS = Path("/sys/class/net/ppp0/statistics")
USB_STATS = Path("/sys/class/net/usb0/statistics")
USB_PROFILE = "carendmr-lte-usb"
HOTSPOT_PROFILE = "carendmr-hotspot"
AUTO, WLAN_ONLY, LTE_ONLY, HOTSPOT = "auto", "wlan", "lte", "hotspot"
MODES = ((AUTO, "Automatisch"), (WLAN_ONLY, "Nur WLAN"), (LTE_ONLY, "Nur LTE"), (HOTSPOT, "Hotspot"))
CONFIRM_MODES = (LTE_ONLY, HOTSPOT)     # trennen SSH über WLAN → zweimal tippen
INFO_SECONDS = 5.0

Runner = Callable[[Sequence[str]], tuple[int, str]]


def _default_runner(args: Sequence[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def _unknown_profile(text: str) -> bool:
    low = text.lower()
    return "unknown connection" in low or "not found" in low or "no such connection" in low


def mode_from(lte_enabled: bool, wifi_on: bool, hotspot: bool = False) -> str:
    if hotspot:
        return HOTSPOT
    if lte_enabled and not wifi_on:
        return LTE_ONLY
    if not lte_enabled:
        return WLAN_ONLY
    return AUTO


def read_apn(path: Path = CHATSCRIPT) -> str:
    try:
        found = re.search(r'CGDCONT=1,"IP","([^"]*)"', path.read_text(encoding="utf-8"))
    except OSError:
        return ""
    return found.group(1) if found else ""


def megabytes(value: int) -> str:
    return f"{value / 1_000_000:.1f}".replace(".", ",") + " MB"


def data_used(stats: Path = STATS) -> str:
    try:
        rx = int((stats / "rx_bytes").read_text().strip())
        tx = int((stats / "tx_bytes").read_text().strip())
    except (OSError, ValueError):
        return "-"
    return f"empf. {megabytes(rx)} / ges. {megabytes(tx)}"


class PortableLte:
    def __init__(self, *, runner: Runner | None = None, clock: Callable[[], float] = time.monotonic,
                 run: Callable[[Callable[[], None]], None] | None = None,
                 chatscript: Path = CHATSCRIPT, stats: Path = STATS, usb_stats: Path = USB_STATS,
                 signal=None) -> None:
        self._runner = runner or _default_runner
        self._clock = clock
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._chatscript = chatscript
        self._stats = stats
        self._usb_stats = usb_stats
        if signal is None:                 # Empfang: Balken und „LTE prüfen“ (0.2.1.448)
            from .lte_signal import LteSignal

            signal = LteSignal(run=self._run)
        self.signal = signal
        self.hotspot = ("", "")         # (Netzname, Kennwort), solange der Hotspot läuft
        self.busy = False
        self.message = ""
        self.mode = ""                 # leer = noch nicht gelesen
        self.installed = False
        self._lines: tuple = (("Zustand", "..."),)
        self._at = -1e9
        self._reading = False

    # ----------------------------------------------------------- Lesen
    def _ok(self, *args: str) -> tuple[bool, str]:
        code, out = self._runner(list(args))
        return code == 0, out.strip()

    def read(self) -> None:
        _ok, enabled = self._ok("systemctl", "is-enabled", SERVICE)
        _ok, active = self._ok("systemctl", "is-active", SERVICE)
        _ok, radio = self._ok("nmcli", "radio", "wifi")
        _ok, connections = self._ok("nmcli", "-t", "-f", "NAME", "connection", "show", "--active")
        hotspot_on = HOTSPOT_PROFILE in connections.splitlines()
        self.installed = enabled in ("enabled", "disabled")
        self.mode = mode_from(enabled == "enabled", radio != "disabled", hotspot_on) if self.installed else ""
        _ok, addr = self._ok("ip", "-o", "-4", "addr", "show", "dev", "ppp0")
        ip = re.search(r"\binet\s+([0-9.]+)", addr)
        _ok, usb_addr = self._ok("ip", "-o", "-4", "addr", "show", "dev", "usb0")
        usb_ip = re.search(r"\binet\s+([0-9.]+)", usb_addr)
        if not self.installed:
            state = "nicht eingerichtet"
        elif usb_ip:
            state = f"über USB {usb_ip.group(1)}"
        elif ip:
            state = f"verbunden {ip.group(1)}"
        else:
            state = {"active": "wählt ein ...", "activating": "startet ...", "failed": "gestört"}.get(active, "aus")
        stats = self._usb_stats if usb_ip else self._stats
        lines = [("Zustand", state), ("Empfang", self.signal.line() if self.installed else "-"),
                 ("APN", read_apn(self._chatscript) or "-"),
                 ("Daten", data_used(stats) if (ip or usb_ip) else "-")]
        self.hotspot = self._hotspot_info() if hotspot_on else ("", "")
        if hotspot_on:                     # Platz für die Knöpfe: APN dann nur unter „LTE prüfen“
            lines = [line for line in lines if line[0] != "APN"]
            lines += [("Hotspot", self.hotspot[0] or "?"), ("Kennwort", self.hotspot[1] or "?")]
        self._lines = tuple(lines)

    def _hotspot_info(self) -> tuple[str, str]:
        _ok, ssid = self._ok("nmcli", "-g", "802-11-wireless.ssid", "connection", "show", HOTSPOT_PROFILE)
        ok, psk = self._ok("nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show",
                           HOTSPOT_PROFILE)
        if not ok or not psk:
            ok, psk = self._ok("sudo", "-n", "nmcli", "-s", "-g", "802-11-wireless-security.psk",
                               "connection", "show", HOTSPOT_PROFILE)
        return ssid.strip(), (psk.strip() if ok else "")

    def lines(self) -> tuple:
        if not self._reading and self._clock() - self._at >= INFO_SECONDS:
            self._reading, self._at = True, self._clock()

            def job() -> None:
                try:
                    self.read()
                except Exception as error:
                    _log.warning("LTE-Anzeige: %s", error)
                finally:
                    self._reading = False
            self._run(job)
        return self._lines

    # ----------------------------------------------------------- Ändern
    def _sudo(self, *args: str) -> None:
        code, out = self._runner(["sudo", "-n", *args])
        if code != 0:
            raise RuntimeError(out.splitlines()[-1] if out.strip() else f"Fehler {code}")

    def _nm(self, *args: str) -> tuple[int, str]:
        """nmcli ohne, sonst mit sudo -n; fehlt ein Profil (kein USB/Hotspot eingerichtet), nur Rückgabe."""
        code, out = self._runner(["nmcli", *args])
        if code != 0 and not _unknown_profile(out):
            code, out = self._runner(["sudo", "-n", "nmcli", *args])
        return code, out

    def _wifi(self, on: bool) -> None:
        code, _out = self._runner(["nmcli", "radio", "wifi", "on" if on else "off"])
        if code != 0:
            self._sudo("nmcli", "radio", "wifi", "on" if on else "off")

    def set_mode(self, mode: str) -> bool:
        if self.busy or mode not in dict(MODES):
            return False
        self.busy, self.message = True, "Stelle um ..."

        def job() -> None:
            try:
                if mode != HOTSPOT:
                    self._nm("connection", "down", HOTSPOT_PROFILE)        # läuft er, ist er jetzt aus
                if mode in (AUTO, LTE_ONLY, HOTSPOT):
                    self._sudo("systemctl", "enable", "--now", SERVICE)
                    self._nm("connection", "modify", USB_PROFILE, "connection.autoconnect", "yes")
                else:
                    self._sudo("systemctl", "disable", "--now", SERVICE)
                    self._nm("connection", "modify", USB_PROFILE, "connection.autoconnect", "no")
                    self._nm("connection", "down", USB_PROFILE)
                self._wifi(mode != LTE_ONLY)
                if mode == HOTSPOT:
                    code, out = self._nm("connection", "up", HOTSPOT_PROFILE)
                    if code != 0:
                        raise RuntimeError("Hotspot nicht eingerichtet (Abschn. 17)" if _unknown_profile(out)
                                           else "Hotspot startet nicht")
                self.message = f"Modus: {dict(MODES)[mode]}"
                _log.info("Internet-Modus: %s", mode)
            except Exception as error:
                self.message = f"Nicht möglich: {error}"[:120]
                _log.warning("Internet-Modus nicht gesetzt: %s", error)
            finally:
                self._at = -1e9
                self.busy = False
                try:
                    self.read()
                except Exception:
                    pass
        self._run(job)
        return True
