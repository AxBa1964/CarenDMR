"""0.2.1.445: Portable – Tasten kurz/lang/zusammen, Aufnahme, YSF, großes QSO-Bild."""

from __future__ import annotations

import io
import json
import wave
from types import SimpleNamespace

import pytest

from carendmr.box.display.status import DisplayStatus, Speaker
from carendmr.portable import keymap, pages, qso as Q, render
from carendmr.portable.config import CONFIG_FILE, PortableConfig, load_portable_config
from carendmr.portable.hardware import KeyRouter, _recording_who
from carendmr.portable.operation_settings import KeyAssignment
from carendmr.portable.recording import GB, MB, PortableRecording
from carendmr.portable.ui import PortableUi
from carendmr.portable.ysf_pages import PortableYsf


def _now(job):
    job()


def _ops_fit(ops):
    for op in ops:
        assert op.x >= 0 and op.y >= 0
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320


# ------------------------------------------------------------------ Tasten: Erkennung
def _gestures(bindings=None):
    seen = []
    engine = keymap.KeyGestures(lambda k: seen.append(("kurz", k)), lambda k: seen.append(("lang", k)),
                                lambda n: seen.append(("zusammen", n)),
                                lambda: bindings if bindings is not None else dict(keymap.DEFAULT_GESTURES))
    return engine, seen


def test_kurz_beim_loslassen_lang_beim_halten():
    engine, seen = _gestures()
    engine.press("F1", 0.0)
    engine.tick(0.3)
    assert seen == []
    engine.release("F1", 0.35)
    assert seen == [("kurz", "F1")]
    engine.press("OK", 1.0)
    engine.tick(1.0 + keymap.LONG_SECONDS)
    assert seen[-1] == ("lang", "OK")
    engine.release("OK", 2.5)                       # Loslassen nach „lang“ wirkt nicht mehr
    assert seen.count(("kurz", "OK")) == 0


def test_zusammen_verbraucht_beide_drucke():
    engine, seen = _gestures()
    engine.press("PLUS", 0.0)
    engine.press("MINUS", 0.2)
    engine.release("PLUS", 0.5)
    engine.release("MINUS", 0.5)
    assert seen == [("zusammen", "PLUS+MINUS")]
    engine.press("LEFT", 1.0)
    engine.press("RIGHT", 1.0 + keymap.COMBO_WINDOW + 0.1)      # zu spät = kein „zusammen“
    engine.release("LEFT", 2.0)
    engine.release("RIGHT", 2.0)
    assert ("zusammen", "LEFT+RIGHT") not in seen and ("kurz", "LEFT") in seen


def test_zusammen_aus_wenn_nichts_belegt():
    engine, seen = _gestures({**keymap.DEFAULT_GESTURES, "F2+F3": "none"})
    engine.press("F2", 0.0)
    engine.press("F3", 0.1)
    engine.release("F2", 0.2)
    engine.release("F3", 0.2)
    assert seen == [("kurz", "F2"), ("kurz", "F3")]


def test_startbelegung_wie_besprochen():
    d = keymap.DEFAULT_GESTURES
    assert all(d[f"F{i}:lang"] == "save" for i in range(1, 5))
    assert (d["OK:lang"], d["LEFT:lang"], d["RIGHT:lang"]) == ("record", "heard", "favs")
    assert (d["PLUS+MINUS"], d["LEFT+RIGHT"], d["F1+F4"]) == ("agc", "net", "qso")
    assert "save" not in keymap.gesture_choices("OK:lang") and "save" in keymap.gesture_choices("F3:lang")
    assert keymap.clean_gestures({"OK:lang": "save", "F1+F4": "mute"})["OK:lang"] == "record"


# ------------------------------------------------------------------ Tasten: Router und Oberfläche
class _UiSpy:
    page = "main"

    def __init__(self):
        self.keys, self.functions = [], []

    def key(self, action, pressed):
        self.keys.append((action, pressed))

    def function(self, name, slot=0):
        self.functions.append((name, slot))

    def wake_key(self):
        return False


