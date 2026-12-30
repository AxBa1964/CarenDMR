"""LTE-Empfang des DigiFunkPortable: Balken in der Kopfzeile und Knopf „LTE prüfen“ (0.2.1.448).

Axel 30.12.2026: über LTE keine Verbindung, Feldstärke nirgends zu sehen. Die Prüfung am 30.12. von Hand
zeigte: Empfang (+CSQ 18), SIM, Netz und APN waren in Ordnung.

Über RX/TX gibt es nur **eine** Leitung zum Modul, und die belegt pppd, solange LTE steht. Deshalb:

- **Bei jeder Einwahl** fragt das Wählskript ``AT+CSQ`` und ``AT+COPS?`` ab; chat schreibt die Antworten in
  ``/run/carendmr-lte.report`` (``REPORT``). Daraus kommen die Balken – **grau**, weil der Wert nicht live ist.
- **„LTE prüfen“** (LTE-Seite) ruft ``/usr/local/sbin/carendmr-lte-pruefen pruefen`` auf: hält pppd kurz an,
  fragt SIM, Empfang, Netz, Anmeldung, Anbieter, APN und Datendienst ab und startet pppd wieder.
- **Mit USB-Kabel** (``/dev/ttyUSB1`` vorhanden) fragt ``… empfang`` alle 30 s nur die Feldstärke ab,
  ohne pppd anzufassen – die Balken werden farbig und laufen live mit.
"""
from __future__ import annotations

import logging
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

_log = logging.getLogger("carendmr.portable")

REPORT = Path("/run/carendmr-lte.report")
PROBE = "/usr/local/sbin/carendmr-lte-pruefen"
USB_AT_PORT = Path("/dev/ttyUSB1")
REPORT_SECONDS = 10.0          # Datei höchstens so oft lesen
LIVE_SECONDS = 30.0            # mit USB: so oft live abfragen

OPERATORS = {"26201": "Telekom", "26206": "Telekom", "26202": "Vodafone", "26204": "Vodafone",
             "26209": "Vodafone", "26203": "O2", "26207": "O2", "26208": "O2", "26277": "O2"}
REGISTRATION = {"0": "nicht angemeldet", "1": "angemeldet", "2": "sucht Netz ...", "3": "abgelehnt",
                "4": "unbekannt", "5": "angemeldet (Roaming)"}

_CSQ = re.compile(r"\+CSQ:\s*(\d+)\s*,")
_COPS = re.compile(r'\+COPS:\s*\d+\s*,\s*\d+\s*,\s*"([^"]*)"')
_CPIN = re.compile(r"\+CPIN:\s*([^\r\n]+)")
_CPSI = re.compile(r"\+CPSI:\s*([^\r\n]+)")
_CEREG = re.compile(r"\+CEREG:\s*\d+\s*,\s*(\d+)")
_CGDCONT = re.compile(r'\+CGDCONT:\s*1\s*,\s*"[^"]*"\s*,\s*"([^"]*)"')
_CGATT = re.compile(r"\+CGATT:\s*(\d)")

Runner = Callable[[Sequence[str]], tuple[int, str]]


