"""0.2.1.353: YSF in der CarenDMR-Box – X doppelt DMR ↔ YSF, FM ausgeblendet, 26200 mit Räumen."""
from __future__ import annotations

import json
import re
import threading

import pytest

from carendmr.box.favorites import FAVORITES_FILE, BoxChannel, BoxFavoritesService
from carendmr.box.fm_operation import BoxNetworkSwitcher
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.config import load_keypad_config, save_behavior
from carendmr.box.ysf_favorites import (
    YSF_FAVORITES_FILE, BoxFavorites, BoxYsfChannel, BoxYsfFavorites,
)
from carendmr.box.ysf_operation import BoxYsfOperation, YsfUnavailable
from carendmr.ysf import protocol as p
from carendmr.ysf.dashboard import Room


# ------------------------------------------------------------------ Favoriten

def test_vorbelegung_26200_deutschland_und_echo(tmp_path):
    fav = BoxFavorites(tmp_path)
    rooms = [(c.talkgroup, c.room, c.name) for c in fav.favorites("ysf")]
    assert rooms == [(26200, 63, "Deutschland"), (26200, 99, "Echo")]
    assert [c.room if c else None for c in fav.hotlist("ysf")] == [63, 99, None, None]
    assert fav.favorites("dmr") == ()


def test_ysf_in_eigener_datei_dmr_datei_unveraendert(tmp_path):
    fav = BoxFavorites(tmp_path)
    fav.add_favorite("dmr", BoxChannel(262, "Deutschland"))
    fav.add_favorite("ysf", BoxYsfChannel(26200, "DL-Nordwest", 79))
    box = json.loads((tmp_path / "config" / FAVORITES_FILE).read_text(encoding="utf-8"))
    assert set(box) == {"dmr", "fm"}          # DigiFunk liest dieselbe Datei – kein neuer Abschnitt
    ysf = json.loads((tmp_path / "config" / YSF_FAVORITES_FILE).read_text(encoding="utf-8"))
    assert ysf["ysf"]["favorites"][-1] == {"talkgroup": 26200, "name": "DL-Nordwest", "room": 79}
    again = BoxFavorites(tmp_path)
    assert [c.room for c in again.favorites("ysf")] == [63, 99, 79]


def test_gleicher_reflektor_anderer_raum_ist_erlaubt_doppelt_nicht(tmp_path):
    fav = BoxYsfFavorites(tmp_path)
    fav.add_favorite("ysf", BoxYsfChannel(26200, "Hessen", 76))
    with pytest.raises(Exception, match="Raum ist bereits"):
        fav.add_favorite("ysf", BoxYsfChannel(26200, "nochmal", 76))
    with pytest.raises(Exception, match="Raum muss"):
        fav.add_favorite("ysf", BoxYsfChannel(26200, "x", 120))


def test_dmr_favoriten_service_unveraendert():
    from carendmr.box import favorites

    assert favorites.NETWORKS == ("dmr", "fm")
    assert not hasattr(BoxChannel(91), "room")


# ------------------------------------------------------------- Einstellung

def test_zweites_netz_vorgabe_ysf_und_speichern(tmp_path):
    assert load_keypad_config(tmp_path).behavior.second_network == "ysf"
    save_behavior(tmp_path, signal_before_tx=True, signal_after_tx=True,
                  talkgroup_announce="name_nummer", volume_levels=10, espeak_wpm=160,
                  second_network="fm")
    assert load_keypad_config(tmp_path).behavior.second_network == "fm"
    with pytest.raises(ValueError):
        save_behavior(tmp_path, signal_before_tx=True, signal_after_tx=True,
                      talkgroup_announce="name_nummer", volume_levels=10, espeak_wpm=160,
                      second_network="dstar")


# ----------------------------------------------------------- YSF-Betrieb

class _Dmr:
    def __init__(self) -> None:
        self.talkgroup = 262
        self.timeslot = 2
        self.call_type = "group"
        self.ready = True
        self.calls: list = []
        self.output_volume_percent = 100
        self.receive_muted = False
        self.agc_enabled = True

    def disconnect(self):
        self.calls.append("disconnect")

    def connect(self, tg, ts=2, ct="group", **kw):
        self.calls.append(("connect", tg))
        self.talkgroup = tg
        return True

    def set_output_volume_percent(self, value):
        self.output_volume_percent = value
        return value


class _Receiver:
    instances: list = []
    fail = None

    def __init__(self, config, *, decoder, output, say, on_talker_end=None):
        self.config = config
        self.disconnected = threading.Event()
        self.talker = None
        self.sent: list[bytes] = []
        self.on_talker_end = on_talker_end
        self.closed = False

        class S:
            disconnect_reason = ""
        self.stats = S()
        _Receiver.instances.append(self)

    def start(self):
        if _Receiver.fail:
            from carendmr.ysf.client import YsfConnectionError
            raise YsfConnectionError(_Receiver.fail)

    def process(self, timeout):
        threading.Event().wait(0.01)

    def send(self, packet):
        self.sent.append(packet)

    def close(self):
        self.closed = True


