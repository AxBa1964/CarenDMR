"""0.2.1.422: DigiFunkPortable – Einstellungen als Untermenü (Klang, Verbindung, System), Update."""
from pathlib import Path

from carendmr.box.updater import UpdateError, UpdateInfo
from carendmr.portable import pages
from carendmr.portable.internet import ConnectionInfo, connection_lines
from carendmr.portable.pages import MENU, NET, SETTINGS, SOUND, SYSTEM
from carendmr.portable.system import REBOOT_EXIT_CODE, RESTART_EXIT_CODE, ExitRequest, PortableSystem
from carendmr.portable.ui import PortableUi

ROOT = Path(__file__).resolve().parents[1]


def _now(job):
    job()


class FakeUpdater:
    def __init__(self, behind=1, fail=False):
        self.behind, self.fail, self.installed = behind, fail, 0

    def check(self):
        if self.fail:
            raise UpdateError("GitHub nicht erreichbar")
        return UpdateInfo("0.2.1.422", "0.2.1.430" if self.behind else "0.2.1.422", self.behind)

    def install(self):
        self.installed += 1
        return "Update von 0.2.1.422 auf 0.2.1.430 installiert."


class Actions:
    operation = None


def _ui(updater=None, now=None):
    clock = now or [0.0]
    exit_request = ExitRequest()
    system = PortableSystem(ROOT, exit_request, updater=updater or FakeUpdater(), run=_now)
    connection = ConnectionInfo(lines=lambda path: (("Internet über", path or "offline"), ("WLAN", "Zuhause")),
                                run=_now, clock=lambda: clock[0])
    ui = PortableUi(Actions(), lambda *a: None, clock=lambda: clock[0], run=_now,
                    connection=connection, system=system)
    return ui, system, exit_request, clock


def _check_layout(view):
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")


def test_untermenue_und_zurueck():
    ui, _system, _exit, clock = _ui()
    ui._open(SETTINGS)
    assert [a for a, _ in pages.page_zones(ui.view())][1:] == pages.settings_actions()
    _check_layout(ui.view())
    for key, page in (("fav1", SYSTEM), ("fav2", pages.OPERATION), ("fav3", pages.MIC),
                      ("fav4", pages.STATION_SET)):          # 0.2.1.439: Mikrofon, Station
        ui._open(SETTINGS)
        ui.key(key, True)
        assert ui.page == page
        _check_layout(ui.view())
        clock[0] += 1.0                        # 0.2.1.434: nicht als „OK doppelt“ zählen
        ui.key("menu", True)
        assert ui.page == SETTINGS
    for key, page in (("fav2", SOUND), ("fav3", NET)):     # 0.2.1.432: Klang, Verbindung im Menü
        ui._open(MENU)
        ui.key(key, True)
        assert ui.page == page
        _check_layout(ui.view())
        clock[0] += 1.0                        # 0.2.1.434: nicht als „OK doppelt“ zählen
        ui.key("menu", True)
        assert ui.page == MENU
    ui._open(SETTINGS)
    box = dict(pages.page_zones(ui.view()))["open:menu"]    # Kachel „Zurück“
    ui.press(box.x + 5, box.y + 5)
    assert ui.page == MENU


def test_verbindung_zeigt_zeilen():
    ui, *_ = _ui()
    ui._open(NET)
    assert ui.view().lines == (("Internet über", "offline"), ("WLAN", "Zuhause"))


def test_update_suchen_einspielen_startet_neu():
    updater = FakeUpdater()
    ui, system, exit_request, _ = _ui(updater)
    ui._open(SYSTEM)
    buttons = {a: on for a, _l, on in ui.view().buttons}
    assert buttons["do:check"] and not buttons["do:install"]
    ui.key("fav1", True)                       # F1 = Update suchen
    assert system.update_ready and "0.2.1.430" in system.message
    ui.key("fav2", True)                       # F2 = Einspielen
    assert updater.installed == 1 and exit_request.code == RESTART_EXIT_CODE and exit_request.event.is_set()
    _check_layout(ui.view())


def test_aktuell_und_fehler_als_text():
    system = PortableSystem(ROOT, ExitRequest(), updater=FakeUpdater(behind=0), run=_now)
    system.check_update()
    assert not system.update_ready and system.message.startswith("Aktuell")
    assert system.install_update() is False
    failing = PortableSystem(ROOT, ExitRequest(), updater=FakeUpdater(fail=True), run=_now)
    failing.check_update()
    assert failing.message.startswith("Nicht möglich") and not failing.busy


def test_geraet_neustart_erst_beim_zweiten_tippen():
    ui, _system, exit_request, clock = _ui()
    ui._open(SYSTEM)
    box = dict(pages.page_zones(ui.view()))["do:reboot"]
    ui.press(box.x + 5, box.y + 5)
    assert not exit_request.event.is_set()
    assert any(l.startswith("Nochmal") for _a, l, _on in ui.view().buttons)
    clock[0] = 1.0
    ui.press(box.x + 5, box.y + 5)
    assert exit_request.code == REBOOT_EXIT_CODE


def test_verbindungszeilen_aus_befehlen():
    answers = {"nmcli": (0, "Zuhause\n"), "ip": (0, "3: wlan0    inet 192.168.1.50/24 brd ..."),
               "systemctl": (0, "active\n")}

    def runner(args):
        if args[0] == "ip" and "ppp0" in args:
            return 1, ""
        return answers[args[0]]
    lines = dict(connection_lines("WLAN", runner))
    assert lines == {"Internet über": "WLAN", "WLAN": "Zuhause 192.168.1.50", "LTE": "Dienst läuft"}


def test_startscript_und_sudoers():
    run = (ROOT / "packaging" / "portable_run.sh").read_text(encoding="utf-8")
    assert '"$code" -eq 44' in run and "sudo -n systemctl reboot" in run
    service = (ROOT / "packaging" / "install_portable_service.sh").read_text(encoding="utf-8")
    assert "NOPASSWD: ${SYSTEMCTL} reboot" in service
    from carendmr.portable.hardware import portable_hardware

    assert portable_hardware(ROOT).stop_event is not None


def test_anleitung_einstellungen():
    doc = (ROOT / "docs" / "portable" / "software" / "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "## 10. Einstellungen und Update" in doc and "Update suchen" in doc
