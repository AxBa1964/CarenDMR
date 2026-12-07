"""Verbindungsüberwachung von DigiFunk (Qt-frei, 0.2.1.250).

Bisher merkte DigiFunk einen Abriss der BrandMeister-Verbindung nicht: ohne
Zeitüberwachung blieb der Empfang still „taub“ (siehe ``brandmeister/listen.py``).
Jetzt:

- Der Funkkern meldet nach ``LINK_TIMEOUT_SECONDS`` ohne Antwort des Servers den
  Zustand „Fehler“ (``DmrBackend`` schaltet die Zeitüberwachung ein).
- ``ConnectionWatch.tick`` (alle ``WATCH_SECONDS`` aus der Oberfläche) bemerkt das,
  meldet es einmal mit Grund und Ort und verbindet im Hintergrund mit wachsendem
  Abstand neu (5, 10, 20, 30, 60 s, dann alle 60 s) – mit dem gewählten Kanal.
- Klappt es, kommt „Wieder verbunden: …“.

Die Erkennung des Grundes nutzt die der Box (``box/connection_watch.reason_text``),
die Texte sind eigene (DigiFunk statt „Box“, Deutsch/Englisch). Meldungen werden
gesammelt und von der Oberfläche abgeholt (``take_notices``) – der Neuversuch läuft
in einem eigenen Thread und darf die Oberfläche nicht direkt anfassen.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

LINK_TIMEOUT_SECONDS = 30.0      # wie die Box: so lange ohne Antwort des Servers → „Fehler“
WATCH_SECONDS = 2.0              # so oft prüft die Oberfläche
RETRY_DELAYS = (5.0, 10.0, 20.0, 30.0, 60.0)


def reason_key(message: str) -> str:
    """Fehlermeldung des Funkkerns → Schlüssel des Grundes (``conn.reason.*``)."""
    from carendmr.box import connection_watch as box

    reason = box.reason_text(message)
    return {
        box.NO_INTERNET: "no_internet",
        box.SERVER_SILENT: "server_silent",
        box.SERVER_ENDED: "server_ended",
        box.REJECTED: "rejected",
        box.STATION_MISSING: "station_missing",
    }.get(reason, "unknown")


class ConnectionWatch:
    """Wacht über die Verbindung des aktuellen Netzes und verbindet neu."""

    def __init__(self, radio, *, language: Callable[[], str] = lambda: "de",
                 clock: Callable[[], float] = time.monotonic,
                 retry_delays: tuple[float, ...] = RETRY_DELAYS,
                 run_async: Callable[[Callable[[], None]], None] | None = None,
                 switcher=None) -> None:
        self._radio = radio
        self.switcher = switcher             # automatischer Serverwechsel (0.2.1.262) oder None
        self._reason = "unknown"
        self._language = language
        self._clock = clock
        self._delays = tuple(retry_delays) or (30.0,)
        self._run_async = run_async or (lambda job: threading.Thread(
            target=job, name="digifunk-reconnect", daemon=True).start())
        self._lock = threading.Lock()
        self._busy = threading.Event()
        self._notices: list[str] = []
        self._lost = False
        self._ever_connected = False
        self._attempt = 0
        self._next_try = 0.0

    # ------------------------------------------------------------ Zustand
    @property
    def lost(self) -> bool:
        return self._lost

    def status_text(self) -> str:
        """Zusatz für die Statuszeile, z. B. „neuer Versuch in 20 s“ ("" = alles gut)."""
        from carendmr.digifunk.i18n import tr

        if not self._lost:
            return ""
        lang = self._language()
        if self._busy.is_set():
            return tr("conn.retrying", lang)
        seconds = max(0, int(self._next_try - self._clock() + 0.999))
        return tr("conn.retry_in", lang, seconds=seconds)

    def take_notices(self) -> list[str]:
        with self._lock:
            notices, self._notices = self._notices, []
        return notices

    def _notify(self, text: str) -> None:
        with self._lock:
            self._notices.append(text)

    # ------------------------------------------------------------- Prüfen
    def tick(self) -> None:
        if self._busy.is_set():
            return
        radio = self._radio
        if radio.channel is None:          # nichts gewählt: nichts zu überwachen
            self._lost = False
            return
        try:
            state, message = radio.backend.state()
        except Exception as error:
            _log.warning("Verbindungszustand nicht lesbar: %s", error)
            return
        if state != "error":
            if state in ("connected", "transmitting"):
                self._ever_connected = True
                if self._lost:
                    self._restored()
            return
        now = self._clock()
        if not self._lost:
            from carendmr.digifunk.i18n import tr

            self._lost = True
            self._attempt = 0
            self._next_try = now + self._delays[0]
            lang = self._language()
            self._reason = reason_key(message)
            reason = tr(f"conn.reason.{self._reason}", lang)
            _log.warning("Verbindung verloren: %s", message)
            self._notify(tr("conn.lost" if self._ever_connected else "conn.none", lang, reason=reason))
            return
        if now < self._next_try:
            return
        self._busy.set()
        self._run_async(self._try_reconnect)

    def _try_reconnect(self) -> None:
        try:
            self._attempt += 1
            _log.info("Neu verbinden, Versuch %d", self._attempt)
            try:
                ok = bool(self._radio.reconnect())
            except Exception as error:
                _log.warning("Neu verbinden fehlgeschlagen: %s", error)
                ok = False
            if not ok:
                ok = self._try_other_server()
            if ok:
                self._restored()
            else:
                delay = self._delays[min(self._attempt, len(self._delays) - 1)]
                self._next_try = self._clock() + delay
        finally:
            self._busy.clear()

    def _last_reason(self) -> str:
        try:
            _state, message = self._radio.backend.state()
        except Exception:
            return self._reason
        return reason_key(message) if message else self._reason

    def _try_other_server(self) -> bool:
        """Nach ``SWITCH_AFTER_ATTEMPTS`` Fehlversuchen auf den anderen Master ausweichen.

        Lehnt der die Anmeldung ab, sofort zurück zum vorigen Server (Kennwort gilt dort nicht).
        """
        from carendmr.digifunk.i18n import tr
        from carendmr.digifunk.server_switch import NO_SWITCH_REASONS, SWITCH_AFTER_ATTEMPTS

        switcher = self.switcher
        if switcher is None or not switcher.enabled or self._attempt < SWITCH_AFTER_ATTEMPTS:
            return False
        if getattr(self._radio, "network", "dmr") != "dmr":
            return False                    # Ausweichserver gibt es nur bei BrandMeister (0.2.1.290)
        reason = self._last_reason()
        if reason in NO_SWITCH_REASONS:
            return False
        before = switcher.current()
        host = switcher.switch()
        if host is None:
            return False
        lang = self._language()
        self._notify(tr("conn.switching", lang, host=host))
        try:
            ok = bool(self._radio.reconnect())
        except Exception as error:
            _log.warning("Ausweichserver %s: %s", host, error)
            ok = False
        if ok:
            self._notify(tr("conn.switched", lang, host=host))
            return True
        if self._last_reason() == "rejected":
            switcher.blocked = True
            home = switcher.restore_home() or (before[0] if before else "")
            self._notify(tr("conn.switch_rejected", lang, host=host, home=home))
        return False

    def _restored(self) -> None:
        from carendmr.digifunk.i18n import tr

        if not self._lost:
            return
        self._lost = False
        self._attempt = 0
        channel = self._radio.channel
        label = channel.label() if channel is not None else ""
        _log.info("Verbindung wiederhergestellt")
        self._notify(tr("conn.restored", self._language(), channel=label))
