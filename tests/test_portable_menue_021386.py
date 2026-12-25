"""0.2.1.386: DigiFunkPortable – Menü, Favoriten, TG-Eingabe, Zuletzt gehört, Schrift ohne Sonderzeichen."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.box.display.render import Box, Text
from carendmr.box.display.status import DisplayStatus, HotSlot
from carendmr.box.favorites import BoxChannel
from carendmr.box.keypad.controller import FAV, POWER, PTT, QUIETER
from carendmr.portable import pages, render
from carendmr.portable.pages import ENTRY, FAVS, HEARD, MAIN, MENU, Row, UiView
from carendmr.portable.render import MENU_ZONE
from carendmr.portable.ui import PortableUi, install_save_current


class _Actions:
    def __init__(self):
        self.operation = SimpleNamespace(
            talkgroup=262,
            recent_heard=lambda n=5: [SimpleNamespace(callsign="DK7EE", name="Axel", talkgroup=2623,
                                                      source_id=1)])
        self.favs = [BoxChannel(91, "Weltweit"), BoxChannel(262, "Deutschland"),
                     BoxChannel(9990, "Papagei", 2, "private")]
        self._browse_index = -1
        self.calls = []

    def _favorites(self):
        return self.favs

    def select_browsed(self):
        self.calls.append(("select", self._browse_index))

    def tg_entry_finish(self, digits):
        self.calls.append(("entry", digits))

    def save_hotlist(self, slot):
        self.calls.append(("save", slot, self._browse_index))


def _ui():
    actions = _Actions()
    fed = []
    ui = PortableUi(actions, lambda k, p, t: fed.append((k, p)), clock=lambda: 0.0, run=lambda job: job())
    return ui, actions, fed


def _center(view, action):
    box = dict(pages.page_zones(view))[action]
    return box.x + box.w / 2, box.y + box.h / 2


def _inside(op) -> bool:
    if isinstance(op, Box):
        return op.x >= 0 and op.y >= 0 and op.x + op.w <= 480 and op.y + op.h <= 320
    return 0 <= op.x <= 480 and 0 <= op.y <= 320


def test_menueknopf_oeffnet_menue_und_zurueck():
    ui, _a, fed = _ui()
    ui.press(MENU_ZONE.x + 5, MENU_ZONE.y + 5)
    assert ui.page == MENU and fed == []
    ui.press(*_center(ui.view(), "back"))
    assert ui.page == MAIN


def test_favoriten_antippen_verbindet_auch_papagei():
    ui, actions, _ = _ui()
    ui.press(MENU_ZONE.x + 5, MENU_ZONE.y + 5)
    ui.press(*_center(ui.view(), "open:favs"))
    view = ui.view()
    assert view.page == FAVS and view.total == 3
    assert view.rows[1] == Row("TG 262", "Deutschland", active=True)
    assert "privat" in view.rows[2].detail
    ui.press(*_center(view, "row:2"))
    assert actions.calls == [("select", 2)] and ui.page == MAIN


def test_tg_eingabe_mit_loeschen_und_ok():
    ui, actions, _ = _ui()
    ui._open(ENTRY)
    for action in ("digit:2", "digit:6", "digit:9", "del", "digit:2", "digit:3"):
        ui.press(*_center(ui.view(), action))
    assert ui.view().digits == "2623"
    ui.press(*_center(ui.view(), "ok"))
    assert actions.calls == [("entry", "2623")] and ui.page == MAIN


def test_zuletzt_gehoert_wechselt_auf_dessen_tg():
    ui, actions, _ = _ui()
    ui._open(HEARD)
    view = ui.view()
    assert view.rows[0].title == "DK7EE" and "TG 2623" in view.rows[0].detail
    ui.press(*_center(view, "row:0"))
    assert actions.calls == [("entry", "2623")]


def test_blaettern_in_langer_liste():
    ui, actions, _ = _ui()
    actions.favs = [BoxChannel(1000 + i, f"T{i}") for i in range(14)]
    ui._open(FAVS)
    assert len(ui.view().rows) == 5                    # quer: 5 Zeilen (0.2.1.413)
    ui.press(*_center(ui.view(), "down"))
    assert ui.view().offset == 5
    ui.press(*_center(ui.view(), "down"))
    ui.press(*_center(ui.view(), "down"))
    assert ui.view().offset == 13 and len(ui.view().rows) == 1
    ui.press(*_center(ui.view(), "up"))
    assert ui.view().offset == 8


def test_betriebsseite_gibt_tasten_weiter():
    ui, _a, fed = _ui()
    ui.press(30, render.HOT_Y + 10)
    ui.release()
    assert fed == [(FAV[0], True), (FAV[0], False)]


def test_platz_lang_speichert_aktive_tg():
    actions = _Actions()
    install_save_current(actions)
    actions.save_hotlist(3)
    assert actions.calls == [("save", 3, 1)]          # 262 steht an Index 1


def test_alle_seiten_passen_und_nur_latin1():
    status = DisplayStatus(talkgroup=262, talkgroup_name="Deutschland", ready=True, clock="19:00",
                           hotlist=tuple(HotSlot(i) for i in range(1, 5)))
    rows = tuple(Row(f"TG {i}", "Name") for i in range(pages.ROWS_PER_PAGE))
    views = [UiView(MENU), UiView(FAVS, rows=rows, total=10), UiView(HEARD), UiView(ENTRY, digits="2623"),
             UiView(ENTRY)]
    for view in views:
        for op in pages.page_layout(view, "19:00"):
            assert _inside(op), (view.page, op)
            if isinstance(op, Text):
                op.text.encode("latin-1")
        image = render.render_image((status, view))
        assert image.size == (480, 320)
    for op in render.layout(status):
        if isinstance(op, Text):
            op.text.encode("latin-1")
    labels = render.CONTROL_LABELS                     # 0.2.1.419: − + Stumm sind Tasten
    assert set(labels.values()) == {"TG eingeben", "Zuletzt gehört"}
    assert QUIETER not in dict(render.zones()) and POWER not in dict(render.zones())


def test_menueknopf_ueberdeckt_keine_taste():
    for key, box in render.zones():
        assert box.y >= MENU_ZONE.y + MENU_ZONE.h, key
    assert render.key_at(MENU_ZONE.x + 5, MENU_ZONE.y + 5) is None
    assert FAV[0] in dict(render.zones())
