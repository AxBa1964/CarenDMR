"""0.2.1.421: DigiFunkPortable – Internet-Automatik WLAN ↔ LTE."""
from pathlib import Path

from carendmr.portable import internet
from carendmr.portable.internet import LTE, OFFLINE, WLAN, InternetWatch, active_path, path_of_device

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "packaging" / "install_portable_internet.sh"


def _runner(out: str, code: int = 0):
    return lambda args: (code, out)


def test_weg_aus_ip_route_get():
    assert active_path(_runner("9.9.9.9 via 192.168.1.1 dev wlan0 src 192.168.1.50 uid 1000 \\    cache")) == WLAN
    assert active_path(_runner("9.9.9.9 dev ppp0 src 10.1.2.3 uid 1000 \\    cache")) == LTE
    assert active_path(_runner("RTNETLINK answers: Network is unreachable", code=2)) == OFFLINE
    assert path_of_device("wwan0") == LTE and path_of_device("") == OFFLINE and path_of_device("eth0") == "eth0"


def test_wechsel_verbindet_neu_aber_nicht_beim_start_und_nicht_nach_offline():
    seen = []
    paths = iter([WLAN, WLAN, OFFLINE, LTE, WLAN])
    watch = InternetWatch(lambda old, new: seen.append((old, new)), probe=lambda: next(paths))
    for _ in range(5):
        watch.check()
    assert seen == [(OFFLINE, LTE), (LTE, WLAN)]
    assert watch.path == WLAN


def test_kein_neuverbinden_beim_senden():
    started = []

    class Op:
        transmitting = True

        def reconnect(self):
            started.append(True)

    class Actions:
        operation = Op()

    internet.reconnect_dmr(Actions())(WLAN, LTE)
    assert started == []


def test_kopfzeile_zeigt_weg():
    from carendmr.box.display.status import DisplayStatus
    from carendmr.portable.render import layout

    texts = [getattr(op, "text", "") for op in layout(DisplayStatus(), internet=LTE)]
    assert "LTE" in texts
    assert "LTE" not in [getattr(op, "text", "") for op in layout(DisplayStatus())]


def test_ui_reicht_weg_weiter():
    from carendmr.portable.ui import PortableUi

    class Actions:
        operation = None

    ui = PortableUi(Actions(), lambda *a: None, internet=lambda: WLAN)
    assert ui.view().internet == WLAN


def test_einrichtung_wlan_vorrang_und_rueckweg():
    text = SCRIPT.read_text(encoding="utf-8")
    # LTE mit Metrik 900 hinter WLAN (600), pppd setzt selbst keinen Weg
    assert "metric 900" in text and "nodefaultroute" in text and "persist" in text
    assert "/dev/serial0" in text and 'APN="internet.telekom"' in text
    # Eigene Dateien, Handdateien „lte“ bleiben
    assert "/etc/ppp/peers/carendmr-lte" in text and "rm -f /etc/ppp/peers/lte" not in text
    # WLAN wird nicht angefasst, NetworkManager nicht neu gestartet (SSH bleibt)
    assert "systemctl restart NetworkManager" not in text
    # WLAN-Profile bleiben unberührt; geändert wird nur das eigene USB-Profil (0.2.1.436)
    modified = [line for line in text.splitlines() if "nmcli connection modify" in line]
    assert all('"$USB_PROFILE"' in line for line in modified) and "nmcli radio" not in text
    assert "dns=none" in text and "carendmr-dns" in text
    for mode in ("--pruefen", "--entfernen", "--apn"):
        assert mode in text
    assert "RESOLV_BACKUP" in text


def test_anleitung_internet():
    doc = (ROOT / "docs" / "portable" / "software" / "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    for needle in ("## 9. Internet: WLAN und LTE", "install_portable_internet.sh --pruefen",
                   "install_portable_internet.sh --entfernen"):
        assert needle in doc
