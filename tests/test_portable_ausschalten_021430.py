"""0.2.1.430: DigiFunkPortable – sofortige Meldung beim Ausschalten, Neustart und Update."""
from pathlib import Path
from types import SimpleNamespace

from carendmr.box.display.status import DisplayStatus
from carendmr.portable import pages, render
from carendmr.portable.pages import MENU, NOTICE, NOTICES, SHUTDOWN_ACTION, SYSTEM
from carendmr.portable.render import HEIGHT, WIDTH, _font
from carendmr.portable.system import REBOOT_EXIT_CODE, RESTART_EXIT_CODE, ExitRequest, PortableSystem
from carendmr.portable.ui import PortableUi

ROOT = Path(__file__).resolve().parents[1]


class _Actions:
    def __init__(self):
        self.operation = SimpleNamespace(talkgroup=262, recent_heard=lambda n=5: [])
        self.calls = []

    def _favorites(self):
        return []

    def shutdown(self):
        self.calls.append("shutdown")


class _Updater:
    def check(self):
        from carendmr.box.updater import UpdateInfo
        return UpdateInfo("0.2.1.430", "0.2.1.431", 1)

    def install(self):
        return "Update von 0.2.1.430 auf 0.2.1.431 installiert."


def _ui(now, updater=None):
    actions, exit_request = _Actions(), ExitRequest()
    system = PortableSystem(ROOT, exit_request, updater=updater or _Updater(), run=lambda job: job())
    ui = PortableUi(actions, lambda *a: None, clock=lambda: now[0], run=lambda job: job(), system=system)
    return ui, actions, exit_request


def _tap(ui, action):
    box = dict(pages.page_zones(ui.view()))[action]
    ui.press(box.x + 5, box.y + 5)


def _texts(view):
    return [op.text for op in pages.page_layout(view) if hasattr(op, "text")]


def test_zweites_tippen_zeigt_sofort_herunterfahren():
    now = [0.0]
    ui, actions, _ = _ui(now)
    ui._open(MENU)
    _tap(ui, SHUTDOWN_ACTION)
    assert ui.view().page == MENU                         # erst einmal getippt: noch keine Meldung
    _tap(ui, SHUTDOWN_ACTION)
    view = ui.view()
    assert actions.calls == ["shutdown"]
    assert view.page == NOTICE and view.notice == "shutdown"
    texts = _texts(view)
    assert "Gerät fährt herunter" in texts and "Bitte warten." in texts
    assert "Doppelton kommt und das" in texts             # Schalter erst danach ausschalten (0.2.1.447)


def test_waehrend_der_meldung_wirkt_nichts_mehr():
    now = [0.0]
    ui, actions, _ = _ui(now)
    ui._open(MENU)
    _tap(ui, SHUTDOWN_ACTION)
    _tap(ui, SHUTDOWN_ACTION)
    assert pages.page_zones(ui.view()) == []
    ui.press(10, 10)
    ui.press(WIDTH - 20, 10)
    ui.key("menu", True)
    ui.key("fav1", True)
    assert ui.view().page == NOTICE and actions.calls == ["shutdown"]


def test_neustart_und_update_melden_sich():
    now = [0.0]
    ui, _, exit_request = _ui(now)
    ui._open(SYSTEM)
    ui._do("do:restart")
    assert exit_request.code == RESTART_EXIT_CODE
    assert ui.view().notice == "restart" and "Programm startet neu" in _texts(ui.view())

    ui, _, exit_request = _ui(now)
    ui._open(SYSTEM)
    ui._do("do:reboot")
    assert ui.view().page == SYSTEM                       # erst bestätigen
    ui._do("do:reboot")
    assert exit_request.code == REBOOT_EXIT_CODE
    assert ui.view().notice == "reboot" and "Gerät startet neu" in _texts(ui.view())

    ui, _, exit_request = _ui(now)
    ui._open(SYSTEM)
    ui._do("do:check")
    ui._do("do:install")
    assert exit_request.code == RESTART_EXIT_CODE
    assert ui.view().notice == "update" and "Update installiert" in _texts(ui.view())


def test_meldungen_passen_aufs_display_und_sind_latin1():
    for kind in NOTICES:
        ops = pages.notice_layout(kind)
        for op in ops:
            if hasattr(op, "text"):
                op.text.encode("latin-1")
                width = _font(op.size, op.bold).getlength(op.text)
                assert width <= WIDTH - 16, (kind, op.text, width)
                assert op.y + op.size // 2 <= HEIGHT - 4, (kind, op.text)
        image = render.render_notice(kind)
        assert image.size == (480, 320)
        image = render.render_image((DisplayStatus(), pages.UiView(NOTICE, notice=kind, dark=True)))
        assert image.getpixel((5, 5)) != (0, 0, 0)        # Display-aus gilt nicht für die Meldung


def test_stop_zeigt_meldung_statt_beendet():
    text = (ROOT / "carendmr/portable/hardware.py").read_text(encoding="utf-8")
    assert "render_notice(notice) if notice else render_message(STOP_MESSAGE)" in text


def test_herunterfahren_schneller_und_mit_zeitstempel():
    service = (ROOT / "packaging/carendmr-portable.service").read_text(encoding="utf-8")
    assert "TimeoutStopSec=15" in service
    lte = (ROOT / "packaging/install_portable_internet.sh").read_text(encoding="utf-8")
    assert "TimeoutStopSec=5" in lte
    run = (ROOT / "packaging/portable_run.sh").read_text(encoding="utf-8")
    assert 'echo "Herunterfahren beginnt"' in run
    assert run.index('echo "Herunterfahren beginnt"') < run.index("sudo systemctl poweroff")
