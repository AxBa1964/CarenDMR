"""DigiFunk – Verbindungsanzeige als Ampel: Laufzeit, Verlust, Aussetzer (Idee 9, 0.2.1.260)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.digifunk.link_quality import LinkQuality, short_text
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Transport:
    def __init__(self):
        self.sent = []
        self.inbox = []

    def send(self, packet):
        self.sent.append(packet)

    def receive(self):
        return self.inbox.pop(0)


def setup(stats=None):
    clock = Clock()
    client = SimpleNamespace(transport=Transport())
    link = LinkQuality(lambda: client, statistics=stats, clock=clock)
    assert link.attach()
    return link, client, clock


def ping_pong(client, clock, ms, answer=True):
    client.transport.send(b"RPTPING\x00\x00\x00\x01")
    clock.now += ms / 1000.0
    if answer:
        client.transport.inbox.append(b"MSTPONG\x00\x00\x00\x01")
        client.transport.receive()
    clock.now += 5.0 - ms / 1000.0


def test_green_with_latency_and_grey_before():
    link, client, clock = setup()
    assert link.report("connected").light == "grey"
    for _ in range(4):
        ping_pong(client, clock, 40)
    report = link.report("connected")
    assert report.light == "green" and round(report.latency_ms) == 40 and report.loss_percent == 0
    assert short_text(report) == "40 ms"
    assert client.transport.sent[0].startswith(b"RPTPING")     # Pakete gehen weiter durch


def test_slow_and_lost_turn_yellow_then_red():
    link, client, clock = setup()
    for _ in range(4):
        ping_pong(client, clock, 220)
    assert link.report("connected").reason == "slow"
    link, client, clock = setup()
    for index in range(12):
        ping_pong(client, clock, 30, answer=index != 5)
    report = link.report("connected")
    assert report.light == "yellow" and report.reason == "loss" and round(report.loss_percent) == 8
    for _ in range(3):
        ping_pong(client, clock, 30, answer=False)
    report = link.report("connected")
    assert report.light == "red"                    # 15 s ohne Antwort


def test_offline_is_red_and_new_connection_is_tapped_again():
    link, client, clock = setup()
    assert link.report("error").light == "red" and link.report("error").reason == "offline"
    old = client.transport
    client.transport = Transport()
    link.report("connecting")                       # Anzeige prüft alle 200 ms → hängt sich an
    ping_pong(client, clock, 50)
    assert link.report("connected").latency_ms is not None
    assert old._digifunk_link_tap and client.transport._digifunk_link_tap


def test_voice_gaps_from_statistics():
    numbers = SimpleNamespace(voice_bursts=0, concealed_bursts=0)
    link, client, clock = setup(stats=lambda: numbers)
    for _ in range(4):
        ping_pong(client, clock, 30)
    assert link.report("connected").gaps_percent is None
    numbers.voice_bursts, numbers.concealed_bursts = 90, 10
    report = link.report("connected")
    assert round(report.gaps_percent) == 10 and report.light == "yellow" and report.reason == "gaps"


def test_no_client_is_harmless():
    link = LinkQuality(lambda: None)
    assert not link.attach() and link.report("connected").light == "grey"


def test_main_view_shows_light(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    window.refresh()
    assert "misst" in window.link_label.text()
    client = SimpleNamespace(transport=Transport())
    window.link = LinkQuality(lambda: client)
    window.link.ping_sent()
    window.link.pong_received()
    window.refresh()
    assert "#2ecc71" in window.link_label.text() and " ms" in window.link_label.text()
    window.close()
