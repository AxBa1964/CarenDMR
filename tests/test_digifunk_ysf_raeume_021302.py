"""0.2.1.302: DigiFunk – YSF-Favoriten mit Senderaum und Mithör-Räumen, Suche in der Weltliste."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from carendmr.box.favorites import BoxFavoritesError
from carendmr.digifunk.menu_services import FavoritesEditor
from carendmr.digifunk.net_favorites import (
    YSF_FAVORITES_FILE,
    NetworkFavorites,
    YsfChannel,
    YsfFavoriteHelp,
    clean_rooms,
)
from carendmr.digifunk.radio import Channel, DigiFunkRadio, channel_from
from carendmr.digifunk.ysf_backend import YsfBackend
from carendmr.ysf.hosts import YsfHostBook
from carendmr.ysf.rooms import YsfRoomBook
from carendmr.ysf.transmit import home_dgid
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_ysf_netz_021290 import FakeReceiver, _backend
from tests.test_ysf_spektrum_021294 import SAMPLE

WORLD = "\n".join([
    "26200;DE-Deutschland;Multistream D;85.215.138.68;42000;000;",
    "26237;DE-Nordsee;YSF Nordsee;85.215.138.68;42337;000;",
    "23500;GB-London;London Hub;1.2.3.4;42000;000;",
    "23501;GB-Scotland;Scotland;1.2.3.5;42000;000;",
    "31000;US-America;US Link to GB;1.2.3.6;42000;000;",
] + [f"{10000 + i};XX-Test{i};Beschreibung;10.0.0.{i};42000;000;" for i in range(10)]) + "\n"


def _favorites(tmp_path: Path) -> NetworkFavorites:
    return NetworkFavorites(tmp_path)


# --- Speicher ---------------------------------------------------------------------

def test_derselbe_reflektor_mit_anderem_raum(tmp_path: Path) -> None:
    favorites = _favorites(tmp_path)
    editor = FavoritesEditor(favorites, "ysf")
    editor.add(26200, name="DE-Deutschland", room=63, room_name="Deutschland", listen=(79, 63, 76))
    editor.add(26200, name="DE-Deutschland", room=76, room_name="Hessen/RLP")
    editor.add(26200, name="DE-Deutschland")                         # ohne Raum: wie bisher
    with pytest.raises(ValueError, match="mit diesem Raum"):
        editor.add(26200, room=76)
    first, second, third = editor.favorites()
    assert (first.room, first.room_name, first.listen) == (63, "Deutschland", (76, 79))   # ohne Senderaum
    assert (second.room, second.listen, third.room) == (76, (), None)
    saved = json.loads((tmp_path / "config" / YSF_FAVORITES_FILE).read_text(encoding="utf-8"))
    assert saved["fm"]["favorites"][0] == {"talkgroup": 26200, "name": "DE-Deutschland", "room": 63,
                                           "room_name": "Deutschland", "listen": [76, 79]}
    assert saved["fm"]["favorites"][2] == {"talkgroup": 26200, "name": "DE-Deutschland"}
    again = FavoritesEditor(_favorites(tmp_path), "ysf").favorites()
    assert again == editor.favorites()


def test_alte_datei_ohne_raum_bleibt_gueltig(tmp_path: Path) -> None:
    path = tmp_path / "config" / YSF_FAVORITES_FILE
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"fm": {"favorites": [{"talkgroup": 26237, "name": "DE-Nordsee"}],
                                       "hotlist": [{"talkgroup": 26237, "name": "DE-Nordsee"}, None]}}),
                    encoding="utf-8")
    radio = DigiFunkRadio({"ysf": object()}, favorites=_favorites(tmp_path), run_async=lambda job: None)
    (channel,) = radio.favorites()
    assert (channel.talkgroup, channel.room, channel.listen) == (26237, None, ())
    assert radio.hotlist()[0] == channel


def test_hotliste_und_raeume_aendern(tmp_path: Path) -> None:
    editor = FavoritesEditor(_favorites(tmp_path), "ysf")
    editor.add(26200, name="DE-Deutschland", room=63)
    editor.put_on_hotlist(1, 0)
    changed = editor.set_rooms(0, 79, "DL-Nordwest", (63, 96))
    assert (changed.room, changed.room_name, changed.listen) == (79, "DL-Nordwest", (63, 96))
    assert editor.hotlist()[0] == changed                              # FAV 1 zieht mit
    assert editor.set_rooms(0, None, "egal", (1,)).room is None
    assert editor.favorites()[0].listen == () and editor.favorites()[0].room_name == ""


def test_dmr_favoriten_unveraendert(tmp_path: Path) -> None:
    editor = FavoritesEditor(_favorites(tmp_path), "dmr")
    added = editor.add(9990)
    assert (added.call_type, added.room) == ("private", None)           # Papagei bleibt Privatruf
    assert "room" not in (tmp_path / "config" / "box_favorites.local.json").read_text(encoding="utf-8")


def test_raeume_pruefen() -> None:
    assert clean_rooms([79, "63", 63, 76, 200, "x"], without=76) == (63, 79)
    with pytest.raises(BoxFavoritesError):
        YsfChannel(26200, room=100).normalized()
    with pytest.raises(BoxFavoritesError):
        YsfChannel(0).normalized()
    assert YsfChannel(26200, "DE", room=76).label() == "DE (26200) Raum 76"
    assert channel_from(YsfChannel(26200, room=0)).room == 0                         # Raum 0 ist gültig


# --- Radio und Netz-Baustein --------------------------------------------------------

def test_favoriten_mit_raum_blaettern(tmp_path: Path) -> None:
    editor = FavoritesEditor(_favorites(tmp_path), "ysf")
    for room in (63, 76, 79):
        editor.add(26200, name="DE-Deutschland", room=room)
    chosen: list = []

    class Backend:
        default_channels = ()

        def connect(self, channel):
            chosen.append(channel)

        def channel_name(self, number):
            return "DE-Deutschland"

    radio = DigiFunkRadio({"ysf": Backend()}, favorites=editor._service, run_async=lambda job: job())
    radio.select(radio.favorites()[0])
    radio.step_favorite(1)
    radio.step_favorite(1)
    assert [c.room for c in chosen] == [63, 76, 79]                   # Raumwechsel wie TG-Wechsel
    radio.select(Channel(26200, "", room=76))
    assert radio.channel.room == 76 and radio.channel.name == "DE-Deutschland"


def test_raeume_des_favoriten_gehen_zum_reflektor(tmp_path: Path) -> None:
    from carendmr.ysf.config import YsfConfig

    local = YsfConfig(callsign="DK7EE", host="85.215.138.68", port=42000, options="63")
    backend = _backend(tmp_path, local=local, threads=[])
    backend.connect(Channel(26200, room=76, listen=(63, 79)))
    config = FakeReceiver.instances[-1].config
    assert config.options == "76;63;79" and home_dgid(config.options) == 76    # PTT in Raum 76
    assert backend.connected_reflector == (26200, "76;63;79")               # Spektrum zeigt diese Räume
    backend.connect(Channel(26200))                                         # ohne Raum: ysf.local.json
    assert FakeReceiver.instances[-1].config.options == "63"
    backend.connect(Channel(26237, room=13))                                # fremder Reflektor mit Raum
    assert FakeReceiver.instances[-1].config.options == "13"
    assert YsfBackend.channel_options(Channel(26200, room=0)) == "0"
    backend.disconnect()


# --- Weltliste und Raumliste --------------------------------------------------------

def test_suche_in_der_weltliste(tmp_path: Path) -> None:
    book = YsfHostBook(tmp_path, fetch=lambda timeout: WORLD, run_async=lambda job: job())
    book.start()
    assert [h.number for h in book.search("gb")] == [23500, 23501, 31000]   # Land vorn, dann Beschreibung
    assert [h.number for h in book.search("GB- london")] == [23500]
    assert [h.number for h in book.search("Nordsee")] == [26237]
    assert [h.number for h in book.search("262")][:2] == [26200, 26237]
    assert book.search("   ") == () and book.search("gibtsnicht") == ()
    assert len(book.search("xx", limit=3)) == 3
    empty = YsfHostBook(tmp_path / "leer", fetch=lambda timeout: "", run_async=lambda job: None)
    assert [h.number for h in empty.search("deutschland")] == [26200]       # eingebauter Notbehelf


def test_raumliste_einmal_abrufen(tmp_path: Path) -> None:
    calls: list = []
    now = [1000.0]

    def fetch(base, *, timeout):
        calls.append((base, timeout))
        return SAMPLE

    book = YsfRoomBook(tmp_path, fetch=fetch, clock=lambda: now[0])
    rooms = book.rooms(26200)
    assert [(r.dgid, r.name) for r in rooms] == [(21, ""), (63, "Deutschland"), (74, ""), (76, ""),
                                                 (79, "DL-Nordwest"), (96, "Hessen-Nord")]   # ohne lokalen Raum 9
    assert book.rooms(26200) == rooms and len(calls) == 1                  # gespeichert, kein zweiter Abruf
    assert calls[0][0] == "https://ysf-deutschland.de/" and calls[0][1] <= 6.0
    assert YsfRoomBook(tmp_path, fetch=fetch).cached(26200) == rooms
    assert book.rooms(26237) == () and len(calls) == 1                     # ohne Dashboard: nichts abrufen
    now[0] += 31 * 24 * 3600

    def broken(base, *, timeout):
        raise OSError("kein Netz")

    old = YsfRoomBook(tmp_path, fetch=broken, clock=lambda: now[0])
    assert old.rooms(26200) == rooms and "kein Netz" in old.error           # alt, aber besser als nichts


def test_hilfe_fuer_die_favoritenseite(tmp_path: Path) -> None:
    hosts = YsfHostBook(tmp_path, fetch=lambda timeout: WORLD, run_async=lambda job: job())
    hosts.start()
    help_ = YsfFavoriteHelp(hosts, YsfRoomBook(tmp_path, fetch=lambda base, timeout: SAMPLE))
    assert help_.count() == 15 and help_.reflector_name(23500) == "GB-London"
    assert help_.search("scotland")[0].number == 23501
    assert 76 in [r.dgid for r in help_.rooms(26200)]
    assert YsfFavoriteHelp(None, None).search("x") == () and YsfFavoriteHelp(None, None).rooms(1) == ()


# --- Einstellungen ------------------------------------------------------------------

def test_letzter_kanal_merkt_den_raum(tmp_path: Path) -> None:
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.window import channel_key, last_channel_to_select, remember_channel

    store = SettingsStore(tmp_path)
    remember_channel(store)("ysf", Channel(26200, "DE-Deutschland", room=76, listen=(63,)))
    last = SettingsStore(tmp_path).settings.last_channel
    assert (last.network, last.talkgroup, last.room) == ("ysf", 26200, 76)
    editor = FavoritesEditor(_favorites(tmp_path), "ysf")
    editor.add(26200, name="DE-Deutschland", room=63)
    editor.add(26200, name="DE-Deutschland", room=76, room_name="Hessen/RLP", listen=(63,))
    radio = DigiFunkRadio({"ysf": object()}, favorites=editor._service, run_async=lambda job: None)
    picked = last_channel_to_select(radio, last)
    assert (picked.room, picked.room_name, picked.listen) == (76, "Hessen/RLP", (63,))
    assert channel_key(Channel(26200, room=63)) != channel_key(Channel(26200, room=76))
    remember_channel(store)("dmr", Channel(91, "World"))
    assert SettingsStore(tmp_path).settings.last_channel.room is None


# --- Oberfläche ---------------------------------------------------------------------

def test_favoritenseite_im_ysf_netz(qt, tmp_path: Path) -> None:  # noqa: F811
    from PySide6.QtWidgets import QPushButton

    from carendmr.digifunk.pages import FavoritesPage, ysf_channel_text

    editor = FavoritesEditor(_favorites(tmp_path), "ysf", defaults=((26200, "DE-Deutschland", 2, "group"),))
    editor.add(26200, name="DE-Deutschland", room=76, room_name="Hessen/RLP", listen=(63, 79))
    editor.put_on_hotlist(1, 0)
    page = FavoritesPage(None, "de", editor, lambda channel: None)
    texts = [b.text() for b in page.findChildren(QPushButton)]
    assert "Räume …" in texts and "Zeitschlitz" not in texts and "Gruppe/Privat" not in texts
    assert "26200 DE-Deutschland – Raum 76 Hessen/RLP (hört auch 63, 79)" in texts
    assert "1: 26200 R76" in page.hotlist_label.text()
    assert ysf_channel_text(Channel(26200, "DE-Deutschland"), "de") == "26200 DE-Deutschland"
    page.reject()
    dmr = FavoritesPage(None, "de", FavoritesEditor(_favorites(tmp_path), "dmr"), lambda channel: None)
    texts = [b.text() for b in dmr.findChildren(QPushButton)]
    assert "Zeitschlitz" in texts and "Räume …" not in texts
    dmr.reject()


def test_raeume_waehlen_auf_der_seite(qt, tmp_path: Path, monkeypatch) -> None:  # noqa: F811
    from carendmr.digifunk import pages

    editor = FavoritesEditor(_favorites(tmp_path), "ysf")
    editor.add(26200, name="DE-Deutschland")
    help_ = YsfFavoriteHelp(None, YsfRoomBook(tmp_path, fetch=lambda base, timeout: SAMPLE))
    page = pages.FavoritesPage(None, "de", editor, lambda channel: None, ysf_help=help_)
    seen: dict = {}

    def choice_exec(dialog):
        seen["rooms"] = list(dialog.buttons)
        dialog.choice = "76"
        return pages.ChoiceDialog.DialogCode.Accepted

    def check_exec(dialog):
        seen["listen"] = list(dialog.buttons)
        dialog.toggle("63")
        dialog.toggle("79")
        return pages.CheckListDialog.DialogCode.Accepted

    monkeypatch.setattr(pages.ChoiceDialog, "exec", choice_exec)
    monkeypatch.setattr(pages.CheckListDialog, "exec", check_exec)
    page.selected = 0
    page.edit_rooms()
    assert seen["rooms"][:2] == ["21", "63"] and seen["rooms"][-2:] == ["type", "none"]
    assert "76" not in seen["listen"] and "63" in seen["listen"]             # Senderaum nicht doppelt
    channel = editor.favorites()[0]
    assert (channel.room, channel.listen) == (76, (63, 79))
    page.reject()


def test_suchen_und_hinzufuegen(qt, tmp_path: Path, monkeypatch) -> None:  # noqa: F811
    from carendmr.digifunk import keyboard, pages

    hosts = YsfHostBook(tmp_path, fetch=lambda timeout: WORLD, run_async=lambda job: job())
    hosts.start()
    editor = FavoritesEditor(_favorites(tmp_path), "ysf", defaults=((26200, "DE-Deutschland", 2, "group"),))
    page = pages.FavoritesPage(None, "de", editor, lambda channel: None,
                               ysf_help=YsfFavoriteHelp(hosts, YsfRoomBook(tmp_path, fetch=lambda b, timeout: {})))
    answers = iter(["search", "23500", "none"])

    def choice_exec(dialog):
        dialog.choice = next(answers)
        return pages.ChoiceDialog.DialogCode.Accepted

    monkeypatch.setattr(pages.ChoiceDialog, "exec", choice_exec)
    monkeypatch.setattr(keyboard.TextEntryDialog, "ask", classmethod(lambda cls, *a, **k: "GB london"))
    page.add_new()
    seeded, added = editor.favorites()
    assert seeded.talkgroup == 26200
    assert (added.talkgroup, added.name, added.room) == (23500, "GB-London", None)
    page.reject()


def test_check_list_dialog(qt) -> None:  # noqa: F811
    from carendmr.digifunk.dialogs import CheckListDialog

    dialog = CheckListDialog(None, "de", "Mithör-Räume", [("63", "Raum 63"), ("79", "Raum 79")], checked=["79"])
    assert dialog.buttons["79"].text().startswith("✓") and not dialog.buttons["63"].isChecked()
    dialog.buttons["63"].click()
    dialog.buttons["79"].click()
    assert dialog.chosen == ["63"]
    dialog.reject()


def test_hinweis_erstes_druecken_nur_einmal(qt, tmp_path: Path) -> None:  # noqa: F811
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, radio = make_window(tmp_path)
    window.radio.network = "ysf"
    radio.channel = Channel(26200, "DE-Deutschland", room=76)
    window.ysf_room_notice()
    assert "erste Drücken" in window.message_label.text()
    window.message_label.clear()
    window.ysf_room_notice()
    assert window.message_label.text() == ""
    radio.network = "dmr"
    window.close()


def test_kopfzeile_zeigt_den_raum(qt, tmp_path: Path) -> None:  # noqa: F811
    from carendmr.digifunk.radio import RadioStatus
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    status = RadioStatus(network="ysf", state="connected",
                         channel=Channel(26200, "DE-Deutschland", room=76, room_name="Hessen/RLP"),
                         channel_name="DE-Deutschland")
    window.render(status, "de")
    assert window.channel_label.text() == "YSF 26200 · Raum 76 Hessen/RLP"
    assert window.mode_label.text().startswith("DE-Deutschland · C4FM · DN")
    window.render(RadioStatus(network="ysf", state="connected", channel=Channel(26200, "DE-Deutschland"),
                              channel_name="DE-Deutschland"), "de")
    assert window.channel_label.text() == "YSF 26200  DE-Deutschland"
    window.close()
