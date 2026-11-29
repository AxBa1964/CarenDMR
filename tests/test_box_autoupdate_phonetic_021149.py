"""0.2.1.149: Rufzeichen im Buchstabieralphabet + automatisches Kontakt-Update."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from carendmr.box.keypad.actions import phonetic_callsign, spoken_station
from carendmr.box.keypad.config import load_keypad_config, save_behavior
from carendmr.box.keypad.contact_update import contact_update_due
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore


# ----------------------------------------------------- Buchstabieralphabet

def test_phonetic_callsign_examples():
    assert phonetic_callsign("DL4FCT") == "Delta Lima 4, Foxtrot Charlie Tango"
    assert phonetic_callsign("W3WGS") == "Whisky 3, Whisky Golf Sierra"


def test_phonetic_callsign_without_digit_has_no_comma():
    assert phonetic_callsign("ABC") == "Alfa Bravo Charlie"


def test_phonetic_callsign_empty():
    assert phonetic_callsign("") == ""


def test_phonetic_callsign_keeps_unknown_chars():
    # Portabel-Zusatz „/P" bleibt erhalten.
    assert phonetic_callsign("DL1AB/P") == "Delta Lima 1, Alfa Bravo / Papa"


def test_spoken_station_phonetic_toggle():
    assert spoken_station("DL4FCT", "Hans", "Deutschland", 1, phonetic=True) == (
        "Delta Lima 4, Foxtrot Charlie Tango, Hans, Deutschland")
    assert spoken_station("DL4FCT", "Hans", "Deutschland", 1, phonetic=False) == (
        "DL4FCT, Hans, Deutschland")


def test_spoken_station_without_callsign_uses_dmr_id():
    assert spoken_station("", "", "", 999, phonetic=True) == "DMR-ID 999"


# --------------------------------------------------- Fälligkeit Auto-Update

def test_contact_update_due_never_when_interval_zero():
    assert contact_update_due("", 0) is False
    old = (datetime.now(timezone.utc) - timedelta(days=99)).isoformat()
    assert contact_update_due(old, 0) is False


def test_contact_update_due_when_never_loaded():
    assert contact_update_due("", 7) is True


def test_contact_update_due_by_age():
    old = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
    fresh = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    assert contact_update_due(old, 7) is True
    assert contact_update_due(fresh, 7) is False


def test_contact_update_due_invalid_date_triggers_update():
    assert contact_update_due("kein-datum", 7) is True


# --------------------------------------------------------------- Konfig

def test_defaults_are_phonetic_and_weekly(tmp_path):
    behavior = load_keypad_config(tmp_path).behavior
    assert behavior.callsign_phonetic is True
    assert behavior.contact_update_days == 7


def test_save_behavior_round_trip(tmp_path):
    save_behavior(
        tmp_path, signal_before_tx=True, signal_after_tx=False,
        talkgroup_announce="name", volume_levels=8, espeak_wpm=150,
        callsign_announce="kurzform", contact_update_days=14,
    )
    behavior = load_keypad_config(tmp_path).behavior
    assert behavior.callsign_phonetic is False
    assert behavior.contact_update_days == 14
    assert behavior.talkgroup_announce == "name"


def test_save_behavior_rejects_bad_interval(tmp_path):
    with pytest.raises(ValueError, match="Rhythmus"):
        save_behavior(
            tmp_path, signal_before_tx=True, signal_after_tx=True,
            talkgroup_announce="name_nummer", volume_levels=10, espeak_wpm=160,
            callsign_announce="alphabet", contact_update_days=5,
        )


def test_save_behavior_rejects_bad_callsign_mode(tmp_path):
    with pytest.raises(ValueError, match="Rufzeichen"):
        save_behavior(
            tmp_path, signal_before_tx=True, signal_after_tx=True,
            talkgroup_announce="name_nummer", volume_levels=10, espeak_wpm=160,
            callsign_announce="quatsch", contact_update_days=7,
        )


# ------------------------------------------------------- Web-Bedienung

def _login(app) -> str:
    response = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1",
    }))
    return response.set_cookie


def _cookies(token: str) -> dict:
    return {SESSION_COOKIE: token}


def test_bedienung_page_has_new_controls_and_saves(tmp_path):
    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore())
    token = _login(app)

    html = app.handle(Request("GET", "/bedienung", {}, _cookies(token))).body
    assert 'name="rufzeichen_ansage"' in html
    assert 'name="kontakt_update_tage"' in html
    csrf = re.search(r'name="csrf" value="([^"]+)"', html).group(1)

    app.handle(Request("POST", "/bedienung", {
        "csrf": csrf, "talkgroup_announce": "name_nummer", "volume_levels": "10",
        "espeak_wpm": "160", "rufzeichen_ansage": "kurzform", "kontakt_update_tage": "30",
    }, _cookies(token)))

    behavior = load_keypad_config(tmp_path).behavior
    assert behavior.callsign_phonetic is False
    assert behavior.contact_update_days == 30
