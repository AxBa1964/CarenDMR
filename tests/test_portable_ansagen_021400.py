"""0.2.1.400: DigiFunkPortable – Ansagen standardmäßig aus (Menüschalter), Töne bei Verbindung."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from types import SimpleNamespace

from carendmr.portable import pages
from carendmr.portable.config import load_portable_config
from carendmr.portable.hardware import portable_hardware
from carendmr.portable.pages import ANNOUNCE_ACTION, MENU, Text
from carendmr.portable.sound import (
    AnnounceSetting, ConnectionTones, SwitchableVoice, connected_tone, lost_tone,
    start_connection_tones,
)
from carendmr.portable.ui import PortableUi

ROOT = Path(__file__).resolve().parents[1]


def test_ansagen_standardmaessig_aus(tmp_path):
    assert load_portable_config(tmp_path).announcements is False


def test_ansagen_nur_mit_true_ein(tmp_path):
    (tmp_path / "config").mkdir()
    path = tmp_path / "config" / "portable.local.json"
    path.write_text(json.dumps({"announcements": "ja"}), encoding="utf-8")
    assert load_portable_config(tmp_path).announcements is False
    path.write_text(json.dumps({"announcements": True}), encoding="utf-8")
    assert load_portable_config(tmp_path).announcements is True


def test_umschalten_speichert_und_behaelt_andere_eintraege(tmp_path):
    (tmp_path / "config").mkdir()
    path = tmp_path / "config" / "portable.local.json"
    path.write_text(json.dumps({"ptt_gpio": 5, "touch": {"x_min": 100}}), encoding="utf-8")
    setting = AnnounceSetting(tmp_path, False)
    assert setting.toggle() is True
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"ptt_gpio": 5, "touch": {"x_min": 100}, "announcements": True,
                    "announce_level": "alles"}                      # Stufe seit 0.2.1.425
    assert load_portable_config(tmp_path).announcements is True
    setting.toggle()
    assert load_portable_config(tmp_path).announcements is False


def test_umschalten_legt_datei_an(tmp_path):
    AnnounceSetting(tmp_path).set(True)
    assert json.loads((tmp_path / "config" / "portable.local.json").read_text("utf-8")) == {
        "announcements": True, "announce_level": "alles"}


def test_stimme_schweigt_und_laedt_nichts_wenn_aus(tmp_path):
    setting = AnnounceSetting(tmp_path, False)
    built, spoken = [], []

    def build():
        built.append(1)
        return SimpleNamespace(speak=lambda text, stop: spoken.append(text))

    voice = SwitchableVoice(setting, build)
    voice.speak("Box bereit.", threading.Event())
    assert built == [] and spoken == []
    setting.set(True)
    voice.speak("Hallo", threading.Event())
    voice.speak("Nochmal", threading.Event())
    assert built == [1] and spoken == ["Hallo", "Nochmal"]


def test_ansagen_schalter_auf_der_einstellungsseite(tmp_path):
    """Seit 0.2.1.419 steht „Ansagen“ in den Einstellungen (Menü hat dafür Ausschalten)."""
    from carendmr.portable.settings import PortableSettings

    setting = AnnounceSetting(tmp_path, False)
    actions = SimpleNamespace(operation=SimpleNamespace(talkgroup=None, agc_enabled=False),
                              volume_level=(5, 10))
    ui = PortableUi(actions, lambda *a: None, clock=lambda: 0.0, run=lambda job: job(),
                    announce=setting, settings=PortableSettings(actions, announce=setting))
    from carendmr.portable.operation_settings import OperationSettings

    ops = OperationSettings(tmp_path, actions)
    ops.announce_row = ui._settings                     # 0.2.1.439: „Ansagen“ steht unter Betrieb
    ui._operation_settings = ops
    ui._open(pages.OPERATION)
    box = dict(pages.page_zones(ui.view()))["set:announce"]
    assert dict((k, t) for k, t, _ in ui.view().settings)["announce"] == "Aus"
    ui.press(box.x + box.w / 2, box.y + box.h / 2)
    assert setting.enabled is True and ui.page == pages.OPERATION
    assert dict((k, t) for k, t, _ in ui.view().settings)["announce"] == "Wesentlich"   # 0.2.1.425: Aus → Wesentlich → Alles


def test_menue_passt_auf_den_bildschirm():
    for action, box in pages.page_zones(pages.UiView(MENU)):
        if action == "back":
            continue
        assert box.y >= 0 and box.y + box.h <= 320 and box.h >= 60


class _Op:
    def __init__(self):
        self.wants_connection = True
        self.talkgroup = 91
        self.state = "connecting"

    def connection_state(self):
        return self.state, ""


def test_toene_verbunden_abgerissen_wieder_verbunden():
    op, events = _Op(), []
    tones = ConnectionTones(op, lambda: events.append("ok"), lambda: events.append("weg"))
    tones.tick()
    assert events == []
    op.state = "connected"
    tones.tick()
    tones.tick()
    assert events == ["ok"]
    op.state = "error"
    tones.tick()
    tones.tick()
    assert events == ["ok", "weg"]
    op.state = "connecting"
    tones.tick()
    op.state = "connected"
    tones.tick()
    assert events == ["ok", "weg", "ok"]


def test_tg_wechsel_ohne_ton():
    op, events = _Op(), []
    tones = ConnectionTones(op, lambda: events.append("ok"), lambda: events.append("weg"))
    op.state = "connected"
    tones.tick()
    for state in ("disconnecting", "connecting", "connected"):
        op.state = state
        tones.tick()
    assert events == ["ok"]


def test_gewollt_getrennt_ohne_ton():
    op, events = _Op(), []
    tones = ConnectionTones(op, lambda: events.append("ok"), lambda: events.append("weg"))
    op.state = "connected"
    tones.tick()
    op.wants_connection = False
    op.state = "error"
    tones.tick()
    assert events == ["ok"]


def test_toene_klingen_verschieden():
    hoch, tief = connected_tone(), lost_tone()
    assert hoch.size > 0 and tief.size > 0 and tief.size > hoch.size // 2
    assert float(abs(hoch).max()) <= 1.0 and float(abs(tief).max()) <= 1.0


def test_toene_laufen_ueber_den_mischer():
    played = []
    op = _Op()
    op.state = "connected"
    mixer = SimpleNamespace(play_announcement=lambda samples, rate, stop=None, block=True, gain=1.0:
                            played.append(rate))
    stop = threading.Event()
    thread = start_connection_tones({"operation": op, "mixer": mixer}, interval=0.01, stop=stop)
    for _ in range(200):
        if played:
            break
        stop.wait(0.01)
    stop.set()
    thread.join(1)
    assert played and played[0] == 48000


def test_hardware_bindet_stimme_und_toene_an(tmp_path):
    hw = portable_hardware(tmp_path)
    assert hw.voice is not None and callable(hw.on_started) and hw.tone_gain() == 0.4


def test_box_bleibt_unveraendert():
    """Die Box (carendmr/box) kennt die Portable-Töne nicht."""
    for path in (ROOT / "carendmr" / "box").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "carendmr.portable" not in text and "AnnounceSetting" not in text, path
