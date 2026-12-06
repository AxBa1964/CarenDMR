"""DigiFunk – Verbindungsüberwachung: Abriss melden, selbst neu verbinden (0.2.1.250)."""
from __future__ import annotations

from carendmr.digifunk.connection import LINK_TIMEOUT_SECONDS, ConnectionWatch, reason_key
from carendmr.digifunk.radio import Channel
from tests.test_digifunk_core import make_radio
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def watched(state=("error", "Der Server antwortet nicht mehr (seit 30 Sekunden keine Antwort).")):
    radio, backend = make_radio()
    backend.state_value = state
    backend.state = lambda: backend.state_value
    backend.connect_result = False
    original = backend.connect

    def connect(channel):
        original(channel)
        if backend.connect_result:
            backend.state_value = ("connected", "")
        return backend.connect_result

    backend.connect = connect
    clock = Clock()
    watch = ConnectionWatch(radio, clock=clock, run_async=lambda job: job())
    return watch, radio, backend, clock


def test_reason_keys():
    assert reason_key("Der Server antwortet nicht mehr (seit 30 Sekunden keine Antwort).") == "server_silent"
    assert reason_key("[Errno 101] Network is unreachable") == "no_internet"
    assert reason_key("MSTNAK") == "rejected"
    assert reason_key("brandmeister.local.json fehlt") == "station_missing"
    assert reason_key("") == "unknown"
    assert LINK_TIMEOUT_SECONDS == 30.0


def test_nothing_selected_nothing_to_watch():
    watch, _radio, backend, _clock = watched()
    watch.tick()
    assert not watch.lost and watch.take_notices() == [] and backend.connected == []


def test_lost_retries_with_growing_delay_and_restores():
    watch, radio, backend, clock = watched(("connected", ""))
    radio.select(Channel(262, "Deutschland"))
    backend.connected.clear()
    watch.tick()
    assert not watch.lost
    backend.state_value = ("error", "Der Server antwortet nicht mehr (seit 30 Sekunden keine Antwort).")
    watch.tick()
    assert watch.lost
    assert watch.take_notices() == ["Verbindung verloren. Der BrandMeister-Server antwortet nicht. Neuer Versuch läuft."]
    assert watch.status_text() == "neuer Versuch in 5 s"
    clock.now += 4
    watch.tick()
    assert backend.connected == []                                   # noch nicht
    clock.now += 1
    watch.tick()
    assert backend.connected == [Channel(262, "Deutschland")]        # 1. Versuch, gleicher Kanal
    assert watch.status_text() == "neuer Versuch in 10 s"
    clock.now += 10
    backend.connect_result = True
    watch.tick()
    assert len(backend.connected) == 2 and not watch.lost
    assert watch.take_notices() == ["Wieder verbunden: 262 Deutschland."]
    assert watch.status_text() == ""


def test_first_connect_fails_says_no_connection_and_restore_by_state():
    watch, radio, backend, _clock = watched(("error", "[Errno 101] Network is unreachable"))
    radio.select(Channel(91, "World"))
    watch.tick()
    assert watch.take_notices()[0].startswith("Keine Verbindung. Das Internet ist nicht erreichbar")
    backend.state_value = ("connected", "")                          # Nutzer wählt neu, klappt
    watch.tick()
    assert watch.take_notices() == ["Wieder verbunden: 91 World."] and not watch.lost


def test_reconnect_exception_is_retried():
    watch, radio, backend, clock = watched()
    radio.select(Channel(262))
    backend.connect = lambda channel: (_ for _ in ()).throw(OSError("kaputt"))
    watch.tick()
    clock.now += 5
    watch.tick()
    assert watch.lost and watch.status_text() == "neuer Versuch in 10 s"


def test_window_shows_notice_and_state(qt, tmp_path):  # noqa: F811
    window, backend, radio = make_window(tmp_path)
    radio.select(Channel(262, "Deutschland"))
    window.watch_connection(force=True)                              # verbunden gesehen
    backend.state = lambda: ("error", "Der Server antwortet nicht mehr.")
    window.watch_connection(force=True)
    window.refresh()
    assert window.message_label.text().startswith("Verbindung verloren.")
    assert "neuer Versuch in" in window.state_label.text()
    backend.state = lambda: ("connected", "")
    window.watch_connection(force=True)
    assert window.message_label.text() == "Wieder verbunden: 262 Deutschland."
    window.refresh()
    assert "neuer Versuch" not in window.state_label.text()
    window.close()
