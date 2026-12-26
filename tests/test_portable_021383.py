"""0.2.1.383: DigiFunkPortable – Anzeige, Touch mit Halten, PTT am GPIO (seit 0.2.1.413 quer 480 × 320)."""
from __future__ import annotations

import json
from pathlib import Path

from carendmr.box.display.render import Box, Text
from carendmr.box.display.status import DisplayStatus, HotSlot, Speaker
from carendmr.box.display.touch import ABS_X, ABS_Y, BTN_TOUCH, EV_ABS, EV_KEY, EV_SYN
from carendmr.box.keypad.controller import FAV, LOUDER, POWER, PTT, QUIETER
from carendmr.portable import render
from carendmr.portable.config import (
    DEFAULT_PTT_GPIO, PortableConfig, TouchCalibration, load_portable_config,
)
from carendmr.portable.hardware import (
    make_button_source, no_vibration, portable_hardware,
)
from carendmr.portable.touch import PressDecoder, TouchKeys

ROOT = Path(__file__).resolve().parents[1]


def _status(**kw) -> DisplayStatus:
    base = dict(talkgroup=262, talkgroup_name="Deutschland", ready=True, clock="18:00",
                volume_level=5, volume_levels=10,
                hotlist=(HotSlot(1, 262, "Deutschland", True), HotSlot(2), HotSlot(3, 9990, "Papagei"),
                         HotSlot(4, 2623, "Bayern")))
    base.update(kw)
    return DisplayStatus(**base)


def _inside(op) -> bool:
    if isinstance(op, Box):
        return op.x >= 0 and op.y >= 0 and op.x + op.w <= 480 and op.y + op.h <= 320
    return 0 <= op.x <= 480 and 0 <= op.y <= 320


def test_layout_passt_quer_in_480x320_in_allen_zustaenden():
    states = [
        _status(),
        _status(transmitting=True),
        _status(speaker=Speaker("DK7EE", "Axel", city="Musterstadt")),
        _status(talkgroup=None, ready=False, muted=True),
    ]
    for status in states:
        for op in render.layout(status):
            assert _inside(op), op


def test_zonen_ueberlappen_nicht_und_decken_alle_tasten_ab():
    zones = render.zones()
    keys = [key for key, _ in zones]
    assert keys == [*FAV, render.ENTRY_KEY, render.MUTE_KEY, render.HEARD_KEY]   # 0.2.1.434: Stumm-Feld
    boxes = [box for _, box in zones]
    for i, a in enumerate(boxes):
        assert _inside(a)
        for b in boxes[i + 1:]:
            apart = (a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y)
            assert apart, (a, b)


def test_key_at_findet_unten_seiten_und_plaetze_nebeneinander():
    assert render.key_at(420, 290) == render.HEARD_KEY and render.key_at(30, 290) == render.ENTRY_KEY
    assert render.key_at(30, render.HOT_Y + 10) == FAV[0]
    assert render.key_at(450, render.HOT_Y + 10) == FAV[3]
    assert render.key_at(200, 10) is None          # Kopfzeile ist kein Knopf


def test_senden_zeigt_rotes_band_und_ptt_text():
    texts = [op.text for op in render.layout(_status(transmitting=True)) if isinstance(op, Text)]
    assert "SENDEN" in texts and "sendet" in texts


def test_render_image_ist_quer():
    image = render.render_image(_status(speaker=Speaker("DK7EE", "Axel")))
    assert image.size == (480, 320)


def test_kalibrierung_quer_bildet_gemessene_ecken_ab():
    cal = TouchCalibration(290, 3860, 240, 3710, swap_xy=False, invert_y=False)
    assert cal.to_pixels(290, 240, 480, 320) == (0.0, 0.0)
    x, y = cal.to_pixels(3860, 3710, 480, 320)
    assert (round(x), round(y)) == (479, 319)
    assert cal.to_pixels(0, 5000, 480, 320) == (0.0, 319.0)      # begrenzt


def test_kalibrierung_hochkant_mit_messwerten_vom_geraet():
    cal = TouchCalibration()
    assert cal.swap_xy and not cal.invert_x and not cal.invert_y
    # Gemessen 18.12. hochkant (roh X, roh Y) → erwartete Ecke.
    for raw, corner in (((356, 304), (0, 0)), ((338, 3658), (319, 0)), ((3765, 3698), (319, 479))):
        x, y = cal.to_pixels(*raw, 320, 480)
        assert abs(x - corner[0]) < 15 and abs(y - corner[1]) < 15, (raw, x, y)


