"""WLAN am DigiFunkPortable: gespeicherte Netze, suchen, verbinden, speichern (0.2.1.423).

Wie beim DigiFunk (Axel 25.12.2026). Die eigentliche Arbeit macht ``carendmr.digifunk.wifi_profiles``
(nur ``nmcli``, Qt-frei): Profilname = Anzeigename, Rangfolge = ``autoconnect-priority`` (höher =
bevorzugt), ein neues Netz wird erst gespeichert, wenn die Testverbindung klappt, Kennwörter liegen
nur bei NetworkManager.

Alle nmcli-Aufrufe dauern (Suchen einige Sekunden, Verbinden bis 30 s) und laufen deshalb im
Hintergrund; die Seiten zeigen nur die zuletzt gelesenen Listen und ``message``.

Seit 0.2.1.431 (Axel 26.12.2026): „Nur LTE“ schaltet den WLAN-Funk ab. Die WLAN-Seiten erkennen das
(``radio_off``) und bieten „WLAN einschalten“; Verbinden und Suchen schalten den Funk vorher selbst ein
und warten, bis das WLAN bereit ist. nmcli-Fehler kommen auf Deutsch (``german_message``) und
vollständig als Hinweis unten auf der Seite (``toast``) statt gekürzt in der Kopfzeile.
"""
from __future__ import annotations

import logging
import subprocess
import threading
import time
from typing import Callable, Sequence

from carendmr.digifunk.wifi_profiles import (
    KIND_PRIORITY, WifiError, WifiProfiles, move, suggested_name,
)

_log = logging.getLogger("carendmr.portable")

KINDS = (("home", "Zuhause"), ("phone", "Handy"), ("club", "OV"), ("other", "Sonstiges"))
IFACE = "wlan0"
READY_SECONDS = 15.0           # nach dem Einschalten: so lange warten, bis wlan0 bereit ist
AUTOCONNECT_SECONDS = 30.0     # danach: so lange auf die automatische Verbindung warten
TOAST_SECONDS = 10.0           # Fehlerhinweis unten auf der Seite

RadioRunner = Callable[[Sequence[str]], tuple[int, str]]

# Englische nmcli-Meldungen → verständliches Deutsch (Reihenfolge: erstes Stichwort gewinnt).
_GERMAN = (
    (("wi-fi is disabled", "wireless is disabled", "radio", "no suitable device", "device is not available",
      "unavailable"), "WLAN ist ausgeschaltet. Bitte 'WLAN einschalten' tippen."),
    (("secrets were required", "no secrets", "802-11-wireless-security", "psk", "password", "4-way",
      "supplicant-disconnect"), "Kennwort falsch."),
    (("no network with ssid", "not found", "ssid-not-found"), "Netz nicht in Reichweite."),
    (("timeout", "timed out", "zeitüberschreitung"), "Netz antwortet nicht (Zeitüberschreitung)."),
    (("ip configuration", "ip-config", "dhcp"), "Keine IP-Adresse vom Netz bekommen."),
    (("not authorized", "insufficient privileges", "permission denied"),
     "Keine Berechtigung. Bitte install_portable_service.sh erneut ausführen."),
)


def german_message(text: str) -> str:
    """nmcli-Fehler in eine deutsche, vollständige Meldung übersetzen; Deutsches bleibt."""
    raw = str(text or "").strip()
    low = raw.lower()
    for words, german in _GERMAN:
        if any(word in low for word in words):
            return german
    if "connection activation failed" in low or low.startswith("error"):
        return "Verbinden hat nicht geklappt."
    return raw or "Nicht möglich."


