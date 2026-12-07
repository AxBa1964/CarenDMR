"""DigiFunk – Funkfreunde: eigene Liste, „melden, wenn online“ (Wunsch 07.12., 0.2.1.276)."""
from __future__ import annotations

import os
import sqlite3
from types import SimpleNamespace

import pytest

from carendmr.digifunk.blocklist import BlocklistError
from carendmr.digifunk.callwatch import CallWatch
from carendmr.digifunk.friends import FRIEND_REPEAT_SECONDS, FriendList, suggest_name

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class FakeHub:
    def __init__(self):
        self.listeners, self.needs, self.running, self.state = [], {}, True, "on"

    def add_listener(self, listener):
        self.listeners.append(listener)

    def need(self, name, wanted):
        self.needs[name] = wanted
        return wanted


def activity(call, source_id, tg, active=True):
    return SimpleNamespace(callsign=call, source_id=source_id, source_name="", target=tg,
                           talkgroup_name="", active=active, started_at=0)


def test_list_add_edit_notify_remove_and_file(tmp_path):
    friends = FriendList(tmp_path)
    friend = friends.add("do4adk", "Andreas")
    assert friend.label() == "Andreas · DO4ADK" and friend.notify
    with pytest.raises(BlocklistError):
        friends.add("DO4ADK")
    with pytest.raises(BlocklistError):
        friends.add("ABCDEF")                         # Rufzeichen ohne Ziffer
    friends.add("2621234")
    assert friends.matches(0, "do4adk") and friends.matches(2621234)
    friends.set_notify(0, False)
    assert not friends.matches(0, "DO4ADK") and friends.find(0, "DO4ADK").name == "Andreas"
    friends.update(0, "DO4ADL", "Andi")
    again = FriendList(tmp_path)                      # gespeichert
    assert [f.label() for f in again.entries()] == ["Andi · DO4ADL", "ID 2621234"]
    assert not again.entries()[0].notify
    again.remove(1)
    assert not again.wanted()                         # niemand mit 🔔 → kein Feed nötig
    assert (tmp_path / "config" / "digifunk_funkfreunde.local.json").is_file()


def test_friend_watch_reports_per_station_every_30_minutes(tmp_path):
    clock = SimpleNamespace(t=1000.0)
    hub = FakeHub()
    friends = FriendList(tmp_path)
    watch = CallWatch(friends, hub=hub, need="friends", repeat_seconds=FRIEND_REPEAT_SECONDS,
                      per_talkgroup=False, clock=lambda: clock.t)
    assert not watch.sync() and hub.needs["friends"] is False
    friends.add("DO4ADK", "Andreas")
    assert watch.sync() and hub.needs["friends"] is True
    watch.on_activity(activity("DO4ADK", 2620001, 262))
    watch.on_activity(activity("DO4ADK", 2620001, 91))        # andere TG: gleicher Freund, keine 2. Meldung
    watch.on_activity(activity("DL1XYZ", 2620002, 262))       # kein Freund
    assert [h.talkgroup for h in watch.take_hits()] == [262]
    clock.t += FRIEND_REPEAT_SECONDS + 1
    watch.on_activity(activity("DO4ADK", 2620001, 91))
    assert [h.talkgroup for h in watch.take_hits()] == [91]


def test_name_suggested_from_contacts(tmp_path):
    (tmp_path / "data").mkdir()
    with sqlite3.connect(tmp_path / "data" / "contacts.db") as db:
        db.execute("CREATE TABLE contacts (dmr_id INTEGER, callsign TEXT, first_name TEXT, last_name TEXT, "
                   "city TEXT, state TEXT, country TEXT, remarks TEXT)")
        db.execute("INSERT INTO contacts VALUES (2620001, 'DO4ADK', 'Andreas', 'X', '', '', '', '')")
    assert suggest_name(tmp_path, "do4adk") == "Andreas"
    assert suggest_name(tmp_path, "DL9ZZZ") == ""
    assert suggest_name(tmp_path / "leer", "DO4ADK") == ""


def test_window_tile_page_and_report(tmp_path):
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6 import QtWidgets

    from carendmr.digifunk.window import MENU_TILES, MenuDialog
    from tests.test_digifunk_window import make_window

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window, _backend, _settings = make_window(tmp_path)
    assert "friends" in MENU_TILES and "contacts" not in MENU_TILES
    assert MenuDialog(window, "de").buttons["friends"].text() == "Funkfreunde"
    page = window.build_page("friends")
    assert page.add_button.text() == "Hinzufügen …" and not page.notify_button.isEnabled()
    window.friendwatch.watchlist.add("DO4ADK", "Andreas")
    page.rebuild()
    assert page.list_buttons[0].text() == "🔔 Andreas · DO4ADK" and page.notify_button.isChecked()
    page.toggle_notify()
    assert page.list_buttons[0].text() == "🔕 Andreas · DO4ADK"
    page.toggle_notify()
    page.done(0)
    window.friendwatch.on_activity(activity("DO4ADK", 2620001, 26486))
    window.report_watch()
    assert window.message_label.text().startswith("Funkfreund Andreas · DO4ADK ist online: spricht auf TG 26486")
    assert window.go_button.isVisibleTo(window) and "26486" in window.go_button.text()
    system = window.build_page("system")
    assert system.contacts_button.text().startswith("Kontakte aktualisieren")
    window.close()
