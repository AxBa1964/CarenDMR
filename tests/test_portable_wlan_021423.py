"""0.2.1.423: DigiFunkPortable – WLAN-Seiten mit Bildschirmtastatur."""
from carendmr.digifunk.wifi_profiles import WifiNetwork, WifiProfile
from carendmr.portable import pages
from carendmr.portable.pages import (
    KEYBOARD, NET, WIFI, WIFI_KIND, WIFI_PROFILE, WIFI_SCAN, WIFI_SCAN_ACTION, keyboard_zones,
)
from carendmr.portable.ui import PortableUi
from carendmr.portable.wifi import PortableWifi


class FakeProfiles:
    def __init__(self):
        self.rows = [WifiProfile("u-home", "Zuhause", "Minimaus24", 40, True, True),
                     WifiProfile("u-phone", "Handy", "AxelPhone", 10, False, False)]
        self.calls = []

    def available(self):
        return True

    def profiles(self, networks=None):
        return list(self.rows)

    def scan(self):
        return [WifiNetwork("Minimaus24", 80, "psk", True, True), WifiNetwork("OV-C08", 55, "psk"),
                WifiNetwork("Cafe", 40, "open"), WifiNetwork("Firma", 30, "enterprise")]

    def connect(self, uuid):
        self.calls.append(("connect", uuid))

    def add(self, ssid, password, name, priority, *, security="psk"):
        self.calls.append(("add", ssid, password, name, priority, security))
        self.rows.append(WifiProfile("u-new", name, ssid, priority, True, True))

    def remove(self, uuid):
        self.calls.append(("remove", uuid))
        self.rows = [r for r in self.rows if r.uuid != uuid]

    def set_order(self, uuids):
        self.calls.append(("order", list(uuids)))


class Actions:
    operation = None


def _now(job):
    job()


def _ui(clock=None):
    clock = clock or [0.0]
    fake = FakeProfiles()
    wifi = PortableWifi(fake, run=_now)
    ui = PortableUi(Actions(), lambda *a: None, clock=lambda: clock[0], run=_now, wifi=wifi)
    return ui, fake, wifi, clock


def _tap(ui, action):
    box = dict(pages.page_zones(ui.view()))[action]
    ui.press(box.x + 2, box.y + 2)


def _check(view):
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")


def test_verbindung_hat_wlan_knopf_und_liste():
    ui, *_ = _ui()
    ui._open(NET)
    _tap(ui, "open:wifi")
    assert ui.page == WIFI
    rows = ui.view().rows
    assert rows[0].title == "1. Zuhause" and "verbunden" in rows[0].detail and rows[0].active
    _check(ui.view())


def test_neues_netz_mit_kennwort_speichern():
    ui, fake, wifi, _ = _ui()
    ui._open(WIFI)
    _tap(ui, WIFI_SCAN_ACTION)
    assert ui.page == WIFI_SCAN and wifi.message == "4 Netze gefunden"
    _check(ui.view())
    ui._do("row:1")                                     # OV-C08 → Tastatur
    assert ui.page == KEYBOARD
    for char in "geheim12":
        _tap(ui, f"ch:{char}")
    _tap(ui, "kb:shift")
    _tap(ui, "ch:X")
    _check(ui.view())
    assert ui.view().text == "geheim12X"
    _tap(ui, "kb:ok")
    assert ui.page == WIFI_KIND
    _check(ui.view())
    _tap(ui, "do:kind:club")
    assert ("add", "OV-C08", "geheim12X", "OV", 30, "psk") in fake.calls
    assert ui.page == WIFI and wifi.message == "Gespeichert als OV" and ui.kb_text == ""


def test_kennwort_zu_kurz_und_offenes_netz():
    ui, fake, wifi, _ = _ui()
    ui._open(WIFI)
    ui._do(WIFI_SCAN_ACTION)
    ui._do("row:1")
    _tap(ui, "ch:a")
    _tap(ui, "kb:ok")
    assert ui.page == KEYBOARD and ui.view().message == "mindestens 8 Zeichen"
    ui.key("prev", True)                                # ◀ = löschen
    assert ui.view().text == ""
    ui._open(WIFI_SCAN)
    ui._do("row:2")                                     # Cafe, offen → gleich „speichern als“
    assert ui.page == WIFI_KIND
    ui._do("do:kind:other")
    assert ("add", "Cafe", "", "Cafe", 20, "open") in fake.calls


def test_bekanntes_netz_verbindet_firmennetz_nicht():
    ui, fake, wifi, _ = _ui()
    ui._open(WIFI)
    ui._do(WIFI_SCAN_ACTION)
    ui._do("row:0")
    assert ("connect", "u-home") in fake.calls and ui.page == WIFI
    ui._open(WIFI_SCAN)
    ui._do("row:3")
    assert ui.page == WIFI_SCAN and "Firmen" in wifi.message


def test_gespeichertes_netz_rang_und_loeschen():
    ui, fake, wifi, clock = _ui()
    ui._open(WIFI)
    ui.key("fav2", True)                                # F2 = zweite Zeile (Handy)
    assert ui.page == WIFI_PROFILE
    view = ui.view()
    assert dict(view.lines)["Rang"] == "2 von 2"
    _check(view)
    ui.key("fav3", True)                                # F3 = Nach oben
    assert ("order", ["u-phone", "u-home"]) in fake.calls
    ui._do("do:wifi_remove")
    assert not any(c[0] == "remove" for c in fake.calls)
    clock[0] = 1.0
    ui._do("do:wifi_remove")
    assert ("remove", "u-phone") in fake.calls and ui.page == WIFI
    ui.key("menu", True)
    assert ui.page == NET


def test_tastatur_passt_und_hat_alle_reihen():
    for mode in ("abc", "ABC", "sym"):
        zones = keyboard_zones(mode)
        assert len(zones) == 45
        for _action, box in zones:
            assert box.x + box.w <= 480 and box.y + box.h <= 320 and box.w >= 40 and box.h >= 38


def test_anleitung_wlan():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs" / "portable" / "software" /
           "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "## 11. WLAN am Gerät" in doc