def test_router_lang_und_zusammen():
    router = KeyRouter(PortableConfig(), clock=lambda: 0.0)
    ui = _UiSpy()
    router.ui = ui
    router.feed("key:F2", True, 0.0)
    router.tick(1.0)
    router.feed("key:F2", False, 1.1)
    assert ui.functions == [("save", 2)] and ui.keys == []
    router.feed("key:OK", True, 2.0)
    router.tick(3.0)
    assert ui.functions[-1] == ("record", 0)
    router.feed("key:OK", False, 3.1)
    router.feed("key:LEFT", True, 4.0)
    router.feed("key:RIGHT", True, 4.1)
    router.feed("key:LEFT", False, 4.3)
    router.feed("key:RIGHT", False, 4.3)
    assert ui.functions[-1] == ("net", 0) and ui.keys == []
    router.feed("key:OK", True, 5.0)
    router.feed("key:OK", False, 5.1)
    assert ui.keys == [("menu", True), ("menu", False)]


def _actions(**extra):
    calls = []
    op = SimpleNamespace(talkgroup=262, room=0, current_call=lambda: None, recent_heard=lambda n: (),
                         transmitting=False)
    actions = SimpleNamespace(operation=op, calls=calls, network="dmr", _browse_index=-1,
                              select_hotlist=lambda n: calls.append(("hot", n)),
                              save_hotlist=lambda n: calls.append(("save", n)),
                              toggle_agc=lambda: calls.append(("agc",)),
                              switch_network=lambda: calls.append(("net",)),
                              select_browsed=lambda: calls.append(("select", actions._browse_index)),
                              tg_entry_finish=lambda d: calls.append(("entry", d)),
                              _favorites=lambda: [], **extra)
    return actions


def test_funktionen_der_tasten(tmp_path):
    actions = _actions()
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 10.0)
    ui.function("save", slot=3)
    ui.function("agc")
    ui.function("fav2")
    ui.function("heard")
    assert ui.page == pages.HEARD
    ui.function("net")
    assert actions.calls == [("save", 3), ("agc",), ("hot", 2), ("net",)] and ui.page == pages.MAIN
    ui.function("screen")
    assert ui.view().dark is True
    assert ui.wake_key() is True and ui.view().dark is False      # erster Druck weckt nur


def test_tastenseite_mit_ansichten(tmp_path):
    router = KeyRouter(load_portable_config(tmp_path))
    keys = KeyAssignment(tmp_path, router)
    ui = PortableUi(_actions(), lambda *a: None, run=_now, keys=keys)
    ui._open(pages.KEYS)
    view = ui.view()
    assert [r[0] for r in view.setting_rows] == ["tab", "F1", "F2", "F3", "F4"]
    keys.change("tab")
    keys.change("tab")
    assert [r[0] for r in ui.view().setting_rows] == ["tab", "OK:lang", "LEFT:lang", "RIGHT:lang"]
    keys.change("OK:lang", +1)
    assert router._gestures["OK:lang"] == "qso"                     # record → qso
    keys.change("tab")
    view = ui.view()
    assert dict((k, t) for k, t, _ in view.settings)["PLUS+MINUS"] == "AGC an/aus"
    _ops_fit(pages.page_layout(view, "18:00"))
    assert {a for a, _b in pages.page_zones(view)} >= {"set:tab", "set:F1+F4:-1", "set:F1+F4:+1"}
    saved = json.loads((tmp_path / "config" / CONFIG_FILE).read_text(encoding="utf-8"))
    assert saved["key_gestures"]["OK:lang"] == "qso"
    assert load_portable_config(tmp_path).key_gestures["OK:lang"] == "qso"


