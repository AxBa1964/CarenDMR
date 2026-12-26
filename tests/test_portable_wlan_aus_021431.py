"""0.2.1.431: DigiFunkPortable – WLAN-Seite bei „Nur LTE“ (Funk aus), deutsche Fehlermeldungen."""
from carendmr.box.display.status import DisplayStatus
from carendmr.digifunk.wifi_profiles import WifiError, WifiNetwork, WifiProfile
from carendmr.portable import pages, render
from carendmr.portable.pages import WIFI, WIFI_ON_ACTION, WIFI_PROFILE, WIFI_SCAN_ACTION
from carendmr.portable.ui import PortableUi
from carendmr.portable.wifi import PortableWifi, german_message


class FakeProfiles:
    def __init__(self, radio):
        self.radio = radio
        self.rows = [WifiProfile("u-buero", "Büro", "Buero", 40, False, False)]
        self.calls = []
        self.fail = ""

    def available(self):
        return True

    def profiles(self, networks=None):
        active = self.radio.state == "enabled"
        return [WifiProfile(r.uuid, r.name, r.ssid, r.priority, active, active) for r in self.rows]

    def scan(self):
        if self.radio.state != "enabled":
            raise WifiError("Error: Wi-Fi is disabled.")
        return [WifiNetwork("Buero", 70, "psk", True, True)]

    def connect(self, uuid):
        self.calls.append(("connect", uuid, self.radio.state))
        if self.fail:
            raise WifiError(self.fail)


class FakeRadio:
    def __init__(self, state="disabled"):
        self.state = state
        self.calls = []

    def __call__(self, args):
        args = list(args)
        self.calls.append(args)
        if args[:3] == ["nmcli", "radio", "wifi"] and len(args) == 3:
            return 0, self.state + "\n"
        if args[-4:] == ["nmcli", "radio", "wifi", "on"]:
            self.state = "enabled"
            return 0, ""
        if args[:5] == ["nmcli", "-t", "-f", "DEVICE,STATE", "device"]:
            return 0, "wlan0:" + ("connected" if self.state == "enabled" else "unavailable") + "\nppp0:connected\n"
        return 1, "unbekannt"


class Actions:
    operation = None


def _now(job):
    job()


def _ui(state="disabled"):
    clock = [0.0]
    radio = FakeRadio(state)
    fake = FakeProfiles(radio)
    wifi = PortableWifi(fake, run=_now, radio=radio, clock=lambda: clock[0], sleep=lambda s: None)
    ui = PortableUi(Actions(), lambda *a: None, clock=lambda: clock[0], run=_now, wifi=wifi)
    return ui, fake, wifi, radio, clock


def _tap(ui, action):
    box = dict(pages.page_zones(ui.view()))[action]
    ui.press(box.x + 2, box.y + 2)


def _texts(view):
    return [op.text for op in pages.page_layout(view, "12:00") if hasattr(op, "text")]


def test_nur_lte_zeigt_wlan_aus_und_knopf():
    ui, *_ = _ui("disabled")
    ui._open(WIFI)
    view = ui.view()
    assert view.wifi_off and view.rows == ()
    texts = _texts(view)
    assert "WLAN ist aus (Nur LTE)" in texts and "WLAN einschalten" in texts
    assert WIFI_ON_ACTION in dict(pages.page_zones(view))
    render.render_image((DisplayStatus(), view))


def test_wlan_einschalten_schaltet_funk_ein_und_meldet_verbindung():
    ui, _fake, wifi, radio, clock = _ui("disabled")
    ui._open(WIFI)
    _tap(ui, WIFI_ON_ACTION)
    assert radio.state == "enabled" and not wifi.radio_off
    clock[0] = 3.0                          # Liste wird alle 2 s neu gelesen
    view = ui.view()
    assert not view.wifi_off
    assert wifi.message == "Verbunden mit Büro"
    assert view.rows and view.rows[0].active


def test_verbinden_schaltet_funk_vorher_ein():
    ui, fake, wifi, radio, _ = _ui("disabled")
    wifi.saved = fake.profiles()
    ui._wifi_uuid = "u-buero"
    ui._open(WIFI_PROFILE)
    ui._do("do:wifi_connect")
    assert fake.calls == [("connect", "u-buero", "enabled")]
    assert ["nmcli", "radio", "wifi", "on"] in radio.calls


def test_suchen_schaltet_funk_vorher_ein():
    ui, _fake, wifi, radio, _ = _ui("disabled")
    ui._open(WIFI)
    _tap(ui, WIFI_SCAN_ACTION)
    assert radio.state == "enabled" and wifi.found and wifi.message == "1 Netze gefunden"


def test_wlan_an_zeigt_liste_wie_bisher():
    ui, *_ = _ui("enabled")
    ui._open(WIFI)
    view = ui.view()
    assert not view.wifi_off and view.rows
    assert WIFI_ON_ACTION not in dict(pages.page_zones(view))


def test_fehler_deutsch_vollstaendig_unten_und_tipp_blendet_aus():
    ui, fake, wifi, _radio, clock = _ui("enabled")
    wifi.saved = fake.profiles()
    fake.fail = "Error: Connection activation failed: Secrets were required, but not provided."
    ui._wifi_uuid = "u-buero"
    ui._open(WIFI_PROFILE)
    ui._do("do:wifi_connect")
    view = ui.view()
    assert view.toast == "Kennwort falsch."
    assert "Kennwort falsch." in _texts(view)
    ui.press(240, 100)                      # erster Tipp blendet nur aus
    assert ui.view().toast == "" and ui.page == WIFI_PROFILE
    fake.fail = "Error: Connection activation failed: No suitable device found for this connection."
    ui._do("do:wifi_connect")
    assert ui.view().toast.startswith("WLAN ist ausgeschaltet")
    clock[0] = 11.0                          # nach 10 s von selbst weg
    assert ui.view().toast == ""


def test_german_message():
    assert german_message("Error: Connection activation failed: (7) Secrets were required") == "Kennwort falsch."
    assert german_message("Error: No network with SSID 'X' found.") == "Netz nicht in Reichweite."
    assert german_message("Error: Timeout expired (30 seconds)").startswith("Netz antwortet nicht")
    assert german_message("Error: Connection activation failed: IP configuration could not be reserved") \
        == "Keine IP-Adresse vom Netz bekommen."
    assert german_message("Error: Connection activation failed: Unknown reason") == "Verbinden hat nicht geklappt."
    assert german_message("Kein Netzname angegeben.") == "Kein Netzname angegeben."
    for text in ("Kennwort falsch.", german_message("radio off")):
        text.encode("latin-1")


def test_toast_passt_aufs_display():
    long = "Netz antwortet nicht (Zeitüberschreitung). " * 4
    for op in pages.toast_ops(long):
        if hasattr(op, "text"):
            op.text.encode("latin-1")
            assert render._font(op.size, op.bold).getlength(op.text) <= 480 - 12
    assert len([op for op in pages.toast_ops(long) if hasattr(op, "text")]) == 2
