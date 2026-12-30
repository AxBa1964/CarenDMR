"""Internet des DigiFunkPortable: WLAN oder LTE (0.2.1.421, Axel 25.12.2026).

Prinzip (Axel): Ist ein gespeichertes WLAN da, läuft alles darüber. Fällt es weg, übernimmt LTE.
Kommt das WLAN zurück, geht es wieder darüber.

Die Umschaltung macht das System selbst, nicht dieses Programm
(``packaging/install_portable_internet.sh``): LTE läuft als Dienst ``carendmr-lte`` (pppd über
``/dev/serial0``) ständig mit und trägt seinen Internetweg mit Metrik 900 ein, WLAN hat bei
NetworkManager Metrik 600 und damit Vorrang. Fällt das WLAN weg, verschwindet dessen Weg und
der LTE-Weg bleibt übrig.

Dieses Modul schaut nur nach (``ip route get``), welcher Weg gerade gilt, zeigt ihn oben in der
Anzeige („WLAN“, „LTE“, „offline“) und verbindet DMR neu, sobald der Weg wechselt. Das ist nötig,
weil der UDP-Kanal zu BrandMeister an die Absenderadresse des alten Wegs gebunden bleibt.
"""
from __future__ import annotations

import logging
import re
import subprocess
import threading
import time
from typing import Callable, Sequence

_log = logging.getLogger("carendmr.portable")

PROBE_ADDRESS = "9.9.9.9"     # nur für die Wegsuche im Kernel, es wird nichts gesendet
POLL_SECONDS = 5.0
WLAN, LTE, OFFLINE = "WLAN", "LTE", "offline"

_DEV = re.compile(r"\bdev\s+(\S+)")

Runner = Callable[[Sequence[str]], tuple[int, str]]