def test_tasten_schnittstelle_fuers_studio(tmp_path):
    keys = KeyAssignment(tmp_path)
    assert keys.key_binding("F1") == ("fav1", False)
    assert keys.key_binding("PLUS") == ("fixed", True)
    assert keys.key_binding("OK", "long") == ("record", False)
    assert keys.key_binding("PLUS", "long") == ("none", True)
    assert keys.key_binding("LEFT+RIGHT", "combo") == ("net", False)
    keys.set_key("F1+F4", "mute")
    keys.set_key("F3", "record")
    assert keys.key_binding("F1+F4", "combo") == ("mute", False) and keys.key_binding("F3")[0] == "record"
    with pytest.raises(ValueError):
        keys.set_key("OK:lang", "save")
    with pytest.raises(ValueError):
        keys.set_key("F1+F4", "senden")
    keys.reset()
    assert keys.key_binding("F1+F4", "combo")[0] == "qso" and keys.key_binding("F3")[0] == "fav3"


# ------------------------------------------------------------------ Aufnahme
def _recording(tmp_path, free=5 * GB, folder=0, clock=None):
    times = clock or [0.0]
    rec = PortableRecording(tmp_path, clock=lambda: times[0], free_bytes=lambda _p: free,
                            folder_size=lambda _p: folder)
    return rec, times


def test_aufnahme_beide_seiten_mit_marken(tmp_path):
    rec, times = _recording(tmp_path)
    mixer_seen = []
    mixer = SimpleNamespace(write_rx=lambda samples, src_rate=None: mixer_seen.append(len(samples)))
    audio = SimpleNamespace(observer=None)
    audio.set_tx_pcm_observer = lambda cb: setattr(audio, "observer", cb)
    assert rec.install(mixer, audio)
    rec.who = lambda: ("DL1ABC", 262)
    assert rec.start() and rec.active
    rec.recorder._clock = lambda: times[0]
    mixer.write_rx([1000] * 800)
    times[0] = 5.0
    audio.observer(tuple([500] * 800))
    times[0] = 65.0
    assert rec.elapsed() == "01:05"
    path = rec.stop()
    assert mixer_seen == [800] and path is not None and path.parent.name == "Mitschnitte"
    with wave.open(str(path), "rb") as handle:
        assert handle.getframerate() == 8000 and handle.getnframes() >= 1600
    labels = path.with_suffix(".txt").read_text(encoding="utf-8")
    assert "DL1ABC TG 262" in labels and "eigene Aussendung" in labels
    assert "Gespeichert" in rec.message


def test_aufnahme_schont_die_sd_karte(tmp_path):
    rec, _t = _recording(tmp_path, free=900 * MB)
    assert rec.start() is False and "1 GB" in rec.message
    rec, _t = _recording(tmp_path, folder=2 * GB)
    assert rec.start() is False and "voll" in rec.message
    rec, _t = _recording(tmp_path)
    rec.start()
    rec._free = lambda _p: 400 * MB
    rec.tick()
    assert rec.active is False and "fast voll" in rec.message
    assert list((tmp_path / "Mitschnitte").glob("*.wav")) == []    # nichts aufgenommen → keine Datei


def test_gesperrte_station_wird_nicht_aufgenommen(tmp_path):
    rec, _t = _recording(tmp_path)
    rec.blocked = lambda: True
    rec.start()
    rec.add_rx([1000] * 800)
    assert rec.stop() is None


def test_rec_in_der_kopfzeile_zweimal_tippen(tmp_path):
    rec, times = _recording(tmp_path)
    clock = [100.0]
    ui = PortableUi(_actions(), lambda *a: None, run=_now, clock=lambda: clock[0], recording=rec)
    ui.function("record")
    assert rec.active
    view = ui.view()
    assert view.rec == "00:00"
    texts = [op.text for op in render.layout(DisplayStatus(clock="18:00"), rec=view.rec) if hasattr(op, "text")]
    assert "REC 00:00" in texts
    r = render.REC_ZONE
    ui.press(r.x + 5, r.y + 5)
    assert rec.active and ui.view().rec_confirm
    ui.press(r.x + 5, r.y + 5)
    assert not rec.active
    ui.function("record")
    ui._open(pages.MENU)
    view = ui.view()
    assert view.rec and "REC 00:00" in [op.text for op in pages.page_layout(view, "18:00") if hasattr(op, "text")]
    b = pages.REC_BOX
    ui.press(b.x + 5, b.y + 5)
    ui.press(b.x + 5, b.y + 5)
    assert not rec.active and ui.page == pages.MENU


