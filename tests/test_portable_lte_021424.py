"""0.2.1.424: DigiFunkPortable – LTE-Seite mit Internet-Modus."""
from pathlib import Path

from carendmr.portable import pages
from carendmr.portable.lte import AUTO, LTE_ONLY, WLAN_ONLY, PortableLte, data_used, mode_from, read_apn
from carendmr.portable.pages import LTE, NET
from carendmr.portable.ui import PortableUi

ROOT = Path(__file__).resolve().parents[1]


class FakeSystem:
    def __init__(self, enabled="enabled", radio="enabled", ip="10.20.30.40"):
        self.enabled, self.radio, self.ip = enabled, radio, ip
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        if args[:2] == ["systemctl", "is-enabled"]:
            return 0 if self.enabled == "enabled" else 1, self.enabled
        if args[:2] == ["systemctl", "is-active"]:
            return 0, "active"
        if args == ["nmcli", "radio", "wifi"]:
            return 0, self.radio
        if args[0] == "ip" and "usb0" in args:
            return 1, ""
        if args[0] == "ip":
            return (0, f"5: ppp0    inet {self.ip} peer 10.64.64.64/32") if self.ip else (1, "")
        if args[:3] == ["sudo", "-n", "systemctl"]:
            self.enabled = "enabled" if args[3] == "enable" else "disabled"
            return 0, ""
        if args[:3] == ["nmcli", "radio", "wifi"]:
            self.radio = "enabled" if args[3] == "on" else "disabled"
            return 0, ""
        return 1, "unbekannt"


def _now(job):
    job()


def _lte(tmp_path, system=None):
    chat = tmp_path / "chat"
    chat.write_text('OK AT+CGDCONT=1,"IP","internet.telekom"\n', encoding="utf-8")
    stats = tmp_path / "stats"
    stats.mkdir()
    (stats / "rx_bytes").write_text("12500000")
    (stats / "tx_bytes").write_text("3100000")
    from carendmr.portable.lte_signal import LteSignal

    signal = LteSignal(runner=lambda a: (1, ""), run=_now, report=tmp_path / "report", usb_port=tmp_path / "usb")
    return PortableLte(runner=system or FakeSystem(), run=_now, chatscript=chat, stats=stats, signal=signal)


def test_modus_aus_dem_system():
    assert mode_from(True, True) == AUTO and mode_from(False, True) == WLAN_ONLY
    assert mode_from(True, False) == LTE_ONLY and mode_from(False, False) == WLAN_ONLY


def test_zeilen_zustand_apn_daten(tmp_path):
    lte = _lte(tmp_path)
    lte.read()
    lines = dict(lte.lines())
    assert lines == {"Zustand": "verbunden 10.20.30.40", "Empfang": "noch nicht gemessen", "APN": "internet.telekom",
                     "Daten": "empf. 12,5 MB / ges. 3,1 MB"}
    assert lte.mode == AUTO and lte.installed
    assert read_apn(tmp_path / "fehlt") == "" and data_used(tmp_path / "fehlt") == "-"


def test_nicht_eingerichtet(tmp_path):
    lte = _lte(tmp_path, FakeSystem(enabled="not-found", ip=""))
    lte.read()
    assert not lte.installed and dict(lte.lines())["Zustand"] == "nicht eingerichtet"


def test_modus_umstellen_nur_lte_zweimal(tmp_path):
    system = FakeSystem()
    lte = _lte(tmp_path, system)
    clock = [0.0]

    class Actions:
        operation = None

    ui = PortableUi(Actions(), lambda *a: None, clock=lambda: clock[0], run=_now, lte=lte)
    ui._open(NET)
    assert "open:lte" in [b[0] for b in ui.view().buttons]
    ui._do("open:lte")
    assert ui.page == LTE
    lte.read()
    view = ui.view()
    assert [b[3] for b in view.buttons] == [True, False, False, False, False]   # + „LTE prüfen“ (0.2.1.448)
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")
    ui.key("fav2", True)                                # F2 = Nur WLAN
    assert ["sudo", "-n", "systemctl", "disable", "--now", "carendmr-lte"] in system.calls
    assert lte.mode == WLAN_ONLY and lte.message == "Modus: Nur WLAN"
    ui._do("do:mode:lte")
    assert lte.mode == WLAN_ONLY                       # erst beim zweiten Tippen
    clock[0] = 1.0
    ui._do("do:mode:lte")
    assert lte.mode == LTE_ONLY and system.radio == "disabled"
    ui._do("do:mode:auto")
    assert lte.mode == AUTO and system.radio == "enabled"


def test_einrichtung_erlaubt_nur_diese_befehle():
    text = (ROOT / "packaging" / "install_portable_internet.sh").read_text(encoding="utf-8")
    assert "/etc/sudoers.d/carendmr-lte" in text and "visudo -cf" in text
    assert "${SYSTEMCTL} enable --now carendmr-lte, ${SYSTEMCTL} disable --now carendmr-lte" in text
    assert "${NMCLI} radio wifi on, ${NMCLI} radio wifi off" in text


def test_anleitung_lte():
    doc = (ROOT / "docs" / "portable" / "software" / "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "## 12. LTE und Internet-Modus am Gerät" in doc
