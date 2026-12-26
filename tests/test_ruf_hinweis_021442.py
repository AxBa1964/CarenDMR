"""Ruf-Hinweis (Wunsch Axel 26.12.2026): Privatruf an die eigene DMR-ID melden, Ja/Nein, Rückruf."""
from dataclasses import replace
from pathlib import Path

from carendmr.brandmeister.config import BrandMeisterConfig
from carendmr.brandmeister.dmrd import DmrdCallType, parse_dmrd_packet
from carendmr.brandmeister.listen import listen_receive_only
from carendmr.brandmeister.silent_call import build_tg91_ts2_silent_call_fixture
from carendmr.digifunk.private_call import IncomingPrivateCalls, PrivateCall, question_text
from tests.test_brandmeister_listen import Clock, FakeClient, FakeDecoder, FakeOutput

ROOT = Path(__file__).resolve().parents[1]
OWN_ID = 1_234_567
CALLER = 2_345_678


def _config():
    return BrandMeisterConfig(host="example.invalid", port=62031, dmr_id=OWN_ID,
                              password="not-a-secret-fixture", callsign="N0TEST")


def _packets(*, call_type=DmrdCallType.PRIVATE, destination=OWN_ID, source=CALLER, stream=0x11111111):
    fixture = build_tg91_ts2_silent_call_fixture(source_id=source, repeater_id=OWN_ID, stream_id=stream)
    result = []
    for raw in fixture.to_bytes():
        packet = parse_dmrd_packet(raw)
        result.append(replace(packet, call_type=call_type, destination_id=destination).to_bytes())
    return result


def _listen(packets, **kwargs):
    config = _config()
    client = FakeClient(config, packets)
    output = FakeOutput()
    result = listen_receive_only(config, seconds=0.2, client_factory=lambda _: client,
                                 output_factory=lambda **_: output, decoder_factory=FakeDecoder,
                                 monotonic=Clock(), sleep=lambda _: None, **kwargs)
    return result, output


def test_privatruf_an_eigene_id_wird_einmal_gemeldet_und_nicht_gespielt():
    seen = []
    result, output = _listen(_packets() + _packets(stream=0x22222222),
                             incoming_private_callback=lambda src, stream: seen.append((src, stream)))
    assert seen == [(CALLER, 0x11111111), (CALLER, 0x22222222)]   # je Durchgang einmal
    assert result.target_voice_bursts == 0                          # TG 91 läuft weiter, kein Ton
    assert 7 not in output.samples                                  # nur der stumme Pfad-Test, kein Ruf-Ton


def test_gruppenruf_und_fremde_privatrufe_loesen_nichts_aus():
    seen = []
    callback = lambda src, stream: seen.append(src)    # noqa: E731
    _listen(_packets(call_type=DmrdCallType.GROUP, destination=91), incoming_private_callback=callback)
    _listen(_packets(destination=3_456_789), incoming_private_callback=callback)
    _listen(_packets(source=OWN_ID), incoming_private_callback=callback)      # eigenes Echo
    assert seen == []


def test_ohne_beobachter_bleibt_empfang_wie_bisher():
    result, _ = _listen(_packets(call_type=DmrdCallType.GROUP, destination=91))
    assert result.target_voice_bursts == 6


def test_privatruf_im_privatmodus_wird_nicht_als_hinweis_gemeldet():
    seen = []
    _listen(_packets(), target_call_type="private", incoming_private_callback=lambda *a: seen.append(a))
    assert seen == []


def test_sammler_unterdrueckt_wiederholung_und_sucht_rufzeichen():
    now = [100.0]
    calls = IncomingPrivateCalls(lambda dmr_id: "dl1abc" if dmr_id == CALLER else "", clock=lambda: now[0])
    calls.report(CALLER, 1)
    calls.report(CALLER, 2)                  # nächster Durchgang gleich danach: nicht nochmal
    assert calls.take() == (PrivateCall(CALLER, "DL1ABC"),)
    assert calls.take() == ()
    now[0] += 61
    calls.report(CALLER, 3)
    calls.report(4_444_444, 4)
    assert [c.station() for c in calls.take()] == ["DL1ABC", "ID 4444444"]


