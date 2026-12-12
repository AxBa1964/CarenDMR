"""0.2.1.329: mehrere Stationen am Gerät (Konzept E7) – Gruppen und Funkfreunde getrennt."""
from __future__ import annotations

import json

import pytest

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.stations import StationBook, StationError, parse_dmr_id
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def _setup(root, callsign="DK7EE", dmr_id=2631234):
    config = root / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "brandmeister.local.json").write_text(json.dumps({
        "host": "master2.bm262.de", "port": 62031, "dmr_id": dmr_id, "password": "geheim1",
        "callsign": callsign, "latitude": 52.1, "longitude": 9.9, "location": "JO42",
    }), encoding="utf-8")
    (config / "box_favorites.local.json").write_text('{"dmr": "A"}', encoding="utf-8")
    (config / "digifunk_funkfreunde.local.json").write_text('{"friends": "A"}', encoding="utf-8")
    (root / "data").mkdir(exist_ok=True)
    (root / "data" / "digifunk_qsos.adi").write_text("A", encoding="utf-8")
    return StationBook(root)


def _bm(root):
    return json.loads((root / "config" / "brandmeister.local.json").read_text(encoding="utf-8"))


def test_dmr_id_mit_und_ohne_zusatz():
    assert parse_dmr_id("2631234") == (2631234, 0)
    assert parse_dmr_id("263123402") == (2631234, 2)
    for wrong in ("12345", "26312340x", "263123400"):
        with pytest.raises(StationError):
            parse_dmr_id(wrong)


def test_erste_station_aus_dem_zugang(tmp_path):
    book = _setup(tmp_path)
    stations = book.stations()
    assert len(stations) == 1 and stations[0].label() == "DK7EE · 2631234"
    assert book.active_id() == stations[0].id


def test_anlegen_pruefen_loeschen(tmp_path):
    book = _setup(tmp_path)
    second = book.add("dk7ee", "263123402", "kennwort")
    assert second.label() == "DK7EE · 2631234-02"
    with pytest.raises(StationError):
        book.add("DK7EE", "263123402", "x")          # doppelt
    with pytest.raises(StationError):
        book.add("DK7EE", "2631234", "")              # Kennwort fehlt
    with pytest.raises(StationError):
        book.remove(book.active_id())                 # aktive bleibt
    book.remove(second.id)
    assert len(book.stations()) == 1


def test_wechsel_tauscht_zugang_und_listen(tmp_path):
    book = _setup(tmp_path)
    first = book.active()
    other = book.add("DL1ABC", "2639999", "anderes")
    book.request_switch(other.id)
    assert book.active_id() == first.id               # erst beim Neustart
    assert book.apply_pending().id == other.id
    bm = _bm(tmp_path)
    assert (bm["callsign"], bm["dmr_id"], bm["password"]) == ("DL1ABC", 2639999, "anderes")
    assert bm["host"] == "master2.bm262.de" and bm["location"] == ""        # Server gemeinsam
    config = tmp_path / "config"
    assert not (config / "box_favorites.local.json").exists()               # eigene Gruppen: leer
    assert not (config / "digifunk_funkfreunde.local.json").exists()
    assert not (tmp_path / "data" / "digifunk_qsos.adi").exists()
    (config / "box_favorites.local.json").write_text('{"dmr": "B"}', encoding="utf-8")
    # zurück: alles von Station 1 wieder da, Station 2 aufgehoben
    book.request_switch(first.id)
    book.apply_pending()
    bm = _bm(tmp_path)
    assert (bm["callsign"], bm["password"], bm["location"]) == ("DK7EE", "geheim1", "JO42")
    assert (config / "box_favorites.local.json").read_text(encoding="utf-8") == '{"dmr": "A"}'
    assert (config / "digifunk_funkfreunde.local.json").read_text(encoding="utf-8") == '{"friends": "A"}'
    assert (tmp_path / "data" / "digifunk_qsos.adi").read_text(encoding="utf-8") == "A"
    book.request_switch(other.id)
    book.apply_pending()
    assert (config / "box_favorites.local.json").read_text(encoding="utf-8") == '{"dmr": "B"}'
    assert book.apply_pending() is None                # nichts mehr vorgemerkt


def test_aenderung_ueber_einrichtung_bleibt_erhalten(tmp_path):
    book = _setup(tmp_path)
    first = book.active()
    other = book.add("DL1ABC", "2639999", "anderes")
    data = _bm(tmp_path)
    data["password"] = "neu123"                        # z. B. über Einstellungen → Einrichtung
    (tmp_path / "config" / "brandmeister.local.json").write_text(json.dumps(data), encoding="utf-8")
    book.request_switch(other.id)
    book.apply_pending()
    book.request_switch(first.id)
    book.apply_pending()
    assert _bm(tmp_path)["password"] == "neu123"


def test_aktive_station_aendern_schreibt_zugang(tmp_path):
    book = _setup(tmp_path)
    book.update(book.active_id(), "DK7EE", "263123401", "")
    bm = _bm(tmp_path)
    assert (bm["dmr_id"], bm["hotspot_suffix"], bm["password"]) == (2631234, 1, "geheim1")


def test_taste_station_wechseln():
    assert Action.STATION in ASSIGNABLE_ACTIONS
    assert label(Action.STATION) == "Station wechseln"


def test_knopf_unter_einrichtung(qt, tmp_path):
    from carendmr.digifunk.pages import SettingsPage, StationsPage

    book = _setup(tmp_path)
    page = SettingsPage(None, "de", SettingsStore(tmp_path), section="setup", stations=book)
    assert not page.stations_button.isHidden()
    assert page.stations_button.text() == "Station: DK7EE · 2631234 …"
    assert page._first_visible() is page.stations_button
    book.add("DL1ABC", "2639999", "anderes")
    switched = []
    stations = StationsPage(None, "de", book, on_switch=switched.append)
    assert stations.list_buttons[0].text() == "✓ DK7EE · 2631234"
    assert not stations.use_button.isEnabled() and not stations.remove_button.isEnabled()
    stations.mark(1)
    assert stations.use_button.isEnabled() and stations.remove_button.isEnabled()
    stations.use_button.click()
    assert switched and switched[0].callsign == "DL1ABC"


def test_ohne_stationen_kein_knopf(qt, tmp_path):
    from carendmr.digifunk.pages import SettingsPage

    page = SettingsPage(None, "de", SettingsStore(tmp_path), section="setup")
    assert page.stations_button.isHidden()
