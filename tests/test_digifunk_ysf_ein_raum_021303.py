"""0.2.1.303: DigiFunk – YSF wie am Funkgerät: ein Raum zum Hören und Senden, Raum im Wasserfall wechseln."""
from __future__ import annotations

import json
from pathlib import Path

from carendmr.digifunk.menu_services import FavoritesEditor
from carendmr.digifunk.net_favorites import YSF_FAVORITES_FILE, NetworkFavorites, YsfFavoriteHelp
from carendmr.digifunk.radio import Channel, DigiFunkRadio, back_label
from carendmr.digifunk.spectrum import SpectrumBar
from carendmr.digifunk.ysf_spectrum import describe_bar, ysf_spectrum_bars
from carendmr.ysf import protocol as p
from carendmr.ysf.dashboard import parse_dashboard
from carendmr.ysf.rooms import YsfRoomBook
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_ysf_netz_021290 import FakeReceiver, _backend
from tests.test_ysf_spektrum_021294 import SAMPLE


# --- Mithör-Räume entfallen ---------------------------------------------------------

def test_gespeicherte_mithoer_raeume_werden_ignoriert(tmp_path: Path) -> None:
    path = tmp_path / "config" / YSF_FAVORITES_FILE
    path.parent.mkdir(parents=True)
    old = {"talkgroup": 26200, "name": "DE-Deutschland", "room": 63, "room_name": "Deutschland", "listen": [76, 79]}
    path.write_text(json.dumps({"fm": {"favorites": [old], "hotlist": [old, None, None, None]}}), encoding="utf-8")
    editor = FavoritesEditor(NetworkFavorites(tmp_path), "ysf")
    (channel,) = editor.favorites()
    assert (channel.room, channel.room_name) == (63, "Deutschland") and not hasattr(channel, "listen")
    editor.move(0, 0)
    editor.set_room(0, 76, "DL-Hessen/RLP")                               # speichert neu, ohne „listen“
    assert "listen" not in path.read_text(encoding="utf-8")


def test_kein_ankreuz_dialog_mehr() -> None:
    import carendmr.digifunk.dialogs as dialogs
    from carendmr.digifunk.i18n import TEXTS

    assert not hasattr(dialogs, "CheckListDialog")
    assert "ysf.listen.title" not in TEXTS and "ysf.room_first_ptt" not in TEXTS


# --- Standardraum -------------------------------------------------------------------

def test_raumliste_merkt_den_standardraum(tmp_path: Path) -> None:
    calls: list = []

    def fetch(base, *, timeout):
        calls.append(base)
        return SAMPLE

    book = YsfRoomBook(tmp_path, fetch=fetch)
    book.rooms(26200)
    assert book.default_room(26200) == 63 and book.default_room(26237) is None
    assert YsfFavoriteHelp(None, book).default_room(26200) == 63
    book.rooms(26200)
    assert len(calls) == 1


def test_liste_aus_021302_ohne_standardraum_wird_einmal_nachgeladen(tmp_path: Path) -> None:
    path = tmp_path / "config" / "ysf_rooms.local.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"26200": {"fetched": 9e12, "rooms": [[63, "Deutschland"]]}}), encoding="utf-8")
    calls: list = []
    book = YsfRoomBook(tmp_path, fetch=lambda base, timeout: calls.append(base) or SAMPLE, clock=lambda: 9e12)
    assert 76 in [r.dgid for r in book.rooms(26200)] and len(calls) == 1
    book.rooms(26200)
    assert len(calls) == 1 and book.default_room(26200) == 63


def test_neuer_favorit_mit_standardraum_vorausgewaehlt(qt, tmp_path: Path, monkeypatch) -> None:  # noqa: F811
    from carendmr.digifunk import pages

    editor = FavoritesEditor(NetworkFavorites(tmp_path), "ysf", defaults=((26200, "DE-Deutschland", 2, "group"),))
    help_ = YsfFavoriteHelp(None, YsfRoomBook(tmp_path, fetch=lambda base, timeout: SAMPLE))
    page = pages.FavoritesPage(None, "de", editor, lambda channel: None, ysf_help=help_)
    seen: list = []

    def choice_exec(dialog):
        seen.append([key for key, button in dialog.buttons.items() if button.isChecked()])
        dialog.choice = ""
        return pages.ChoiceDialog.DialogCode.Rejected

    monkeypatch.setattr(pages.ChoiceDialog, "exec", choice_exec)
    assert page.ask_room(26200, "DE-Deutschland") is None
    assert page.ask_room(26237, "DE-Nordsee") is None                 # ohne Raumliste: „Ohne Raum“
    assert seen == [["63"], ["none"]]
    page.reject()


# --- Raum umschalten beim Verbinden -------------------------------------------------

class SendingReceiver(FakeReceiver):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.sent: list[bytes] = []

    def send(self, packet: bytes) -> None:
        self.sent.append(packet)


def _kinds(packets) -> list[tuple[int, int]]:
    """(FI, DG-ID) je Paket."""
    result = []
    for packet in packets:
        fich = p.decode_fich(packet[-p.FRAME_LENGTH:])
        result.append((fich.fi, fich.dgid))
    return result


