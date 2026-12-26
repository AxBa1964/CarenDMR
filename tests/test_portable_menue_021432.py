"""0.2.1.432: DigiFunkPortable – Menü mit Klang und Verbindung statt der doppelten Punkte."""
from types import SimpleNamespace

from carendmr.portable import pages
from carendmr.portable.pages import ENTRY, HEARD, MAIN, MENU, NET, SETTINGS, SOUND
from carendmr.portable.ui import PortableUi


class _Actions:
    operation = SimpleNamespace(talkgroup=262, recent_heard=lambda n=5: [])

    def _favorites(self):
        return []


def _ui():
    return PortableUi(_Actions(), lambda *a: None, run=lambda job: job())


def _labels(view):
    return [op.text for op in pages.page_layout(view) if hasattr(op, "text")]


def test_menue_neu():
    assert pages.menu_actions() == ["open:favs", "open:sound", "open:net", "open:settings",
                                    "open:callback", "open:friends", pages.NET_SWITCH_ACTION,
                                    pages.SHUTDOWN_ACTION, "open:main"]   # 0.2.1.445: DMR/YSF
    labels = _labels(pages.UiView(MENU))
    for text in ("Favoriten", "Klang", "Verbindung", "Einstellungen", "Ausschalten", "Zurück"):
        assert text in labels
    assert "TG eingeben" not in labels and "Zuletzt gehört" not in labels


def test_einstellungen_nur_system_betrieb_tasten():
    assert pages.settings_actions() == ["open:system", "open:operation", "open:mic", "open:stationset",
                                        "open:keys", "open:touchcal", "open:studio", "open:menu"]  # 0.2.1.440
    labels = _labels(pages.UiView(SETTINGS))
    assert "Klang" not in labels and "Verbindung" not in labels and "System" in labels


def test_zurueck_aus_klang_und_verbindung_ins_menue():
    ui = _ui()
    for page in (SOUND, NET):
        ui._open(MENU)
        box = dict(pages.page_zones(ui.view()))[f"open:{page}"]
        ui.press(box.x + 5, box.y + 5)
        assert ui.page == page
        ui._do("back")
        assert ui.page == MENU


def test_tg_eingeben_und_zuletzt_gehoert_zurueck_zur_funkseite():
    ui = _ui()
    for page in (ENTRY, HEARD):
        ui._open(page)
        ui._do("back")
        assert ui.page == MAIN
