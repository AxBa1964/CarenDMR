"""0.2.1.191: Audio-Gerät trotz wechselnder ALSA-Kartennummer (hw:N,0) wiederfinden."""
from __future__ import annotations

from carendmr.audio.devices import (
    AudioDevice, AudioDirection, AudioSelection, match_device, portable_key,
)

HAT = "snd_rpi_googlevoicehat_soundcar: Google voiceHAT SoundCard HiFi voicehat-hifi-0"


def _dev(index, name, host="ALSA", out=2, inp=2):
    return AudioDevice(index=index, name=name, host_api=host, max_input_channels=inp,
                       max_output_channels=out, default_sample_rate=48000.0)


def test_portable_key_entfernt_nur_hw_suffix():
    assert portable_key(f"alsa|{HAT} (hw:1,0)") == f"alsa|{HAT}"
    assert portable_key("mme|Lautsprecher (Realtek)") == "mme|Lautsprecher (Realtek)"


def test_exakter_treffer_bevorzugt():
    a = _dev(0, f"{HAT} (hw:0,0)")
    b = _dev(1, "USB Audio Device: - (hw:1,0)")
    assert match_device([a, b], b.stable_key) is b


def test_kartennummer_gewechselt():
    saved = AudioSelection(name=f"{HAT} (hw:1,0)", host_api="ALSA", direction=AudioDirection.OUTPUT)
    now = _dev(3, f"{HAT} (hw:0,0)")
    other = _dev(4, "USB Audio Device: - (hw:1,0)")
    assert match_device([other, now], saved.stable_key) is now


def test_zwei_gleiche_karten_bleiben_unverwechselt():
    a = _dev(0, "USB Audio Device: - (hw:1,0)")
    b = _dev(1, "USB Audio Device: - (hw:2,0)")
    assert match_device([a, b], "alsa|usb audio device: - (hw:3,0)") is None


def test_manager_findet_gespeichertes_geraet_nach_wechsel():
    from carendmr.audio.manager import AudioManager

    class Store:
        def load(self):
            return {AudioDirection.OUTPUT: AudioSelection(
                name=f"{HAT} (hw:1,0)", host_api="ALSA", direction=AudioDirection.OUTPUT)}

    now = _dev(2, f"{HAT} (hw:0,0)")
    manager = AudioManager.__new__(AudioManager)
    manager.store = Store()
    manager.list_devices = lambda direction: [_dev(0, "default"), now]
    manager.default_device = lambda direction: None
    result = manager.resolve(AudioDirection.OUTPUT)
    assert result.device is now and result.used_fallback is False
