"""Gemeinsamer BrandMeister-Last-Heard-Feed für DigiFunk (Qt-frei, 0.2.1.265).

Socket.IO ``api.brandmeister.network/lh``, „join everything“ – wie im TG-Monitor
(``tg_monitor/activity_service.py``, dessen Auswertung hier mitbenutzt wird, ohne ihn
zu ändern). Der Feed liefert jede Aussendung weltweit; gefiltert wird bei den Nutzern.

``FeedHub`` hält **eine** Verbindung für alle Nutzer (Beobachten, Scanner, Wasserfall):
Jeder meldet mit ``need(name, True/False)`` Bedarf an; der Feed läuft nur, solange
mindestens einer ihn braucht (Datenmenge auf dem Pi).
"""
from __future__ import annotations

import logging
import threading
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

STATES = ("off", "connecting", "on", "lost", "missing", "error")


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
            self._feed = self._factory(self._dispatch, self._set_state)
            self.state = "connecting"
            self._feed.start()
        elif not self._demand and self._feed is not None:
            self._close()
        return self._feed is not None

    def stop(self) -> None:
        self._demand.clear()
        self._close()

    def _close(self) -> None:
        feed, self._feed = self._feed, None
        if feed is not None:
            try:
                feed.stop()
            except Exception as error:
                _log.warning("Last Heard: Feed nicht beendet: %s", error)
        self.state = "off"

    def _set_state(self, state: str) -> None:
        if self._feed is None and state != "off":
            return                                  # Nachzügler eines beendeten Feeds
        self.state = state if state in STATES else "error"

    def _dispatch(self, activity) -> None:
        for listener in tuple(self._listeners):
            try:
                listener(activity)
            except Exception as error:
                _log.warning("Last Heard: Auswertung fehlgeschlagen: %s", error)