class _Output:
    def __init__(self):
        self.blocked = []

    def block(self, value):
        self.blocked.append(value)


@pytest.fixture(autouse=True)
def _reset():
    _Receiver.instances = []
    _Receiver.fail = None
    yield
    _Receiver.fail = None


def _ysf(dmr=None, **kw):
    return BoxYsfOperation("dk7ee", dmr=dmr or _Dmr(), output=kw.pop("output", _Output()),
                           decoder_factory=lambda: object(), receiver_factory=_Receiver,
                           sleep=lambda s: None, **kw)


def _fich_dgid(packet: bytes):
    return p.decode_fich(packet[p.FRAME_OFFSET:p.FRAME_OFFSET + p.FRAME_LENGTH])


def test_anmeldung_mit_raum_als_option_und_raumwechsel(tmp_path):
    op = _ysf()
    assert op.connect(26200, room=79) is True
    rx = _Receiver.instances[-1]
    assert (rx.config.host, rx.config.port, rx.config.options) == ("85.215.138.68", 42000, "79")
    assert rx.config.callsign == "DK7EE" and op.ready and (op.talkgroup, op.room) == (26200, 79)
    # Raum umschalten: einmal Kopf + Ende ohne Sprache mit DG-ID 79
    assert len(rx.sent) == 2 and {_fich_dgid(x).dgid for x in rx.sent} == {79}
    # Neu verbinden ohne Raum (Hotspot/Fernwartung) bleibt im Raum, ohne erneutes Umschalten
    op.connect(26200)
    rx2 = _Receiver.instances[-1]
    assert rx.closed and rx2.config.options == "79" and rx2.sent == []
    op.close()


def test_unbekannter_reflektor_und_fehlende_anmeldung(tmp_path):
    op = _ysf()
    with pytest.raises(YsfUnavailable, match="unbekannt"):
        op.connect(12345, room=1)
    _Receiver.fail = "keine Antwort"
    with pytest.raises(YsfUnavailable, match="fehlgeschlagen"):
        op.connect(26200, room=63)
    assert not op.ready


def test_wer_war_das_buchstabiert_und_ohne_suffix():
    op = _ysf()
    op.connect(26200, room=63)
    rx = _Receiver.instances[-1]
    rx.talker = "DO2MJ-APP"
    assert op.spoken_talker() == "Es spricht Delta Oscar 2, Mike Juliett."
    rx.talker = None
    rx.on_talker_end("DL9AF", 3.0)
    assert op.spoken_talker().startswith("Zuletzt gehört: Delta Lima 9, Alfa Foxtrot")
    op.close()


class _Capture:
    def __init__(self, stop, blocks=12):
        self._stop = stop
        self._blocks = blocks

    def chunks(self):
        for _ in range(self._blocks):
            yield (100,) * 160
        self._stop.wait(2.0)


class _Encoder:
    closed = False

    def encode_2450x1150(self, block):
        return bytes(9)

    def close(self):
        _Encoder.closed = True


def test_senden_mit_raum_dgid_und_empfang_stumm():
    output = _Output()
    op = _ysf(output=output, encoder_factory=_Encoder,
              capture_factory=lambda stop: _Capture(stop))
    op.connect(26200, room=63)
    rx = _Receiver.instances[-1]
    rx.sent.clear()
    op.start_tx()
    assert op.transmitting and output.blocked == [True]
    op.stop_tx()
    assert not op.transmitting and output.blocked == [True, False]
    fiches = [_fich_dgid(x) for x in rx.sent]
    assert fiches[0].fi == p.FI_HEADER and fiches[-1].fi == p.FI_TERMINATOR
    assert {f.dgid for f in fiches} == {63} and op.last_tx_frames >= 2 and _Encoder.closed
    op.close()


def test_senden_ohne_verbindung_meldet_grund():
    op = _ysf(encoder_factory=_Encoder, capture_factory=lambda stop: _Capture(stop))
    with pytest.raises(YsfUnavailable, match="nicht mit dem YSF-Reflektor"):
        op.start_tx()


# ------------------------------------------------------------- Netzwechsel

def _switcher(dmr, ysf, second="ysf"):
    return BoxNetworkSwitcher(dmr, lambda: pytest.fail("FM darf nicht starten"),
                              dmr_default_talkgroup=lambda: 91, ysf_factory=lambda: ysf,
                              second_network=lambda: second, ysf_default=lambda: (26200, 63),
                              ysf_spoken=lambda r, room: "Deutschland, Raum 63")


