"""Logbuch von DigiFunk (Qt-frei): QSO loggen → ADIF-Datei, ADIF-UDP, QRZ.com.

Nutzt die vorhandenen Bausteine des Desktops unverändert:
``QsoHistoryService`` (Empfangshistorie, „gearbeitet“, QRZ-LOGID),
``adif_udp`` (WSJT-X-kompatibles UDP) und ``qrz.logbook`` (QRZ.com Logbook API).
Die Einstellungen liegen in denselben Dateien wie beim Desktop
(``config/adif_udp.local.json``, ``config/qrz_logbook.local.json``) – der
QRZ-Schlüssel steht nur dort, nie im Protokoll oder in der Anzeige.

Ein Druck auf „QSO loggen“ markiert die Station als gearbeitet, hängt den
Datensatz an ``data/digifunk_qsos.adi`` an und schickt ihn an jedes
eingeschaltete Ziel (UDP sofort, QRZ im Hintergrund).
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from carendmr.adif_udp import AdifUdpConfig, AdifUdpError, AdifUdpService, build_adif
from carendmr.digifunk.menu_services import BackgroundJob
from carendmr.qrz.logbook import QrzLogbookConfig, QrzLogbookError, QrzLogbookService

_log = logging.getLogger("carendmr.digifunk")

ADIF_FILE = "digifunk_qsos.adi"
JOURNAL_FILE = "digifunk_logbuch.jsonl"   # alle geloggten QSOs, Reiter „Logbuch“ (0.2.1.317)
UDP_FILE = "adif_udp.local.json"
QRZ_FILE = "qrz_logbook.local.json"
STATION_LIMIT = 30
RELOG_GUARD_SECONDS = 300     # Taste/Sprache: dieselbe Station nicht zweimal in 5 Min.


class LogbookError(ValueError):
    """Klartext für die Anzeige (fehlendes Rufzeichen, falsche Eingabe …)."""


@dataclass(frozen=True)
class LogResult:
    callsign: str
    worked_at: str
    adif_file: Path | None
    udp: str = ""            # "" = aus, sonst "gesendet an host:port" oder Fehlertext
    udp_ok: bool = False
    qrz_started: bool = False
    errors: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class LoggedQso:
    """Ein geloggtes QSO (Reiter „Logbuch“, 0.2.1.317)."""
    callsign: str
    worked_at: str                 # ISO, UTC
    source_id: int = 0
    name: str = ""
    city: str = ""
    country: str = ""
    talkgroup: int = 0
    timeslot: int = 2
    adif: bool = True              # in die ADIF-Datei geschrieben
    qrz: bool = False              # QRZ.com-Übertragung gestartet
    network: str = "dmr"           # „ysf“: talkgroup = Reflektor (0.2.1.331)
    room: int | None = None        # YSF-Raum (DG-ID)


_ADIF_FIELD = re.compile(r"<([A-Za-z_]+):(\d+)(?::[A-Za-z])?>", re.IGNORECASE)


def parse_adif_records(text: str) -> list[dict[str, str]]:
    """Einfacher ADIF-Leser: Felder je Datensatz (Schlüssel groß)."""
    _head, sep, body = text.partition("<EOH>")
    if not sep:
        _head, sep, body = text.partition("<eoh>")
        if not sep:
            body = text
    records: list[dict[str, str]] = []
    current: dict[str, str] = {}
    pos = 0
    while True:
        match = _ADIF_FIELD.search(body, pos)
        end = re.search(r"<EOR>", body[pos:], re.IGNORECASE)
        if end is not None and (match is None or pos + end.start() < match.start()):
            if current:
                records.append(current)
            current = {}
            pos = pos + end.end()
            continue
        if match is None:
            break
        length = int(match.group(2))
        current[match.group(1).upper()] = body[match.end():match.end() + length]
        pos = match.end() + length
    return records


def delete_qrz_logids(api_key: str, logids: list[str], *, timeout: float = 15.0) -> None:
    """QSOs im QRZ-Logbuch löschen (``ACTION=DELETE``, ``LOGIDS``; Erfolg ``RESULT=OK``)."""
    from urllib.error import HTTPError, URLError
    from urllib.parse import parse_qs, urlencode
    from urllib.request import Request, urlopen

    from carendmr.qrz.logbook import QRZ_LOGBOOK_URL

    if not api_key:
        raise LogbookError("QRZ.com-Schlüssel fehlt.")
    body = urlencode({"KEY": api_key, "ACTION": "DELETE", "LOGIDS": ",".join(logids)}).encode("utf-8")
    request = Request(QRZ_LOGBOOK_URL, data=body, method="POST", headers={
        "User-Agent": "CarenDMR", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urlopen(request, timeout=timeout) as response:
            text = response.read().decode("utf-8", errors="replace")
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise LogbookError(f"QRZ.com ist nicht erreichbar: {error}") from error
    values = {k.upper(): v[-1] for k, v in parse_qs(text, keep_blank_values=True).items()}
    result = values.get("RESULT", "").upper()
    if result != "OK":
        reason = values.get("REASON", "") or result or "unbekannte Antwort"
        if result == "AUTH":
            reason = "Schlüssel ohne Berechtigung zum Löschen (QRZ-Abo nötig?)"
        raise LogbookError(f"QRZ.com: {reason}")


def is_callsign(text: str) -> bool:
    """Rufzeichen statt bloßer DMR-ID (unbekannte Stationen zeigen nur Ziffern)."""
    text = str(text or "").strip()
    return bool(text) and not text.isdigit() and any(c.isalpha() for c in text)


def parse_host_port(text: str) -> tuple[str, int]:
    """„192.168.1.20:2237“ oder „192.168.1.20“ (Port 2237) → (Adresse, Port)."""
    text = str(text or "").strip()
    if not text:
        raise LogbookError("Adresse fehlt.")
    host, sep, port_text = text.rpartition(":")
    if not sep:
        host, port_text = text, "2237"
    host = host.strip()
    if not host or " " in host:
        raise LogbookError("Adresse ist ungültig.")
    try:
        port = int(port_text)
    except ValueError as error:
        raise LogbookError("Port ist ungültig.") from error
    if not 1 <= port <= 65535:
        raise LogbookError("Port muss zwischen 1 und 65535 liegen.")
    return host, port


def mode_and_comment(network: str, talkgroup: int, timeslot: int, room: int | None = None) -> tuple[str, str]:
    """(Betriebsart, Kommentar): DMR mit TG/Zeitschlitz, YSF als C4FM mit Reflektor und Raum (0.2.1.331)."""
    if network == "ysf":
        comment = f"CarenDMR YSF {int(talkgroup or 0):05d}"
        if isinstance(room, int):
            comment += f" Raum {room}"
        return "C4FM", comment
    return "DMR", f"CarenDMR BrandMeister TG {int(talkgroup or 0)} TS{int(timeslot or 0)}"


def adif_header_and_record(adif_text: str) -> tuple[str, str]:
    header, _sep, record = adif_text.partition("<EOH>")
    return header + "<EOH>", record


class DigiLogbook:
    """QSOs loggen und an die eingeschalteten Ziele weitergeben."""

    def __init__(self, project_root: Path, history, *,
                 station_callsign: Callable[[], str] | None = None,
                 qrz: QrzLogbookService | None = None,
                 adif_udp: AdifUdpService | None = None,
                 run_async: Callable[[Callable[[], None]], None] | None = None,
                 network: str = "dmr") -> None:
        self.root = Path(project_root)
        self.history = history
        self.network = network          # „ysf“: Historie nach Rufzeichen, C4FM im ADIF (0.2.1.331)
        config = self.root / "config"
        self.udp_path = config / UDP_FILE
        self.qrz_path = config / QRZ_FILE
        self.adif_udp = adif_udp or AdifUdpService(self.udp_path)
        self.qrz = qrz or QrzLogbookService(self.qrz_path)
        self._station_callsign = station_callsign or self._load_station_callsign
        self.job = BackgroundJob(run_async)
        self.min_call_seconds: float = 1.0     # kurze Durchgänge ausblenden (0.2.1.244)
        # Sperrliste (0.2.1.257): blocked(source_id, callsign) → nicht zeigen, nicht loggen
        self.blocked: Callable[[int, str], bool] | None = None
        self._station_info = None

    @property
    def station_info(self):
        """Mehr zur Station: gearbeitet, Entfernung/Richtung (0.2.1.249)."""
        if self._station_info is None:
            from carendmr.digifunk.station_info import StationInfo

            self._station_info = StationInfo(self.root, self.history)
        return self._station_info

    # ------------------------------------------------------------ Angaben
    @property
    def adif_path(self) -> Path:
        return self.root / "data" / ADIF_FILE

    @property
    def journal_path(self) -> Path:
        return self.root / "data" / JOURNAL_FILE

    # ------------------------------------------------- Reiter „Logbuch“
    def logged_qsos(self, limit: int = 500) -> tuple[LoggedQso, ...]:
        """Alle geloggten QSOs, neueste zuerst (0.2.1.317).

        Quelle ist das Journal; QSOs von vor 0.2.1.317 stehen nur in der ADIF-Datei
        und werden von dort ergänzt.
        """
        entries: list[LoggedQso] = []
        try:
            for line in self.journal_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    entries.append(LoggedQso(**{k: raw[k] for k in LoggedQso.__dataclass_fields__ if k in raw}))
                except (ValueError, TypeError, KeyError):
                    continue
        except OSError:
            pass
        known = {(e.callsign, e.worked_at[:16]) for e in entries}
        for old in self._adif_entries():
            if (old.callsign, old.worked_at[:16]) not in known:
                entries.append(old)
        entries.sort(key=lambda e: e.worked_at, reverse=True)
        return tuple(entries[:limit])

    def _adif_entries(self) -> list[LoggedQso]:
        try:
            text = self.adif_path.read_text(encoding="utf-8")
        except OSError:
            return []
        result = []
        for record in parse_adif_records(text):
            call, date, time_on = record.get("CALL", ""), record.get("QSO_DATE", ""), record.get("TIME_ON", "")
            if not call or len(date) != 8:
                continue
            time_on = (time_on + "000000")[:6]
            try:
                at = datetime.strptime(date + time_on, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            comment = record.get("COMMENT", "")
            tg = re.search(r"TG (\d+) TS(\d)", comment)
            ysf = re.search(r"YSF (\d+)(?: Raum (\d+))?", comment)
            if ysf is not None or record.get("SUBMODE", "").upper() == "C4FM":
                result.append(LoggedQso(call.upper(), at.isoformat(), 0, record.get("NAME", ""), "",
                                        record.get("COUNTRY", ""), int(ysf.group(1)) if ysf else 0, 0, True,
                                        False, "ysf", int(ysf.group(2)) if ysf and ysf.group(2) else None))
                continue
            result.append(LoggedQso(call.upper(), at.isoformat(), 0, record.get("NAME", ""), "",
                                    record.get("COUNTRY", ""), int(tg.group(1)) if tg else 0,
                                    int(tg.group(2)) if tg else 2, True, False))
        return result

    def _journal(self, entry: LoggedQso) -> None:
        path = self.journal_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")

    def entry_qrz_logid(self, entry: LoggedQso) -> str:
        try:
            return self.history.qrz_logid(entry.callsign, entry.worked_at)
        except Exception:
            return ""

    def send_qrz_entry(self, entry: LoggedQso) -> bool:
        """Geloggtes QSO aus dem Reiter „Logbuch“ nachträglich an QRZ.com."""
        if not self.qrz_ready():
            raise LogbookError("QRZ.com ist nicht eingerichtet (Logbuch → Einstellungen).")
        if self.entry_qrz_logid(entry):
            raise LogbookError("Dieses QSO ist schon bei QRZ.com.")
        own = self.station_callsign()
        qso_at = datetime.fromisoformat(entry.worked_at)
        if qso_at.tzinfo is None:
            qso_at = qso_at.replace(tzinfo=timezone.utc)
        return self._start_qrz(entry.source_id, entry.callsign, own, qso_at, entry.worked_at,
                               entry.talkgroup, entry.timeslot, network=entry.network, room=entry.room)

    def _load_station_callsign(self) -> str:
        from carendmr.application.station_settings_service import StationSettingsService

        return StationSettingsService(self.root).station_callsign()

    def station_callsign(self) -> str:
        try:
            own = str(self._station_callsign() or "").strip().upper()
        except Exception as error:
            raise LogbookError(f"Eigenes Rufzeichen nicht lesbar: {error}") from error
        if not own:
            raise LogbookError("Eigenes Rufzeichen fehlt (Menü → Einstellungen → Einrichtung).")
        return own

    def stations(self, limit: int = STATION_LIMIT) -> tuple:
        """Zuletzt gehörte Stationen (je Station eine Zeile, neueste zuerst).

        Stationen, von denen nur Durchgänge unter ``min_call_seconds`` kamen (kurz
        angetastet), fehlen – außer sie sind schon als gearbeitet markiert.
        """
        minimum = float(self.min_call_seconds or 0)
        blocked = self.blocked

        def allowed(summary) -> bool:
            if blocked is None:
                return True
            try:
                return not blocked(summary.source_id, summary.callsign)
            except Exception:
                return True

        try:
            if minimum <= 0 and blocked is None:
                return tuple(self.history.list_station_summaries(limit=limit))
            summaries = self.history.list_station_summaries(limit=max(limit * 4, 100))
            real = None
            if minimum > 0:
                real = {entry.source_id or entry.callsign for entry in self.history.list_recent(limit=5000)
                        if entry.duration_seconds >= minimum}       # YSF: ohne DMR-ID nach Rufzeichen
        except Exception as error:
            _log.warning("Logbuch: Historie nicht lesbar: %s", error)
            return ()
        return tuple(s for s in summaries
                     if (real is None or (s.source_id or s.callsign) in real or s.worked) and allowed(s))[:limit]

    def qrz_logid(self, summary) -> str:
        if not summary.worked_at or not summary.callsign:
            return ""
        try:
            return self.history.qrz_logid(summary.callsign, summary.worked_at)
        except Exception:
            return ""

    # ------------------------------------------------------- Einstellungen
    def udp_config(self) -> AdifUdpConfig:
        try:
            return AdifUdpConfig.load(self.udp_path)
        except AdifUdpError as error:
            _log.warning("ADIF-UDP-Einstellungen: %s", error)
            return AdifUdpConfig()

    def qrz_config(self) -> QrzLogbookConfig:
        try:
            return QrzLogbookConfig.load(self.qrz_path)
        except QrzLogbookError as error:
            _log.warning("QRZ-Einstellungen: %s", error)
            return QrzLogbookConfig()

    def udp_enabled(self) -> bool:
        return self.udp_config().enabled

    def qrz_ready(self) -> bool:
        cfg = self.qrz_config()
        return cfg.enabled and bool(cfg.api_key)

    def qrz_has_key(self) -> bool:
        return bool(self.qrz_config().api_key)

    def set_udp_enabled(self, enabled: bool) -> AdifUdpConfig:
        cfg = self.udp_config()
        cfg = AdifUdpConfig(bool(enabled), cfg.host, cfg.port)
        cfg.save(self.udp_path)
        return cfg

    def set_udp_target(self, text: str) -> AdifUdpConfig:
        host, port = parse_host_port(text)
        cfg = AdifUdpConfig(self.udp_config().enabled, host, port)
        cfg.save(self.udp_path)
        return cfg

    def set_qrz_enabled(self, enabled: bool) -> QrzLogbookConfig:
        cfg = self.qrz_config()
        if enabled and not cfg.api_key:
            raise LogbookError("Erst den QRZ-Schlüssel eingeben.")
        cfg = QrzLogbookConfig(bool(enabled), cfg.api_key)
        cfg.save(self.qrz_path)
        return cfg

    def set_qrz_key(self, key: str) -> QrzLogbookConfig:
        key = str(key or "").strip()
        if not key:
            raise LogbookError("Schlüssel fehlt.")
        if any(c.isspace() for c in key):
            raise LogbookError("Schlüssel enthält Leerzeichen.")
        cfg = QrzLogbookConfig(True, key)      # Schlüssel eingegeben → gleich einschalten
        cfg.save(self.qrz_path)
        return cfg

    # -------------------------------------------------------------- Loggen
    # ------------------------------------------------- QSO löschen (0.2.1.328)
    def delete_qso(self, entry: LoggedQso, *, qrz: bool = False) -> bool:
        """Geloggtes QSO entfernen: Reiter „Logbuch“, ADIF-Datei, „gearbeitet“ (Wunsch 12.12.).

        ``qrz``: auch im QRZ-Logbuch löschen (QRZ-Logbuch-API ``ACTION=DELETE`` mit der beim
        Hochladen gespeicherten LOGID, im Hintergrund). Rückgabe: QRZ-Löschen gestartet.
        Was per UDP an ein Logprogramm ging, lässt sich nicht zurückholen.
        """
        logid = self.entry_qrz_logid(entry) if qrz else ""
        if qrz and not logid:
            raise LogbookError("Dieses QSO ist nicht bei QRZ.com.")
        if qrz and not self.qrz_has_key():
            raise LogbookError("QRZ.com-Schlüssel fehlt (Logbuch → Einstellungen).")
        self._drop_journal(entry)
        self._drop_adif(entry)
        still = [e for e in self.logged_qsos() if e.callsign == entry.callsign]
        if not still:
            try:
                if entry.source_id > 0:
                    self.history.set_worked(entry.source_id, False)
                forget = getattr(self.history, "set_worked_callsign", None)      # YSF (0.2.1.331)
                if forget is not None:
                    forget(entry.callsign, False)
            except Exception as error:
                _log.warning("„gearbeitet“ nicht zurückgesetzt: %s", error)
        if self._station_info is not None:
            self._station_info.forget_worked()
        _log.info("QSO gelöscht: %s %s", entry.callsign, entry.worked_at)
        if not logid:
            return False
        key = self.qrz_config().api_key

        def work() -> str:
            delete_qrz_logids(key, [logid])
            return f"{entry.callsign}:{logid}"

        return self.job.start("qrz_delete", work)

    def _drop_journal(self, entry: LoggedQso) -> None:
        path = self.journal_path
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        kept, dropped = [], False
        for line in lines:
            try:
                raw = json.loads(line) if line.strip() else {}
            except ValueError:
                raw = {}
            if not dropped and raw.get("callsign") == entry.callsign and raw.get("worked_at") == entry.worked_at:
                dropped = True
                continue
            if line.strip():
                kept.append(line)
        if dropped:
            tmp = path.with_suffix(".tmp")
            tmp.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8", newline="\n")
            tmp.replace(path)

    def _drop_adif(self, entry: LoggedQso) -> None:
        """Datensatz mit gleichem Rufzeichen, Datum und Uhrzeit (Minute, UTC) aus der ADIF-Datei."""
        path = self.adif_path
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return
        try:
            at = datetime.fromisoformat(entry.worked_at)
        except ValueError:
            return
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        at = at.astimezone(timezone.utc)
        date, minute = at.strftime("%Y%m%d"), at.strftime("%H%M")
        head_end = re.search(r"<eoh>", text, re.IGNORECASE)
        start = head_end.end() if head_end else 0
        header, body = text[:start], text[start:]
        parts = re.split(r"(?<=<eor>)", body, flags=re.IGNORECASE)
        kept, dropped = [], False
        for part in parts:
            records = parse_adif_records(part) if "<" in part else []
            record = records[0] if records else {}
            if (not dropped and record.get("CALL", "").upper() == entry.callsign
                    and record.get("QSO_DATE") == date and record.get("TIME_ON", "")[:4] == minute):
                dropped = True
                continue
            kept.append(part)
        if dropped:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(header + "".join(kept), encoding="utf-8", newline="\n")
            tmp.replace(path)

    def _check(self, summary) -> str:
        callsign = str(summary.callsign or "").strip().upper()
        if not is_callsign(callsign):
            raise LogbookError("Ohne Rufzeichen kann nicht geloggt werden (nur DMR-ID bekannt)."
                               if self.network != "ysf" else "Kein gültiges Rufzeichen – nicht geloggt.")
        return callsign

    def _adif(self, summary, callsign: str, own: str, qso_at: datetime) -> str:
        submode, comment = mode_and_comment(self.network, summary.last_talkgroup, summary.last_timeslot,
                                            getattr(summary, "room", None))
        return build_adif(callsign=callsign, station_callsign=own, qso_at=qso_at,
                          talkgroup=summary.last_talkgroup, timeslot=summary.last_timeslot,
                          name=summary.name, country=summary.country, submode=submode, comment=comment)

    def _append_file(self, adif_text: str) -> None:
        header, record = adif_header_and_record(adif_text)
        path = self.adif_path
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists() or path.stat().st_size == 0
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            if new:
                handle.write("DigiFunk QSOs (CarenDMR)\n" + header + "\n")
            handle.write(record + "\n")

    def log_qso(self, summary, *, adif: bool = True, qrz: bool | None = None) -> LogResult:
        """QSO jetzt loggen: gearbeitet markieren, ADIF-Datei, UDP, QRZ (Hintergrund).

        0.2.1.317: ``adif`` (Haken „ADIF“: Datei und – falls eingeschaltet – UDP) und
        ``qrz`` (Haken „QRZ.com“; None = wie in den Logbuch-Einstellungen) je QSO.
        Ins Journal (Reiter „Logbuch“) kommt jedes geloggte QSO.
        """
        callsign = self._check(summary)
        send_qrz = self.qrz_ready() if qrz is None else bool(qrz) and self.qrz_has_key()
        own = self.station_callsign()
        worked_at = self.history.mark_worked(
            summary.source_id, callsign=callsign, name=summary.name, city=summary.city,
            state=summary.state, country=summary.country,
            talkgroup=summary.last_talkgroup, timeslot=summary.last_timeslot,
        )
        if self._station_info is not None:
            self._station_info.forget_worked()
        qso_at = datetime.fromisoformat(worked_at)
        if qso_at.tzinfo is None:
            qso_at = qso_at.replace(tzinfo=timezone.utc)
        errors: list[str] = []
        if adif:
            adif_text = self._adif(summary, callsign, own, qso_at)
            try:
                self._append_file(adif_text)
            except OSError as error:
                errors.append(f"ADIF-Datei: {error}")
        udp, udp_ok = "", False
        if adif and self.udp_enabled():
            try:
                submode, comment = mode_and_comment(self.network, summary.last_talkgroup,
                                                    summary.last_timeslot, getattr(summary, "room", None))
                host, port, _size = self.adif_udp.send_qso(
                    callsign=callsign, station_callsign=own, qso_at=qso_at,
                    talkgroup=summary.last_talkgroup, timeslot=summary.last_timeslot,
                    name=summary.name, country=summary.country, submode=submode, comment=comment)
                udp, udp_ok = f"{host}:{port}", True
            except AdifUdpError as error:
                udp = str(error)
                errors.append(str(error))
        qrz_started = False
        if send_qrz:
            qrz_started = self._start_qrz(summary.source_id, callsign, own, qso_at, worked_at,
                                          summary.last_talkgroup, summary.last_timeslot,
                                          network=self.network, room=getattr(summary, "room", None))
        ysf = self.network == "ysf"
        try:
            self._journal(LoggedQso(callsign, worked_at, int(summary.source_id or 0), summary.name or "",
                                    summary.city or "", summary.country or "", int(summary.last_talkgroup or 0),
                                    0 if ysf else int(summary.last_timeslot or 2), bool(adif), bool(qrz_started),
                                    self.network, getattr(summary, "room", None) if ysf else None))
        except OSError as error:
            errors.append(f"Logbuch: {error}")
        _log.info("Logbuch: QSO mit %s um %s geloggt (UDP: %s, QRZ: %s)", callsign, worked_at,
                  udp or "aus", "läuft" if qrz_started else "aus")
        return LogResult(callsign, worked_at, self.adif_path if adif else None, udp, udp_ok, qrz_started,
                         tuple(errors))

    def last_station(self):
        """Zuletzt gehörte Station (Zusammenfassung) oder None."""
        stations = self.stations(1)
        return stations[0] if stations else None

    def log_last(self, *, guard_seconds: float = RELOG_GUARD_SECONDS, adif: bool = True,
                 qrz: bool | None = None) -> LogResult:
        """Taste/Sprachbefehl „QSO loggen“: zuletzt gehörte Station loggen (0.2.1.242).

        Wurde sie gerade erst geloggt (``guard_seconds``), wird nicht doppelt geloggt –
        ein Fehlauslöser des Sprachassistenten legt so kein zweites QSO an.
        """
        summary = self.last_station()
        if summary is None:
            raise LogbookError("Noch niemand gehört.")
        if summary.worked and summary.worked_at:
            try:
                then = datetime.fromisoformat(summary.worked_at)
                if then.tzinfo is None:
                    then = then.replace(tzinfo=timezone.utc)
                age = (datetime.now(timezone.utc) - then).total_seconds()
            except ValueError:
                age = guard_seconds
            if age < guard_seconds:
                raise LogbookError(f"QSO mit {summary.callsign or summary.source_id} ist schon geloggt.")
        return self.log_qso(summary, adif=adif, qrz=qrz)

    def send_qrz(self, summary) -> bool:
        """Gearbeitetes QSO (nachträglich) an QRZ.com; False, wenn schon eine Übertragung läuft."""
        callsign = self._check(summary)
        if not summary.worked or not summary.worked_at:
            raise LogbookError("Erst das QSO loggen.")
        if not self.qrz_ready():
            raise LogbookError("QRZ.com ist nicht eingerichtet (Logbuch → Einstellungen).")
        if self.qrz_logid(summary):
            raise LogbookError("Dieses QSO ist schon bei QRZ.com.")
        own = self.station_callsign()
        qso_at = datetime.fromisoformat(summary.worked_at)
        if qso_at.tzinfo is None:
            qso_at = qso_at.replace(tzinfo=timezone.utc)
        return self._start_qrz(summary.source_id, callsign, own, qso_at, summary.worked_at,
                               summary.last_talkgroup, summary.last_timeslot,
                               network=self.network, room=getattr(summary, "room", None))

    def _start_qrz(self, source_id: int, callsign: str, own: str, qso_at: datetime,
                   worked_at: str, talkgroup: int, timeslot: int, *, network: str = "dmr",
                   room: int | None = None) -> bool:
        mode, comment = mode_and_comment(network, talkgroup, timeslot, room)

        def work() -> str:
            result = self.qrz.insert_dmr_qso(callsign=callsign, station_callsign=own, qso_at=qso_at,
                                             talkgroup=talkgroup, timeslot=timeslot, mode=mode,
                                             comment=comment)
            self.history.record_qrz_log(source_id, callsign, worked_at, result.logid)
            return f"{callsign}:{result.logid}"

        return self.job.start("qrz", work)

    def take_result(self):
        """(Name, Ergebnis, Fehlertext) der QRZ-Übertragung einmal nach Abschluss."""
        return self.job.take_result()
