"""0.2.1.148: Kontaktdaten aktualisieren (A), „Wer war das?" (B), Web-Monitor (C)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions, spoken_ago, spoken_station
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.keypad.config import BehaviorConfig
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


# =========================================================== B) Wer war das?

class _WhoOperation:
    def __init__(self, current=None, last=None) -> None:
        self._current = current
        self._last = last

    def current_call(self):
        return self._current

    def last_heard(self):
        return self._last


def _who_actions(tmp_path, *, current=None, last=None, phonetic=True):
    voice = FakeVoice()
    actions = BoxKeypadActions(
        _WhoOperation(current=current, last=last),
        BoxFavoritesService(tmp_path),
        Announcer(voice, synchronous=True),
        behavior_provider=lambda: BehaviorConfig(callsign_phonetic=phonetic),
    )
    return actions, voice


def _contact(callsign, name, country):
    return SimpleNamespace(callsign=callsign, display_name=name, country=country)


def test_who_was_that_announces_current_plain(tmp_path):
    call = SimpleNamespace(
        source_id=2632198, talkgroup=91, timeslot=2, elapsed_seconds=3.0,
        contact=_contact("EA1JAX", "Jose", "Spanien"),
    )
    actions, voice = _who_actions(tmp_path, current=call, phonetic=False)
    actions.who_was_that()
    assert voice.spoken[-1] == "Es spricht EA1JAX, Jose, Spanien."


def test_who_was_that_current_phonetic(tmp_path):
    call = SimpleNamespace(
        source_id=2632198, talkgroup=91, timeslot=2, elapsed_seconds=3.0,
        contact=_contact("DL4FCT", "Hans", "Deutschland"),
    )
    actions, voice = _who_actions(tmp_path, current=call, phonetic=True)
    actions.who_was_that()
    assert voice.spoken[-1] == "Es spricht Delta Lima 4, Foxtrot Charlie Tango, Hans, Deutschland."


def test_who_was_that_current_without_contact_uses_dmr_id(tmp_path):
    call = SimpleNamespace(source_id=123, talkgroup=91, timeslot=2, elapsed_seconds=0.0, contact=None)
    actions, voice = _who_actions(tmp_path, current=call)
    actions.who_was_that()
    assert "DMR-ID 123" in voice.spoken[-1]


def test_who_was_that_falls_back_to_last_heard(tmp_path):
    from datetime import datetime, timedelta, timezone

    ended = (datetime.now(timezone.utc) - timedelta(seconds=20)).isoformat()
    entry = SimpleNamespace(
        callsign="DK7EE", name="Axel", country="Deutschland", source_id=2632198,
        ended_at=ended, talkgroup=262, timeslot=2,
    )
    actions, voice = _who_actions(tmp_path, current=None, last=entry, phonetic=False)
    actions.who_was_that()
    assert "Zuletzt gehört: DK7EE, Axel, Deutschland" in voice.spoken[-1]
    assert "vor 20 Sekunden" in voice.spoken[-1]


def test_who_was_that_nothing_heard(tmp_path):
    actions, voice = _who_actions(tmp_path, current=None, last=None)
    actions.who_was_that()
    assert "Noch keine Station" in voice.spoken[-1]


# ==================================================== Web-Test-Hilfen

def _login(app) -> str:
    response = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1",
    }))
    assert response.set_cookie
    return response.set_cookie


def _cookies(token: str) -> dict:
    return {SESSION_COOKIE: token}


def _csrf(app, token, path) -> str:
    html = app.handle(Request("GET", path, {}, _cookies(token))).body
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


# =========================================================== A) Kontaktdaten

class _FakeContacts:
    def __init__(self) -> None:
        self.count = 0
        self.date = ""
        self.updates = 0

    def info(self):
        return SimpleNamespace(record_count=self.count, updated_at=self.date)

    def update(self):
        self.updates += 1
        self.count = 42
        self.date = "2026-11-29T10:00:00+00:00"
        return self.count, self.date


def _web(tmp_path, *, contacts=None, receive_service=None, history=None):
    return BoxWebApp(
        tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
        contacts_factory=(lambda _root: contacts) if contacts is not None else None,
        history_factory=(lambda _root: history) if history is not None else None,
        receive_service=receive_service,
    )


def test_kontakte_page_shows_empty_then_updates(tmp_path):
    contacts = _FakeContacts()
    app = _web(tmp_path, contacts=contacts)
    token = _login(app)

    html = app.handle(Request("GET", "/kontakte", {}, _cookies(token))).body
    assert "Noch keine Kontaktdaten" in html

    csrf = _csrf(app, token, "/kontakte")
    result = app.handle(Request("POST", "/kontakte", {"csrf": csrf, "aktion": "update"}, _cookies(token)))
    assert contacts.updates == 1
    assert "42 Kontakte geladen" in result.body


def test_kontakte_update_failure_is_reported(tmp_path):
    class _Boom(_FakeContacts):
        def update(self):
            raise RuntimeError("radioid.net nicht erreichbar")

    contacts = _Boom()
    app = _web(tmp_path, contacts=contacts)
    token = _login(app)
    csrf = _csrf(app, token, "/kontakte")
    result = app.handle(Request("POST", "/kontakte", {"csrf": csrf, "aktion": "update"}, _cookies(token)))
    assert "fehlgeschlagen" in result.body
    assert "radioid.net nicht erreichbar" in result.body


# =============================================================== C) Monitor

class _FakeHistory:
    def __init__(self, entries) -> None:
        self._entries = entries

    def list_recent(self, limit):
        return tuple(self._entries[:limit])


def _rx(current_call, entries):
    return SimpleNamespace(
        state_store=SimpleNamespace(get=lambda: SimpleNamespace(current_call=current_call)),
        history=_FakeHistory(entries),
    )


def test_monitor_requires_login(tmp_path):
    app = _web(tmp_path)
    html = app.handle(Request("GET", "/monitor", {})).body
    assert "anmelden" in html.lower()


def test_monitor_json_reports_current_and_recent(tmp_path):
    from datetime import datetime, timedelta, timezone

    ended = (datetime.now(timezone.utc) - timedelta(seconds=30)).isoformat()
    entry = SimpleNamespace(
        callsign="DK7EE", name="Axel", country="Deutschland", source_id=2632198,
        ended_at=ended, talkgroup=262, timeslot=2,
    )
    current = SimpleNamespace(
        source_id=111, talkgroup=91, timeslot=2, elapsed_seconds=4.0,
        contact=SimpleNamespace(spoken_identity="EA1JAX, Jose, Spanien"),
    )
    app = _web(tmp_path, receive_service=_rx(current, [entry]))
    token = _login(app)

    response = app.handle(Request("GET", "/monitor", {"data": "1"}, _cookies(token)))
    assert response.content_type.startswith("application/json")
    data = json.loads(response.body)
    assert data["current"]["identity"] == "EA1JAX, Jose, Spanien"
    assert data["current"]["talkgroup"] == 91
    assert data["recent"][0]["identity"] == "DK7EE, Axel, Deutschland"
    assert data["recent"][0]["talkgroup"] == 262
    assert "vor 30 Sekunden" in data["recent"][0]["when"]


def test_monitor_json_without_current_is_null(tmp_path):
    app = _web(tmp_path, receive_service=_rx(None, []))
    token = _login(app)
    data = json.loads(app.handle(Request("GET", "/monitor", {"data": "1"}, _cookies(token))).body)
    assert data["current"] is None
    assert data["recent"] == []


def test_monitor_html_has_live_region(tmp_path):
    app = _web(tmp_path, receive_service=_rx(None, []))
    token = _login(app)
    html = app.handle(Request("GET", "/monitor", {}, _cookies(token))).body
    assert 'aria-live="polite"' in html
    assert "Aktuelle Station" in html
    assert "Zuletzt gehört" in html
