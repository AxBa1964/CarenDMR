"""DigiFunk – Funkrunden aufzeichnen, Kachel „Funkrunden“, Sprache unter Einstellungen (0.2.1.248)."""
from __future__ import annotations

import wave
from types import SimpleNamespace

from carendmr.digifunk.actions import Action
from carendmr.digifunk.radio import make_recorder
from carendmr.digifunk.round_recorder import RoundRecorder
from carendmr.digifunk.rounds import Round, RoundsStore
from tests.test_digifunk_funkrunden_021247 import at, make
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def frames(path):
    with wave.open(str(path), "rb") as handle:
        assert (handle.getframerate(), handle.getsampwidth(), handle.getnchannels()) == (8000, 2, 1)
        return handle.getnframes()


# ------------------------------------------------------------ Aufzeichnung
def test_recorder_filters_talkgroup_and_own_tx(tmp_path):
    clock = Clock()
    recorder = RoundRecorder(tmp_path, clock=clock)
    path = recorder.start("Rundspruch NI/2", 2623, 30)
    assert recorder.active and path.parent.name == "Mitschnitte"
    assert path.name.startswith("Funkrunde_") and path.name.endswith("_Rundspruch_NI_2.wav")
    recorder.add_rx(262, [100] * 160)              # andere TG: nicht
    recorder.add_tx([100] * 160)                   # nicht auf der TG der Runde: nicht
    recorder.add_rx(2623, [100] * 160)
    recorder.on_round_channel = True
    clock.now += 0.02
    recorder.add_tx([200] * 160)
    clock.now += 600                                # lange Pause → auf 1 s gekürzt
    recorder.add_rx(2623, [300] * 160)
    assert recorder.stop() == path
    assert frames(path) == 160 * 3 + 8000
    assert not recorder.active and recorder.stop() is None


def test_recorder_time_limit_and_empty(tmp_path):
    clock = Clock()
    recorder = RoundRecorder(tmp_path, clock=clock)
    path = recorder.start("Leer", 91, 30)
    assert recorder.stop() is None and not path.exists()          # nichts gehört → keine Datei
    path = recorder.start("Kurz", 91, 30)
    recorder.add_rx(91, [1] * 160)
    clock.now += 30 * 60
    assert recorder.expired() and recorder.remaining_seconds() == 0
    recorder.add_rx(91, [1] * 160)                                  # nach Ablauf nichts mehr
    recorder.stop()
    assert frames(path) == 160


def test_store_keeps_record_minutes(tmp_path):
    store = RoundsStore(tmp_path)
    store.put(Round("A", 262, record_minutes=60))
    store.put(Round("B", 91, record_minutes=45))                    # keine Auswahl → aus
    assert {r.name: r.record_minutes for r in store.load()} == {"A": 60, "B": 0}


def test_make_recorder_hooks_core(tmp_path):
    hooks = {}
    core = SimpleNamespace(
        project_root=tmp_path,
        receive_service=SimpleNamespace(set_decoded_pcm_callback=lambda cb: hooks.update(rx=cb)),
        audio_send_service=SimpleNamespace(set_tx_pcm_observer=lambda cb: hooks.update(tx=cb)))
    recorder = make_recorder(core)
    path = recorder.start("X", 262, 30)
    hooks["rx"](2621234, 262, 2, 7, (5,) * 160, 0)
    recorder.on_round_channel = True
    hooks["tx"]((6,) * 160)
    recorder.stop()
    assert frames(path) >= 320


# ---------------------------------------------------------------- Fenster
def window_with_recorder(tmp_path, minutes=30):
    window, backend, radio = make(tmp_path)
    clock = Clock()
    backend.recorder = RoundRecorder(tmp_path, clock=clock)
    item = window.rounds.store.load()[0]
    window.rounds.store.put(Round(item.name, item.talkgroup, days=item.days, start=item.start,
                                  record_minutes=minutes, id=item.id))
    return window, backend, radio, clock