def test_press_decoder_meldet_druecken_und_loslassen():
    events = []
    dec = PressDecoder(TouchCalibration(), lambda x, y: events.append(("press", round(x), round(y))),
                       lambda: events.append(("release",)),
                       on_raw=lambda rx, ry: events.append(("raw", rx, ry)))
    dec.feed(EV_KEY, BTN_TOUCH, 1)
    dec.feed(EV_ABS, ABS_X, 3860)
    dec.feed(EV_ABS, ABS_Y, 3710)
    dec.feed(EV_SYN, 0, 0)
    dec.feed(EV_ABS, ABS_X, 400)        # Bewegung während des Haltens: kein neuer Druck
    dec.feed(EV_SYN, 0, 0)
    dec.feed(EV_KEY, BTN_TOUCH, 0)
    dec.feed(EV_SYN, 0, 0)
    # Hochkant-Ecke unten rechts (319, 479) liegt quer (Drehung 90°) oben links.
    assert events == [("raw", 3860, 3710), ("press", 0, 319), ("release",)]


def test_touch_keys_halten_auf_ptt_gibt_druecken_und_loslassen():
    fed = []
    keys = TouchKeys(lambda k, p, t: fed.append((k, p)), clock=lambda: 1.0)
    keys.press(30, render.HOT_Y + 10)     # Platz 1 (PTT-Feld gibt es seit 0.2.1.420 nicht mehr)
    keys.release()
    keys.press(160, 10)                   # kein Feld
    keys.release()
    assert fed == [(FAV[0], True), (FAV[0], False)]


def test_config_vorgaben_und_datei(tmp_path):
    assert load_portable_config(tmp_path) == PortableConfig()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "portable.local.json").write_text(json.dumps(
        {"framebuffer": "/dev/fb0", "ptt_gpio": 5, "touch": {"x_min": 100, "invert_y": True}}),
        encoding="utf-8")
    cfg = load_portable_config(tmp_path)
    assert cfg.framebuffer == "/dev/fb0" and cfg.sysfs == Path("/sys/class/graphics/fb0")
    assert cfg.ptt_gpio == 5 and cfg.touch.x_min == 100 and cfg.touch.invert_y
    assert cfg.touch.x_max == 3710 and cfg.touch.swap_xy


def test_ptt_auf_display_pin_wird_abgelehnt(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "portable.local.json").write_text('{"ptt_gpio": 24}', encoding="utf-8")
    assert load_portable_config(tmp_path).ptt_gpio == DEFAULT_PTT_GPIO
    (tmp_path / "config" / "portable.local.json").write_text("kaputt", encoding="utf-8")
    assert load_portable_config(tmp_path) == PortableConfig()


def test_button_source_belegt_ptt_und_9_tasten_und_ueberlebt_fehlendes_gpio():
    seen = {}

    def fake(gpio_map, feed):
        seen.update(gpio_map)
        return type("S", (), {"errors": [], "close": lambda self: None})()

    source = make_button_source(PortableConfig(), gpio_factory=fake)({"fav1": 17, "x": 25}, None)
    assert seen[PTT] == 4 and len(seen) == 10 and source.errors == []
    assert seen["key:F1"] == 5 and seen["key:RIGHT"] == 21

    def broken(gpio_map, feed):
        raise ImportError("gpiozero fehlt")

    source = make_button_source(PortableConfig(), gpio_factory=broken)({}, None)
    assert source.errors and source.errors[0][0] == PTT and len(source.errors) == 10
    source.close()


def test_hardware_ohne_vibration_fernwartung_und_box_update(tmp_path):
    hw = portable_hardware(tmp_path)
    assert hw.vibration is no_vibration and hw.status_display is not None
    assert not hw.remote_maintenance and not hw.self_update
    pulse, close = no_vibration(7)
    pulse()
    close()


def test_box_code_bleibt_unveraendert_und_app_kennt_portable():
    app = (ROOT / "carendmr" / "app.py").read_text(encoding="utf-8")
    assert '"--portable"' in app and "run_portable" in app
    for path in (ROOT / "carendmr" / "box").rglob("*.py"):
        assert "portable" not in path.read_text(encoding="utf-8").lower(), path


def test_app_lehnt_portable_mit_box_ab(capsys):
    from carendmr.app import run

    assert run(["--portable", "--box"]) == 2
    assert "--portable" in capsys.readouterr().err


def test_framebuffer_wird_ueber_den_namen_gefunden(tmp_path):
    from carendmr.portable.config import find_display_framebuffer

    for name, text in (("fb0", "vc4drmfb"), ("fb1", "fb_ili9486")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "name").write_text(text + "\n", encoding="ascii")
    assert find_display_framebuffer(tmp_path) == "/dev/fb1"
    (tmp_path / "fb1" / "name").write_text("anders", encoding="ascii")
    assert find_display_framebuffer(tmp_path) == "/dev/fb0"
    assert find_display_framebuffer(tmp_path / "fehlt") == "/dev/fb0"
    assert PortableConfig(framebuffer="/dev/fb3").sysfs == Path("/sys/class/graphics/fb3")
