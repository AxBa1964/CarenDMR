"""0.2.1.187: + und − zusammen = AGC an/aus (Ansage, Vibration, gespeichert);
Selbsttest mit der Belegung des Betriebs; Vibration GPIO7; AGC-Speicherfehler behoben."""
from __future__ import annotations

import json
import sys
import types

from carendmr.box.keypad.config import DEFAULT_VIBRATION_GPIO, load_keypad_config
from carendmr.box.keypad.controller import LOUDER, QUIETER, VOLUME_BOTH, KeypadController
from carendmr.box.keypad.gestures import Gesture, GestureRecognizer, KeyConfig


# ------------------------------------------------------------ Gestenerkennung
def _rec():
    seen = []
    rec = GestureRecognizer({LOUDER: KeyConfig(), QUIETER: KeyConfig()},
                            lambda k, g: seen.append((k, g)), combos={VOLUME_BOTH: (LOUDER, QUIETER)})
    return rec, seen


def test_beide_zusammen_ergibt_kombination_ohne_lauter_leiser():
    rec, seen = _rec()
    rec.feed(LOUDER, True, 0.00)
    rec.feed(QUIETER, True, 0.05)
    rec.feed(LOUDER, False, 0.30)
    rec.feed(QUIETER, False, 0.32)
    rec.tick(1.0)
    assert seen == [(VOLUME_BOTH, Gesture.COMBO)]


def test_reihenfolge_egal():
    rec, seen = _rec()
    rec.feed(QUIETER, True, 0.0)
    rec.feed(LOUDER, True, 0.1)
    rec.feed(QUIETER, False, 0.2)
    rec.feed(LOUDER, False, 0.25)
    assert seen == [(VOLUME_BOTH, Gesture.COMBO)]


def test_einzeln_getippt_bleibt_kurz():
    rec, seen = _rec()
    rec.feed(LOUDER, True, 0.0)
    rec.feed(LOUDER, False, 0.1)
    rec.feed(QUIETER, True, 0.2)          # erst nach dem Loslassen gedrückt
    rec.feed(QUIETER, False, 0.3)
    assert seen == [(LOUDER, Gesture.SHORT), (QUIETER, Gesture.SHORT)]


# ------------------------------------------------------------ Aktion
class _Op:
    def __init__(self, agc=True):
        self.agc_enabled = agc
        self.calls = []
        self.receive_muted = False

    def set_agc_enabled(self, value, *, persist=False):
        self.agc_enabled = bool(value)
        self.calls.append((bool(value), persist))


class _Say:
    def __init__(self):
        self.said = []

    def announce(self, text, interrupt=True):
        self.said.append(text)


def _actions(op, vib):
    from carendmr.box.keypad.actions import BoxKeypadActions
    a = BoxKeypadActions(op, favorites=None, announcer=_Say(), vibrate=lambda: vib.append(1),
                         background=lambda f: f())
    a.AGC_PULSE_GAP = 0.0
    return a


def test_toggle_agc_aus_und_wieder_an():
    vib = []
    op = _Op(agc=True)
    a = _actions(op, vib)
    a.toggle_agc()
    assert op.calls == [(False, True)]                  # gespeichert
    assert a._say.said[-1] == "AGC ausgeschaltet."
    assert len(vib) == 2                                 # 2× = aus
    vib.clear()
    a.toggle_agc()
    assert op.calls[-1] == (True, True)
    assert a._say.said[-1] == "AGC eingeschaltet."
    assert len(vib) == 1                                 # 1× = an


def test_controller_ruft_toggle_agc():
    calls = []

    class Fake:
        def __getattr__(self, name):
            return lambda *a, **k: calls.append(name)

    ctrl = KeypadController(Fake())
    ctrl.feed(LOUDER, True, 0.0)
    ctrl.feed(QUIETER, True, 0.05)
    ctrl.feed(LOUDER, False, 0.2)
    ctrl.feed(QUIETER, False, 0.2)
    assert "toggle_agc" in calls and "volume_step" not in calls