def test_x_doppelt_dmr_ysf_und_zurueck():
    dmr = _Dmr()
    ysf = _ysf(dmr)
    sw = _switcher(dmr, ysf)
    network, op, text = sw.toggle()
    assert network == "ysf" and op is ysf and text == "Netz YSF, Deutschland, Raum 63."
    assert dmr.calls == ["disconnect"] and (ysf.talkgroup, ysf.room) == (26200, 63)
    network, op, text = sw.toggle()
    assert network == "dmr" and op is dmr and text == "Netz DMR, Talkgroup 262."
    assert not ysf.ready
    sw.close()


def test_ysf_scheitert_zurueck_zu_dmr():
    dmr = _Dmr()
    _Receiver.fail = "keine Antwort"
    sw = _switcher(dmr, _ysf(dmr))
    network, op, text = sw.toggle()
    assert network == "dmr" and op is dmr and "Zurück zu DMR" in text
    assert dmr.calls == ["disconnect", ("connect", 262)]


def test_kein_zweites_netz():
    dmr = _Dmr()
    sw = _switcher(dmr, _ysf(dmr), second="aus")
    network, op, text = sw.toggle()
    assert network == "dmr" and dmr.calls == [] and "Kein zweites Funknetz" in text


def test_ohne_einstellung_bleibt_fm_wie_bisher():
    sw = BoxNetworkSwitcher(_Dmr(), lambda: None, dmr_default_talkgroup=lambda: 91)
    assert sw.second_network() == "fm"


def test_ysf_verloren_zurueck_zu_dmr():
    dmr = _Dmr()
    sw = _switcher(dmr, _ysf(dmr))
    sw.toggle()
    network, op, text = sw.ysf_lost()
    assert network == "dmr" and text.startswith("YSF-Verbindung beendet. Netz DMR")
    assert sw.ysf_lost() is None


# ------------------------------------------------------------------ Tasten

class _Say:
    def __init__(self) -> None:
        self.said: list[str] = []

    def announce(self, text, **_):
        self.said.append(text)

    def confirm(self):
        pass

    def silence(self):
        pass


class _YsfOp:
    network = "ysf"
    call_type = "group"
    timeslot = None
    tx_blocked_reason = ""
    transmitting = False
    output_volume_percent = 200

    def __init__(self):
        self.talkgroup = 26200
        self.room = 63
        self.ready = True
        self.connected: list = []

    def connect(self, tg, ts=None, ct="", *, room=None):
        self.connected.append((tg, room))
        self.talkgroup, self.room = tg, room
        return True


def _ysf_actions(tmp_path):
    fav = BoxFavorites(tmp_path)
    say, op = _Say(), _YsfOp()
    acts = BoxKeypadActions(op, fav, say, network="ysf", background=lambda f: f(),
                            second_network=lambda: "ysf")
    return acts, say, op


def test_wo_bin_ich_im_ysf_netz(tmp_path):
    acts, say, _ = _ysf_actions(tmp_path)
    acts.where_am_i()
    assert say.said == ["Netz YSF. Reflektor 26200, Raum 63 Deutschland. Lautstärke 5."]


def test_platz_2_echo_wechselt_den_raum(tmp_path):
    acts, say, op = _ysf_actions(tmp_path)
    acts.select_hotlist(1)
    assert say.said == ["Platz 1, Deutschland, Raum 63, bereit."] and op.connected == []
    acts.select_hotlist(2)
    assert say.said[-2:] == ["Platz 2, Echo, Raum 99, verbinde.", "Bereit."]
    assert op.connected == [(26200, 99)]


def test_blaettern_nennt_raum(tmp_path):
    acts, say, _ = _ysf_actions(tmp_path)
    acts.browse(+1)
    acts.browse(+1)
    assert say.said == ["Deutschland, Raum 63", "Echo, Raum 99"]


def test_wechsel_ansage_nennt_ysf(tmp_path):
    fav = BoxFavoritesService(tmp_path)
    say = _Say()
    acts = BoxKeypadActions(_Dmr(), fav, say, network="dmr", background=lambda f: f(),
                            network_switch=lambda: ("dmr", _Dmr(), "x"),
                            second_network=lambda: "ysf")
    acts.switch_network()
    assert say.said[0] == "Wechsle zu YSF."


def test_ptt_fehler_wird_angesagt(tmp_path):
    acts, say, op = _ysf_actions(tmp_path)

    def boom():
        raise YsfUnavailable("Senden nicht möglich: kein Mikrofon")
    op.start_tx = boom
    acts.ptt_start()
    assert say.said[-1] == "Senden nicht möglich: kein Mikrofon"


# -------------------------------------------------------------- Anzeige