def test_window_records_round_and_saves(qt, tmp_path):  # noqa: F811
    window, backend, radio, clock = window_with_recorder(tmp_path)
    window.check_rounds(at(19, 30))
    recorder = backend.recorder
    assert recorder.active and "Aufnahme läuft (30 Min.)." in window.message_label.text()
    assert recorder.path.name.startswith("Funkrunde_2026-12-07_19-30_Rundspruch_NI")
    window.refresh()
    assert recorder.on_round_channel                                 # auf der TG der Runde
    assert "● Aufnahme, noch 30 Min." in window.mode_label.text()
    recorder.add_rx(2623, [9] * 160)
    clock.now += 30 * 60
    window.refresh()                                                 # Zeit um → abgeschlossen
    assert not recorder.active
    assert "Aufnahme Rundspruch NI gespeichert: Mitschnitte/Funkrunde_" in window.message_label.text()
    assert not backend.tx                                            # nie gesendet
    window.close()


def test_record_key_stops_early_and_close_finishes(qt, tmp_path):  # noqa: F811
    window, backend, _radio, _clock = window_with_recorder(tmp_path)
    window.trigger(Action.RECORD)                    # seit 0.2.1.275: freie Aufnahme an …
    assert window.message_label.text() == "Aufnahme läuft …"
    window.trigger(Action.RECORD)                    # … und wieder aus
    assert window.message_label.text() == "Aufnahme beendet – nichts zu hören, keine Datei."
    window.check_rounds(at(19, 30))
    window.trigger(Action.RECORD)
    assert not backend.recorder.active
    assert window.message_label.text() == "Aufnahme Rundspruch NI beendet – nichts zu hören, keine Datei."
    window.close()
    window2, backend2, _radio2, _clock2 = window_with_recorder(tmp_path / "b")
    window2.check_rounds(at(19, 30))
    backend2.recorder.add_rx(2623, [1] * 160)
    path = backend2.recorder.path
    window2.close()                                                  # Beenden schließt die Datei ab
    assert not backend2.recorder.active and frames(path) == 160


def test_without_recorder_round_still_switches(qt, tmp_path):  # noqa: F811
    window, backend, radio, _clock = window_with_recorder(tmp_path)
    backend.recorder = None
    window.check_rounds(at(19, 30))
    assert radio.channel.talkgroup == 2623
    assert "Aufnahme hier nicht möglich." in window.message_label.text()
    window.close()


# ----------------------------------------------------------------- Seiten
def test_edit_page_record_button_and_list_text(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("rounds")
    edit = pages.RoundEditPage(page, "de", window.rounds.store, Round("NI", 2623))
    assert edit.record_button.text() == "Aufzeichnen: aus"
    edit.next_record()
    edit.next_record()
    assert edit.record_button.text() == "Aufzeichnen: 60 Min." and edit.record_button.isChecked()
    assert edit.save_button.parent() is not None
    edit.save()
    assert window.rounds.store.load()[0].record_minutes == 60
    assert pages.round_text(window.rounds.store.load()[0], "de").endswith("umschalten · Aufnahme 60 Min.")
    window.close()


def test_favorites_page_without_rounds_button(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    favorites = window.build_page("favorites")
    assert not hasattr(favorites, "rounds_button")
    page = window.build_page("rounds")
    assert page.windowTitle() == "Runden"                 # Name seit 0.2.1.277
    window.close()


def test_language_in_settings(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    page = window.build_page("settings")
    assert page.language_button.text() == "Sprache: Deutsch → Language: English"
    assert page.focusWidget() in (None, page.language_button)
    page.language_button.click()
    assert window.language == "en"
    assert page.title_label.text() == "Settings" and page.back_button.text() == "Back"
    assert page.language_button.text() == "Language: English → Sprache: Deutsch"
    page.next_language()
    assert window.language == "de" and page.title_label.text() == "Einstellungen"
    page.reject()
    window.close()