def test_raumwechsel_sendet_kurz_kopf_und_ende(tmp_path: Path) -> None:
    backend = _backend(tmp_path, threads=[])
    backend._receiver_factory = SendingReceiver
    backend._sleep = lambda seconds: None
    backend.connect(Channel(26200, room=76))
    first = FakeReceiver.instances[-1]
    assert _kinds(first.sent) == [(p.FI_HEADER, 76), (p.FI_TERMINATOR, 76)]   # keine Sprache
    backend.connect(Channel(26200, room=76))                         # gleicher Raum: nichts senden
    assert FakeReceiver.instances[-1].sent == []
    backend.connect(Channel(26200, room=63))
    assert _kinds(FakeReceiver.instances[-1].sent) == [(p.FI_HEADER, 63), (p.FI_TERMINATOR, 63)]
    backend.connect(Channel(26237))                                  # ohne Raum: nie
    assert FakeReceiver.instances[-1].sent == [] and backend.room_kicks == 2
    backend.disconnect()


def test_umschalten_scheitert_leise(tmp_path: Path) -> None:
    class Broken(FakeReceiver):
        def send(self, packet):
            raise OSError("Netz weg")

    backend = _backend(tmp_path, threads=[])
    backend._receiver_factory = Broken
    backend._sleep = lambda seconds: None
    assert backend.connect(Channel(26200, room=76))
    assert backend.state()[0] == "connected" and backend.room_kicks == 0
    backend.disconnect()


# --- Wasserfall ---------------------------------------------------------------------

def test_eigener_raum_im_wasserfall_markiert() -> None:
    snapshot = parse_dashboard(SAMPLE)
    bars = ysf_spectrum_bars(snapshot, reflector=26200, options="76", own_room=76)
    own = [b for b in bars if b.own]
    assert [b.talkgroup for b in own] == [76]
    assert describe_bar(own[0], "de").startswith("Raum 76 (dein Raum)")
    single = ysf_spectrum_bars(None, reflector=26237, own_room=None)
    assert single[0].kind == "reflector" and not single[0].own


def test_raum_besuchen_und_zurueck(tmp_path: Path) -> None:
    chosen: list = []

    class Backend:
        default_channels = ()

        def connect(self, channel):
            chosen.append(channel)

        def channel_name(self, number):
            return "DE-Deutschland"

    radio = DigiFunkRadio({"ysf": Backend()}, run_async=lambda job: job())
    radio.select(Channel(26200, "DE-Deutschland", room=63, room_name="Deutschland"))
    radio.visit_room(76, "DL-Hessen/RLP")
    assert (radio.channel.room, radio.channel.room_name) == (76, "DL-Hessen/RLP")
    assert radio.return_channel.room == 63
    assert back_label(radio.return_channel) == "26200 DE-Deutschland (Raum 63)"
    radio.visit_room(79, "DL-Nordwest")                              # Rückweg bleibt der Favorit
    radio.return_to_previous()
    assert radio.channel.room == 63 and radio.return_channel is None
    assert [c.room for c in chosen] == [63, 76, 79, 63]


def _ysf_window(tmp_path: Path):
    from tests.test_digifunk_menu_021221 import make_window

    window, backend, radio = make_window(tmp_path)
    radio._backends["ysf"] = backend
    radio.network = "ysf"
    radio.channel = Channel(26200, "DE-Deutschland", room=63, room_name="Deutschland")
    window.spectrum_view.set_bars([SpectrumBar(63, 0.12, False, kind="room", name="Deutschland", own=True),
                                   SpectrumBar(76, 1.0, True, "DC6PZ", kind="room", name="DL-Hessen/RLP")])
    return window, radio


def test_raum_im_wasserfall_antippen(qt, tmp_path: Path, monkeypatch) -> None:  # noqa: F811
    from carendmr.digifunk import window as window_module

    window, radio = _ysf_window(tmp_path)
    questions: list = []
    monkeypatch.setattr(window_module.ConfirmDialog, "ask",
                        classmethod(lambda cls, parent, lang, question: questions.append(question) or True))
    window.ask_spectrum_switch(63)
    assert "schon in Raum 63" in window.message_label.text() and questions == []
    window.ask_spectrum_switch(76)
    assert questions == ["In Raum 76 DL-Hessen/RLP wechseln?"]
    assert radio.channel.room == 76 and radio.return_channel.room == 63
    assert "zurück" in window.message_label.text()
    radio.network = "dmr"
    window.close()


def test_rueckfrage_abgelehnt_bleibt_im_raum(qt, tmp_path: Path, monkeypatch) -> None:  # noqa: F811
    from carendmr.digifunk import window as window_module

    window, radio = _ysf_window(tmp_path)
    monkeypatch.setattr(window_module.ConfirmDialog, "ask", classmethod(lambda cls, *a: False))
    window.ask_spectrum_switch(76)
    assert radio.channel.room == 63 and radio.return_channel is None
    window.spectrum_view.set_bars([SpectrumBar(26237, 1.0, True, "DL1ABC", kind="reflector")])
    window.ask_spectrum_switch(26237)                                # ein Balken: nur ansagen
    assert window.message_label.text().startswith("YSF 26237")
    radio.network = "dmr"
    window.close()


def test_sprecher_ohne_raum_zeigt_fragezeichen(qt, tmp_path: Path) -> None:  # noqa: F811
    from carendmr.digifunk.radio import Heard

    window, radio = _ysf_window(tmp_path)
    assert window.room_text(Heard("DC6PZ"), "de") == "Raum ?"
    assert window.room_text(Heard("DC6PZ"), "de", short=True) == "(Raum ?)"
    radio.channel = Channel(26237, "DE-Nordsee")                     # Reflektor ohne Raum: nichts
    assert window.room_text(Heard("DC6PZ"), "de") == ""
    radio.network = "dmr"
    window.close()
