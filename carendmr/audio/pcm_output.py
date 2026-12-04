"""Bounded callback-driven mono PCM output for live receive audio."""

from __future__ import annotations

import math
import struct
import threading
from typing import Any, Callable, Iterable


class PcmOutputError(RuntimeError):
    """The default output device cannot provide the requested PCM stream."""


class BufferedPcmOutput:
    """Thread-safe 8 kHz signed-16-bit mono output with gain, AGC and limiting."""

    def __init__(
        self,
        *,
        sample_rate: int = 8000,
        maximum_buffer_seconds: float = 2.0,
        sounddevice_module: Any | None = None,
        muted: Callable[[], bool] | None = None,
        volume: Callable[[], float] | None = None,
        agc_enabled: Callable[[], bool] | None = None,
        level_callback: Callable[[float], None] | None = None,
        processed_tap: Callable[[tuple[int, ...]], None] | None = None,
        output_device_index: int | None = None,
        output_sample_rate: int | None = None,
    ) -> None:
        if sample_rate <= 0 or maximum_buffer_seconds <= 0:
            raise ValueError("Audio rate and buffer duration must be positive.")
        self.sample_rate = sample_rate
        self._output_device_index = output_device_index
        self._output_sample_rate = int(output_sample_rate or sample_rate)
        self._maximum_bytes = int(self._output_sample_rate * maximum_buffer_seconds * 2)
        self._sd = sounddevice_module
        self._muted = muted or (lambda: False)
        self._volume = volume or (lambda: 1.0)
        self._agc_enabled = agc_enabled or (lambda: False)
        self._level_callback = level_callback
        self._processed_tap = processed_tap
        self._stream: Any | None = None
        # Ausgabekanäle des Geräts: Mono wird auf 2 Kanäle verdoppelt (0.2.1.218).
        self._channels = 1
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self._agc_gain = 1.0
        self.samples_written = 0
        self.samples_played = 0
        self.underrun_callbacks = 0
        self.dropped_samples = 0

    @property
    def is_open(self) -> bool:
        return self._stream is not None

    def _module(self) -> Any:
        if self._sd is None:
            try:
                import sounddevice as sd
            except ImportError as error:
                raise PcmOutputError(
                    "Die Audio-Bibliothek sounddevice ist nicht verfügbar."
                ) from error
            self._sd = sd
        return self._sd

    def start(self) -> None:
        if self._stream is not None:
            return
        sd = self._module()
        try:
            device = (
                sd.query_devices(self._output_device_index)
                if self._output_device_index is not None
                else sd.query_devices(kind="output")
            )
            if int(device["max_output_channels"]) < 1:
                raise PcmOutputError(
                    "Das gewählte Wiedergabegerät besitzt keinen Ausgabekanal."
                )
            # 0.2.1.218: Auf Stereo-Geräten Mono auf BEIDE Kanäle legen. Mit
            # channels=1 spielt ALSA direkt (hw:…) nur links – ein Verstärker am
            # rechten Kanal bekam nur Übersprechen (DigiFunk, Pi 5, Faktor ~100 leiser).
            self._channels = 2 if int(device["max_output_channels"]) >= 2 else 1
            self._stream = sd.RawOutputStream(
                samplerate=self._output_sample_rate,
                channels=self._channels,
                dtype="int16",
                callback=self._callback,
                blocksize=max(1, int(round(self._output_sample_rate * 0.02))),
                device=self._output_device_index,
            )
            self._stream.start()
        except PcmOutputError:
            self._stream = None
            raise
        except Exception as error:
            self._stream = None
            raise PcmOutputError(
                "Das Standard-Wiedergabegerät konnte nicht geöffnet werden."
            ) from error

    def write(self, samples: Iterable[int]) -> None:
        values = tuple(samples)
        if not values:
            return
        if any(not -32768 <= value <= 32767 for value in values):
            raise ValueError("PCM-Samples müssen signed 16 bit sein.")
        if self._output_sample_rate != self.sample_rate:
            import numpy as np
            from math import gcd
            from scipy.signal import resample_poly
            data = np.asarray(values, dtype=np.float32)
            divisor = gcd(self.sample_rate, self._output_sample_rate)
            data = resample_poly(
                data, self._output_sample_rate // divisor, self.sample_rate // divisor
            )
            data = np.clip(np.rint(data), -32768, 32767).astype(np.int16)
            values = tuple(int(value) for value in data)
        encoded = struct.pack(f"<{len(values)}h", *values)
        with self._lock:
            excess = len(self._buffer) + len(encoded) - self._maximum_bytes
            if excess > 0:
                drop = min(len(self._buffer), excess + (excess % 2))
                del self._buffer[:drop]
                self.dropped_samples += drop // 2
            self._buffer.extend(encoded)
            self.samples_written += len(values)

    @staticmethod
    def _limit_pcm16(value: float) -> int:
        # Valid PCM16 samples pass unchanged. Only real overflow caused by
        # AGC or amplification is clipped to the representable PCM16 range.
        return max(-32768, min(32767, int(round(value))))

    def _apply_agc(self, values: tuple[int, ...]) -> tuple[int, ...]:
        if not values or not self._agc_enabled():
            self._agc_gain += (1.0 - self._agc_gain) * 0.05
            return values
        rms = math.sqrt(sum(float(v) * float(v) for v in values) / len(values))
        if rms < 80.0:
            target_gain = self._agc_gain
        else:
            target_rms = 6500.0
            target_gain = max(0.35, min(4.0, target_rms / rms))
        # Slow attack/release avoids audible pumping between syllables.
        rate = 0.08 if target_gain < self._agc_gain else 0.025
        self._agc_gain += (target_gain - self._agc_gain) * rate
        return tuple(int(round(v * self._agc_gain)) for v in values)

    def _callback(
        self,
        outdata: memoryview,
        frames: int,
        _time: object,
        _status: object,
    ) -> None:
        required = frames * 2
        if self._muted():
            with self._lock:
                self._buffer.clear()
            outdata[:required * self._channels] = bytes(required * self._channels)
            self.samples_played += frames
            if self._level_callback is not None:
                self._level_callback(0.0)
            return
        with self._lock:
            available = min(required, len(self._buffer))
            chunk = bytes(self._buffer[:available])
            del self._buffer[:available]
        if chunk:
            values = struct.unpack(f"<{len(chunk) // 2}h", chunk)
            values = self._apply_agc(values)
            # 0.2.1.70: MD380 RX ist der produktive Referenzdecoder.
            # RX 100 % bedeutet deshalb exakt Faktor 1.0. Es gibt keine feste
            # Decoder-Kompensation mehr. Zulässige PCM16-Samples bleiben bei
            # AGC aus und 100 % unverändert; nur echte Überläufe werden gekappt.
            base_gain = 1.0
            user_factor = max(0.0, min(4.0, float(self._volume())))
            factor = base_gain * user_factor
            processed = tuple(self._limit_pcm16(v * factor) for v in values)
            peak = max(abs(v) for v in processed) / 32767.0 * 100.0 if processed else 0.0
            if self._level_callback is not None:
                self._level_callback(max(0.0, min(100.0, peak)))
            if self._processed_tap is not None:
                self._processed_tap(processed)
            chunk = struct.pack(f"<{len(processed)}h", *processed)
        if available < required:
            chunk = chunk + bytes(required - available)
            self.underrun_callbacks += 1
        if self._channels == 2:
            chunk = self._mono_to_stereo(chunk)
        outdata[:len(chunk)] = chunk
        self.samples_played += frames

    @staticmethod
    def _mono_to_stereo(mono: bytes) -> bytes:
        """Mono-PCM16 → Stereo (jedes Sample links und rechts)."""
        stereo = bytearray(len(mono) * 2)
        low, high = mono[0::2], mono[1::2]
        stereo[0::4] = low
        stereo[1::4] = high
        stereo[2::4] = low
        stereo[3::4] = high
        return bytes(stereo)

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()
        with self._lock:
            self._buffer.clear()

    def __enter__(self) -> "BufferedPcmOutput":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