def _default_runner(args: Sequence[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(list(args), capture_output=True, text=True, timeout=40)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return result.returncode, result.stdout


def bars_of(rssi: int | None) -> int:
    """+CSQ-Wert → 0–4 Balken (99 = kein Empfang). Axel 30.12.: 18 = 3 Balken."""
    if rssi is None or rssi == 99 or rssi < 2:
        return 0
    if rssi < 10:
        return 1
    if rssi < 15:
        return 2
    if rssi < 20:
        return 3
    return 4


def dbm_of(rssi: int) -> int:
    return -113 + 2 * rssi


def operator_name(code: str) -> str:
    code = code.strip()
    return OPERATORS.get(code, code)


def signal_text(rssi: int | None) -> str:
    if rssi is None:
        return "-"
    if rssi == 99:
        return "kein Empfang"
    return f"{bars_of(rssi)} von 4, {dbm_of(rssi)} dBm"


def last_csq(text: str) -> int | None:
    found = _CSQ.findall(text)
    return int(found[-1]) if found else None


def last_operator(text: str) -> str:
    found = _COPS.findall(text)
    return operator_name(found[-1]) if found else ""


@dataclass(frozen=True)
class ProbeResult:
    lines: tuple            # (Bezeichnung, Wert) für die Seite
    summary: str            # „LTE in Ordnung“ oder die wahrscheinliche Ursache
    ok: bool
    rssi: int | None


def parse_probe(text: str) -> ProbeResult:
    """Antworten von ``carendmr-lte-pruefen pruefen`` deuten (Werte wie am 30.12. von Hand)."""
    if "OK" not in text:
        return ProbeResult((("Modul", "antwortet nicht"),),
                           "Modul antwortet nicht: Leitung RX/TX oder Strom prüfen", False, None)
    lines: list[tuple[str, str]] = []
    problems: list[str] = []
    pin = _CPIN.search(text)
    sim = pin.group(1).strip() if pin else "?"
    if sim == "READY":
        lines.append(("SIM", "in Ordnung"))
    else:
        lines.append(("SIM", "fehlt" if not pin else sim))
        problems.append("SIM fehlt oder PIN aktiv" if not pin or "PIN" in sim else f"SIM: {sim}")
    rssi = last_csq(text)
    lines.append(("Empfang", signal_text(rssi)))
    if bars_of(rssi) == 0:
        problems.append("kein Empfang: Antenne an der LTE-Buchse?")
    elif bars_of(rssi) == 1:
        problems.append("Empfang sehr schwach: Antenne prüfen")
    cpsi = _CPSI.search(text)
    if cpsi:
        parts = [p.strip() for p in cpsi.group(1).split(",")]
        band = next((p.replace("EUTRAN-BAND", "Band ") for p in parts if p.startswith("EUTRAN-BAND")), "")
        if len(parts) >= 2 and parts[1].lower() == "online":
            lines.append(("Netz", f"{parts[0]} {band}".strip()))
        else:
            lines.append(("Netz", "kein Netz"))
            problems.append("kein Netz gefunden")
    reg = _CEREG.search(text)
    state = reg.group(1) if reg else ""
    if state:
        lines.append(("Anmeldung", REGISTRATION.get(state, state)))
        if state not in ("1", "5"):
            problems.append(f"Netz: {REGISTRATION.get(state, state)}")
    lines.sort(key=lambda line: ("SIM", "Empfang", "Netz", "Anbieter", "Anmeldung").index(line[0]))
    operator = last_operator(text)
    if operator:                       # Anbieter mit in die Zeile „Netz“ (Platz auf 480 × 320)
        for index, (label, value) in enumerate(lines):
            if label == "Netz" and value != "kein Netz":
                lines[index] = ("Netz", f"{value}, {operator}")
                break
        else:
            lines.append(("Anbieter", operator))
    apn = _CGDCONT.search(text)
    lines.append(("APN", apn.group(1) if apn else "?"))
    attach = _CGATT.search(text)
    if attach and attach.group(1) != "1":
        problems.append("Datendienst nicht verbunden")
    ok = not problems
    return ProbeResult(tuple(lines), "LTE in Ordnung" if ok else problems[0], ok, rssi)


class LteSignal:
    """Liefert die Balken für die Kopfzeile und führt „LTE prüfen“ aus."""

    def __init__(self, *, runner: Runner | None = None, clock: Callable[[], float] = time.monotonic,
                 run: Callable[[Callable[[], None]], None] | None = None, report: Path = REPORT,
                 usb_port: Path = USB_AT_PORT, wall: Callable[[], float] = time.time) -> None:
        self._runner = runner or _default_runner
        self._clock = clock
        self._wall = wall
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._report = report
        self._usb_port = usb_port
        self._read_at = -1e9
        self._live_at = -1e9
        self._live_busy = False
        self._report_value: tuple[int | None, float] = (None, 0.0)     # (CSQ, Zeit der Datei)
        self._live_value: tuple[int | None, float] = (None, -1e9)      # (CSQ, monotonic)
        self._probe_value: tuple[int | None, float] = (None, 0.0)      # (CSQ, Wanduhr)
        self.operator = ""
        self.busy = False
        self.message = ""
        self.result: ProbeResult | None = None

    # ----------------------------------------------------------- Balken
    def _read_report(self) -> None:
        if self._clock() - self._read_at < REPORT_SECONDS:
            return
        self._read_at = self._clock()
        try:
            stamp = self._report.stat().st_mtime
            text = self._report.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        rssi = last_csq(text)
        if rssi is not None:
            self._report_value = (rssi, stamp)
        operator = last_operator(text)
        if operator:
            self.operator = operator

    def _poll_live(self) -> None:
        if self._live_busy or self._clock() - self._live_at < LIVE_SECONDS:
            return
        self._live_busy, self._live_at = True, self._clock()

        def job() -> None:
            try:
                code, out = self._runner(["sudo", "-n", PROBE, "empfang"])
                rssi = last_csq(out) if code == 0 else None
                if rssi is not None:
                    self._live_value = (rssi, self._clock())
            finally:
                self._live_busy = False
        self._run(job)

    def value(self) -> tuple[int, bool] | None:
        """(Balken 0–4, live) oder None, wenn noch kein Wert da ist."""
        if self._usb_port.exists():
            self._poll_live()
            rssi, at = self._live_value
            if rssi is not None and self._clock() - at < 3 * LIVE_SECONDS:
                return bars_of(rssi), True
        self._read_report()
        rssi = self._newest()
        return None if rssi is None else (bars_of(rssi), False)

    def _newest(self) -> int | None:
        report, probe = self._report_value, self._probe_value
        if probe[0] is not None and probe[1] >= report[1]:
            return probe[0]
        return report[0]

    def line(self) -> str:
        """Zeile „Empfang“ der LTE-Seite."""
        live = self.value()
        rssi = self._live_value[0] if live and live[1] else self._newest()
        if rssi is None:
            return "noch nicht gemessen"
        if live and live[1]:
            return f"{signal_text(rssi)} (live)"
        report, probe = self._report_value, self._probe_value
        stamp = probe[1] if probe[0] is not None and probe[1] >= report[1] else report[1]
        source = "geprüft" if stamp == probe[1] and probe[0] is not None else "Einwahl"
        return f"{signal_text(rssi)} ({source} {time.strftime('%H:%M', time.localtime(stamp))})"

    # ----------------------------------------------------------- LTE prüfen
    def probe(self) -> bool:
        if self.busy:
            return False
        self.busy, self.message = True, "Prüfe ... (LTE kurz unterbrochen)"

        def job() -> None:
            try:
                code, out = self._runner(["sudo", "-n", PROBE, "pruefen"])
                if code != 0 and not out.strip():
                    self.result = None
                    self.message = "Prüfen nicht möglich: install_portable_internet.sh erneut ausführen"
                    return
                self.result = parse_probe(out)
                if self.result.rssi is not None:
                    self._probe_value = (self.result.rssi, self._wall())
                operator = last_operator(out)
                if operator:
                    self.operator = operator
                self.message = self.result.summary
                _log.info("LTE prüfen: %s (%s)", self.result.summary,
                          ", ".join(f"{k} {v}" for k, v in self.result.lines))
            except Exception as error:
                self.message = f"Prüfen fehlgeschlagen: {error}"[:100]
                _log.warning("LTE prüfen: %s", error)
            finally:
                self.busy = False
        self._run(job)
        return True
