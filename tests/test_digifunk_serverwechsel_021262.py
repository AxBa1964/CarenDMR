"""DigiFunk – automatischer Serverwechsel master2 ↔ master1 (Idee 5, 0.2.1.262)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.server_switch import ServerSwitch
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_verbindung_021250 import watched

EXAMPLE = Path(__file__).resolve().parent.parent / "config" / "brandmeister.example.json"
SILENT = ("error", "Der Server antwortet nicht mehr (seit 30 Sekunden keine Antwort).")


def station(tmp_path, host="master2.bm262.de", port=62031):
    config = tmp_path / "config"
    config.mkdir(exist_ok=True)
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data.update(host=host, port=port, password="geheim-test", callsign="DK7EE", dmr_id=2632198)
    (config / "brandmeister.local.json").write_text(json.dumps(data), encoding="utf-8")
    return config / "brandmeister.local.json"


def stored(path):
    return json.loads(path.read_text(encoding="utf-8"))


def make(tmp_path, auto=True):
    store = SettingsStore(tmp_path)
    store.update(server_auto=auto)
    return ServerSwitch(tmp_path, lambda: store.settings, store.update), store


def test_switch_and_restore_keep_everything_else(tmp_path):
    path = station(tmp_path)
    switch, store = make(tmp_path)
    assert switch.alternative().host == "master1.bm262.de"
    assert switch.switch() == "master1.bm262.de"
    data = stored(path)
    assert data["host"] == "master1.bm262.de" and data["password"] == "geheim-test" and data["dmr_id"] == 2632198
    assert store.settings.server_home == "master2.bm262.de:62031"
    assert switch.on_alternate() == "master1.bm262.de"
    assert switch.restore_home() == "master2.bm262.de"
    assert stored(path)["host"] == "master2.bm262.de" and store.settings.server_home == ""
    assert switch.on_alternate() == "" and switch.restore_home() is None


def test_own_server_or_missing_file_never_switches(tmp_path):
    switch, _store = make(tmp_path)
    assert switch.alternative() is None and switch.switch() is None      # keine Datei
    station(tmp_path, host="127.0.0.1", port=62030)                       # eigener UDPProvider
    assert switch.alternative() is None and switch.switch() is None


def watched_with_switch(tmp_path, auto=True):
    path = station(tmp_path)
    switch, store = make(tmp_path, auto)
    watch, radio, backend, clock = watched(("connected", ""))
    watch.switcher = switch
    radio.select(Channel(262, "Deutschland"))
    watch.tick()
    backend.state_value = SILENT
    watch.tick()
    watch.take_notices()
    return watch, backend, clock, path, store


def run_retries(watch, clock, count):
    for _ in range(count):
        clock.now += 61
        watch.tick()


def test_watch_switches_after_three_failed_retries(tmp_path):
    watch, backend, clock, path, _store = watched_with_switch(tmp_path)
    run_retries(watch, clock, 2)
    assert stored(path)["host"] == "master2.bm262.de"                    # noch nicht
    hosts = []
    original = backend.connect

    def connect(channel):
        hosts.append(stored(path)["host"])
        backend.connect_result = hosts[-1] == "master1.bm262.de"
        return original(channel)

    backend.connect = connect
    run_retries(watch, clock, 1)
    assert hosts == ["master2.bm262.de", "master1.bm262.de"] and not watch.lost
    assert watch.take_notices() == ["Server antwortet nicht – versuche master1.bm262.de …",
                                    "Auf Ausweichserver master1.bm262.de gewechselt.",
                                    "Wieder verbunden: 262 Deutschland."]


def test_rejected_on_fallback_goes_back_and_stays(tmp_path):
    watch, backend, clock, path, store = watched_with_switch(tmp_path)
    original = backend.connect

    def connect(channel):
        if stored(path)["host"] == "master1.bm262.de":
            backend.state_value = ("error", "MSTNAK")
        return original(channel)

    backend.connect = connect
    run_retries(watch, clock, 3)
    notices = watch.take_notices()
    assert notices[-1] == ("master1.bm262.de hat die Anmeldung abgelehnt – zurück zu master2.bm262.de, "
                           "kein weiterer Wechsel.")
    assert stored(path)["host"] == "master2.bm262.de" and watch.switcher.blocked
    backend.state_value = SILENT
    run_retries(watch, clock, 3)
    assert stored(path)["host"] == "master2.bm262.de"


def test_off_or_no_internet_does_not_switch(tmp_path):
    watch, _backend, clock, path, _store = watched_with_switch(tmp_path, auto=False)
    run_retries(watch, clock, 4)
    assert stored(path)["host"] == "master2.bm262.de"
    shutil.rmtree(tmp_path / "config")
    watch, backend, clock, path, _store = watched_with_switch(tmp_path)
    backend.state_value = ("error", "[Errno 101] Network is unreachable")
    run_retries(watch, clock, 4)
    assert stored(path)["host"] == "master2.bm262.de"


def test_settings_button_and_status_line(qt, tmp_path):  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("settings")
    assert page.server_button.text() == "Automatischer Serverwechsel: nur bei master1/master2"
    path = station(tmp_path)
    page.update_texts()
    assert page.server_button.isEnabled() and page.server_button.text() == "Automatischer Serverwechsel: aus"
    page.server_button.click()
    assert window.settings.settings.server_auto
    window.server_switch.switch()
    window.watch_connection(force=True)
    window.refresh()
    assert "Ausweichserver master1" in window.state_label.text()
    assert stored(path)["host"] == "master1.bm262.de"
    window.close()
