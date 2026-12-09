"""Fernwartung der Box über Tailscale (0.2.1.310).

Caren startet den Wartungsmodus selbst (Platz 4 + großer Kreis 3 s halten) – das
ist ihre Zustimmung. Erst dann geht Tailscale an und die Box ist von außen
erreichbar (Web-Verwaltung, Diagnose, SSH). Während der Wartung ist der Funk aus.
Beenden: derselbe Griff noch einmal, der Knopf in der Web-Verwaltung oder von
selbst, wenn sich niemand verbindet bzw. die Verbindung ruht.

Sicherheit in zwei Stufen:
- Außerhalb der Wartung ist Tailscale aus (``tailscale down``), die Box ist im
  Tailnet nicht erreichbar. Beim Start der Box wird das sicherheitshalber erzwungen.
- Die Web-Verwaltung weist Anfragen aus dem Tailscale-Netz ab, solange die
  Wartung nicht läuft; das Verwaltungskennwort gilt zusätzlich immer.
"""
from __future__ import annotations

import ipaddress
import json
import logging
import shutil
import subprocess
import threading
import time
from typing import Callable, Sequence

_log = logging.getLogger("carendmr.box.maintenance")

CommandResult = tuple[int, str, str]
Runner = Callable[[Sequence[str]], CommandResult]

# Adressbereiche, die Tailscale vergibt (CGNAT 100.64.0.0/10 und das eigene IPv6-Netz).
TAILSCALE_NETWORKS = (ipaddress.ip_network("100.64.0.0/10"),
                      ipaddress.ip_network("fd7a:115c:a1e0::/48"))

WAIT_TIMEOUT_SECONDS = 15 * 60.0   # so lange wartet die Box auf die erste Verbindung
IDLE_TIMEOUT_SECONDS = 30 * 60.0   # so lange darf eine Verbindung ruhen

HINT_START = "Fernwartung. Zum Starten beide Tasten 3 Sekunden weiter halten."
HINT_STOP = "Fernwartung beenden. Zum Bestätigen beide Tasten 3 Sekunden weiter halten."
START_TEXT = "Fernwartung startet. Die Funkverbindung wird unterbrochen."
READY_TEXT = ("Fernwartung bereit. Warte auf Verbindung. Zum Beenden Platz 4 und "
              "großen Kreis 3 Sekunden halten.")
FAILED_TEXT = "Fernwartung konnte nicht starten."
NOT_INSTALLED_TEXT = "Fernwartung ist auf dieser Box nicht eingerichtet."
BUSY_TEXT = "Fernwartung läuft. Der Funk ist aus. Zum Beenden Platz 4 und großen Kreis 3 Sekunden halten."
END_TEXT = "Fernwartung beendet. Die Box verbindet den Funk wieder."
END_NO_PEER_TEXT = "Niemand hat sich verbunden. Fernwartung beendet. Die Box verbindet den Funk wieder."
END_IDLE_TEXT = "Die Fernwartung war länger nicht aktiv und wird beendet. Die Box verbindet den Funk wieder."
END_REMOTE_TEXT = "Die Fernwartung wurde aus der Ferne beendet. Die Box verbindet den Funk wieder."


def is_tailscale_address(address: str | None) -> bool:
    """Kommt die Anfrage aus dem Tailscale-Netz?"""
    if not address:
        return False
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return any(ip in net for net in TAILSCALE_NETWORKS if ip.version == net.version)


def _default_runner(args: Sequence[str]) -> CommandResult:
    try:
        done = subprocess.run(list(args), capture_output=True, text=True, timeout=40)
    except (OSError, subprocess.SubprocessError) as error:
        return 1, "", str(error)
    return done.returncode, done.stdout, done.stderr


