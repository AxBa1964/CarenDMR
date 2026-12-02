"""Datenmodelle für Audio-Geräte und deren Auswahl."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Iterable

# ALSA-Geräte heißen bei PortAudio z. B. „Google voiceHAT … (hw:1,0)“. Die
# Kartennummer N wechselt am Pi zwischen Neustarts (0.2.1.191) – für den
# Wiederfinden-Vergleich wird sie deshalb weggelassen.
_ALSA_HW_SUFFIX = re.compile(r"\s*\(hw:\d+,\d+\)\s*$", re.IGNORECASE)


def portable_key(key: str) -> str:
    """Geräteschlüssel ohne die wechselnde ALSA-Kartennummer „(hw:N,M)“."""
    return _ALSA_HW_SUFFIX.sub("", str(key or "").strip())


def match_device(devices: Iterable["AudioDevice"], key: str | None) -> "AudioDevice | None":
    """Findet das Gerät zum gespeicherten Schlüssel.

    Erst exakt; sonst ohne „(hw:N,M)“ – aber nur, wenn genau EIN Gerät passt
    (zwei gleiche Karten bleiben so unverwechselt).
    """
    if not key:
        return None
    devices = list(devices)
    for device in devices:
        if device.stable_key == key:
            return device
    wanted = portable_key(key)
    candidates = [d for d in devices if portable_key(d.stable_key) == wanted]
    return candidates[0] if len(candidates) == 1 else None


class AudioDirection(str, Enum):
    INPUT = "input"
    OUTPUT = "output"


@dataclass(frozen=True, slots=True)
class AudioDevice:
    """Ein von PortAudio gemeldetes Audiogerät."""

    index: int
    name: str
    host_api: str
    max_input_channels: int
    max_output_channels: int
    default_sample_rate: float
    is_default_input: bool = False
    is_default_output: bool = False

    @property
    def supports_input(self) -> bool:
        return self.max_input_channels > 0

    @property
    def supports_output(self) -> bool:
        return self.max_output_channels > 0

    def supports(self, direction: AudioDirection) -> bool:
        if direction is AudioDirection.INPUT:
            return self.supports_input
        return self.supports_output

    @property
    def stable_key(self) -> str:
        """Stabilerer Schlüssel als der veränderliche PortAudio-Index."""
        return f"{self.host_api.strip().casefold()}|{self.name.strip().casefold()}"

    def display_name(self, direction: AudioDirection) -> str:
        marker = ""
        if direction is AudioDirection.INPUT and self.is_default_input:
            marker = "Standardgerät: "
        elif direction is AudioDirection.OUTPUT and self.is_default_output:
            marker = "Standardgerät: "
        return f"{marker}{self.name} ({self.host_api})"


@dataclass(frozen=True, slots=True)
class AudioSelection:
    """Persistierte Geräteidentität ohne Abhängigkeit vom Geräteindex."""

    name: str
    host_api: str
    direction: AudioDirection

    @property
    def stable_key(self) -> str:
        return f"{self.host_api.strip().casefold()}|{self.name.strip().casefold()}"

    @classmethod
    def from_device(
        cls,
        device: AudioDevice,
        direction: AudioDirection,
    ) -> "AudioSelection":
        if not device.supports(direction):
            raise ValueError(
                f"Das Gerät unterstützt die Richtung {direction.value} nicht."
            )
        return cls(
            name=device.name,
            host_api=device.host_api,
            direction=direction,
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["direction"] = self.direction.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AudioSelection":
        return cls(
            name=str(data["name"]),
            host_api=str(data["host_api"]),
            direction=AudioDirection(str(data["direction"])),
        )
