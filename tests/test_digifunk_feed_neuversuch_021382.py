"""0.2.1.382: Last-Heard-Feed versucht es nach einem Fehler selbst wieder.

Vorher blieben Spektrum, Funkfreunde und Ausguck stumm, wenn beim Start das Netz (DNS) noch
nicht bereit war – der Feed probierte es nie wieder (Pi-Log 16.12.2026).
"""
from carendmr.digifunk.lastheard import NOTICE_AFTER_SECONDS, RETRY_SECONDS, FeedHub
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make_hub(results):
    """Feed, dessen Start nacheinander die Zustände aus ``results`` meldet."""
    made = []

    class Feed:
        def __init__(self, on_activity, on_state):
            self.on_state, self.stopped = on_state, False
            made.append(self)

        def start(self):
            self.on_state(results.pop(0) if results else "on")

        def stop(self):
            self.stopped = True

    hub = FeedHub(Feed)
    hub._clock = Clock()
    return hub, made


def test_feed_retries_after_start_failure_with_growing_wait():
    hub, made = make_hub(["error", "error", "on"])
    assert hub.need("spectrum", True)
    assert hub.state == "error" and hub.failing and len(made) == 1
    assert not hub.tick()                                     # noch nicht fällig
    hub._clock.now += RETRY_SECONDS[0]
    assert hub.tick() and len(made) == 2 and made[0].stopped
    assert hub.state == "error"
    hub._clock.now += RETRY_SECONDS[0]
    assert not hub.tick()                                     # zweiter Abstand ist länger
    hub._clock.now += RETRY_SECONDS[1]
    assert hub.tick() and hub.state == "on" and not hub.failing and len(made) == 3
    assert hub.down_seconds() == 0.0


def test_down_seconds_counts_from_first_failure():
    hub, _made = make_hub(["error", "error", "error"])
    hub.need("friends", True)
    hub._clock.now += RETRY_SECONDS[0]
    hub.tick()
    assert hub.down_seconds() == RETRY_SECONDS[0]
    hub._clock.now += NOTICE_AFTER_SECONDS
    assert hub.down_seconds() >= NOTICE_AFTER_SECONDS


def test_retry_now_only_when_failing():
    hub, made = make_hub(["on"])
    hub.need("watch", True)
    assert not hub.retry_now() and len(made) == 1             # läuft: nichts tun
    hub, made = make_hub(["error", "on"])
    hub.need("watch", True)
    assert hub.retry_now() and hub.state == "on" and len(made) == 2


def test_stale_state_of_old_feed_is_ignored():
    hub, made = make_hub(["error", "on"])
    hub.need("scan", True)
    hub.retry_now()
    made[0].on_state("off")                                   # Nachzügler des alten Feeds
    assert hub.state == "on" and hub.running


def test_no_retry_without_demand():
    hub, made = make_hub(["error"])
    hub.need("scan", True)
    hub.need("scan", False)
    hub._clock.now += 1000
    assert not hub.tick() and len(made) == 1 and hub.state == "off"


def test_window_calls_feed_watch():
    from pathlib import Path

    source = Path("carendmr/digifunk/window.py").read_text(encoding="utf-8")
    assert "self.watch_feed()" in source
    assert "self.feed_hub.retry_now()" in source


def test_window_reports_feed_outage_once_and_recovery(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    hub, _made = make_hub(["error", "error", "on"])
    window.feed_hub = hub
    hub.need("spectrum", True)
    shown = []
    window.round_notice = lambda text, urgent=False: shown.append(text)
    window.show_message = lambda text, seconds=4.0: shown.append(text)
    window.watch_feed()
    assert shown == []                                         # kurzer Ausfall: still
    hub._clock.now += NOTICE_AFTER_SECONDS
    window.watch_feed()                                        # Neuversuch scheitert, Meldung einmal
    window.watch_feed()
    assert len(shown) == 1 and "Keine Live-Daten" in shown[0]
    hub._clock.now += max(RETRY_SECONDS)
    window.watch_feed()
    assert hub.state == "on" and len(shown) == 2 and "wieder da" in shown[1]
