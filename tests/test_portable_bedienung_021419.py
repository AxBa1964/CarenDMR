"""0.2.1.419: neue Bedienung DigiFunkPortable (Axel 25.12.2026).

Blättern mit ◀/▶ und OK verbindet, Hauptansicht ohne − + Stumm, Menü mit Einstellungen und
Ausschalten, Töne leise/laut/aus über einen neutralen Einstellpunkt der Box (``tone_gain``).
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from carendmr.box.favorites import BoxChannel
from carendmr.box.hardware import PI_HARDWARE, BoxHardware
from carendmr.box.keypad.runner import _scaled_player
from carendmr.portable import pages, render
from carendmr.portable.config import load_portable_config
from carendmr.portable.pages import ENTRY, HEARD, MAIN, MENU, SETTINGS, SHUTDOWN_ACTION, SOUND
from carendmr.portable.settings import PortableSettings
from carendmr.portable.sound import TONE_GAIN, ToneSetting
from carendmr.portable.ui import BROWSE_SECONDS, PortableUi

ROOT = Path(__file__).resolve().parents[1]


class _Audio:
    def __init__(self):
        self.tx_input_gain_db = 0.0
        self.saved = 0

    def set_tx_input_gain_db(self, value):
        self.tx_input_gain_db = float(value)

    def set_agc_enabled(self, value):
        pass

    def save_settings(self):
        self.saved += 1


class _Actions:
    def __init__(self):
        self.audio = _Audio()
        self.operation = SimpleNamespace(talkgroup=262, agc_enabled=False, recent_heard=lambda n=5: [],
                                         _core=SimpleNamespace(audio_send_service=self.audio))
        self.favs = [BoxChannel(91, "Weltweit"), BoxChannel(262, "Deutschland"), BoxChannel(2623, "Bayern")]
        self._browse_index = -1
        self.calls = []
        self.level = 5

    def _favorites(self):
        return self.favs

    def select_browsed(self):
        self.calls.append(("select", self._browse_index))

    def shutdown(self):
        self.calls.append(("shutdown",))

    @property
    def volume_level(self):
        return self.level, 10

    def volume_step(self, direction):
        self.level += direction

    def toggle_agc(self):
        self.operation.agc_enabled = not self.operation.agc_enabled


def _ui(tmp_path, now):
    actions = _Actions()
    tones = ToneSetting(tmp_path)
    ui = PortableUi(actions, lambda *a: None, clock=lambda: now[0], run=lambda job: job(),
                    settings=PortableSettings(actions, tones=tones))
    return ui, actions, tones


def test_blaettern_endet_nach_8_s_dann_ok_menue(tmp_path):
    now = [0.0]
    ui, actions, _ = _ui(tmp_path, now)
    ui.key("next", True)
    assert ui.view().browse == (2623, "Bayern")
    now[0] = BROWSE_SECONDS + 0.1
    assert ui.view().browse is None
    ui.key("menu", True)
    assert ui.page == MENU and actions.calls == []


def test_band_antippen_verbindet(tmp_path):
    ui, actions, _ = _ui(tmp_path, [0.0])
    zone = render.BROWSE_ZONE
    ui.press(zone.x + 10, zone.y + 10)                  # ohne Blättern: nichts
    assert actions.calls == []
    ui.key("prev", True)
    ui.press(zone.x + 10, zone.y + 10)
    assert actions.calls == [("select", 0)]


def test_hauptansicht_tg_eingeben_und_zuletzt_gehoert(tmp_path):
    ui, _actions, _ = _ui(tmp_path, [0.0])
    zones = dict(render.zones())
    box = zones[render.ENTRY_KEY]
    assert box.x == render.PAD and box.w >= zones[render.HEARD_KEY].w  # unten links
    ui.press(box.x + 5, box.y + 5)
    assert ui.page == ENTRY
    ui._open(MAIN)
    box = zones[render.HEARD_KEY]
    ui.press(box.x + 5, box.y + 5)
    assert ui.page == HEARD


def test_band_beim_blaettern_passt_und_latin1():
    from carendmr.box.display.status import DisplayStatus

    ops = render.layout(DisplayStatus(), browse=(2623, "Bayern"))
    texts = [op.text for op in ops if hasattr(op, "text")]
    assert any(t.startswith("Blättern: TG 2623") for t in texts)
    for text in texts:
        text.encode("latin-1")
    image = render.render_image((DisplayStatus(), pages.UiView(MAIN, browse=(2623, "Bayern"))))
    assert image.size == (480, 320)


def test_ausschalten_erst_beim_zweiten_tippen(tmp_path):
    now = [0.0]
    ui, actions, _ = _ui(tmp_path, now)
    ui._open(MENU)
    box = dict(pages.page_zones(ui.view()))[SHUTDOWN_ACTION]
    ui.press(box.x + 5, box.y + 5)
    assert actions.calls == [] and ui.view().confirm_shutdown
    texts = [op.text for op in pages.page_layout(ui.view()) if hasattr(op, "text")]
    assert "Nochmal = aus" in texts
    ui.press(box.x + 5, box.y + 5)
    assert actions.calls == [("shutdown",)]
    now[0] = 100.0                                      # später erneut: wieder erst bestätigen
    ui.press(box.x + 5, box.y + 5)
    assert actions.calls == [("shutdown",)]


def test_einstellungen_aendern_und_passen(tmp_path):
    ui, actions, tones = _ui(tmp_path, [0.0])
    ui._open(MENU)
    ui.key("fav2", True)                                # 0.2.1.432: F2 im Menü = Klang
    assert ui.page == SOUND
    zones = dict(pages.page_zones(ui.view()))
    for action in ("set:vol:-1", "set:agc", "set:tones"):
        box = zones[action]
        ui.press(box.x + 5, box.y + 5)
    values = {key: text for key, text, _on in ui.view().settings}
    # 0.2.1.439: Mikrofon auf eigener Seite, „Ansagen“ unter Betrieb, dazu Ansagen laut/Tiefen/Höhen
    assert values == {"vol": "4/10", "agc": "Ein", "tones": "Laut", "rxextra": "-",
                      "annvol": "-", "bass": "-", "treble": "-"}
    from carendmr.portable.settings import MicSettings

    mic = MicSettings(ui._settings)
    mic.change("mic", 1)
    mic.change("mic", 1)
    assert dict((k, t) for k, t, _ in mic.values())["mic"] == "+4 dB"
    assert actions.audio.saved == 2 and tones.gain() == 1.0
    data = json.loads((tmp_path / "config" / "portable.local.json").read_text(encoding="utf-8"))
    assert data["tones"] == "laut"
    for op in pages.page_layout(ui.view(), "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")
    ui.key("menu", True)
    assert ui.page == MENU                              # 0.2.1.432: Klang liegt direkt im Menü


def test_toene_vorgabe_leise_und_aus_der_datei(tmp_path):
    assert load_portable_config(tmp_path).tones == "leise" and TONE_GAIN["leise"] == 0.4
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "portable.local.json").write_text('{"tones": "aus"}', encoding="utf-8")
    assert load_portable_config(tmp_path).tones == "aus"
    tones = ToneSetting(tmp_path, "aus")
    assert tones.gain() == 0.0 and tones.cycle() == "leise"


def test_box_toene_unveraendert_ohne_tone_gain():
    assert PI_HARDWARE.tone_gain is None and BoxHardware().tone_gain is None
    played = []
    player = _scaled_player(lambda s, r, stop, factor: played.append(factor), lambda: 0.1)
    player(np.ones(10, dtype="float32"), 48000, None)
    assert played == [0.1]
    _scaled_player(lambda s, r, stop, factor: played.append(1), lambda: 0.0)(np.ones(3), 48000, None)
    assert len(played) == 1                              # „aus“: kein Ton
    runner = (ROOT / "carendmr" / "box" / "keypad" / "runner.py").read_text(encoding="utf-8")
    assert "tone_player = box_player if hw.tone_gain is None" in runner


def test_hardware_reicht_toene_weiter(tmp_path):
    from carendmr.portable.hardware import portable_hardware

    hw = portable_hardware(tmp_path)
    assert hw.tone_gain() == 0.4 and callable(hw.on_started)


def test_ton_faktor_wirkt_nach_der_agc_0_2_1_420():
    """Axel 25.12.: „leise“ blieb laut – die AGC des Mischers hob den Ton wieder an."""
    import struct

    from carendmr.box.audio_output import BoxMixerOutput

    def level(gain):
        mix = BoxMixerOutput(output_sample_rate=8000, rx_agc_enabled=lambda: True)
        mix.write_announcement([0.1, -0.1], src_rate=8000, gain=gain)
        data = bytearray(4)
        mix._callback(memoryview(data), 2, None, None)
        return max(abs(v) for v in struct.unpack("<2h", data))

    full, quiet = level(1.0), level(0.1)
    assert full > 20000 and abs(quiet - full * 0.1) <= 2


def test_kein_ptt_feld_mehr_0_2_1_420():
    from carendmr.box.keypad.controller import PTT

    assert PTT not in dict(render.zones())


def test_lautstaerke_wert_aus_methode_0_2_1_420():
    """Box-Aktionen haben ``volume_level()`` als Methode – vorher stand „?“ da."""
    actions = SimpleNamespace(operation=SimpleNamespace(agc_enabled=True), volume_level=lambda: (7, 10))
    values = {key: text for key, text, _on in PortableSettings(actions).values()}
    assert values["vol"] == "7/10"
