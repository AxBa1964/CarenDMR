"""DigiFunk – kurze Durchgänge (Antasten) ausblenden (0.2.1.244)."""
from __future__ import annotations

import json

from carendmr.digifunk.radio import MIN_CALL_CHOICES, DigiFunkRadio, Heard, keep_heard
from carendmr.digifunk.settings import SettingsStore
from carendmr.domain import CurrentCall
from carendmr.domain.radio_contact import RadioContact
from tests.test_digifunk_core import FakeBackend
from tests.test_digifunk_logbuch_021240 import make_logbook, window_with_logbook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def call(history, source_id, callsign, seconds):
    contact = RadioContact(source_id, callsign, "X")
    history.add_completed_call(CurrentCall(source_id, 262, 2, 1, seconds, contact))


class RecentBackend(FakeBackend):
    def __init__(self, entries):
        super().__init__()
        self.entries = entries
        self.asked = []

    def recent(self, count):
        self.asked.append(count)
        return tuple(self.entries[:count])


def test_keep_heard():
    assert keep_heard(Heard("A", duration=0.4), 0)
    assert not keep_heard(Heard("A", duration=0.4), 1)
    assert keep_heard(Heard("A", duration=1.0), 1)
    assert keep_heard(Heard("A"), 3)                    # Länge unbekannt → zeigen


def test_radio_recent_filters_and_fills_up():
    entries = [Heard("K1", duration=0.3), Heard("DL1", duration=8.0), Heard("K2", duration=0.5),
               Heard("DL2", duration=2.0), Heard("DL3", duration=1.5)]
    backend = RecentBackend(entries)
    radio = DigiFunkRadio({"dmr": backend}, run_async=lambda job: job())
    assert [h.callsign for h in radio.recent(2)] == ["DL1", "DL2"]
    assert backend.asked[-1] == 12                      # mehr geholt, damit die Liste voll wird
    assert [h.callsign for h in radio.status(3).recent] == ["DL1", "DL2", "DL3"]
    radio.min_call_seconds = 0
    assert [h.callsign for h in radio.recent(2)] == ["K1", "DL1"]


def test_logbook_hides_stations_with_only_short_calls(tmp_path):
    book, history = make_logbook(tmp_path)
    call(history, 1, "DL1ONE", 6.0)
    call(history, 2, "DL2TWO", 0.4)                     # nur angetastet
    call(history, 3, "DL3TRE", 0.3)
    call(history, 3, "DL3TRE", 4.0)                     # einmal richtig gesprochen
    call(history, 3, "DL3TRE", 0.2)
    assert [s.callsign for s in book.stations()] == ["DL3TRE", "DL1ONE"]
    assert book.last_station().callsign == "DL3TRE"
    history.mark_worked(2)                              # gearbeitet bleibt sichtbar
    assert "DL2TWO" in [s.callsign for s in book.stations()]
    book.min_call_seconds = 0
    assert len(book.stations()) == 3


def test_setting_default_saved_and_validated(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.settings.min_call_seconds == 1
    store.update(min_call_seconds=3)
    assert SettingsStore(tmp_path).settings.min_call_seconds == 3
    raw = json.loads(store.path.read_text())
    raw["min_call_seconds"] = 9
    store.path.write_text(json.dumps(raw))
    assert SettingsStore(tmp_path).settings.min_call_seconds == 1


def test_window_passes_setting_and_page_cycles(qt, tmp_path):  # noqa: F811
    window, book, _history = window_with_logbook(tmp_path)
    window.settings.update(min_call_seconds=2)
    window.refresh()
    assert window.radio.min_call_seconds == 2 and book.min_call_seconds == 2
    page = window.build_page("settings")
    assert page.min_call_button.text() == "Kurze Durchgänge ausblenden: unter 2 s"
    seen = []
    for _ in MIN_CALL_CHOICES:
        page.next_min_call()
        seen.append(window.settings.settings.min_call_seconds)
    assert seen == [3, 0, 1, 2]
    page.next_min_call()
    page.next_min_call()
    assert page.min_call_button.text() == "Kurze Durchgänge ausblenden: aus"
    page.reject()
    window.close()
