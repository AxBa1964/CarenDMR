"""Bluetooth-Headset für DigiFunk (Qt-frei, Idee 18, 0.2.1.268).

Koppeln und Verbinden über ``bluetoothctl`` (BlueZ, auf Pi OS vorhanden) – ohne
eigenes Bluetooth-Paket. Danach erscheint das Headset als Audiogerät; Mikrofon und
Lautsprecher wählt man wie sonst unter Menü → Audio.

**Nicht belegt** (Pi-Test): ob das Headset unter Pi OS als Mikrofon (Headset-Profil)
und Lautsprecher in DigiFunk auftaucht und wie gut der Ton im Headset-Betrieb ist
(Bluetooth-Headset-Profil: nur Schmalband, für DMR mit 8 kHz reicht das).

Headset-Taste als PTT: Die Taste kommt (wenn überhaupt) als Medientaste
(Play/Pause) bei DigiFunk an – nur kurz gedrückt, nicht gehalten. Deshalb
**umschalten**: einmal drücken = senden, nochmal = aufhören. Das Sendezeitlimit
des Funkkerns gilt wie immer. Ob die Taste ankommt, ist nicht belegt (Pi-Test).
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable

SCAN_SECONDS = 10
COMMAND_TIMEOUT = 25
_DEVICE = re.compile(r"Device\s+([0-9A-F]{2}(?::[0-9A-F]{2}){5})\s*(.*)$", re.IGNORECASE)
_MAC = re.compile(r"^[0-9A-F]{2}(?::[0-9A-F]{2}){5}$", re.IGNORECASE)
HEADSET_MODES = ("off", "toggle")


class BluetoothError(RuntimeError):
    """Klartext für die Anzeige."""


@dataclass(frozen=True)
class BtDevice:
    mac: str
    name: str = ""
    paired: bool = False
    connected: bool = False

    def label(self) -> str:
        return self.name or self.mac


def parse_devices(text: str) -> list[tuple[str, str]]:
    """Zeilen „Device AA:BB:… Name“ → [(MAC, Name)] (ohne doppelte)."""
    found: dict[str, str] = {}
    for line in str(text or "").splitlines():
        match = _DEVICE.search(line)
        if match is not None:
            mac = match.group(1).upper()
            name = match.group(2).strip()
            if name.replace("-", ":").upper() == mac:
                name = ""                    # unbekannte Geräte heißen wie ihre Adresse
            found.setdefault(mac, name)
            if name and not found[mac]:
                found[mac] = name
    return list(found.items())


def parse_info(text: str) -> dict[str, str]:
    values = {}
    for line in str(text or "").splitlines():
        key, sep, value = line.strip().partition(":")
        if sep and key and " " not in key.strip():
            values[key.strip()] = value.strip()
    return values


class BluetoothManager:
    def __init__(self, run: Callable[..., subprocess.CompletedProcess] | None = None,
                 which: Callable[[str], str | None] = shutil.which) -> None:
        self._run = run or subprocess.run
        self._which = which

    def available(self) -> bool:
        return self._which("bluetoothctl") is not None

    def _ctl(self, *args: str, timeout: float = COMMAND_TIMEOUT) -> str:
        if not self.available():
            raise BluetoothError("bluetoothctl fehlt – Bluetooth ist auf diesem Gerät nicht eingerichtet.")
        try:
            result = self._run(["bluetoothctl", *args], capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise BluetoothError("Bluetooth antwortet nicht.") from None
        except OSError as error:
            raise BluetoothError(f"Bluetooth nicht nutzbar: {error}") from None
        return f"{result.stdout or ''}\n{result.stderr or ''}"

    @staticmethod
    def _check_mac(mac: str) -> str:
        mac = str(mac or "").strip().upper()
        if not _MAC.match(mac):
            raise BluetoothError("Ungültige Bluetooth-Adresse.")
        return mac

    # ------------------------------------------------------------ Abfragen
    def device(self, mac: str, name: str = "") -> BtDevice:
        info = parse_info(self._ctl("info", self._check_mac(mac)))
        return BtDevice(mac.upper(), info.get("Name", name) or name, info.get("Paired") == "yes",
                        info.get("Connected") == "yes")

    def paired(self) -> list[BtDevice]:
        text = self._ctl("devices", "Paired")
        pairs = parse_devices(text)
        if not pairs and "Invalid" in text:          # ältere BlueZ-Versionen
            pairs = parse_devices(self._ctl("paired-devices"))
        return [self.device(mac, name) for mac, name in pairs]

    def scan(self, seconds: int = SCAN_SECONDS) -> list[BtDevice]:
        """Suchen (Headset in den Kopplungsmodus bringen); gekoppelte zuerst."""
        self._ctl("power", "on")
        self._ctl("--timeout", str(int(seconds)), "scan", "on", timeout=seconds + COMMAND_TIMEOUT)
        known = {d.mac: d for d in self.paired()}
        found = list(known.values())
        for mac, name in parse_devices(self._ctl("devices")):
            if mac not in known:
                found.append(BtDevice(mac, name))
        return found

    # ------------------------------------------------------------ Aktionen
    def connect(self, mac: str) -> BtDevice:
        """Koppeln (falls nötig), vertrauen, verbinden – dann verbindet es sich künftig selbst."""
        mac = self._check_mac(mac)
        current = self.device(mac)
        if not current.paired:
            out = self._ctl("pair", mac)
            if "Failed" in out or "not available" in out:
                raise BluetoothError("Koppeln fehlgeschlagen – Headset im Kopplungsmodus?")
        self._ctl("trust", mac)
        out = self._ctl("connect", mac)
        result = self.device(mac, current.name)
        if not result.connected:
            raise BluetoothError("Verbinden fehlgeschlagen." + (" " + out.strip().splitlines()[-1]
                                                               if out.strip() else ""))
        return result

    def disconnect(self, mac: str) -> BtDevice:
        mac = self._check_mac(mac)
        self._ctl("disconnect", mac)
        return self.device(mac)

    def remove(self, mac: str) -> None:
        self._ctl("remove", self._check_mac(mac))


class HeadsetPtt:
    """Headset-Taste → Senden umschalten (``toggle``) oder aus."""

    def __init__(self, mode: Callable[[], str], transmitting: Callable[[], bool],
                 ptt_down: Callable[[], None], ptt_up: Callable[[], None]) -> None:
        self._mode = mode
        self._transmitting = transmitting
        self._down = ptt_down
        self._up = ptt_up

    def press(self) -> bool:
        """Taste gedrückt; True = verarbeitet."""
        if self._mode() != "toggle":
            return False
        if self._transmitting():
            self._up()
        else:
            self._down()
        return True
