"""0.2.1.413: DigiFunkPortable quer 480 × 320 (Drehung 90/270 in der Software) und 9 Tasten an GPIO."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from carendmr.box.favorites import BoxChannel
from carendmr.box.keypad.controller import FAV, LOUDER, POWER, PTT
from carendmr.portable import pages, render
from carendmr.portable.config import (
    DEFAULT_KEY_ACTIONS, DEFAULT_KEY_GPIOS, DISPLAY_GPIOS, KEY_NAMES, PortableConfig,
    load_portable_config, set_rotation,
)
from carendmr.portable.hardware import KeyRouter, gpio_map, make_button_source, run_key_test
from carendmr.portable.pages import ENTRY, FAVS, MAIN, MENU
from carendmr.portable.ui import PortableUi


class _Actions:
    def __init__(self):
        self.operation = SimpleNamespace(talkgroup=262, recent_heard=lambda n=5: [])
        self.favs = [BoxChannel(91, "Weltweit"), BoxChannel(262, "Deutschland"), BoxChannel(2623, "Bayern")]
        self._browse_index = -1
        self.calls = []

    def _favorites(self):
        return self.favs

    def select_browsed(self):
        self.calls.append(("select", self._browse_index))

    def tg_entry_finish(self, digits):
        self.calls.append(("entry", digits))


def _ui():
    actions = _Actions()
    fed = []
    ui = PortableUi(actions, lambda k, p, t: fed.append((k, p)), clock=lambda: 0.0, run=lambda job: job())
    return ui, actions, fed


@pytest.mark.parametrize("rotation", [90, 270])
def test_touchpunkt_passt_zur_bilddrehung(rotation):
    from PIL import Image

    for lx, ly in ((0, 0), (479, 0), (100, 250), (479, 319)):
        image = Image.new("L", (480, 320), 0)
        image.putpixel((lx, ly), 255)
        panel = render.to_panel(image, rotation)
        assert panel.size == (320, 480)
        px, py = next((x, y) for y in range(480) for x in range(320) if panel.getpixel((x, y)) == 255)
        assert render.screen_point(px, py, rotation) == (lx, ly)


def test_querer_framebuffer_wird_nicht_gedreht():
    from PIL import Image

    image = Image.new("RGB", (480, 320))
    assert render.to_panel(image, 90, 480, 320) is image


def test_vorgaben_tasten_frei_von_display_uart_und_ptt():
    cfg = PortableConfig()
    pins = list(DEFAULT_KEY_GPIOS.values())
    assert len(set(pins)) == 9 and not set(pins) & DISPLAY_GPIOS and not set(pins) & {4, 14, 15}
    assert tuple(DEFAULT_KEY_ACTIONS) == KEY_NAMES and cfg.rotation == 270
    assert DEFAULT_KEY_ACTIONS["OK"] == "menu" and DEFAULT_KEY_ACTIONS["F1"] == "fav1"


def test_eigene_belegung_und_drehung_aus_datei(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "portable.local.json").write_text(json.dumps({
        "rotation": 270,
        "key_gpios": {"F1": 24, "F2": 5},                 # 24 = Display, 5 doppelt mit F1-Vorgabe? nein: F1 aus
        "key_actions": {"OK": "mute", "F4": "quatsch"},
    }), encoding="utf-8")
    cfg = load_portable_config(tmp_path)
    assert cfg.rotation == 270
    assert "F1" not in cfg.key_gpios and cfg.key_gpios["F2"] == 5
    assert cfg.key_actions["OK"] == "mute" and cfg.key_actions["F4"] == "fav4"


def test_drehung_umschalten_behaelt_andere_eintraege(tmp_path):
    (tmp_path / "config").mkdir()
    path = tmp_path / "config" / "portable.local.json"
    path.write_text('{"announcements": true}', encoding="utf-8")
    assert set_rotation(tmp_path) == 90                 # Vorgabe 270 → 90
    assert set_rotation(tmp_path) == 270
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"announcements": True, "rotation": 270}
    with pytest.raises(ValueError):
        set_rotation(tmp_path, 180)


def test_betriebsseite_plaetze_lautstaerke_menue():
    ui, _a, fed = _ui()
    ui.key("fav2", True)
    ui.key("fav2", False)
    ui.key("louder", True)
    ui.key("louder", False)
    assert fed == [(FAV[1], True), (FAV[1], False), (LOUDER, True), (LOUDER, False)]
    ui.key("menu", True)
    assert ui.page == MENU
    ui.key("menu", True)
    assert ui.page == MAIN


def test_pfeile_blaettern_ok_verbindet():
    """0.2.1.419: ◀/▶ blättern nur, erst OK verbindet (wie die CarenDMR-Box)."""
    ui, actions, _ = _ui()
    ui.key("next", True)
    assert actions.calls == [] and ui.view().browse[0] == 2623      # 262 steht an Index 1
    ui.key("prev", True)
    ui.key("prev", True)
    assert ui.view().browse[0] == 91
    ui.key("menu", True)                                            # OK = verbinden
    assert actions.calls == [("select", 0)] and ui.page == MAIN and ui.view().browse is None
    actions.operation.talkgroup = 2623
    ui.key("next", True)
    ui.key("menu", True)
    assert actions.calls[-1] == ("select", 0)                       # rundum


def test_menue_und_listen_mit_tasten():
    ui, actions, fed = _ui()
    ui.key("menu", True)
    ui.key("fav1", True)                                            # F1 = Favoriten
    assert ui.page == FAVS
    ui.key("fav3", True)                                            # 3. Zeile wählen
    assert ui.page == MAIN and actions.calls == [("select", 2)]
    ui._open(ENTRY)                         # 0.2.1.432: TG eingeben nur noch auf der Funkseite
    ui.digits = "2623"
    ui._last_ok = (-1e9, "")                    # 0.2.1.434: kein „OK doppelt“ (Uhr steht im Test)
    ui.key("menu", True)                                            # OK mit Nummer = verbinden
    assert ui.page == MAIN and actions.calls[-1] == ("entry", "2623")
    assert fed == []                                                # nichts an den Controller


def test_lautstaerke_und_ptt_auch_im_menue_und_loslassen_nach_seitenwechsel():
    ui, _a, fed = _ui()
    ui.key("fav1", True)                     # auf der Betriebsseite gedrückt
    ui._open(MENU)
    ui.key("fav1", False)                    # Loslassen kommt trotzdem an
    ui.key("ptt", True)
    ui.key("ptt", False)
    assert fed == [(FAV[0], True), (FAV[0], False), (PTT, True), (PTT, False)]


def test_router_ohne_oberflaeche_und_mit():
    cfg = PortableConfig(key_actions={**DEFAULT_KEY_ACTIONS, "OK": "mute", "LEFT": "none"})
    router = KeyRouter(cfg)
    fed = []
    router.feed_controller = lambda k, p, t: fed.append((k, p))
    router.feed(PTT, True, 0.0)
    router.feed("key:OK", True, 0.0)
    router.feed("key:OK", False, 0.1)              # 0.2.1.445: kurz wirkt beim Loslassen
    router.feed("key:LEFT", True, 0.0)
    router.feed("key:LEFT", False, 0.1)
    assert fed == [(PTT, True), (POWER, True), (POWER, False)]
    seen = []
    router.ui = SimpleNamespace(key=lambda action, pressed: seen.append((action, pressed)))
    router.feed("key:F3", True, 0.0)
    assert seen == []                               # erst beim Loslassen (F3 hat „lang“)
    router.feed("key:F3", False, 0.1)
    assert seen == [("fav3", True), ("fav3", False)]


def test_button_source_nutzt_router():
    captured = {}

    def fake(pins, feed):
        captured.update(pins=pins, feed=feed)
        return SimpleNamespace(errors=[], close=lambda: None)

    router = KeyRouter(PortableConfig())
    make_button_source(PortableConfig(), gpio_factory=fake, router=router)({}, lambda *a: None)
    assert captured["pins"] == gpio_map(PortableConfig()) and captured["feed"] == router.feed


def test_tasten_test_meldet_taste_gpio_und_aktion(tmp_path):
    said = []

    def fake(pins, feed):
        feed("key:OK", True, 0.0)
        feed(PTT, False, 0.0)
        return SimpleNamespace(errors=[], close=lambda: None)

    assert run_key_test(tmp_path, say=said.append, seconds=0, gpio_factory=fake) == 0
    assert "OK (GPIO20, menu) gedrückt" in said and "ptt (GPIO4, senden) los" in said


def test_menue_quer_zwei_spalten_alle_knoepfe_gross():
    zones = pages.page_zones(pages.UiView(MENU))
    boxes = [box for action, box in zones if action != "back"]
    assert len(boxes) == 9 and all(b.h >= 60 and b.x + b.w <= 480 and b.y + b.h <= 320 for b in boxes)
    assert pages.menu_actions() == ["open:favs", "open:sound", "open:net", "open:settings",
                                    "open:callback", "open:friends", pages.NET_SWITCH_ACTION,
                                    pages.SHUTDOWN_ACTION, "open:main"]   # 0.2.1.445: 3 × 3 mit DMR/YSF


def test_app_kennt_drehen_und_tasten_test():
    from pathlib import Path

    app = (Path(__file__).resolve().parents[1] / "carendmr" / "app.py").read_text(encoding="utf-8")
    assert '"--portable-drehen"' in app and '"--portable-tasten-test"' in app
