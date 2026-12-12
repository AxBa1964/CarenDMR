"""DigiFunk – mehr zur Station: gearbeitet, Entfernung/Richtung, Hinweise (0.2.1.249)."""
from __future__ import annotations

import json

import pytest

from carendmr.digifunk.radio import Heard
from carendmr.digifunk.station_info import (
    StationFacts,
    StationInfo,
    StationInfoError,
    compass,
    distance_bearing,
    facts_text,
    normalized_locator,
)
from carendmr.qrz.service import QrzNotFound, QrzProfile, QrzServiceError
from tests.test_digifunk_logbuch_021240 import heard, make_logbook, window_with_logbook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401

BERLIN = (52.52, 13.405)
MUNICH = (48.137, 11.575)


class FakeLookup:
    def __init__(self, profiles=None, error=None):
        self.profiles = profiles or {}
        self.error = error
        self.calls = []

    def lookup(self, call):
        self.calls.append(call)
        if self.error is not None:
            raise self.error
        if call not in self.profiles:
            raise QrzNotFound(call)
        return self.profiles[call]


def make_info(tmp_path, *, lookup=None, position=None, history=None):
    info = StationInfo(tmp_path, history, lookup=lookup, station_position=lambda: position,
                       run_async=lambda job: job())
    return info


def with_qrz(info):
    info.set_qrz_login("dk7ee", "geheim")
    return info


# ------------------------------------------------------------- Rechnen
def test_distance_bearing_and_compass():
    distance, bearing = distance_bearing(BERLIN, MUNICH)
    assert 495 < distance < 510 and 190 < bearing < 200
    assert compass(bearing) == "S"
    assert [compass(d) for d in (0, 44, 46, 90, 135, 180, 225, 270, 315, 359)] == \
        ["N", "NO", "NO", "O", "SO", "S", "SW", "W", "NW", "N"]
    assert compass(90, "en") == "E"
    assert distance_bearing(BERLIN, BERLIN)[0] == 0


def test_locator_input():
    assert normalized_locator(" jo52fi ") == "JO52FI" and normalized_locator("JO62") == "JO62"
    for bad in ("", "XX99", "JO5", "JO52F"):
        with pytest.raises(StationInfoError):
            normalized_locator(bad)


def test_facts_text():
    assert facts_text(StationFacts(hint="qrz"), "de") == \
        "noch nicht gearbeitet · Entfernung/Richtung: QRZ.com-Abfrage unter Logbuch → Einstellungen"
    text = facts_text(StationFacts(worked_at="2026-12-03T10:00:00+00:00", distance_km=504.4, bearing=195.6), "de")
    assert text == "✓ gearbeitet 03.12.2026 · 504 km S (196°)"
    assert facts_text(StationFacts(), "en") == "not worked yet"             # ohne Standort: nichts dazu


# --------------------------------------------------------- Einrichtung
def test_qrz_login_keeps_other_values(tmp_path):
    info = make_info(tmp_path)
    assert not info.qrz_configured() and info.qrz_user() == ""
    (tmp_path / "config").mkdir()
    info.qrz_path.write_text(json.dumps({"maptiler_api_key": "k"}), encoding="utf-8")
    with pytest.raises(StationInfoError):
        info.set_qrz_login("dk7ee", "")
    info.set_qrz_login(" dk7ee ", "geheim")
    data = json.loads(info.qrz_path.read_text(encoding="utf-8"))
    assert data == {"maptiler_api_key": "k", "username": "dk7ee", "password": "geheim", "own_callsign": "DK7EE"}
    assert info.qrz_user() == "dk7ee" and info.qrz_configured()
    info.clear_qrz_login()
    assert not info.qrz_configured()


def test_locator_overrides_station_position(tmp_path):
    info = make_info(tmp_path, position=MUNICH)
    assert info.own_position() == MUNICH                                  # aus der Station
    info.set_locator("jo62qm")
    assert info.locator() == "JO62QM" and info.own_position() != MUNICH
    info.set_locator("")
    assert info.own_position() == MUNICH
    assert make_info(tmp_path / "x").own_position() is None


# --------------------------------------------------------------- Fakten
def test_hints_only_when_needed(tmp_path):
    lookup = FakeLookup({"DO4ADK": QrzProfile("DO4ADK", latitude=MUNICH[0], longitude=MUNICH[1])})
    info = make_info(tmp_path, lookup=lookup)
    assert info.facts("DO4ADK").hint == "qrz"
    with_qrz(info)
    info._lookup = lookup
    assert info.facts("DO4ADK").hint == "locator"
    info.set_locator("JO62QM")                                             # Berlin
    info._lookup = lookup
    facts = info.facts("DO4ADK")
    assert facts.hint == "" and 480 < facts.distance_km < 520 and compass(facts.bearing) == "S"
    info.facts("DO4ADK")
    assert lookup.calls == ["DO4ADK"]                                      # gemerkt