def _radio_runner(args: Sequence[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)
    return result.returncode, (result.stdout or "") + (result.stderr or "")


class PortableWifi:
    def __init__(self, profiles: WifiProfiles | None = None, *,
                 run: Callable[[Callable[[], None]], None] | None = None,
                 radio: RadioRunner | None = None, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._wifi = profiles or WifiProfiles()
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._radio = radio or _radio_runner
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self.busy = False
        self.radio_off = False         # WLAN-Funk aus (Modus „Nur LTE“, 0.2.1.431)
        self._toast = ""
        self._toast_at = -1e9
        self.message = ""
        self.saved: list = []          # WifiProfile, bevorzugtes zuerst
        self.found: list = []          # WifiNetwork, stärkstes zuerst
        self.scanned = False

    # ----------------------------------------------------------- Hintergrund
    def _start(self, text: str | None, job: Callable[[], str | None]) -> bool:
        """``text`` None = stiller Lauf (alte Meldung bleibt stehen)."""
        with self._lock:
            if self.busy:
                return False
            self.busy = True
            if text is not None:
                self.message = text
                self._toast = ""               # neuer Versuch: alter Fehlerhinweis weg

        def wrapped() -> None:
            try:
                done = job()
                if done is not None:
                    self.message = done
            except WifiError as error:
                self._fail(str(error))
            except Exception as error:
                self._fail(f"Nicht möglich: {error}")
                _log.warning("WLAN: %s", error)
            finally:
                self.busy = False
        self._run(wrapped)
        return True

    def _reload(self) -> None:
        self.saved = self._wifi.profiles(self.found if self.scanned else None)

    def _fail(self, text: str) -> None:
        """Fehler: kurz in der Kopfzeile, vollständig unten auf der Seite."""
        german = german_message(text)
        _log.info("WLAN: %s (%s)", german, text)
        self.message = "Fehler"
        self._toast, self._toast_at = german, self._clock()

    def toast(self) -> str:
        """Fehlerhinweis der letzten ``TOAST_SECONDS`` oder leer."""
        if self._toast and self._clock() - self._toast_at < TOAST_SECONDS:
            return self._toast
        return ""

    def dismiss_toast(self) -> None:
        self._toast = ""

    # ----------------------------------------------------------- WLAN-Funk (0.2.1.431)
    def _read_radio(self) -> None:
        code, out = self._radio(["nmcli", "radio", "wifi"])
        if code == 0:
            self.radio_off = out.strip().lower().startswith("disabled")

    def _device_state(self) -> str:
        code, out = self._radio(["nmcli", "-t", "-f", "DEVICE,STATE", "device"])
        if code != 0:
            return ""
        for line in out.splitlines():
            device, _sep, state = line.partition(":")
            if device == IFACE:
                return state.strip().lower()
        return ""

    def _radio_on(self) -> None:
        """WLAN-Funk einschalten (ohne, sonst mit sudo -n) und warten, bis wlan0 bereit ist."""
        code, out = self._radio(["nmcli", "radio", "wifi", "on"])
        if code != 0:
            code, out = self._radio(["sudo", "-n", "nmcli", "radio", "wifi", "on"])
            if code != 0:
                raise WifiError(out.strip().splitlines()[-1] if out.strip() else "WLAN lässt sich nicht einschalten")
        self.radio_off = False
        _log.info("WLAN-Funk eingeschaltet")
        deadline = self._clock() + READY_SECONDS
        while self._clock() < deadline:
            state = self._device_state()
            if state and not state.startswith("unavailable"):
                return
            self._sleep(0.5)

    def _ensure_radio(self) -> None:
        self._read_radio()
        if self.radio_off:
            self.message = "Schalte WLAN ein ..."
            self._radio_on()

    def _wait_connected(self) -> str:
        """Nach dem Einschalten: auf die automatische Verbindung zu einem gespeicherten Netz warten."""
        deadline = self._clock() + AUTOCONNECT_SECONDS
        while self._clock() < deadline:
            if self._device_state().startswith("connected"):
                break
            self._sleep(1.0)
        self._reload()
        active = next((p for p in self.saved if p.active), None)
        if active is not None:
            return f"Verbunden mit {active.name}"
        return "WLAN an - kein bekanntes Netz"

    def turn_on(self) -> bool:
        """Knopf „WLAN einschalten“: Funk an (Modus wieder Automatisch), suchen, verbinden lassen."""
        def job() -> str:
            self._radio_on()
            self.message = "WLAN sucht ..."
            try:
                self.found = self._wifi.scan()
                self.scanned = True
            except WifiError:
                pass
            return self._wait_connected()
        return self._start("Schalte WLAN ein ...", job)

    # ----------------------------------------------------------- Abfragen
    def refresh(self) -> bool:
        """Gespeicherte Netze und den WLAN-Funk neu lesen (beim Öffnen der Seite)."""
        def job() -> None:
            self._read_radio()
            self._reload()
        return self._start(None, job)

    def scan(self) -> bool:
        def job() -> str:
            self._ensure_radio()
            self.message = "Suche Netze ..."
            self.found = self._wifi.scan()
            self.scanned = True
            self._reload()
            return f"{len(self.found)} Netze gefunden" if self.found else "Kein Netz gefunden"
        return self._start("Suche Netze ...", job)

    # ----------------------------------------------------------- Ändern
    def connect(self, uuid: str) -> bool:
        profile = next((p for p in self.saved if p.uuid == uuid), None)
        name = profile.name if profile else "Netz"

        def job() -> str:
            self._ensure_radio()
            self.message = f"Verbinde mit {name} ..."
            self._wifi.connect(uuid)
            self._reload()
            return f"Verbunden mit {name}"
        return self._start(f"Verbinde mit {name} ...", job)

    def add(self, ssid: str, password: str, kind: str, security: str = "psk") -> bool:
        taken = [p.name for p in self.saved]
        name = suggested_name(kind, ssid, "de", taken)
        priority = KIND_PRIORITY.get(kind, KIND_PRIORITY["other"])

        def job() -> str:
            self._ensure_radio()
            self.message = f"Verbinde mit {ssid} ..."
            self._wifi.add(ssid, password, name, priority, security=security)
            self._reload()
            return f"Gespeichert als {name}"
        return self._start(f"Verbinde mit {ssid} ...", job)

    def remove(self, uuid: str) -> bool:
        def job() -> str:
            self._wifi.remove(uuid)
            self._reload()
            return "Netz gelöscht"
        return self._start("Lösche ...", job)

    def shift(self, uuid: str, delta: int) -> bool:
        """In der Rangfolge nach oben (−1) oder unten (+1)."""
        order = move([p.uuid for p in self.saved], uuid, delta)

        def job() -> str:
            self._wifi.set_order(order)
            self._reload()
            return "Reihenfolge gespeichert"
        return self._start("Speichere Reihenfolge ...", job)

    # ----------------------------------------------------------- Hilfen
    def profile(self, uuid: str):
        return next((p for p in self.saved if p.uuid == uuid), None)

    def network(self, ssid: str):
        return next((n for n in self.found if n.ssid == ssid), None)

    def profile_for_ssid(self, ssid: str):
        return next((p for p in self.saved if p.ssid == ssid), None)
