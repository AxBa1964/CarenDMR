"""0.2.1.439: Portable – feine Lautstärke, Ansagen laut, Klang, Sperrliste, Funkfreunde, Rückruf, QRZ."""

from __future__ import annotations

import json
from datetime import time as clock_time
from types import SimpleNamespace

import numpy as np
import pytest

from carendmr.box.display.status import DisplayStatus
from carendmr.portable import audio_levels as al
from carendmr.portable import pages, render
from carendmr.portable.operation_settings import OperationSettings
from carendmr.portable.stations import FRIEND_LABELS, PortableStations, StationSettings
from carendmr.portable.ui import PortableUi


def _now(job):
    job()


# ------------------------------------------------------------------ Lautstärke
def test_zwanzig_stufen_zu_je_zwei_db():
    assert al.volume_factor(400) == pytest.approx(4.0)              # Stufe 20 = bisher Stufe 10
    assert al.volume_factor(0) == 0.0
    ratio = al.volume_factor(19 * 20) / al.volume_factor(20 * 20)
    assert 20 * np.log10(ratio) == pytest.approx(-2.0)
    assert 20 * np.log10(al.volume_factor(20) / 4.0) == pytest.approx(-38.0)


def test_umrechnung_einmalig_und_gleich_laut(tmp_path):
    op = SimpleNamespace(output_volume_percent=80.0)                # bisher Stufe 2 von 10 (Faktor 0,8)
    op.set_output_volume_percent = lambda p: setattr(op, "output_volume_percent", p)
    level = al.migrate_volume(tmp_path, op)
    assert level == 13 and op.output_volume_percent == 260
    assert al.volume_factor(260) == pytest.approx(0.8, rel=0.15)
    assert al.migrate_volume(tmp_path, op) is None                  # nur einmal


def test_keypad_bekommt_zwanzig_stufen(tmp_path):
    al.ensure_volume_levels(tmp_path)
    data = json.loads((tmp_path / "config" / "keypad.local.json").read_text(encoding="utf-8"))
    assert data["bedienung"]["lautstaerke_stufen"] == 20


# ------------------------------------------------------------------ Ansagen laut
def test_ansagen_auf_eigene_lautstaerke(tmp_path):
    extras = al.SoundExtras(tmp_path)
    played = []
    play = al.speech_player(lambda d, r, s: played.append(d), extras)
    play(np.array([0.0, 0.1, -0.2], dtype=np.float32), 22050, None)
    assert float(np.max(np.abs(played[0]))) == pytest.approx(extras.announce_peak())
    loud = extras.announce_peak()
    extras.step_announce(+1)
    assert 20 * np.log10(extras.announce_peak() / loud) == pytest.approx(3.0)
    assert al.SoundExtras(tmp_path).announce_volume == 6            # gespeichert


def test_box_anhebung_nicht_fuer_sprache(tmp_path):
    mixer = SimpleNamespace(_level_announcement=lambda arr: arr * 10)
    assert al.install_speech_level(mixer)
    seen = []
    extras = al.SoundExtras(tmp_path)
    play = al.speech_player(lambda d, r, s: seen.append(mixer._level_announcement(d)), extras)
    play(np.array([0.5], dtype=np.float32), 22050, None)
    assert float(seen[0][0]) == pytest.approx(extras.announce_peak())
    assert float(mixer._level_announcement(np.array([0.1]))[0]) == pytest.approx(1.0)   # Töne wie bisher


def test_tiefen_hoehen_filter(tmp_path):
    pytest.importorskip("scipy")
    extras = al.SoundExtras(tmp_path)
    shelf = al.ShelfFilter(extras)
    data = np.sin(np.linspace(0, 200 * np.pi, 4800)).astype(np.float32) * 1000
    assert shelf(data, 48000) is data                               # 0/0 = unverändert
    extras.cycle_tone("bass")
    assert extras.bass == 3 and al.SoundExtras(tmp_path).bass == 3
    out = shelf(data, 48000)
    assert out.shape == data.shape and float(np.max(np.abs(out))) > 1000   # 1 kHz-Anteil … tiefer Ton lauter


# ------------------------------------------------------------------ Betrieb
def test_betrieb_nacht_und_kurze_durchgaenge(tmp_path):
    ops = OperationSettings(tmp_path, SimpleNamespace(operation=None))
    assert ops.is_night(clock_time(23, 0)) is False                 # Vorgabe aus
    ops.change("night")
    assert ops.night == "22-6" and ops.is_night(clock_time(23, 0)) and not ops.is_night(clock_time(12, 0))
    ops.change("mincall")
    assert ops.min_call == 2


# ------------------------------------------------------------------ Stationen
class _Op:
    def __init__(self):
        self.calls = []

    def connect(self, dmr_id, slot, kind):
        self.calls.append((dmr_id, slot, kind))

    def current_call(self):
        return SimpleNamespace(source_id=2621234, callsign="DL1ABC")


class _Hub:                                  # kein echter BrandMeister-Feed im Test
    def __init__(self):
        self.wanted = {}
        self.running = False
        self.state = "off"

    def need(self, name, wanted):
        self.wanted[name] = wanted
        return wanted

    def add_listener(self, listener):
        pass

    def tick(self):
        pass


def _stations(tmp_path, internet="WLAN"):
    op = _Op()
    actions = SimpleNamespace(operation=op, cleared=[])
    actions.clear_receive_mute = lambda: actions.cleared.append(True)
    st = PortableStations(tmp_path, actions, internet=lambda: internet, run=_now, clock=lambda: 0.0,
                          hub=_Hub())
    return st, actions, op