def _default_runner(args: Sequence[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return result.returncode, result.stdout


def path_of_device(device: str) -> str:
    """Schnittstelle → Anzeige: ppp*/wwan*/usb* = LTE, wlan* = WLAN, sonst der Name (z. B. eth0).

    ``usb0`` ist das LTE-Modul am USB-Kabel (RNDIS, 0.2.1.435)."""
    if not device:
        return OFFLINE
    if device.startswith(("ppp", "wwan", "usb")):
        return LTE
    if device.startswith("wlan"):
        return WLAN
    return device


def active_path(runner: Runner | None = None) -> str:
    """Weg, über den das Internet gerade läuft: „WLAN“, „LTE“ oder „offline“."""
    code, out = (runner or _default_runner)(["ip", "-o", "route", "get", PROBE_ADDRESS])
    if code != 0:
        return OFFLINE
    match = _DEV.search(out)
    return path_of_device(match.group(1) if match else "")


class InternetWatch:
    """Prüft alle paar Sekunden den Weg; bei einem Wechsel wird DMR neu verbunden."""

    def __init__(self, on_change: Callable[[str, str], None] | None = None, *,
                 probe: Callable[[], str] = active_path, interval: float = POLL_SECONDS,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._on_change = on_change
        self._probe = probe
        self._interval = interval
        self._sleep = sleep
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.path = ""            # noch nicht geprüft

    def check(self) -> str:
        """Einmal prüfen (auch für Tests); meldet einen Wechsel zwischen zwei echten Wegen."""
        try:
            new = self._probe()
        except Exception:
            new = OFFLINE
        old, self.path = self.path, new
        if old and old != new:
            _log.info("Internet: %s → %s", old, new)
            if new != OFFLINE and self._on_change is not None:
                try:
                    self._on_change(old, new)
                except Exception as error:
                    _log.warning("Neu verbinden nach Wegwechsel fehlgeschlagen: %s", error)
        return new

    def start(self) -> None:
        if self._thread is not None:
            return
        self.check()
        _log.info("Internet: %s", self.path)
        self._thread = threading.Thread(target=self._loop, name="portable-internet", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._stop.wait(self._interval)
            if not self._stop.is_set():
                self.check()

    def close(self) -> None:
        self._stop.set()


def reconnect_dmr(actions) -> Callable[[str, str], None]:
    """Neu verbinden, aber nie mitten im Senden (dann holt es der Verbindungswächter nach)."""

    def run(_old: str, _new: str) -> None:
        operation = getattr(actions, "operation", None)
        if operation is None or getattr(operation, "transmitting", False):
            if operation is not None:
                _log.info("Wegwechsel %s → %s während des Sendens: Neuanmeldung übernimmt der Wächter", _old, _new)
            return
        reconnect = getattr(operation, "reconnect", None)
        if not callable(reconnect):
            return

        def job() -> None:                 # Ergebnis ins Protokoll (0.2.1.448)
            started = time.monotonic()
            try:
                ok = reconnect()
            except Exception as error:
                _log.warning("Neuanmeldung bei BrandMeister nach Wegwechsel %s → %s: Fehler %s", _old, _new, error)
                return
            seconds = time.monotonic() - started
            if ok is False:
                _log.warning("Neuanmeldung bei BrandMeister nach Wegwechsel %s → %s fehlgeschlagen (%.1f s)"
                             " – der Verbindungswächter versucht es weiter", _old, _new, seconds)
            else:
                _log.info("Neuanmeldung bei BrandMeister nach Wegwechsel %s → %s erfolgreich (%.1f s)",
                          _old, _new, seconds)
        threading.Thread(target=job, name="portable-reconnect", daemon=True).start()

    return run


# ------------------------------------------------------------------ Seite „Verbindung“ (0.2.1.422)
INFO_SECONDS = 5.0
LTE_SERVICE = "carendmr-lte"


def wifi_name(runner: Runner | None = None) -> str:
    """Name der aktiven WLAN-Verbindung bei NetworkManager, sonst leer."""
    code, out = (runner or _default_runner)(["nmcli", "-t", "-g", "GENERAL.CONNECTION", "device", "show", "wlan0"])
    name = out.strip() if code == 0 else ""
    return "" if name in ("", "--") else name


def ipv4_of(device: str, runner: Runner | None = None) -> str:
    code, out = (runner or _default_runner)(["ip", "-o", "-4", "addr", "show", "dev", device])
    match = re.search(r"\binet\s+([0-9.]+)", out) if code == 0 else None
    return match.group(1) if match else ""


def lte_service_state(runner: Runner | None = None) -> str:
    code, out = (runner or _default_runner)(["systemctl", "is-active", LTE_SERVICE])
    state = out.strip()
    if state == "active":
        return "Dienst läuft"
    if state in ("inactive", "failed", "activating"):
        return {"inactive": "Dienst aus", "failed": "Dienst gestört", "activating": "startet"}[state]
    return "nicht eingerichtet"


def connection_lines(path: str, runner: Runner | None = None) -> tuple[tuple[str, str], ...]:
    """Zeilen der Seite „Verbindung“: aktiver Weg, WLAN, LTE."""
    wifi = wifi_name(runner)
    wifi_ip = ipv4_of("wlan0", runner) if wifi else ""
    lte_ip = ipv4_of("ppp0", runner)
    lte = f"verbunden {lte_ip}" if lte_ip else lte_service_state(runner)
    return (("Internet über", path or OFFLINE),
            ("WLAN", f"{wifi} {wifi_ip}".strip() if wifi else "nicht verbunden"),
            ("LTE", lte))


class ConnectionInfo:
    """Zeilen für die Seite „Verbindung“, im Hintergrund höchstens alle 5 s neu gelesen."""

    def __init__(self, watch: InternetWatch | None = None, *,
                 lines: Callable[[str], tuple] = connection_lines,
                 clock: Callable[[], float] = time.monotonic,
                 run: Callable[[Callable[[], None]], None] | None = None) -> None:
        self._watch = watch
        self._lines = lines
        self._clock = clock
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._cached: tuple = (("Internet über", "..."),)
        self._at = -1e9
        self._busy = False

    def lines(self) -> tuple:
        if not self._busy and self._clock() - self._at >= INFO_SECONDS:
            self._busy = True
            self._at = self._clock()

            def job() -> None:
                try:
                    self._cached = self._lines(self._watch.path if self._watch is not None else "")
                except Exception as error:
                    _log.warning("Verbindungsanzeige: %s", error)
                finally:
                    self._busy = False
            self._run(job)
        return self._cached
