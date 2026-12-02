"""0.2.1.110: Hardware-Selbsttest der Box (Lautsprecher, Mikrofon, Tasten, Vibration)."""
from __future__ import annotations

from pathlib import Path

from carendmr.app import _build_parser
from carendmr.box import selftest


def test_make_tone_shape_and_fade():
    tone = selftest.make_tone(440, 0.1, sample_rate=8000)
    assert len(tone) == 800
    assert abs(tone[0]) < 0.05 and abs(tone[-1]) < 0.05  # weich ein-/ausgeblendet
    assert max(abs(v) for v in tone) <= 0.31


def test_button_map_from_keypad_config(tmp_path):
    # 0.2.1.187: Belegung wie im Betrieb (keypad.local.json bzw. Vorgaben), 12 Tasten.
    selftest._ROOT = tmp_path
    try:
        keys = selftest.buttons()
        assert len(keys) == 12 and len(set(keys.values())) == 12
        assert keys["PTT"] == 4 and keys["− leiser"] == 12
        assert not set(keys.values()) & {18, 19, 20, 21}      # I2S bleibt frei
        assert selftest.vibration_gpio() == 7
        assert selftest.vibration_gpio() not in keys.values()
    finally:
        selftest._ROOT = None


def test_find_device_prefers_usb(monkeypatch):
    fake_devices = [
        {"name": "bcm2835 Headphones", "max_output_channels": 8, "max_input_channels": 0},
        {"name": "USB Audio Device: - (hw:3,0)", "max_output_channels": 2, "max_input_channels": 1},
    ]

    import types, sys
    fake_sd = types.SimpleNamespace(query_devices=lambda: fake_devices)
    monkeypatch.setitem(sys.modules, "sounddevice", fake_sd)
    assert selftest.find_device_index(output=True) == 1
    assert selftest.find_device_index(output=False) == 1
    fake_sd.query_devices = lambda: [fake_devices[0]]
    assert selftest.find_device_index(output=False) is None  # kein USB-Eingang


def test_menu_runs_actions_and_quits(tmp_path):
    called = []
    monkey = {
        "1": lambda say: called.append("speaker"),
        "2": lambda say: called.append("mic"),
        "3": lambda say: called.append("buttons"),
        "4": lambda say: called.append("vib"),
    }
    # Aktionen über das Modul ersetzen
    import carendmr.box.selftest as st
    orig = (st.test_speaker, st.test_microphone, st.test_buttons, st.test_vibration)
    st.test_speaker, st.test_microphone, st.test_buttons, st.test_vibration = (
        monkey["1"], monkey["2"], monkey["3"], monkey["4"])
    try:
        say: list[str] = []
        rc = st.run_selftest(tmp_path, reader=iter(["1", "2", "x", "q"]).__next__, say=say.append)
    finally:
        st.test_speaker, st.test_microphone, st.test_buttons, st.test_vibration = orig
    assert rc == 0
    assert called == ["speaker", "mic"]
    assert any("Unbekannte Auswahl" in s for s in say)


def test_parser_box_selftest():
    assert _build_parser().parse_args(["--box-selftest"]).box_selftest is True


def test_selftest_qt_free():
    text = (Path(__file__).resolve().parents[1] / "carendmr" / "box" / "selftest.py").read_text(encoding="utf-8")
    assert "PySide6" not in text
