"""0.2.1.342: Hauptansicht bleibt im Bildschirm (Pi 13.12.: rechts abgeschnitten) und Spektrum im Studio-Cockpit."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_digifunk_studio_021337 import qt  # noqa: F401 (Fixture)
from tests.test_digifunk_studio_021341 import more  # noqa: F401 (Fixture)
from tests.test_digifunk_studio_021341 import _activity

WEBAPP = Path(__file__).resolve().parents[1] / "carendmr" / "digifunk" / "webapp"
LONG_STATE = "YSF · verbinde neu mit dem Reflektor DE-Hessen-Funknetz-Langname · AGC · Netz wechseln"
LONG_LINK = "● 12345 ms · Paketverlust 99 % · Verbindung wackelt"


def _window(tmp_path):
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, _radio = make_window(tmp_path)
    window.resize(1024, 600)
    window.show()
    return window


def test_hauptansicht_wird_nie_breiter_als_der_bildschirm(qt, tmp_path):
    window = _window(tmp_path)
    try:
        window.state_label.setText(LONG_STATE)
        window.link_label.setText(LONG_LINK)
        window.mode_label.setText("DE-Hessen-Funknetz-Reflektor-mit-sehr-langem-Namen · C4FM · DN")
        window.call_label.setText("▶ ER1CW  Victor Alexandrovich · Strada Lunga 123 · Chisinau · Moldova   0:01")
        window.station_label.setText("noch nicht gearbeitet · 1441 km O (107°) · " + "x" * 200)
        window.qso_button.setVisible(True)
        qt.processEvents()
        assert window.minimumSizeHint().width() <= 1024 and window.minimumSizeHint().height() <= 600
        assert window.minimumSize().width() <= 1024
        assert (window.width(), window.height()) == (1024, 600)
        # Die Statusleiste selbst passt, Menü-Knopf ganz zu sehen
        top = window.findChild(type(window.centralWidget()), "topbar")
        assert top.minimumSizeHint().width() <= 1004
        right = window.menu_button.mapTo(window, window.menu_button.rect().topRight()).x()
        assert right <= 1024
        assert window.state_label.elided_text().endswith("…")
    finally:
        window.close()


def test_kurzer_status_steht_ganz_da(qt, tmp_path):
    window = _window(tmp_path)
    try:
        window.state_label.setText("DMR · verbunden · AGC")
        window.link_label.setText("● 22 ms")
        qt.processEvents()
        assert window.state_label.elided_text() == "DMR · verbunden · AGC"
        gap = window.link_label.x() - (window.state_label.x() + window.state_label.width())
        assert gap <= 30                                     # Ampel direkt hinter dem Zustand (0.2.1.282)
    finally:
        window.close()


def test_aktivitaet_liefert_spektrum_balken(more):
    run, device = more
    device.board.set_talkgroups([91, 262])
    device.board.on_activity(_activity(91, "CR7CBJ", True, 2))
    device.clock[0] += 12
    _response, data = run("/activity")
    bars = {bar["talkgroup"]: bar for bar in data["bars"]}
    assert list(bars) == [91, 262]
    assert bars[91]["active"] and bars[91]["station"] == "CR7CBJ" and bars[91]["level"] == 1.0
    assert bars[91]["name"] == "World" and not bars[262]["active"]


def test_hinwechseln_ohne_geraet_klar_abgelehnt(more):
    run, _device = more                                      # Brücke ohne visit
    response, _data = run("/activity", {"action": "visit", "talkgroup": 26232})
    assert response.status == 404


@pytest.fixture
def visiting(tmp_path):
    from carendmr.digifunk.web import DigiFunkWebApp
    from tests.test_digifunk_studio_021337 import _web_bridge, call, login
    from tests.test_digifunk_studio_021341 import MoreDevice

    device = MoreDevice(tmp_path)
    visits = []
    app = DigiFunkWebApp(tmp_path, _web_bridge())
    app.auth.set_password("geheim123")
    bridge = device.bridge()
    bridge.more.visit = lambda tg: visits.append(tg) or f"TG {tg}. Zurück: Taste „zurück“."
    app.studio.bridge = bridge
    token, csrf = login(app)
    return (lambda path, body=None: call(app, "/api/v1" + path, body, token=token, csrf=csrf)), visits, device


def test_hinwechseln_mit_pruefung(visiting):
    run, visits, device = visiting
    response, data = run("/activity", {"action": "visit", "talkgroup": 26232})
    assert response.status == 200 and visits == [26232] and data["message"].startswith("TG 26232")
    response, data = run("/activity", {"action": "visit", "talkgroup": "abc"})
    assert response.status == 400
    assert visits == [26232]


def test_echtes_fenster_hinwechseln(qt, tmp_path):
    from tests.test_digifunk_menu_021221 import make_window

    window, _backend, radio = make_window(tmp_path)
    try:
        assert window.studio_more_bridge().visit is not None
        text = window.studio_visit(26232)
        assert "26232" in text
        assert radio.channel is not None and radio.channel.talkgroup == 26232
        assert window.studio_visit(26232) == "Du bist schon auf TG 26232."
    finally:
        window.close()


def test_cockpit_hat_umschalter_und_balken():
    html = (WEBAPP / "index.html").read_text(encoding="utf-8")
    script = (WEBAPP / "studio.js").read_text(encoding="utf-8")
    for needle in ('id="tab-recent"', 'id="tab-spectrum"', 'id="bars"', 'id="spectrum-box"', 'id="bars-live"'):
        assert needle in html
    assert '"digifunk-lower"' in script and 'action: "visit"' in script
    assert ".innerHTML" not in script