def test_qrz_without_location_or_unknown_shows_nothing(tmp_path):
    lookup = FakeLookup({"DO4ADK": QrzProfile("DO4ADK"),
                         "DL1ABC": QrzProfile("DL1ABC", grid="JN58td")})
    info = with_qrz(make_info(tmp_path, position=BERLIN))
    info._lookup = lookup
    assert info.facts("DO4ADK") == StationFacts()                          # kein Standort: kein Hinweis
    assert info.facts("DL9ZZZ") == StationFacts()                          # nicht gefunden
    assert info.facts("DL1ABC").distance_km is not None                    # Locator reicht
    assert info.facts("2621234") == StationFacts()                         # nur ID: nicht fragen
    assert "2621234" not in lookup.calls


def test_qrz_error_is_retried_later(tmp_path, monkeypatch):
    from carendmr.digifunk import station_info

    lookup = FakeLookup(error=QrzServiceError("kein Netz"))
    info = with_qrz(make_info(tmp_path, position=BERLIN))
    info._lookup = lookup
    clock = [1000.0]
    monkeypatch.setattr(station_info.time, "monotonic", lambda: clock[0])
    info._setup = None
    assert info.facts("DO4ADK").distance_km is None
    info.facts("DO4ADK")
    assert lookup.calls == ["DO4ADK"]                                      # nicht gleich wieder
    clock[0] += station_info.RETRY_SECONDS + 1
    lookup.error = None
    lookup.profiles["DO4ADK"] = QrzProfile("DO4ADK", latitude=MUNICH[0], longitude=MUNICH[1])
    assert info.facts("DO4ADK").distance_km is not None


def test_worked_from_logbook(tmp_path):
    book, history = make_logbook(tmp_path)
    heard(history)
    info = book.station_info
    assert info.facts("DO4ADK", 2621234).worked_at == ""
    book.log_last()
    assert info.facts("DO4ADK", 2621234).worked_at != ""                  # nach „QSO loggen“ neu gelesen
    assert info.facts("DO4ADK", 0).worked_at != ""                         # auch über das Rufzeichen
    assert info.facts("DK7EE", 2627777).worked_at == ""


# -------------------------------------------------------------- Anzeige
def test_main_view_shows_station_line(qt, tmp_path, monkeypatch):  # noqa: F811
    window, book, _history = window_with_logbook(tmp_path)
    monkeypatch.setattr(window.radio.backend, "current",
                        lambda: Heard("DL1ABC", "Hans", "Augsburg", "Germany", 262, 5.0, source_id=2621111))
    window.refresh()
    assert window.station_label.text() == \
        "noch nicht gearbeitet · Entfernung/Richtung: QRZ.com-Abfrage unter Logbuch → Einstellungen"
    window.ptt_down()
    window.refresh()
    assert window.station_label.text() == ""                               # beim Senden nicht
    window.ptt_up()
    monkeypatch.setattr(window.radio.backend, "current", lambda: None)
    window.refresh()
    assert window.station_label.text() == ""
    window.close()


def test_main_view_without_logbook_stays_empty(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    window.refresh()
    assert window.station_label.text() == ""
    window.close()


def test_settings_page_buttons(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    book, _history = make_logbook(tmp_path)
    page = pages.LogbookSettingsPage(None, "de", book)
    assert page.lookup_button.text() == "QRZ-Abfrage einrichten (Entfernung)"
    assert page.locator_button.text() == "Eigener Locator: fehlt"
    answers = iter(["dk7ee", "geheim", "jo62qm"])
    asked = []
    monkeypatch.setattr(page, "_ask_text", lambda title, *a, **k: asked.append((title, k.get("secret"))) or next(answers))
    monkeypatch.setattr(book.station_info, "_run_async", lambda job: None)  # 0.2.1.328: Abo-Abfrage ohne Netz
    page.edit_qrz_lookup()
    assert asked[1] == ("QRZ.com-Passwort", True)                          # Passwort verdeckt
    first, second = page.lookup_button.text().split("\n")                 # 0.2.1.328: zweite Zeile Abo-Stand
    assert first == "QRZ-Abfrage: dk7ee (ändern)" and second == "Abo wird geprüft …"
    assert "geheim" not in page.lookup_button.text()
    page.edit_locator()
    assert page.locator_button.text() == "Eigener Locator: JO62QM"
    monkeypatch.setattr(page, "_ask_text", lambda *a, **k: "XX")
    page.edit_locator()
    assert "Locator" in page.message_label.text()
    page.reject()
