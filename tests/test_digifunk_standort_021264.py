"""DigiFunk – Standort an BrandMeister per Locator (Idee 19, 0.2.1.264)."""
from __future__ import annotations

import json

import pytest

from carendmr.digifunk.position import PositionError, StationPosition
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_serverwechsel_021262 import station, stored


def test_locator_sets_center_and_keeps_everything_else(tmp_path):
    path = station(tmp_path)
    position = StationPosition(tmp_path)
    assert position.available and position.current() is None and position.locator() == ""
    lat, lon = position.set_locator(" jo52fi ")
    data = stored(path)
    assert data["location"] == "JO52FI" and (data["latitude"], data["longitude"]) == (lat, lon)
    assert 52.0 < lat < 53.0 and 10.0 < lon < 11.0
    assert data["password"] == "geheim-test" and data["host"] == "master2.bm262.de"
    assert position.locator() == "JO52FI"
    assert position.set_locator("") is None
    data = stored(path)
    assert data["location"] == "" and data["latitude"] == 0.0 and position.current() is None


def test_invalid_locator_or_missing_station(tmp_path):
    position = StationPosition(tmp_path)
    assert not position.available
    with pytest.raises(PositionError):
        position.set_locator("JO52FI")
    path = station(tmp_path)
    with pytest.raises(PositionError):
        position.set_locator("XYZ")
    assert stored(path).get("location", "") == ""


def test_settings_page_button(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import dialogs
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("settings")
    assert not page.position_button.isEnabled()
    assert page.position_button.text() == "Standort an BrandMeister: erst Station einrichten"
    path = station(tmp_path)
    page.update_texts()
    assert page.position_button.isEnabled() and page.position_button.text() == "Standort an BrandMeister: aus"
    monkeypatch.setattr(dialogs.TextDialog, "exec", lambda self: dialogs.TextDialog.DialogCode.Accepted)
    monkeypatch.setattr(dialogs.TextDialog, "text", "JO52fi", raising=False)
    page.edit_position()
    assert page.position_button.text() == "Standort an BrandMeister: JO52FI"
    assert "gilt nach dem nächsten Start" in page.message_label.text()
    assert json.loads(path.read_text(encoding="utf-8"))["location"] == "JO52FI"
    window.close()
