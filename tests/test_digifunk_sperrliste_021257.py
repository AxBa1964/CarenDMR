"""DigiFunk – Sperrliste: stumm, nicht in Zuletzt gehört/Logbuch/Aufnahme (0.2.1.257)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from carendmr.application.qso_history_service import QsoHistoryService
from carendmr.digifunk import rx_output
from carendmr.digifunk.blocklist import Blocklist, BlocklistError
from carendmr.digifunk.logbook import DigiLogbook
from carendmr.digifunk.radio import DigiFunkRadio, Heard
from carendmr.digifunk.rx_hub import RxHub
from tests.test_digifunk_core import FakeBackend
from tests.test_digifunk_logbuch_021240 import heard
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_blocklist_add_remove_and_file(tmp_path):
    blocklist = Blocklist(tmp_path)
    assert not blocklist and not blocklist.blocked(2621234, "DL1ABC")
    blocklist.add_text("dl1abc")
    blocklist.add_text("2621234")
    blocklist.add_text("DL1ABC")                 # doppelt: nur einmal
    assert len(blocklist) == 2
    assert blocklist.blocked(0, "DL1ABC") and blocklist.blocked(2621234) and not blocklist.blocked(1, "X1Y")
    data = json.loads((tmp_path / "config" / "digifunk_sperrliste.local.json").read_text("utf-8"))
    assert data["stations"][0]["callsign"] == "DL1ABC"
    again = Blocklist(tmp_path)
    assert [e.label() for e in again.entries()] == ["DL1ABC", "ID 2621234"]
    again.remove(0)
    assert not Blocklist(tmp_path).blocked(0, "DL1ABC")
    for bad in ("", "  ", "!!!", "1234-"):
        with pytest.raises(BlocklistError):
            again.add_text(bad)
    assert again.add("2629999").dmr_id == 2629999       # nur Ziffern = ID


def test_broken_file_is_empty(tmp_path):
    path = tmp_path / "config" / "digifunk_sperrliste.local.json"
    path.parent.mkdir()
    path.write_text("{kaputt", encoding="utf-8")
    assert len(Blocklist(tmp_path)) == 0


class Activity(SimpleNamespace):
    pass


def test_hub_blocks_audio_until_next_call_and_skips_pcm(tmp_path):
    blocklist = Blocklist(tmp_path)
    blocklist.add(callsign="DL1ABC")
    hub = RxHub(blocklist)
    hub.callsign_lookup = {2621111: "DL1ABC"}.get
    got = []
    hub.add_pcm_listener(lambda *args: got.append(args[0]))
    hub.on_activity(Activity(active=True, source_id=2621111))
    assert hub.blocked_now()
    hub.on_pcm(2621111, 91, 2, 1, (1, 2), 0)
    hub.on_activity(Activity(active=False, source_id=2621111))
    assert hub.blocked_now()                     # Rest im Jitterpuffer bleibt stumm
    hub.on_activity(Activity(active=True, source_id=2622222))
    assert not hub.blocked_now()
    hub.on_pcm(2622222, 91, 2, 2, (1, 2), 0)
    assert got == [2622222]
    blocklist.remove(0)                          # Änderung wirkt sofort (Cache)
    hub.on_activity(Activity(active=True, source_id=2621111))
    assert not hub.blocked_now()


def test_output_write_skips_blocked(monkeypatch):
    written = []
    monkeypatch.setattr(rx_output.BufferedPcmOutput, "write", lambda self, samples: written.append(samples))
    output = rx_output.DigiFunkPcmOutput.__new__(rx_output.DigiFunkPcmOutput)
    rx_output.set_block_check(lambda: True)
    try:
        output.write((1, 2, 3))
        assert written == []
        rx_output.set_block_check(lambda: False)
        output.write((1, 2, 3))
        assert written == [(1, 2, 3)]
    finally:
        rx_output.set_block_check(None)


class BlockedBackend(FakeBackend):
    def current(self):
        return Heard("DL1ABC", "Hans", talkgroup=91, seconds=3.0, source_id=2621111)

    def recent(self, count):
        return (Heard("DL1ABC", seconds=10.0, duration=5.0, source_id=2621111),
                Heard("DO4ADK", seconds=60.0, duration=5.0, source_id=2621234))[:count]


def test_radio_hides_blocked_station(tmp_path):
    blocklist = Blocklist(tmp_path)
    backend = BlockedBackend()
    backend.rx_hub = RxHub()
    radio = DigiFunkRadio({"dmr": backend}, run_async=lambda job: job(), blocklist=blocklist)
    assert backend.rx_hub.blocklist is blocklist
    status = radio.status()
    assert status.current is not None and not status.blocked
    blocklist.add(dmr_id=2621111)
    status = radio.status()
    assert status.current is None and status.blocked
    assert [h.callsign for h in status.recent] == ["DO4ADK"]


def test_logbook_leaves_out_blocked(tmp_path):
    history = QsoHistoryService(tmp_path)
    book = DigiLogbook(tmp_path, history, station_callsign=lambda: "DK7EE", run_async=lambda job: job())
    heard(history)
    heard(history, 2622222, "DL1ABC", 91)
    blocklist = Blocklist(tmp_path)
    backend = FakeBackend()
    backend.logbook = book
    DigiFunkRadio({"dmr": backend}, run_async=lambda job: job(), blocklist=blocklist)
    assert book.last_station().callsign == "DL1ABC"
    blocklist.add(callsign="DL1ABC")
    assert [s.callsign for s in book.stations()] == ["DO4ADK"]
    assert book.last_station().callsign == "DO4ADK"


def test_pages_block_and_unblock(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages
    from carendmr.digifunk.dialogs import ConfirmDialog
    from carendmr.digifunk.settings import SettingsStore

    blocklist = Blocklist(tmp_path)
    history = QsoHistoryService(tmp_path)
    book = DigiLogbook(tmp_path, history, station_callsign=lambda: "DK7EE", run_async=lambda job: job())
    book.blocked = blocklist.blocked
    heard(history, 2622222, "DL1ABC", 91)
    monkeypatch.setattr(ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page = pages.LogbookPage(None, "de", book, blocklist=blocklist)
    assert page.block_button.isEnabled()
    page.block_current()
    assert blocklist.blocked(2622222, "DL1ABC") and page.stations == ()
    settings = pages.SettingsPage(None, "de", SettingsStore(tmp_path), blocklist=blocklist)
    assert settings.blocklist_button.text() == "Sperrliste: 1 Stationen"
    listing = pages.BlocklistPage(None, "de", blocklist)
    assert [b.text() for b in listing.list_buttons] == ["DL1ABC · ID 2622222"]
    monkeypatch.setattr(listing, "_ask_text", lambda: "2629999")
    listing.add_station()
    assert len(blocklist) == 2 and listing.selected == 1
    listing.mark(0)
    listing.remove_current()
    assert not blocklist.blocked(2622222, "DL1ABC")
    assert pages.SettingsPage(None, "de", SettingsStore(tmp_path)).blocklist_button.isHidden()


def test_main_view_shows_blocked_station(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, backend, radio = make_window(tmp_path)
    radio.blocklist = Blocklist(tmp_path)
    radio.blocklist.add(callsign="DL1ABC")         # FakeBackend.current() = DL1ABC
    window.refresh()
    assert "Gesperrte Station" in window.call_label.text()
    window.close()
