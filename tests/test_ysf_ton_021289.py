"""0.2.1.289: YSF/FM-Konsole spielt auf dem gewählten Gerät; DG-IDs per ``YSFO``."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from carendmr.audio.devices import AudioDevice
from carendmr.audio.selected_output import create_selected_pcm_output, selected_output_device
from carendmr.ysf import protocol as p
from carendmr.ysf.client import YsfReflectorClient
from carendmr.ysf.config import YsfConfig, YsfConfigError, load_ysf_config

ROOT = Path(__file__).resolve().parents[1]


class FakeBackend:
    def __init__(self, devices) -> None:
        self._devices = list(devices)

    def query_devices(self):
        return list(self._devices)


def _device(index: int, name: str, rate: float, *, default: bool = False) -> AudioDevice:
    return AudioDevice(index=index, name=name, host_api="ALSA", max_input_channels=0,
                       max_output_channels=2, default_sample_rate=rate, is_default_output=default)


def test_ohne_auswahl_das_standardgeraet_mit_eigener_rate(tmp_path: Path) -> None:
    backend = FakeBackend([_device(0, "HDMI", 44100.0), _device(3, "Unitek", 48000.0, default=True)])
    assert selected_output_device(tmp_path, backend=backend) == (3, 48000)
    output = create_selected_pcm_output(tmp_path, sample_rate=8000, backend=backend)
    assert output.sample_rate == 8000
    assert output._output_device_index == 3 and output._output_sample_rate == 48000


def test_ohne_geraete_wie_bisher_standardgeraet(tmp_path: Path) -> None:
    assert selected_output_device(tmp_path, backend=FakeBackend([])) == (None, None)
    output = create_selected_pcm_output(tmp_path, sample_rate=8000, backend=FakeBackend([]))
    assert output._output_device_index is None and output._output_sample_rate == 8000


def test_konsolen_nutzen_das_gewaehlte_geraet() -> None:
    for name in ("carendmr/ysf/listen.py", "carendmr/svxreflector/listen.py"):
        source = (ROOT / name).read_text(encoding="utf-8")
        assert "create_selected_pcm_output(project_root" in source
        assert "BufferedPcmOutput(sample_rate=" not in source


def test_optionen_paket_wie_ysfgateway() -> None:
    packet = p.build_options("dk7ee", "63;37")
    assert len(packet) == p.OPTIONS_PACKET_LENGTH == 50
    assert packet == b"YSFODK7EE     " + b"63;37".ljust(36, b" ")
    with pytest.raises(ValueError):
        p.build_options("DK7EE", "1" * 37)


def test_optionen_aus_der_konfiguration(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    path = tmp_path / "config" / "ysf.local.json"
    path.write_text(json.dumps({"callsign": "dk7ee", "host": "85.215.138.68", "options": " 63 "}),
                    encoding="utf-8")
    assert load_ysf_config(tmp_path).options == "63"
    with pytest.raises(YsfConfigError, match="Optionen"):
        YsfConfig(callsign="DK7EE", host="x", options="9" * 40).validate()
    example = json.loads((ROOT / "config" / "ysf.example.json").read_text(encoding="utf-8"))
    assert example["options"] == ""


def test_client_sendet_optionen_nach_jeder_abfrage() -> None:
    from tests.test_ysf_021270 import FakeReflector

    reflector = FakeReflector()
    reflector.start()
    client = YsfReflectorClient(YsfConfig(callsign="DK7EE", host="127.0.0.1", port=reflector.port,
                                          timeout_seconds=3.0, options="63"), lambda event: None)
    try:
        client.connect()
        time.sleep(0.3)
    finally:
        client.close()
        time.sleep(0.2)
        reflector.close()
    assert reflector.received[:3] == [b"YSFPDK7EE     "] * 3
    assert reflector.received[3] == p.build_options("DK7EE", "63")


def test_ohne_optionen_kein_ysfo() -> None:
    from tests.test_ysf_021270 import FakeReflector

    reflector = FakeReflector()
    reflector.start()
    client = YsfReflectorClient(YsfConfig(callsign="DK7EE", host="127.0.0.1", port=reflector.port,
                                          timeout_seconds=3.0), lambda event: None)
    try:
        client.connect()
    finally:
        client.close()
        time.sleep(0.2)
        reflector.close()
    assert not any(r[:4] == b"YSFO" for r in reflector.received)
