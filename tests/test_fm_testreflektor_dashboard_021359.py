"""0.2.1.359: Dashboard für den eigenen Test-SvxReflector."""
from __future__ import annotations

import importlib.util
import json
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _dash():
    spec = importlib.util.spec_from_file_location(
        "fm_testreflektor_dashboard", ROOT / "tools" / "fm_testreflektor_dashboard.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses braucht das Modul in sys.modules
    spec.loader.exec_module(module)
    return module


def _node(tg=20, talker=False, monitored=()):
    return {"sw": "CarenFM", "swVer": "0.2.1.359", "protoVer": {"majorVer": 2, "minorVer": 0},
            "tg": tg, "monitoredTGs": list(monitored), "isTalker": talker, "restrictedTG": False}


def test_talker_listeners_and_last_heard():
    d = _dash()
    state = d.DashboardState()
    state.update({"nodes": {"DK7EE-TEST": _node()}}, when=100.0)
    state.update({"nodes": {"DK7EE-TEST": _node(), "DK7EE-SENDER": _node(),
                            "DL1ABC": _node(tg=91, monitored=[20]), "DL2XYZ": _node(tg=91)}}, when=101.0)
    state.update({"nodes": {"DK7EE-TEST": _node(), "DK7EE-SENDER": _node(talker=True),
                            "DL1ABC": _node(tg=91, monitored=[20]), "DL2XYZ": _node(tg=91)}}, when=102.0)
    snap = state.snapshot()
    assert snap["talkers"][0]["callsign"] == "DK7EE-SENDER"
    assert snap["talkers"][0]["listeners"] == ["DK7EE-TEST", "DL1ABC"]
    state.update({"nodes": {"DK7EE-TEST": _node(), "DK7EE-SENDER": _node()}}, when=104.5)
    snap = state.snapshot()
    assert snap["talkers"] == []
    heard = snap["heard"][0]
    assert (heard["callsign"], heard["talkgroup"], heard["seconds"], heard["active"]) == ("DK7EE-SENDER", 20, 2.5, False)
    texts = [e["text"] for e in snap["events"]]
    assert "DK7EE-SENDER verbunden (TG 20)" in texts
    assert "DK7EE-SENDER spricht auf TG 20" in texts
    assert "DK7EE-SENDER fertig nach 2,5 s" in texts
    assert "DL1ABC getrennt" in texts


def test_tg_change_and_node_summary():
    d = _dash()
    state = d.DashboardState()
    state.update({"nodes": {"A": _node(tg=20)}}, when=1.0)
    state.update({"nodes": {"A": _node(tg=9990)}}, when=2.0)
    assert state.snapshot()["events"][0]["text"] == "A wechselt TG 20 → 9990"
    summary = d.node_summary("A", _node(monitored=[91]))
    assert summary["software"] == "CarenFM 0.2.1.359" and summary["protocol"] == "2.0"
    assert summary["monitoredTGs"] == [91] and "sw" in summary["info"]


def test_reflector_unreachable_is_reported():
    d = _dash()
    state = d.DashboardState()
    state.update({"nodes": {}}, when=1.0)
    assert state.failed("Connection refused")
    snap = state.snapshot()
    assert not snap["reflector_ok"] and "nicht erreichbar" in snap["events"][0]["text"]


def test_port_guard():
    d = _dash()
    for port in ("8080", "8090", "8095"):
        assert d.main(["--port", port]) == 2


def test_http_page_and_api():
    d = _dash()
    state, hub = d.DashboardState(), d.Broadcaster()
    state.update({"nodes": {"DK7EE-TEST": _node()}}, when=1.0)
    server = ThreadingHTTPServer(("127.0.0.1", 0), d.make_handler(state, hub))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        page = urllib.request.urlopen(base + "/", timeout=5).read().decode("utf-8")
        assert "CarenFM Testreflektor" in page and 'lang="de"' in page and "EventSource" in page
        api = json.loads(urllib.request.urlopen(base + "/api/state", timeout=5).read())
        assert api["nodes"][0]["callsign"] == "DK7EE-TEST"
    finally:
        server.shutdown()
        server.server_close()


def test_setup_script_installs_dashboard():
    text = (ROOT / "packaging" / "fm_testreflektor_einrichten.sh").read_text(encoding="utf-8")
    assert "DASH_PORT=8096" in text and "carendmr-fm-dashboard" in text
    assert "carendmr-fm-dashboard" in (ROOT / "packaging" / "fm_testreflektor_entfernen.sh").read_text(encoding="utf-8")
    assert "8096" in (ROOT / "docs" / "kern" / "FM_TESTREFLEKTOR.md").read_text(encoding="utf-8")