def test_statusanzeige_zeigt_ysf_und_raum(tmp_path):
    from carendmr.box.display.render import _call_type_text
    from carendmr.box.display.status import collect_status

    acts, _, op = _ysf_actions(tmp_path)
    op.current_talker = lambda: ""
    op.last_talker = ""
    status = collect_status(acts)
    assert (status.network, status.room, status.talkgroup_name) == ("YSF", 63, "Deutschland")
    assert _call_type_text(status) == "YSF · Raum 63"
    assert [h.active for h in status.hotlist] == [True, False, False, False]


# ------------------------------------------------------------------ Web

class _Rooms:
    def __init__(self, tmp_path):
        self.path = tmp_path / "config" / "ysf_rooms.local.json"
        self.error = ""

    def rooms(self, number, **_):
        return (Room(37, "DE-Nordsee"), Room(63, "Deutschland"), Room(79, "DL-Nordwest"),
                Room(9, "DGID 9"))

    def cached(self, number):
        return self.rooms(number)


def _app(tmp_path):
    from carendmr.box.web.app import BoxWebApp, Request
    from carendmr.box.web.auth import AdminAuth, SessionStore

    app = BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                    favorites_factory=lambda _r: BoxFavorites(tmp_path),
                    ysf_rooms_factory=lambda _r: _Rooms(tmp_path))
    token = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"})).set_cookie
    return app, token


def _get(app, token, form):
    from carendmr.box.web.app import SESSION_COOKIE, Request

    return app.handle(Request("GET", "/talkgroups", form, {SESSION_COOKIE: token})).body


def _post(app, token, form):
    from carendmr.box.web.app import SESSION_COOKIE, Request

    return app.handle(Request("POST", "/talkgroups", form, {SESSION_COOKIE: token})).body


def _csrf(html):
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_web_ysf_seite_mit_raeumen(tmp_path):
    app, token = _app(tmp_path)
    page = _get(app, token, {"netz": "ysf"})
    assert "Talkgroups YSF" in page and "Räume von YSF 26200 übernehmen" in page
    assert 'name="room_79"' in page and 'aria-label="79 DL-Nordwest"' in page
    assert 'id="ysf_room_63" disabled checked' in page          # schon Favorit
    assert "DGID 9" not in page                                   # nur Räume mit Namen
    assert "Deutschland (YSF 26200, Raum 63)" in page
    assert "Aus BrandMeister übernehmen" not in page
    assert "Räume von YSF" not in _get(app, token, {"netz": "dmr"})


def test_web_raeume_uebernehmen_und_von_hand(tmp_path):
    app, token = _app(tmp_path)
    csrf = _csrf(_get(app, token, {"netz": "ysf"}))
    page = _post(app, token, {"netz": "ysf", "csrf": csrf, "aktion": "ysf_add",
                              "room_37": "1", "room_79": "1"})
    assert "2 Räume übernommen (37, 79)." in page
    page = _post(app, token, {"netz": "ysf", "csrf": csrf, "aktion": "add",
                              "name": "Hessen", "talkgroup": "26200", "room": "76"})
    assert "Favorit hinzugefügt." in page
    fav = BoxFavorites(tmp_path)
    assert [(c.room, c.name) for c in fav.favorites("ysf")] == [
        (63, "Deutschland"), (99, "Echo"), (37, "DE-Nordsee"), (79, "DL-Nordwest"), (76, "Hessen")]


def test_web_bedienung_zweites_netz(tmp_path):
    from carendmr.box.web.app import SESSION_COOKIE, Request

    app, token = _app(tmp_path)
    page = app.handle(Request("GET", "/bedienung", {}, {SESSION_COOKIE: token})).body
    assert '<option value="ysf" selected>YSF (C4FM)</option>' in page
    form = {"csrf": _csrf(page), "talkgroup_announce": "name_nummer", "volume_levels": "10",
            "espeak_wpm": "160", "rufzeichen_ansage": "alphabet", "kontakt_update_tage": "7",
            "zweites_netz": "aus"}
    app.handle(Request("POST", "/bedienung", form, {SESSION_COOKIE: token}))
    assert load_keypad_config(tmp_path).behavior.second_network == "aus"


def test_sicherung_enthaelt_ysf(tmp_path):
    from carendmr.box.backup import build_backup, restore_backup

    BoxFavorites(tmp_path).add_favorite("ysf", BoxYsfChannel(26200, "Nordsee", 37))
    data = build_backup(tmp_path)
    assert [c["room"] for c in data["favorites"]["ysf"]["favorites"]] == [63, 99, 37]
    other = tmp_path / "andere"
    restore_backup(other, data)
    assert [c.room for c in BoxFavorites(other).favorites("ysf")] == [63, 99, 37]
