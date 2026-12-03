"""0.2.1.204: Statusanzeige der Box auf einem HDMI-Display (für Sehende)."""
from __future__ import annotations

import dataclasses
from pathlib import Path
from types import SimpleNamespace

import pytest

from carendmr.box.display import render
from carendmr.box.display.framebuffer import Framebuffer, hdmi_connected
from carendmr.box.display.service import StatusDisplay, start_status_display
from carendmr.box.display.status import DisplayStatus, Heard, Speaker, collect_status
from carendmr.box.favorites import BoxChannel
from carendmr.box.keypad.actions import BoxKeypadActions

ROOT = Path(__file__).resolve().parents[1]


class _Op:
    def __init__(self, call=None, recent=()):
        self.talkgroup = 262
        self.timeslot = 2
        self.call_type = "group"
        self.ready = True
        self.transmitting = False
        self.output_volume_percent = 280
        self.receive_muted = False
        self.agc_enabled = True
        self._call = call
        self._recent = recent

    def current_call(self):
        return self._call

    def recent_heard(self, count=5):
        return self._recent[:count]


class _Fav:
    def favorites(self, network):
        return [BoxChannel(262, "Deutschland", 2, "group")]


class _Say:
    def announce(self, text, interrupt=True):
        pass


def _actions(op):
    return BoxKeypadActions(op, _Fav(), _Say(), background=lambda f: f())


def test_status_dmr_mit_sprecher_und_letzten():
    contact = SimpleNamespace(callsign="DL1ABC", display_name="Peter", country="Germany")
    call = SimpleNamespace(source_id=2621234, talkgroup=262, timeslot=2,
                           elapsed_seconds=12.7, contact=contact)
    entry = SimpleNamespace(callsign="", name="", source_id=2629999, talkgroup=91,
                            ended_at="2026-12-03T10:00:00+00:00")
    status = collect_status(_actions(_Op(call, (entry,))), ip_address=lambda: "10.0.0.5")
    assert status.network == "DMR"
    assert status.talkgroup == 262 and status.talkgroup_name == "Deutschland"
    assert status.speaker == Speaker("DL1ABC", "Peter", "Germany", 262, 12)
    assert status.recent[0].callsign == "DMR-ID 2629999"
    assert status.volume_level == 7 and status.volume_levels == 10
    assert status.agc and not status.muted and status.ready
    assert status.ip == "10.0.0.5"


def test_status_name_aus_bm_liste_wenn_kein_favorit():
    op = _Op()
    op.talkgroup = 2623
    status = collect_status(_actions(op), talkgroup_name=lambda tg: "Bayern")
    assert status.talkgroup_name == "Bayern"


def test_status_fm_rufzeichen():
    op = _Op()
    op.talkgroup = 20
    op.current_talker = lambda: "DJ1JAY"
    op.last_talker = "DK7EE"
    actions = _actions(op)
    actions.set_network("fm", op)
    status = collect_status(actions)
    assert status.network == "FM"
    assert status.speaker.callsign == "DJ1JAY"
    assert status.recent == (Heard("DK7EE", talkgroup=20),)


def test_status_wirft_nie():
    class Kaputt(_Op):
        def current_call(self):
            raise RuntimeError("weg")

        def recent_heard(self, count=5):
            raise RuntimeError("weg")
    status = collect_status(_actions(Kaputt()), ip_address=lambda: 1 / 0)
    assert status.speaker is None and status.recent == () and status.ip == ""


def _texts(status):
    return [op.text for op in render.layout(status) if isinstance(op, render.Text)]


def test_layout_zeigt_das_wichtige():
    status = DisplayStatus(talkgroup=262, talkgroup_name="Deutschland", timeslot=2, ready=True,
                           speaker=Speaker("DL1ABC", "Peter", "Germany", 262, 75),
                           volume_level=7, muted=True, clock="14:05")
    texts = _texts(status)
    for expected in ("DMR", "verbunden", "TG 262", "Deutschland", "DL1ABC", "Peter",
                     "Germany · TG 262 · 1:15 min", "7/10", "AGC aus", "STUMM", "14:05"):
        assert expected in texts
    assert "SENDEN" in _texts(dataclasses.replace(status, transmitting=True))
    assert "Ruhe – niemand spricht" in _texts(dataclasses.replace(status, speaker=None))


def test_render_bild_groesse():
    pytest.importorskip("PIL")
    image = render.render_image(DisplayStatus(talkgroup=9990, call_type="private"))
    assert image.size == (1024, 600)


def _fake_fb(tmp_path, bpp, stride=None):
    sysfs = tmp_path / "fb0"
    sysfs.mkdir(parents=True)
    (sysfs / "virtual_size").write_text("4,2\n")
    (sysfs / "bits_per_pixel").write_text(f"{bpp}\n")
    (sysfs / "stride").write_text(f"{stride or 4 * bpp // 8}\n")
    (sysfs / "modes").write_text("U:4x2p-0\n")
    dev = tmp_path / "dev_fb0"
    dev.write_bytes(b"")
    return Framebuffer(dev, sysfs)


def test_framebuffer_rgb565_und_xrgb(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    image = PIL.new("RGB", (4, 2), (255, 0, 0))
    fb16 = _fake_fb(tmp_path / "a", 16)
    data = fb16.encode(image)
    assert len(data) == 16 and data[:2] == b"\x00\xf8"     # Rot = 0xF800, little endian
    fb32 = _fake_fb(tmp_path / "b", 32, stride=20)
    data = fb32.encode(image)
    assert len(data) == 40 and data[:4] == b"\x00\x00\xff\xff"   # B, G, R, X
    fb32.show(image)
    assert fb32.device.read_bytes() == data


def test_hdmi_erkennung(tmp_path):
    port = tmp_path / "card1-HDMI-A-1"
    port.mkdir()
    (port / "status").write_text("disconnected\n")
    assert not hdmi_connected(tmp_path)
    (port / "status").write_text("connected\n")
    assert hdmi_connected(tmp_path)


def test_anzeige_zeichnet_nur_bei_aenderung():
    shown = []
    fb = SimpleNamespace(width=1024, height=600, bits_per_pixel=16, show=shown.append)
    state = {"status": DisplayStatus(talkgroup=262), "t": 0.0, "screen": True}
    display = StatusDisplay(lambda: state["status"], framebuffer_factory=lambda: fb,
                            connected=lambda: state["screen"],
                            render=lambda s, w, h: s, clock=lambda: state["t"])
    assert display.step() and len(shown) == 1
    assert not display.step()                         # unverändert
    state["status"] = DisplayStatus(talkgroup=91)
    assert display.step() and shown[-1].talkgroup == 91
    state["t"] = 11.0
    assert display.step()                             # Auffrischen nach 10 s
    state["screen"] = False
    assert not display.step()                         # kein Bildschirm → nichts


def test_abschaltbar(monkeypatch):
    monkeypatch.setenv("CARENDMR_BOX_DISPLAY", "0")
    stop = start_status_display(ROOT, None)
    stop("x")   # tut nichts


def test_eingebunden_und_paket():
    runner = (ROOT / "carendmr/box/keypad/runner.py").read_text(encoding="utf-8")
    assert "start_status_display(project_root, actions, controller)" in runner
    assert 'stop_display("CarenDMR-Box beendet")' in runner
    assert "pillow" in (ROOT / "requirements-box.txt").read_text(encoding="utf-8")
