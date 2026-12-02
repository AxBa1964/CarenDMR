"""0.2.1.196: Netzwechsel DMR ↔ FM (X lang), FM nur Empfang."""
from __future__ import annotations

import threading

import pytest

from carendmr.box.fm_operation import (
    TX_BLOCKED, BoxFmOperation, BoxNetworkSwitcher, FmUnavailable,
)
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.svxreflector.config import FmFunknetzConfig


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

    def set_output_volume_percent(self, p):
        self.output_volume_percent = p
        return p

    def set_receive_muted(self, m):
        self.receive_muted = m

    def set_agc_enabled(self, e, persist=False):
        self.agc_enabled = e


class _Receiver:
    fail = None

    def __init__(self, config, *, decoder, output, say):
        self.config = config
        self.disconnected = threading.Event()
        self._talker = None
        self.closed = False

        class S:
            disconnect_reason = ""
        self.stats = S()

    def start(self):
        if _Receiver.fail:
            from carendmr.svxreflector.client import FmConnectionError
            raise FmConnectionError(_Receiver.fail)

    def process(self, timeout):
        threading.Event().wait(0.01)

    def close(self):
        self.closed = True


def _config():
    return FmFunknetzConfig(callsign="DK7EE", auth_key="k", host="h", port=5300, talkgroup=20)


def _fm(dmr):
    return BoxFmOperation(_config(), dmr=dmr, output=object(), decoder_factory=lambda: object(),
                          receiver_factory=_Receiver)


@pytest.fixture(autouse=True)
def _reset():
    _Receiver.fail = None
    yield
    _Receiver.fail = None


def test_wechsel_zu_fm_und_zurueck():
    dmr = _Dmr()
    sw = BoxNetworkSwitcher(dmr, lambda: _fm(dmr), dmr_default_talkgroup=lambda: 91)
    network, op, text = sw.toggle()
    assert network == "fm" and isinstance(op, BoxFmOperation)
    assert "FM-Funknetz, Talkgroup 20. Nur Empfang." in text
    assert dmr.calls == ["disconnect"] and op.ready and op.talkgroup == 20
    network, op, text = sw.toggle()
    assert network == "dmr" and op is dmr and text == "Netz DMR, Talkgroup 262."
    assert dmr.calls[-1] == ("connect", 262)
    sw.close()


def test_fm_anmeldung_scheitert_zurueck_zu_dmr():
    dmr = _Dmr()
    _Receiver.fail = "Software/Version nicht zugelassen"
    sw = BoxNetworkSwitcher(dmr, lambda: _fm(dmr), dmr_default_talkgroup=lambda: 91)
    network, op, text = sw.toggle()
    assert network == "dmr" and op is dmr
    assert "nicht zugelassen" in text and "Zurück zu DMR" in text
    assert dmr.calls == ["disconnect", ("connect", 262)]


def test_fm_nicht_eingerichtet_bleibt_dmr_ohne_trennen():
    dmr = _Dmr()

    def factory():
        raise FmUnavailable("Das FM-Funknetz ist noch nicht eingerichtet.")
    sw = BoxNetworkSwitcher(dmr, factory, dmr_default_talkgroup=lambda: 91)
    network, op, text = sw.toggle()
    assert network == "dmr" and dmr.calls == [] and "nicht eingerichtet" in text


def test_fm_teilt_lautstaerke_mit_dmr_und_sperrt_senden():
    dmr = _Dmr()
    fm = _fm(dmr)
    fm.set_output_volume_percent(150)
    assert dmr.output_volume_percent == 150 and fm.output_volume_percent == 150
    fm.set_receive_muted(True)
    assert dmr.receive_muted
    with pytest.raises(FmUnavailable):
        fm.start_tx()


class _Announcer:
    def __init__(self):
        self.said: list[str] = []

    def announce(self, text, interrupt=True):
        self.said.append(text)

    def silence(self):
        pass

    def confirm(self):
        pass


class _Fav:
    def load(self):
        pass

    def favorites(self, network):
        from carendmr.box.favorites import BoxChannel
        return [BoxChannel(20 if network == "fm" else 262, "T", 2, "group")]

    def hotlist(self, network):
        return (None, None, None, None)


def test_aktionen_im_fm_netz():
    dmr = _Dmr()
    fm = _fm(dmr)
    fm.talkgroup = 20
    fm._last_talker = "DL1ABC"
    say = _Announcer()
    sw_calls = []

    def switch():
        sw_calls.append(1)
        return "fm", fm, "Netz FM-Funknetz, Talkgroup 20. Nur Empfang."

    actions = BoxKeypadActions(dmr, _Fav(), say, network_switch=switch, background=lambda f: f())
    actions.switch_network()
    assert say.said[:2] == ["Wechsle zu FM-Funknetz.", "Netz FM-Funknetz, Talkgroup 20. Nur Empfang."]
    actions.ptt_start()
    assert say.said[-1] == TX_BLOCKED
    actions.where_am_i()
    assert say.said[-1].startswith("Netz FM-Funknetz. Talkgroup 20, nur Empfang.")
    actions.who_was_that()
    assert say.said[-1] == "Zuletzt gehört: DL1ABC."
    actions.browse(+1)
    assert "20" in say.said[-1]


def test_ohne_umschalter_hinweis():
    say = _Announcer()
    BoxKeypadActions(_Dmr(), _Fav(), say).switch_network()
    assert say.said == ["Netzwechsel ist hier nicht verfügbar."]


def test_mixer_rx_mit_eigener_rate():
    from carendmr.box.audio_output import BoxMixerOutput

    mixer = BoxMixerOutput(output_sample_rate=48000)
    mixer.write_rx([1000] * 160, src_rate=16000)
    assert len(mixer._rx_buf) == 480 * 2
    mixer.write_rx([1000] * 160)
    assert len(mixer._rx_buf) == 480 * 2 + 960 * 2
