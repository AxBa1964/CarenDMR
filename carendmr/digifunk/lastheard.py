"""Gemeinsamer BrandMeister-Last-Heard-Feed für DigiFunk (Qt-frei, 0.2.1.265).

Socket.IO ``api.brandmeister.network/lh``, „join everything“ – wie im TG-Monitor
(``tg_monitor/activity_service.py``, dessen Auswertung hier mitbenutzt wird, ohne ihn
zu ändern). Der Feed liefert jede Aussendung weltweit; gefiltert wird bei den Nutzern.

``FeedHub`` hält **eine** Verbindung für alle Nutzer (Beobachten, Scanner, Wasserfall):
Jeder meldet mit ``need(name, True/False)`` Bedarf an; der Feed läuft nur, solange
mindestens einer ihn braucht (Datenmenge auf dem Pi).

0.2.1.382: Scheitert der Feed (z. B. Netz beim Start noch nicht bereit) oder endet er von selbst,
versucht ``FeedHub.tick`` es nach ``RETRY_SECONDS`` erneut (15 s, dann länger bis 5 min).
``retry_now`` versucht es sofort (BrandMeister-Verbindung wieder da). Vorher blieben Spektrum,
Funkfreunde und Ausguck nach einem missglückten Start bis zum Programmende stumm.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

STATES = ("off", "connecting", "on", "lost", "missing", "error")
RETRY_SECONDS = (15.0, 30.0, 60.0, 120.0, 300.0)   # Abstände der Neuversuche (0.2.1.382)
NOTICE_AFTER_SECONDS = 120.0                        # so lange ohne Feed: einmal melden


class LastHeardFeed:
    """Last-Heard-Feed in einem eigenen Thread; meldet jede Aussendung an ``on_activity``."""

    def __init__(self, on_activity: Callable[[object], None], on_state: Callable[[str], None]) -> None:
        self._on_activity = on_activity
        self._on_state = on_state
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._client = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="digifunk-lastheard", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        client = self._client
        if client is not None:
            try:
                client.disconnect()
            except Exception:
                pass

    def _run(self) -> None:
        from carendmr.tg_monitor.activity_service import (
            BRANDMEISTER_LASTHEARD_SOCKET_PATH,
            BRANDMEISTER_LASTHEARD_URL,
            TalkgroupActivityService,
        )

        try:
            import socketio
        except ImportError:
            _log.warning("Last Heard: python-socketio fehlt")
            self._on_state("missing")
            return
        client = socketio.Client(reconnection=True, logger=False, engineio_logger=False)
        self._client = client

        @client.event
        def connect():
            client.emit("join", "everything")
            self._on_state("on")

        @client.event
        def disconnect(reason=None):
            if not self._stop.is_set():
                self._on_state("lost")

        @client.on("mqtt")
        def on_mqtt(data):
            activity = TalkgroupActivityService._parse_activity(data)
            if activity is not None:
                self._on_activity(activity)

        try:
            self._on_state("connecting")
            client.connect(BRANDMEISTER_LASTHEARD_URL, socketio_path=BRANDMEISTER_LASTHEARD_SOCKET_PATH,
                           wait_timeout=10)
            client.wait()
            if not self._stop.is_set():
                self._on_state("error")              # von selbst beendet: FeedHub versucht es neu
        except Exception as error:
            _log.warning("Last Heard: Last-Heard-Feed nicht erreichbar: %s", error)
            if not self._stop.is_set():
                self._on_state("error")
        finally:
            self._client = None
            if self._stop.is_set():
                self._on_state("off")


class FeedHub:
    """Eine Feed-Verbindung, mehrere Abnehmer; ``state`` wie ``STATES``."""

    def __init__(self, feed_factory: Callable[..., object] | None = None) -> None:
        self._factory = feed_factory or LastHeardFeed
        self._listeners: list[Callable[[object], None]] = []
        self._demand: set[str] = set()
        self._feed = None
        self.state = "off"
        self._clock = time.monotonic
        self._failed_at: float | None = None     # seit wann ohne Feed (Fehler), für die Meldung
        self._retry_at: float | None = None
        self._failures = 0

    @property
    def running(self) -> bool:
        return self._feed is not None

    @property
    def demand(self) -> frozenset[str]:
        return frozenset(self._demand)

    def add_listener(self, listener: Callable[[object], None]) -> None:
        if listener not in self._listeners:
            self._listeners.append(listener)

    def need(self, name: str, wanted: bool) -> bool:
        """Bedarf an- oder abmelden; startet bzw. beendet den Feed. True = läuft."""
        if wanted:
            self._demand.add(name)
        else:
            self._demand.discard(name)
        if self._demand and self._feed is None:
            self._feed = self._factory(self._dispatch, self._state_callback())
            self.state = "connecting"
            self._feed.start()
        elif not self._demand and self._feed is not None:
            self._close()
        return self._feed is not None

    def stop(self) -> None:
        self._demand.clear()
        self._close()

    # ------------------------------------------------------- Neuversuch (0.2.1.382)
    @property
    def failing(self) -> bool:
        """Feed gebraucht, aber ohne Verbindung (Fehler)."""
        return self._feed is not None and self.state == "error"

    def down_seconds(self) -> float:
        """Wie lange der Feed schon fehlt (0, wenn er läuft oder nicht gebraucht wird)."""
        if not self.failing or self._failed_at is None:
            return 0.0
        return max(0.0, self._clock() - self._failed_at)

    def tick(self) -> bool:
        """Aus der Anzeige-Schleife: gescheiterten Feed zur fälligen Zeit neu starten. True = neu gestartet."""
        if not self.failing or self._retry_at is None or self._clock() < self._retry_at:
            return False
        return self._restart()

    def retry_now(self) -> bool:
        """Sofort neu versuchen (z. B. BrandMeister-Verbindung wieder da); nur, wenn der Feed gescheitert ist."""
        if not self.failing:
            return False
        self._failures = 0
        return self._restart()

    def _restart(self) -> bool:
        _log.info("Last Heard: neuer Versuch")
        failed_at, failures = self._failed_at, self._failures
        self._close()
        self._failed_at, self._failures = failed_at, failures
        if not self._demand:
            return False
        self._feed = self._factory(self._dispatch, self._state_callback())
        self.state = "connecting"
        self._retry_at = None
        self._feed.start()
        return True

    def _close(self) -> None:
        feed, self._feed = self._feed, None
        if feed is not None:
            try:
                feed.stop()
            except Exception as error:
                _log.warning("Last Heard: Feed nicht beendet: %s", error)
        self.state = "off"
        self._failed_at = self._retry_at = None
        self._failures = 0

    def _state_callback(self) -> Callable[[str], None]:
        """Zustandsmeldungen nur vom aktuellen Feed annehmen (Nachzügler eines alten ignorieren)."""
        self._generation = getattr(self, "_generation", 0) + 1
        generation = self._generation

        def on_state(state: str) -> None:
            if generation == self._generation:
                self._set_state(state)

        return on_state

    def _set_state(self, state: str) -> None:
        if self._feed is None and state != "off":
            return                                  # Nachzügler eines beendeten Feeds
        self.state = state if state in STATES else "error"
        now = self._clock()
        if self.state == "on":
            if self._failed_at is not None:
                _log.info("Last Heard: wieder verbunden")
            self._failed_at = self._retry_at = None
            self._failures = 0
        elif self.state == "error":
            if self._failed_at is None:
                self._failed_at = now
            wait = RETRY_SECONDS[min(self._failures, len(RETRY_SECONDS) - 1)]
            self._failures += 1
            self._retry_at = now + wait
            _log.info("Last Heard: neuer Versuch in %.0f s", wait)

    def _dispatch(self, activity) -> None:
        for listener in tuple(self._listeners):
            try:
                listener(activity)
            except Exception as error:
                _log.warning("Last Heard: Auswertung fehlgeschlagen: %s", error)