def test_frage_text():
    assert question_text(PrivateCall(CALLER, "DL1ABC")) == "DL1ABC ruft dich privat. Antworten?"


def test_receive_service_reicht_privatruf_weiter():
    from carendmr.application.receive_service import ReceiveService

    service = ReceiveService.__new__(ReceiveService)
    service._incoming_private_observer = None
    service._on_incoming_private(CALLER, 1)              # ohne Beobachter: nichts passiert
    seen = []
    service.set_incoming_private_observer(lambda src, stream: seen.append(src))
    service._on_incoming_private(CALLER, 1)
    assert seen == [CALLER]


# ------------------------------------------------------------------ Portable
class _Op:
    def __init__(self):
        self.connected = []
        self._core = type("Core", (), {})()
        self._core.receive_service = type("Rs", (), {})()
        self._core.receive_service.contacts = None
        self._core.receive_service.set_incoming_private_observer = self._set
        self.observer = None

    def _set(self, callback):
        self.observer = callback

    def connect(self, *args):
        self.connected.append(args)


class _Actions:
    def __init__(self):
        self.operation = _Op()


def _stations(tmp_path, now):
    from carendmr.portable.stations import PortableStations

    actions = _Actions()
    st = PortableStations(tmp_path, actions, clock=lambda: now[0], run=lambda job: job())
    assert st.install_private_calls(actions.operation)
    return st, actions


def test_portable_frage_ja_ruft_privat_zurueck(tmp_path):
    now = [10.0]
    st, actions = _stations(tmp_path, now)
    heard = []
    st.on_private = heard.append
    actions.operation.observer(CALLER, 5)
    st.tick_private()
    assert heard and st.take_new_private() and not st.take_new_private()
    assert st.current_private().source_id == CALLER
    st.answer_private(True)
    assert actions.operation.connected == [(CALLER, 2, "private")]
    assert st.current_private() is None


def test_portable_frage_nein_und_ablauf(tmp_path):
    now = [10.0]
    st, actions = _stations(tmp_path, now)
    actions.operation.observer(CALLER, 5)
    st.tick_private()
    st.answer_private(False)
    assert actions.operation.connected == []
    actions.operation.observer(3_456_789, 6)
    st.tick_private()
    now[0] += 31                              # Frage steht 30 s
    assert st.current_private() is None


def test_portable_seite_anruf_ja_nein(tmp_path):
    from carendmr.portable import pages
    from carendmr.portable.ui import PortableUi

    now = [10.0]
    st, actions = _stations(tmp_path, now)
    ui = PortableUi(actions, lambda *a: None, clock=lambda: now[0], run=lambda job: job(), stations=st)
    actions.operation.observer(CALLER, 5)
    view = ui.view()
    assert ui.page == pages.CALLIN
    assert [b[0] for b in view.buttons] == ["do:pc_yes", "do:pc_no"]
    assert ("Station", "ID 2345678") in view.lines
    ui._do("do:pc_no")
    assert ui.page == pages.MAIN and actions.operation.connected == []


def test_essentielle_ansage():
    from carendmr.portable.sound import is_essential

    assert is_essential("DL1ABC ruft dich privat. Antworten?")


def test_digifunk_quelltext_hat_rueckfrage():
    source = (ROOT / "carendmr" / "digifunk" / "window.py").read_text(encoding="utf-8")
    assert "self.report_private_calls()" in source
    assert "ConfirmDialog.ask(self, lang, text, timeout_seconds=PRIVATE_ASK_SECONDS)" in source
    radio = (ROOT / "carendmr" / "digifunk" / "radio.py").read_text(encoding="utf-8")
    assert "def take_private_calls" in radio and "IncomingPrivateCalls(" in radio