def test_wer_spricht_fuer_die_marken():
    contact = SimpleNamespace(callsign="DL1ABC")
    dmr = SimpleNamespace(network="dmr", operation=SimpleNamespace(
        talkgroup=262, current_call=lambda: SimpleNamespace(contact=contact, source_id=1, talkgroup=262)))
    assert _recording_who(dmr) == ("DL1ABC", 262)
    ysf = SimpleNamespace(network="ysf", operation=SimpleNamespace(talkgroup=26200, current_talker=lambda: "DO1XYZ"))
    assert _recording_who(ysf) == ("DO1XYZ", 26200)


# ------------------------------------------------------------------ QSO: Aufnahme und großes Bild
class _Info:
    history = None

    def qrz_configured(self):
        return True

    def profile(self, call):
        return SimpleNamespace(display_name="Hans Muster", city="Hannover", country="Germany",
                               grid="JO42UJ", image_url="https://example.invalid/x.jpg")

    def facts(self, call, source_id):
        return SimpleNamespace(distance_km=10.0, bearing=0.0, worked_at="", hint="")

    def photo(self, call):
        from PIL import Image

        buffer = io.BytesIO()
        Image.new("RGB", (600, 800), (200, 60, 60)).save(buffer, "JPEG")
        return buffer.getvalue()

    def forget_worked(self):
        pass


