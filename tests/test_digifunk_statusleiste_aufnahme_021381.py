"""DigiFunk – Statusleiste zeigt nie Formatbefehle; Rundenaufnahme endet mit der Runde (0.2.1.381, 16.12.2026)."""
from __future__ import annotations

from carendmr.digifunk.actions import Action
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_funkrunden_021247 import at
from tests.test_digifunk_rundenaufnahme_021248 import window_with_recorder


def test_status_label_elides_visible_text_only(qt):  # noqa: F811
    from carendmr.digifunk.window import ElideLabel

    label = ElideLabel(60)
    label.setText("<span style='color:#2ecc71'>●</span> DMR · verbunden · AGC · Scanner · Ausweichserver")
    assert label.parts() == ("#2ecc71", "DMR · verbunden · AGC · Scanner · Ausweichserver")
    assert label.visible_text().startswith("● DMR")
    label.resize(140, 30)
    label.show()
    qt.processEvents()
    assert "<" not in label.elided_text() and label.elided_text().endswith("…")
    label.grab()                                       # zeichnet ohne Fehler (Punkt + gekürzter Text)
    label.resize(2000, 30)
    assert label.elided_text() == label.visible_text()   # passt: kein „…“, nichts Rohes
    label.setText("Feed: <b>verbunden</b> &amp; gut")
    assert label.visible_text() == "Feed: verbunden & gut"


def test_main_status_bar_never_shows_markup(qt, tmp_path):  # noqa: F811
    window, _backend, _radio = make_window(tmp_path)
    window.resize(1024, 600)
    window.show()
    window.refresh()
    qt.processEvents()
    for label in (window.state_label, window.link_label):
        assert "<span" not in label.elided_text() and "<span" not in label.visible_text()
    window.close()


def test_round_end_stops_round_recording(qt, tmp_path):  # noqa: F811
    window, backend, _radio, _clock = window_with_recorder(tmp_path)
    window.check_rounds(at(19, 30))
    recorder = backend.recorder
    assert recorder.active and window.round_log.active
    recorder.add_rx(2623, [9] * 160)
    text = window.finish_round_log()                   # „Runde beenden“ / 20 Minuten Stille
    assert not recorder.active and "Aufnahme Rundspruch NI gespeichert" in text
    window.close()


def test_free_recording_keeps_running(qt, tmp_path):  # noqa: F811
    window, backend, radio, _clock = window_with_recorder(tmp_path, minutes=0)
    window.check_rounds(at(19, 30))
    assert window.round_log.active and not backend.recorder.active
    window.trigger(Action.RECORD)                      # freie Aufnahme (roter Knopf)
    assert backend.recorder.active and backend.recorder.free
    window.finish_round_log()
    assert backend.recorder.active                     # läuft weiter
    window.trigger(Action.RECORD)
    window.close()