class TailscaleControl:
    """Dünne Hülle um das ``tailscale``-Kommando (ein/aus, Status, wer ist das)."""

    def __init__(self, *, runner: Runner | None = None, binary: str = "tailscale") -> None:
        self._run = runner or _default_runner
        self._binary = binary
        self._explicit_runner = runner is not None

    def installed(self) -> bool:
        if self._explicit_runner:
            return True
        return shutil.which(self._binary) is not None

    def up(self) -> None:
        # ``up`` ohne weitere Schalter: muss zu der einmaligen Anmeldung
        # (``sudo tailscale up``) passen, sonst verweigert Tailscale den Aufruf.
        code, _out, err = self._run(["sudo", "-n", self._binary, "up"])
        if code != 0:
            raise RuntimeError((err or "tailscale up fehlgeschlagen").strip())

    def down(self) -> None:
        code, _out, err = self._run(["sudo", "-n", self._binary, "down"])
        if code != 0:
            raise RuntimeError((err or "tailscale down fehlgeschlagen").strip())

    def status(self) -> dict:
        code, out, _err = self._run([self._binary, "status", "--json"])
        if code != 0 or not out.strip():
            return {}
        try:
            return json.loads(out)
        except ValueError:
            return {}

    def summary(self) -> tuple[str, str, str]:
        """(Zustand, Tailscale-IP, Name im Tailnet) – leer, wenn unbekannt."""
        data = self.status()
        state = str(data.get("BackendState", "") or "")
        me = data.get("Self") or {}
        ips = me.get("TailscaleIPs") or []
        ip = next((a for a in ips if ":" not in a), ips[0] if ips else "")
        name = str(me.get("DNSName", "") or "").rstrip(".")
        return state, ip, name

    def whois(self, address: str) -> str:
        """Anzeigename der Person hinter einer Tailscale-Adresse (leer, wenn unbekannt)."""
        code, out, _err = self._run([self._binary, "whois", "--json", address])
        if code != 0 or not out.strip():
            return ""
        try:
            data = json.loads(out)
        except ValueError:
            return ""
        profile = data.get("UserProfile") or {}
        name = str(profile.get("DisplayName") or "").strip()
        if not name:
            login = str(profile.get("LoginName") or "").strip()
            name = login.split("@", 1)[0]
        return name


