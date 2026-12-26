"""0.2.1.433: DigiFunkPortable – Touch am Display kalibrieren, größere Trefferflächen oben."""
import json
from types import SimpleNamespace

from carendmr.portable import pages, render
from carendmr.portable.config import TouchCalibration, load_portable_config
from carendmr.portable.pages import MAIN, MENU, SETTINGS, TOUCHCAL
from carendmr.portable.render import PANEL_H, PANEL_W, screen_point
from carendmr.portable.touch_calibration import (
    PROBE_BOX, PROBE_SECONDS, TARGETS, TouchCalibrator, fit_calibration, panel_point,
)
from carendmr.portable.ui import PortableUi

# „Echte“ Kalibrierung des Geräts (unbekannt), daraus erzeugte Rohwerte; Vorgabe liegt daneben.
TRUE = TouchCalibration(x_min=300, x_max=3690, y_min=360, y_max=3770, swap_xy=True)


def _raw_for(x, y, cal=TRUE, rotation=270):
    px, py = panel_point(x, y, rotation)
    a = cal.x_min + px / (PANEL_W - 1) * (cal.x_max - cal.x_min)
    b = cal.y_min + py / (PANEL_H - 1) * (cal.y_max - cal.y_min)
    return (round(b), round(a)) if cal.swap_xy else (round(a), round(b))


def _where(cal, raw, rotation=270):
    return screen_point(*cal.to_pixels(raw[0], raw[1], PANEL_W, PANEL_H), rotation)


def test_panel_point_ist_umkehrung():
    for rotation in (90, 270):
        for x, y in ((0, 0), (479, 319), (100, 200)):
            assert screen_point(*panel_point(x, y, rotation), rotation) == (x, y)


def test_fit_findet_kalibrierung_auch_gespiegelt_und_ungetauscht():
    for cal in (TRUE, TouchCalibration(x_min=3700, x_max=250, y_min=300, y_max=3800, swap_xy=False)):
        for rotation in (90, 270):
            samples = [_raw_for(x, y, cal, rotation) for x, y in TARGETS]
            fitted, error = fit_calibration(samples, rotation)
            assert fitted is not None and error < 3
            for x, y in ((5, 5), (470, 20), (240, 300)):
                fx, fy = _where(fitted, _raw_for(x, y, cal, rotation), rotation)
                assert abs(fx - x) < 3 and abs(fy - y) < 3


def test_fit_lehnt_unsinn_ab():
    assert fit_calibration([(2000, 2000)] * 5, 270)[0] is None
    assert fit_calibration([(1, 2)], 270)[0] is None


class _Actions:
    operation = SimpleNamespace(talkgroup=262, recent_heard=lambda n=5: [])

    def _favorites(self):
        return []


def _ui(tmp_path, clock):
    applied = []
    cal = TouchCalibrator(tmp_path, TouchCalibration(), 270, apply=applied.append, clock=lambda: clock[0])
    ui = PortableUi(_Actions(), lambda *a: None, clock=lambda: clock[0], run=lambda job: job(), touch_cal=cal)
    return ui, cal, applied


def _tap_raw(ui, cal, raw, x=0, y=0):
    cal.raw(*raw)
    ui.press(x, y)


def test_ablauf_kreuze_probe_speichern(tmp_path):
    clock = [0.0]
    ui, cal, applied = _ui(tmp_path, clock)
    ui._open(SETTINGS)
    box = dict(pages.page_zones(ui.view()))["open:touchcal"]
    ui.press(box.x + 5, box.y + 5)
    assert ui.page == TOUCHCAL and ui.view().calib[0] == "points"
    texts = [op.text for op in pages.page_layout(ui.view()) if hasattr(op, "text")]
    assert "Kreuz genau antippen (1/5)" in texts
    for x, y in TARGETS:
        assert ui.view().calib[3] == (x, y)
        _tap_raw(ui, cal, _raw_for(x, y))
    assert cal.phase == "probe" and applied and applied[-1].x_min != TouchCalibration().x_min
    ui.press(10, 10)                                  # daneben: nichts
    assert cal.phase == "probe"
    ui.press(PROBE_BOX.x + 20, PROBE_BOX.y + 20)       # mit den neuen Werten getroffen
    assert cal.phase == "done"
    data = json.loads((tmp_path / "config" / "portable.local.json").read_text(encoding="utf-8"))
    assert abs(data["touch"]["x_min"] - TRUE.x_min) < 15
    assert load_portable_config(tmp_path).touch == cal.current
    ui.press(0, 0)                                    # fertig: Tippen = zurück
    assert ui.page == SETTINGS


def test_probe_verfehlt_alte_werte_zurueck(tmp_path):
    clock = [0.0]
    ui, cal, applied = _ui(tmp_path, clock)
    ui._open(TOUCHCAL)
    for x, y in TARGETS:
        _tap_raw(ui, cal, _raw_for(x, y))
    assert cal.phase == "probe"
    clock[0] = PROBE_SECONDS + 1
    view = ui.view()
    assert cal.phase == "points" and applied[-1] == TouchCalibration()
    assert "alte Werte" in view.calib[4]
    assert not (tmp_path / "config" / "portable.local.json").exists()


def test_abbrechen_mit_ok_nimmt_probe_zurueck(tmp_path):
    clock = [0.0]
    ui, cal, applied = _ui(tmp_path, clock)
    ui._open(TOUCHCAL)
    for x, y in TARGETS:
        _tap_raw(ui, cal, _raw_for(x, y))
    ui.key("menu", True)
    assert ui.page == SETTINGS and applied[-1] == TouchCalibration()


def test_ungenau_getippt_von_vorn(tmp_path):
    clock = [0.0]
    ui, cal, _ = _ui(tmp_path, clock)
    ui._open(TOUCHCAL)
    raws = [_raw_for(x, y) for x, y in TARGETS]
    raws[4] = _raw_for(400, 60)                       # Mitte weit daneben
    for raw in raws:
        _tap_raw(ui, cal, raw)
    assert cal.phase == "points" and cal.samples == [] and "nochmal" in cal.message


def test_kalibrierseite_passt_und_latin1(tmp_path):
    for calib in (("points", 0, 5, TARGETS[0], "", 0), ("points", 4, 5, TARGETS[4], "Ungenau getippt - bitte nochmal.", 0),
                  ("probe", 5, 5, None, "Abweichung 4 Pixel", 12), ("done", 5, 5, None, "Gespeichert.", 0)):
        view = pages.UiView(TOUCHCAL, calib=calib)
        for op in pages.page_layout(view):
            assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
            if hasattr(op, "text"):
                op.text.encode("latin-1")
                assert render._font(op.size, op.bold).getlength(op.text) <= 470
        assert pages.page_zones(view) == []


def test_groessere_trefferflaechen_oben(tmp_path):
    ui, _cal, _ = _ui(tmp_path, [0.0])
    ui.press(450, 40)                                  # unter dem gezeichneten „Menü“ (endet bei 31)
    assert ui.page == MENU
    ui.press(470, 37)                                  # unter dem gezeichneten „Zurück“
    assert ui.page == MAIN
    ui._open(SETTINGS)
    assert pages.action_at(ui.view(), 380, 2) == "back"
    assert pages.action_at(ui.view(), 300, 2) is None
