"""DigiFunk – TG-Namen auch bei Nummerneingabe, Hinwechseln, Spektrum (Pi 07.12.2026, 0.2.1.279)."""
from __future__ import annotations

import json
import os

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.tg_names import TalkgroupBook
from carendmr.digifunk.window import tg_names_label
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def book(tmp_path, fetch=None, clock=lambda: 1_000_000.0, catalog=True):
    config = tmp_path / "config"
    config.mkdir(exist_ok=True)
    if catalog:
        (config / "talkgroups.json").write_text(json.dumps([
            {"target": 91, "call_type": "group", "name": "World-wide"},
            {"target": 9990, "call_type": "private", "name": "Parrot"}]), encoding="utf-8")
    return TalkgroupBook(tmp_path, fetch=fetch or (lambda timeout: {"91": "World  Wide", "2358": "London", "x": "?"}),
                         clock=clock, run_async=lambda job: job())


def test_without_bm_list_uses_builtin_catalog(tmp_path):
    names = book(tmp_path)
    assert names.cached(91) == "World-wide" and names.cached(9990) == "" and names.cached(2358) == ""
    state = names.state()
    assert state.count == 1 and not state.loaded
    assert tg_names_label(state, "de") == "TG-Liste aktualisieren (1 · mitgeliefert)"


def test_download_writes_box_format_and_wins(tmp_path):
    names = book(tmp_path)
    assert names.is_due()
    assert names.start_if_due()
    finished = names.take_finished()
    assert finished.count == 2 and not finished.error and names.take_finished() is None
    assert json.loads((tmp_path / "config" / "bm_talkgroups.local.json").read_text("utf-8")) == {
        "91": "World Wide", "2358": "London"}
    assert names.cached(2358) == "London" and names.cached(91) == "World Wide"
    state = names.state()
    assert state.loaded and state.count == 2
    assert tg_names_label(state, "de").startswith("TG-Liste aktualisieren (2 · ")


def test_weekly_and_failure_keeps_old(tmp_path):
    now = [1_000_000.0]
    names = book(tmp_path, clock=lambda: now[0])
    names.start()
    path = tmp_path / "config" / "bm_talkgroups.local.json"
    os.utime(path, (now[0], now[0]))
    assert not names.is_due() and not names.start_if_due()
    now[0] += 8 * 24 * 3600
    assert names.is_due()

    def broken(timeout):
        raise OSError("kein Netz")

    names._fetch = broken
    names.start()
    assert names.take_finished().error == "kein Netz"
    assert names.cached(2358) == "London"                        # alte Liste bleibt
    assert names.state().error == "kein Netz"


def test_busy_and_garbage(tmp_path):
    jobs = []
    names = TalkgroupBook(tmp_path, fetch=lambda t: {}, run_async=jobs.append)
    assert names.start() and not names.start()
    jobs[0]()
    assert names.take_finished().error
    assert names.cached("kaputt") == "" and names.cached(91) == ""


def test_typed_talkgroup_gets_name_and_late_list_fills_in(qt, tmp_path):  # noqa: F811
    window, backend, radio = make_window(tmp_path)
    radio.select_talkgroup(262)                                  # FakeBackend kennt 262
    assert radio.channel.name == "Deutschland"
    radio.visit_talkgroup(262)
    assert radio.channel.name == "Deutschland"
    names = {}
    backend.channel_name = lambda tg: names.get(tg, "")
    radio.select(Channel(2358))
    assert radio.channel.name == ""
    names[2358] = "London"                                       # Liste kommt später an
    radio.refresh_channel_name()
    assert radio.channel.name == "London"
    window.refresh()
    assert window.channel_label.text() == "TG 2358  London"
    window.close()


def test_setup_page_button(qt, tmp_path, monkeypatch):  # noqa: F811
    window, backend, _radio = make_window(tmp_path)
    (tmp_path / "data").mkdir(exist_ok=True)
    names = book(tmp_path / "data")
    backend.names = names
    page = window.build_page("setup")
    assert page.tg_names_button.isEnabled()
    assert page.tg_names_button.text() == "TG-Liste aktualisieren (1 · mitgeliefert)"
    page.tg_names_button.click()
    window.refresh()
    assert window.message_label.text() == "TG-Liste geladen: 2 Talkgroups."
    page.update_texts()
    assert page.tg_names_button.text().startswith("TG-Liste aktualisieren (2 · ")
    page.reject()
    window.close()