class RemoteMaintenance:
    """Zustand der Fernwartung: aus → wartet → verbunden → aus."""

    OFF = "aus"
    STARTING = "startet"
    WAITING = "wartet"
    CONNECTED = "verbunden"

    def __init__(
        self,
        *,
        announce: Callable[[str], None],
        tailscale: TailscaleControl | None = None,
        before: Callable[[], None] | None = None,
        after: Callable[[], None] | None = None,
        background: Callable[[Callable[[], None]], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
        wait_timeout: float = WAIT_TIMEOUT_SECONDS,
        idle_timeout: float = IDLE_TIMEOUT_SECONDS,
    ) -> None:
        self._announce = announce
        self._ts = tailscale or TailscaleControl()
        self._before = before
        self._after = after
        self._background = background or (
            lambda f: threading.Thread(target=f, name="CarenDMR-Fernwartung", daemon=True).start())
        self._clock = clock
        self._wait_timeout = float(wait_timeout)
        self._idle_timeout = float(idle_timeout)
        self._lock = threading.Lock()
        self._state = self.OFF
        self._since = 0.0
        self._last_activity = 0.0
        self._peers: dict[str, str] = {}

    # ------------------------------------------------------------ Zustand
    @property
    def state(self) -> str:
        return self._state

    @property
    def active(self) -> bool:
        """Läuft die Wartung (auch während des Startens)? Dann ist der Funk aus."""
        return self._state != self.OFF

    @property
    def reachable(self) -> bool:
        """Darf jemand aus dem Tailscale-Netz zugreifen?"""
        return self._state in (self.WAITING, self.CONNECTED)

    def peers(self) -> list[str]:
        with self._lock:
            return [name or ip for ip, name in self._peers.items()]

    def summary(self) -> list[tuple[str, str]]:
        """Zeilen für die Diagnose-Seite."""
        rows = [("Fernwartung", self._state)]
        if self.reachable:
            rows.append(("Verbunden", ", ".join(self.peers()) or "noch niemand"))
        try:
            state, ip, name = self._ts.summary() if self._ts.installed() else ("nicht installiert", "", "")
        except Exception:
            state, ip, name = "", "", ""
        if state:
            rows.append(("Tailscale", state))
        if ip:
            rows.append(("Tailscale-Adresse", ip + (f" ({name})" if name else "")))
        return rows

    # ------------------------------------------------------- Tastengriff
    def hint(self) -> None:
        self._announce(HINT_STOP if self.active else HINT_START)

    def toggle(self) -> None:
        if self.active:
            self.stop(END_TEXT)
        else:
            self.start()

    def start(self) -> None:
        with self._lock:
            if self._state != self.OFF:
                return
            if not self._ts.installed():
                self._announce(NOT_INSTALLED_TEXT)
                return
            self._state = self.STARTING
            self._since = self._clock()
            self._peers = {}
        self._announce(START_TEXT)
        self._background(self._start_session)

    def _start_session(self) -> None:
        try:
            if self._before is not None:
                self._before()
        except Exception as error:
            _log.warning("Funk vor der Fernwartung nicht getrennt: %s", error)
        try:
            self._ts.up()
        except Exception as error:
            _log.warning("Tailscale nicht gestartet: %s", error)
            with self._lock:
                self._state = self.OFF
            self._announce(f"{FAILED_TEXT} {error}")
            self._run_after()
            return
        with self._lock:
            cancelled = self._state != self.STARTING
            if not cancelled:
                self._state = self.WAITING
        if cancelled:
            # Während des Startens abgebrochen: Tailscale wieder aus (der Funk
            # wird vom Abbruch selbst wieder verbunden).
            try:
                self._ts.down()
            except Exception as error:
                _log.warning("Tailscale nach Abbruch nicht beendet: %s", error)
            return
        with self._lock:
            now = self._clock()
            self._since = now
            self._last_activity = now
        _log.info("Fernwartung bereit")
        self._announce(READY_TEXT)

    def stop(self, text: str = END_TEXT) -> None:
        with self._lock:
            if self._state == self.OFF:
                return
            self._state = self.OFF
            self._peers = {}
        _log.info("Fernwartung beendet")
        self._announce(text)
        self._background(self._stop_session)

    def _stop_session(self) -> None:
        try:
            self._ts.down()
        except Exception as error:
            _log.warning("Tailscale nicht beendet: %s", error)
        self._run_after()

    def _run_after(self) -> None:
        if self._after is None:
            return
        try:
            self._after()
        except Exception as error:
            _log.warning("Nach der Fernwartung: %s", error)

    def ensure_closed(self) -> None:
        """Beim Start der Box: Tailscale sicher aus (Wartung überlebt keinen Neustart)."""
        if not self._ts.installed():
            return
        try:
            self._ts.down()
        except Exception as error:
            _log.warning("Tailscale beim Start nicht beendet: %s", error)

    # --------------------------------------------------- Web-Verwaltung
    def seen(self, address: str) -> None:
        """Eine Anfrage aus dem Tailscale-Netz: Aktivität merken, neue Gegenstelle ansagen."""
        with self._lock:
            if not self.reachable:
                return
            self._last_activity = self._clock()
            if address in self._peers:
                return
            self._peers[address] = ""
        try:
            name = self._ts.whois(address)
        except Exception:
            name = ""
        with self._lock:
            if address in self._peers:
                self._peers[address] = name
            self._state = self.CONNECTED if self._state == self.WAITING else self._state
        _log.info("Fernwartung verbunden: %s (%s)", name or "?", address)
        self._announce(f"Fernwartung verbunden mit {name}." if name else "Fernwartung verbunden.")

    def end_remote(self) -> None:
        self.stop(END_REMOTE_TEXT)

    # ------------------------------------------------------ Zeitlimit
    def tick(self) -> None:
        now = self._clock()
        with self._lock:
            state = self._state
            since, last = self._since, self._last_activity
        if state == self.WAITING and now - since >= self._wait_timeout:
            self.stop(END_NO_PEER_TEXT)
        elif state == self.CONNECTED and now - last >= self._idle_timeout:
            self.stop(END_IDLE_TEXT)