# ------------------------------------------------------------ Speichern (Fehler behoben)
class _Audio:
    def __init__(self):
        self.agc = False            # bootstrap schaltet die AGC im Audio-Dienst aus
        self.output_volume_percent = 100
        self.saved = []

    def set_agc_enabled(self, v):
        self.agc = bool(v)

    def set_output_volume_percent(self, p):
        self.output_volume_percent = p
        return p

    def save_settings(self):
        self.saved.append({"agc_enabled": self.agc, "output_volume_percent": self.output_volume_percent})


class _Rx:
    def __init__(self):
        self.agc_enabled = False

    def set_agc_enabled(self, v):
        self.agc_enabled = bool(v)

    def set_output_volume_percent(self, v):
        pass


def _operation():
    from carendmr.box.operation import BoxOperation
    op = BoxOperation.__new__(BoxOperation)
    op._core = types.SimpleNamespace(audio_send_service=_Audio(), receive_service=_Rx())
    return op


def test_agc_bleibt_beim_lautstaerke_speichern_erhalten():
    op = _operation()
    op.set_agc_enabled(True)                 # Start: gespeicherte AGC an
    op.set_output_volume_percent(120)        # Taste lauter speichert
    assert op._core.audio_send_service.saved[-1]["agc_enabled"] is True


def test_agc_persist_speichert_sofort():
    op = _operation()
    op.set_agc_enabled(True, persist=True)
    assert op._core.receive_service.agc_enabled is True
    assert op._core.audio_send_service.saved[-1]["agc_enabled"] is True


# ------------------------------------------------------------ Vorgaben, Selbsttest
def test_vibration_vorgabe_gpio7(tmp_path):
    from pathlib import Path
    assert DEFAULT_VIBRATION_GPIO == 7
    example = json.loads((Path(__file__).resolve().parents[1] / "config" / "keypad.example.json")
                         .read_text(encoding="utf-8"))
    assert example["vibration_gpio"] == 7
    assert load_keypad_config(tmp_path).vibration_gpio == 7


def test_selbsttest_nimmt_eigene_belegung(tmp_path):
    from carendmr.box import selftest
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        json.dumps({"gpio": {"quieter": 12, "louder": 26}, "vibration_gpio": 7}), encoding="utf-8")
    selftest._ROOT = tmp_path
    try:
        keys = selftest.buttons()
        assert keys["− leiser"] == 12 and keys["+ lauter"] == 26
        assert 19 not in keys.values()
        assert selftest.vibration_gpio() == 7
    finally:
        selftest._ROOT = None


def test_selbsttest_bevorzugt_i2s_karte(monkeypatch):
    from carendmr.box import selftest
    devices = [
        {"name": "bcm2835 Headphones", "max_output_channels": 8, "max_input_channels": 0},
        {"name": "USB Audio Device: - (hw:3,0)", "max_output_channels": 2, "max_input_channels": 1},
        {"name": "snd_rpi_googlevoicehat_soundcar: Google voiceHAT (hw:1,0)",
         "max_output_channels": 2, "max_input_channels": 2},
    ]
    monkeypatch.setitem(sys.modules, "sounddevice", types.SimpleNamespace(query_devices=lambda: devices))
    assert selftest.find_device_index(output=True) == 2
    assert selftest.find_device_index(output=False) == 2


def test_vibration_fehler_wird_gemeldet(monkeypatch, caplog):
    from carendmr.box.keypad import runner

    class Boom:
        def __init__(self, *a, **k):
            raise RuntimeError("GPIO busy")

    monkeypatch.setitem(sys.modules, "gpiozero", types.SimpleNamespace(OutputDevice=Boom))
    with caplog.at_level("WARNING"):
        pulse, close = runner._make_vibration(7)
    pulse(); close()
    assert any("GPIO7" in r.getMessage() and "GPIO busy" in r.getMessage() for r in caplog.records)