def test_qso_bild_gross_und_aufnahme_knopf(tmp_path):
    rec, _t = _recording(tmp_path)
    qso = Q.PortableQso(tmp_path, info=_Info())
    contact = SimpleNamespace(callsign="dk7xx", display_name="Hans", city="", country="")
    actions = _actions()
    actions.operation.current_call = lambda: SimpleNamespace(source_id=2621111, talkgroup=262, contact=contact)
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, qso=qso, recording=rec)
    assert ui.start_qso()
    view = ui.view()
    assert pages.REC_ACTION in [b[0] for b in view.buttons]
    zones = dict(pages.page_zones(view))
    zones[pages.REC_ACTION]
    ui._do(pages.REC_ACTION)
    assert rec.active and any(b[0] == pages.REC_ACTION and b[1] == "Aufnahme stopp" for b in ui.view().buttons)
    x, y, w, h = pages.QSO_PHOTO
    ui.press(x + w // 2, y + h // 2)                 # Bild antippen = groß
    view = ui.view()
    assert view.photo_big and view.photo == "big:DK7XX"
    assert Q.thumbnail("big:DK7XX").size[1] <= Q.BIG_H and Q.thumbnail("big:DK7XX").size[0] <= Q.BIG_W
    assert [a for a, _b in pages.page_zones(view)] == ["back", pages.QSO_PHOTO_ACTION]
    image = render.render_image((DisplayStatus(clock="18:05"), view))
    bx, by, bw, bh = pages.QSO_BIG
    assert image.getpixel((bx + bw // 2, by + bh // 2))[0] > 150
    _ops_fit(pages.page_layout(view, "18:05"))
    ui.press(bx + bw // 2, by + bh // 2)             # nochmal = klein
    assert ui.view().photo_big is False and ui.page == pages.QSO


# ------------------------------------------------------------------ YSF
class _Hosts:
    def search(self, text, limit=60):
        return (SimpleNamespace(number=26200, name="DE-Deutschland", description="C4FM Deutschland"),)

    def lookup(self, number):
        return SimpleNamespace(name="DE-Deutschland")


class _Rooms:
    def cached(self, number):
        return ()

    def rooms(self, number):
        return (SimpleNamespace(dgid=63, name="Deutschland"), SimpleNamespace(dgid=99, name="Echo"))


class _Fav:
    def __init__(self):
        self.items = []

    def favorites(self, network):
        return list(self.items)

    def add_favorite(self, network, channel):
        self.items.append(channel)
        return channel


def test_ysf_menue_netzschild_reflektor_und_raum(tmp_path):
    fav = _Fav()
    actions = _actions(_fav=fav)
    ysf = PortableYsf(tmp_path, actions, hosts=_Hosts(), rooms=_Rooms(), run=_now)
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, ysf=ysf)
    n = render.NET_HIT
    ui.press(n.x + 5, n.y + 5)                       # Netz-Schild = DMR/YSF
    assert actions.calls[-1] == ("net",)
    actions.network = "ysf"
    actions.operation.talkgroup = 26200
    assert pages.menu_actions(True)[4:6] == ["open:ysfrefl", "open:ysfroom"]
    ui._open(pages.MENU)
    view = ui.view()
    assert view.ysf and ("do:netswitch", "Zu DMR", True) in view.buttons
    labels = [op.text for op in pages.page_layout(view, "18:00") if hasattr(op, "text")]
    assert "Reflektor" in labels and "Raum" in labels and "Rückruf" not in labels and "Zu DMR" in labels
    _ops_fit(pages.page_layout(view, "18:00"))
    ui._do("open:ysfrefl")
    assert ui.page == pages.KEYBOARD and ui.view().title == "Reflektor suchen"
    ui.kb_text = "26200"
    ui._do("kb:ok")
    assert ui.page == pages.YSF_HOSTS and ui.view().rows[0].title.startswith("26200 DE-Deutschland")
    ui._do("row:0")
    assert ui.page == pages.YSF_ROOMS
    rows = ui.view().rows
    assert [r.title for r in rows] == ["ohne Raum", "Raum 63", "Raum 99"]
    _ops_fit(pages.page_layout(ui.view(), "18:00"))
    ui._do("row:2")                                  # Raum 99 Echo
    assert ui.page == pages.MAIN and fav.items[0].talkgroup == 26200 and fav.items[0].room == 99
    assert fav.items[0].name == "Echo" and actions.calls[-1] == ("select", 0)


def test_ysf_favoriten_und_qso_mit_rufzeichen(tmp_path):
    from carendmr.box.ysf_favorites import BoxYsfChannel

    actions = _actions()
    actions.network = "ysf"
    actions.operation.talkgroup, actions.operation.room = 26200, 63
    actions.operation.current_talker = lambda: "do1xyz"
    actions._favorites = lambda: [BoxYsfChannel(26200, "Deutschland", 63)]
    qso = Q.PortableQso(tmp_path, info=_Info())
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, qso=qso)
    ui._open(pages.FAVS)
    row = ui.view().rows[0]
    assert row.title == "YSF 26200" and "Raum 63" in row.detail and row.active
    assert ui.start_qso() and qso.partner.callsign == "DO1XYZ" and qso.partner.source_id == 0
    assert dict((b[0], b[2]) for b in ui.view().buttons)["do:st_call"] is False     # kein Privatruf bei YSF
    status = DisplayStatus(network="YSF", talkgroup=26200, ready=True, clock="18:05",
                           speaker=Speaker(callsign="DO1XYZ"))
    assert "QSO" in [op.text for op in render.layout(status) if hasattr(op, "text")]


def test_ysf_verbinden_wechselt_erst_ins_netz(tmp_path):
    fav = _Fav()
    actions = _actions(_fav=fav)

    def switch():
        actions.network = "ysf"
    actions.switch_network = switch
    ysf = PortableYsf(tmp_path, actions, hosts=_Hosts(), rooms=_Rooms(), run=_now)
    ysf._sleep = lambda _s: None
    ysf.connect(26200, "DE-Deutschland", 0)
    assert actions.network == "ysf" and fav.items[0].room == 0 and actions.calls[-1] == ("select", 0)


def test_anleitung():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs" / "portable" / "software" /
           "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "0.2.1.445" in doc and "Mitschnitte" in doc and "YSF" in doc and "zusammen" in doc
