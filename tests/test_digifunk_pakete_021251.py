"""DigiFunk – Kanalpakete und Gerätesicherung, USB/Heimnetz, Carens Box (0.2.1.251)."""
from __future__ import annotations

import json
from datetime import datetime

import pytest

from carendmr.box.backup import parse_backup, restore_backup
from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.digifunk.packages import PackageError, PackageService, parse_package
from carendmr.digifunk.rounds import Round, RoundsStore
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 6, 18, 0)

    def __call__(self):
        self.now = self.now.replace(minute=(self.now.minute + 1) % 60)
        return self.now


def service(tmp_path, media=()):
    favorites = BoxFavoritesService(tmp_path)
    favorites.add_favorite("dmr", BoxChannel(262, "Deutschland"))
    favorites.add_favorite("dmr", BoxChannel(2623, "NI/HB"))
    favorites.assign_hotlist("dmr", 1, 1)
    rounds = RoundsStore(tmp_path)
    rounds.put(Round("Rundspruch NI", 2623, days=(0,), start="19:30", record_minutes=30))
    return PackageService(tmp_path, favorites, rounds, media_roots=tuple(media), clock=Clock()), favorites, rounds


def station(tmp_path, password="geheim"):
    path = tmp_path / "config" / "brandmeister.local.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"callsign": "DK7EE", "dmr_id": 2627777, "password": password,
                                "latitude": 52.5}), encoding="utf-8")
    return path


def test_package_has_no_personal_data_and_lists(tmp_path):
    svc, _fav, _rounds = service(tmp_path)
    station(tmp_path)
    with pytest.raises(PackageError, match="Namen"):
        svc.save_package(" ")
    info = svc.save_package("Niedersachsen/Bremen")
    assert info.path.name == "Niedersachsen_Bremen.json" and info.path.parent.name == "Pakete"
    assert (info.favorites, info.rounds, info.is_backup) == (2, 1, False)
    text = info.path.read_text(encoding="utf-8")
    assert "DK7EE" not in text and "geheim" not in text and "2627777" not in text
    assert svc.save_package("Niedersachsen/Bremen").path.name == "Niedersachsen_Bremen_2.json"
    assert [i.name for i in svc.list()] == ["Niedersachsen/Bremen", "Niedersachsen/Bremen"]


def test_load_replaces_and_saves_previous_state(tmp_path):
    svc, favorites, rounds = service(tmp_path)
    info = svc.save_package("Heimat")
    favorites.add_favorite("dmr", BoxChannel(91, "World"))
    rounds.replace_all([])
    done = svc.apply(info)
    assert done == ["Favoriten und Hotlist", "Funkrunden"]
    assert [c.talkgroup for c in favorites.favorites("dmr")] == [262, 2623]
    assert favorites.hotlist("dmr")[0].talkgroup == 2623
    assert [r.name for r in rounds.load()] == ["Rundspruch NI"] and rounds.load()[0].record_minutes == 30
    before = [i for i in svc.list() if i.name.startswith("Vorher")]
    assert len(before) == 1 and before[0].favorites == 3 and before[0].rounds == 0


def test_package_is_accepted_by_carens_box(tmp_path):
    svc, _fav, _rounds = service(tmp_path / "digi")
    info = svc.save_package("Für Caren")
    box_root = tmp_path / "box"
    box_fav = BoxFavoritesService(box_root)
    box_fav.add_favorite("fm", BoxChannel(1, "FM-Raum"))
    station(box_root, password="carens")
    restored = restore_backup(box_root, parse_backup(info.path.read_text(encoding="utf-8")))
    assert restored == ["Favoriten"]
    box_fav = BoxFavoritesService(box_root)
    assert [c.talkgroup for c in box_fav.favorites("dmr")] == [262, 2623]
    assert [c.talkgroup for c in box_fav.favorites("fm")] == [1]                  # FM bleibt
    assert json.loads((box_root / "config" / "brandmeister.local.json").read_text())["password"] == "carens"


def test_box_backup_is_read_as_package(tmp_path):
    from carendmr.box.backup import backup_json

    box_root = tmp_path / "box"
    BoxFavoritesService(box_root).add_favorite("dmr", BoxChannel(91, "World"))
    station(box_root)
    data = parse_package(backup_json(box_root))
    svc, favorites, rounds = service(tmp_path / "digi")
    path = svc.folder / "box.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    info = next(i for i in svc.list() if i.path == path)
    assert svc.apply(info) == ["Favoriten und Hotlist"]                            # Station der Box nicht
    assert [c.talkgroup for c in favorites.favorites("dmr")] == [91]
    assert len(rounds.load()) == 1                                                 # Funkrunden bleiben


