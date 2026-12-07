"""Wiedergabe auf dem gewählten Gerät für Konsolen-Empfänger (YSF, FM).

DMR spielt über ``AudioSendService.create_pcm_output`` auf dem Gerät aus
``config/audio.local.json`` mit dessen eigener Abtastrate. Die Konsolen für YSF
und FM öffneten dagegen das Standardgerät mit 8 bzw. 48 kHz – am Pi (ALSA,
USB-Karte) scheitert das mit „Standard-Wiedergabegerät konnte nicht geöffnet
werden“ (Fehler 07.12.2026). Hier dieselbe Auswahl wie bei DMR, ohne Funkkern.
"""
from __future__ import annotations

import logging
from pathlib import Path

from .backend import SoundDeviceBackend
from .devices import AudioDirection
from .manager import AudioManager
from .pcm_output import BufferedPcmOutput

_log = logging.getLogger("carendmr.audio")


def selected_output_device(project_root: Path, *, backend=None) -> tuple[int | None, int | None]:
    """(Geräteindex, eigene Abtastrate) des gewählten Ausgabegeräts oder (None, None)."""
    try:
        manager = AudioManager(backend or SoundDeviceBackend(),
                               Path(project_root) / "config" / "audio.local.json")
        manager.scan()
        device = manager.resolve(AudioDirection.OUTPUT).device
    except Exception as error:   # keine Auswahl → Standardgerät wie bisher
        _log.info("Kein gewähltes Ausgabegerät, nehme das Standardgerät: %s", error)
        return None, None
    if device is None:
        return None, None
    rate = int(round(float(getattr(device, "default_sample_rate", 0) or 0)))
    return int(device.index), (rate if rate > 0 else None)


def create_selected_pcm_output(project_root: Path, *, sample_rate: int, backend=None,
                               output_cls=BufferedPcmOutput, **kwargs):
    """Ausgabe mit ``sample_rate`` Eingang, abgespielt auf dem gewählten Gerät in dessen Rate."""
    index, rate = selected_output_device(project_root, backend=backend)
    return output_cls(sample_rate=sample_rate, output_device_index=index,
                      output_sample_rate=rate, **kwargs)