def test_sperrliste_macht_stumm(tmp_path):
    st, _actions, _op = _stations(tmp_path)
    assert st.speaker_blocked() is False
    assert st.toggle_block(2621234, "DL1ABC") is True
    assert st.speaker_blocked() is True and st.blocked(callsign="dl1abc")
    assert st.toggle_block(2621234, "DL1ABC") is False and not st.speaker_blocked()


def test_funkfreunde_und_modus(tmp_path):
    st, _actions, _op = _stations(tmp_path)
    assert st.friend_mode == "wlan" and FRIEND_LABELS["immer"].endswith("MB/h)")
    st.add_friend("DL1ABC", "Hans")
    assert st.friend_index(callsign="DL1ABC") == 0
    st.cycle_friend_mode()
    assert st.friend_mode == "immer"
    assert PortableStations(tmp_path, hub=_Hub()).friend_mode == "immer"        # gespeichert
    st.remove_friend(0)
    assert not st.friends.entries()


def test_freund_feed_nur_im_wlan(tmp_path):
    st, _a, _o = _stations(tmp_path, internet="LTE")
    st.add_friend("DL1ABC")
    assert st.feed_wanted() is False                               # Vorgabe: nur WLAN
    st._internet = lambda: "WLAN"
    assert st.feed_wanted() is True
    st.sync()
    assert st._hub.wanted == {"friends": True}


def test_meldung_antippen_wechselt_tg(tmp_path):
    st, actions, _op = _stations(tmp_path)
    st.notice = ("Funkfreund DL1ABC auf TG 262", 262, 100.0)
    entered = []
    actions.tg_entry_finish = entered.append
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, stations=st)
    view = ui.view()
    assert view.friend.startswith("Funkfreund")
    box = render.BROWSE_ZONE
    ui.press(box.x + 20, box.y + 20)
    assert entered == ["262"] and st.notice is None and actions.cleared


def test_rueckruf_eine_station_privatruf(tmp_path, monkeypatch):
    st, _actions, op = _stations(tmp_path)
    contact = SimpleNamespace(dmr_id=2621234, callsign="DL1ABC")
    monkeypatch.setattr(st, "find", lambda text: [contact])
    ui = PortableUi(_actions, lambda *a: None, run=_now, clock=lambda: 0.0, stations=st)
    ui._open(pages.CALLBACK)
    assert ui.page == pages.KEYBOARD
    ui.kb_text = "DL1ABC"
    ui._keyboard_done()
    assert op.calls == [(2621234, 2, "private")] and ui.page == pages.MAIN


def test_rueckruf_mehrere_zur_auswahl(tmp_path, monkeypatch):
    st, _actions, op = _stations(tmp_path)
    found = [SimpleNamespace(dmr_id=1, callsign="DL1ABC"), SimpleNamespace(dmr_id=2, callsign="DL1ABC")]
    monkeypatch.setattr(st, "find", lambda text: found)
    ui = PortableUi(_actions, lambda *a: None, run=_now, clock=lambda: 0.0, stations=st)
    ui._keyboard_for("callback", "DL1ABC")
    ui._keyboard_done()
    assert ui.page == pages.PICK and op.calls == []


def test_qrz_schluessel_gespeichert_nicht_angezeigt(tmp_path):
    st, _a, _o = _stations(tmp_path)
    with pytest.raises(ValueError):
        st.set_qrz_key("kurz")
    st.set_qrz_key("abcd-1234-efgh-5678")
    enabled, has_key = st.qrz_state()
    assert enabled and has_key
    texts = " ".join(t for _k, t, _on in StationSettings(st).values())
    assert "ABCD" not in texts and "gespeichert" in texts
    data = json.loads((tmp_path / "config" / "qrz_logbook.local.json").read_text(encoding="utf-8"))
    assert data.get("api_key", "").startswith("ABCD")


def test_zuletzt_gehoert_filtert(tmp_path):
    st, actions, _op = _stations(tmp_path)
    st.toggle_block(0, "DB0XYZ")
    ops = OperationSettings(tmp_path, actions)
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, stations=st,
                    operation_settings=ops)
    entries = [SimpleNamespace(source_id=1, callsign="DL1ABC", duration_seconds=5.0),
               SimpleNamespace(source_id=2, callsign="DL2KUR", duration_seconds=0.4),
               SimpleNamespace(source_id=3, callsign="DB0XYZ", duration_seconds=9.0)]
    assert [e.callsign for e in ui._filter_heard(entries)] == ["DL1ABC"]


# ------------------------------------------------------------------ Anzeige
def _check(view):
    for op in pages.page_layout(view, "12:00"):
        assert op.x >= 0 and op.y >= 0
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")


def test_neue_seiten_passen(tmp_path):
    st, actions, _op = _stations(tmp_path)
    st.add_friend("DL1ABC", "Hans")
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, stations=st,
                    station_settings=StationSettings(st))
    for page in (pages.MENU, pages.SETTINGS, pages.STATION_SET, pages.FRIENDS, pages.BLOCKS):
        ui._open(page)
        _check(ui.view())


def test_funkseite_mit_freund_ampel_und_nacht():
    status = DisplayStatus(talkgroup=262, talkgroup_name="Deutschland", ready=True, clock="23:10")
    ops = render.layout(status, friend="Funkfreund DL1ABC auf TG 262", link=("green", "42 ms"))
    texts = [op.text for op in ops if hasattr(op, "text")]
    assert "42 ms" in texts and any(t.startswith("Funkfreund") for t in texts)
    for op in ops:
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")
    day = render.render_image((status, pages.UiView(pages.MAIN)))
    night = render.render_image((status, pages.UiView(pages.MAIN, night=True)))
    assert sum(night.convert("L").getdata()) < sum(day.convert("L").getdata()) * 0.5


def test_anleitung_abschnitt():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs" / "portable" / "software" /
           "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "0.2.1.439" in doc and "QRZ-Schlüssel" in doc and "36 MB" in doc