def test_device_backup_keeps_password_and_is_not_for_the_box(tmp_path):
    svc, _fav, _rounds = service(tmp_path)
    path = station(tmp_path)
    (tmp_path / "config" / "digifunk.local.json").write_text('{"language": "en"}', encoding="utf-8")
    info = svc.save_backup()
    assert info.is_backup and info.name == "Sicherung 06.12.2026 18:01"
    data = json.loads(info.path.read_text(encoding="utf-8"))
    assert "carendmr_box_backup" not in data and "geheim" not in info.path.read_text(encoding="utf-8")
    assert data["files"]["brandmeister.local.json"]["callsign"] == "DK7EE"
    from carendmr.box.backup import BackupError

    with pytest.raises(BackupError):
        parse_backup(info.path.read_text(encoding="utf-8"))                       # Box lehnt ab
    path.write_text(json.dumps({"callsign": "DL0XX", "password": "neu"}), encoding="utf-8")
    (tmp_path / "config" / "digifunk.local.json").write_text('{"language": "de"}', encoding="utf-8")
    done = svc.apply(info)
    assert "Station" in done and "Einstellungen" in done
    restored = json.loads(path.read_text(encoding="utf-8"))
    assert restored["callsign"] == "DK7EE" and restored["password"] == "neu"       # Passwort bleibt
    assert json.loads((tmp_path / "config" / "digifunk.local.json").read_text())["language"] == "en"


def test_export_import_usb_and_network_folder(tmp_path, monkeypatch):
    import os

    media = tmp_path / "media"
    stick = media / "pi" / "STICK"
    stick.mkdir(parents=True)
    monkeypatch.setattr(os.path, "ismount", lambda p: str(p) == str(stick))
    svc, _fav, _rounds = service(tmp_path / "digi", media=(media,))
    assert svc.sticks() == (stick,)
    info = svc.save_package("Contest")
    with pytest.raises(PackageError):
        svc.set_network_folder("relativ/pfad")
    share = tmp_path / "share"
    share.mkdir()
    svc.set_network_folder(str(share))
    labels = [label for label, _p in svc.targets()]
    assert labels == ["USB-Stick STICK", f"Heimnetz {share}"]
    target = svc.export(info, svc.targets()[0][1])
    assert target == stick / "CarenDMR-Pakete" / "Contest.json"
    (stick / "kaputt.json").write_text("{", encoding="utf-8")
    (stick / "fremd.json").write_text('{"a": 1}', encoding="utf-8")
    other, _f, _r = service(tmp_path / "zweites", media=(media,))
    found = other.importable(stick / "CarenDMR-Pakete")
    assert [i.name for i in found] == ["Contest"]                                  # Kaputtes übergangen
    imported = other.import_package(found[0])
    assert imported.path.parent == other.folder and imported.name == "Contest"


def test_remove_only_own_archive(tmp_path):
    svc, _fav, _rounds = service(tmp_path)
    info = svc.save_package("Weg")
    svc.remove(info)
    assert svc.list() == ()


# ------------------------------------------------------------- Seite
def test_page_save_load_and_export(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, radio = make_window(tmp_path)
    system = window.build_page("system")                 # 0.2.1.277: Einstellungen → System
    assert system.packages_button.text() == "Pakete und Sicherung" and not system.packages_button.isHidden()
    assert not hasattr(window.build_page("favorites"), "packages_button")
    page = window.build_page("packages")
    assert page.windowTitle() == "Pakete und Sicherung" and not page.load_button.isEnabled()
    monkeypatch.setattr(page, "_ask_text", lambda *a, **k: "Heimat")
    page.save_package()
    assert page.message_label.text() == "Paket Heimat gespeichert."
    assert page.list_buttons[0].text().startswith("Heimat\nPaket · 4 Favoriten · 0 Funkrunden")
    radio.favorites_service.add_favorite("dmr", BoxChannel(91, "World 2", 1))
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.mark(0)
    page.load_current()
    assert page.message_label.text() == "Heimat geladen: Favoriten und Hotlist, Funkrunden."
    assert len(radio.favorites_service.favorites("dmr")) == 4
    page.export_current()
    assert page.message_label.text() == "Kein USB-Stick gefunden und kein Heimnetz-Ordner eingerichtet." \
        or "kopiert nach" in page.message_label.text()
    page.reject()
    system.reject()
    window.close()


def test_page_backup_asks_restart(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, _radio = make_window(tmp_path)
    restarted = []
    page = pages.PackagesPage(None, "de", window.package_service(), on_restart=lambda: restarted.append(1))
    page.save_backup()
    assert page.message_label.text().startswith("Sicherung ") and page.list_buttons
    monkeypatch.setattr(pages.ConfirmDialog, "ask", classmethod(lambda cls, *a: True))
    page.mark([i.is_backup for i in page.items].index(True))
    page.load_current()
    assert restarted == [1]
    page.reject()
    window.close()
