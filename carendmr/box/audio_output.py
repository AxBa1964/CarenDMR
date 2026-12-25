"""Ein einziger Audio-Ausgang für die Box (ein Besitzer der Soundkarte).

Warum: Am PC (erprobt, stabil) gibt es genau EINEN Ausgabestrom; mehrere Töne
mischt der Betriebssystem-Mixer. Der Raspberry Pi hat keinen OS-Mixer. Öffnet die
Box – wie früher – für den Empfang einen Dauerstrom UND für jede Ansage einen
zweiten `sd.play()`-Strom, konkurrieren beide über ALSA-`dmix` um die eine
USB-Karte; unter Last verliert mal der eine, mal der andere → verzerrter Empfang
oder stotternde Ansage.

Lösung im Stil der PC-Version: **ein** dauerhaft offener Ausgabestrom, den wir
selbst mischen. Er hat zwei Lanes:

- **RX-Lane**: 8-kHz-PCM des Funkempfangs (wie `BufferedPcmOutput`: Lautstärke,
  AGC, Stummschaltung/Ducking, Pegel-Callback).
- **Ansage-Lane**: Sprachansagen und Töne (volle Lautstärke, kein AGC).

Der Callback summiert beide Lanes (mit Begrenzung) und schreibt sie in den EINEN
ALSA-Strom. Dadurch sieht ALSA nur einen Client – `dmix` wird überflüssig, kein
Gezerre mehr. Beim Senden ist die RX-Lane stumm und die Ansage-Lane leer, also
gibt der Strom Stille aus (kein Schließen/Öffnen der Karte).

Dieser Mischer ist bewusst box-eigen; der produktive `BufferedPcmOutput` des
Hauptprogramms bleibt unverändert.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable

# AGC-Parameter der RX-Lane (nur Box; der PC-BufferedPcmOutput bleibt unverändert).
AGC_TARGET_RMS = 6500.0   # Zielpegel ~ -14 dBFS
AGC_MIN_GAIN = 0.3        # laute Stationen so weit absenken
AGC_MAX_GAIN = 6.0        # leise Stationen so weit anheben
AGC_ATTACK = 0.04         # Anstieg (leiser -> lauter): ruhig
AGC_DECAY = 0.12          # Absenkung (lauter -> leiser): schneller, gegen „Knall"

# 0.2.1.200: Bei AGC an bestimmt die Lautstärke den Zielpegel. Lautstärke-Faktor
# 0,4–4,0 (Stufe 1–10) × AGC_VOLUME_SCALE × AGC_TARGET_RMS ergibt ~900 RMS
# (Stufe 1) bis ~9000 RMS (Stufe 10, knapp unter Übersteuerung). Vorher lag der
# AGC-Pegel schon bei 6500 RMS und wurde danach ×2 (Stufe 5) verstärkt → ab
# Stufe 3 abgeschnitten, jede Stufe klang gleich.
AGC_TOP_RMS = 9000.0
MAX_VOLUME_FACTOR = 4.0
AGC_VOLUME_SCALE = AGC_TOP_RMS / (AGC_TARGET_RMS * MAX_VOLUME_FACTOR)

# Weicher Begrenzer statt hartem Abschneiden (AGC an und aus): bis zur Knie-
# schwelle unverändert, darüber sanft gegen Vollaussteuerung.
LIMITER_KNEE = 0.6 * 32767.0
LIMITER_CEILING = 0.98 * 32767.0

# Ansagen/Töne bei eingeschaltetem AGC auf ein gleichmäßiges, kräftiges Niveau
# heben (Spitzenwert-Normalisierung je Ansage), damit sie nicht leiser sind als
# der angeglichene Empfang. Bei AGC aus bleiben Ansagen in natürlicher Lautstärke.
ANN_TARGET_PEAK = 0.9     # Zielspitze (Anteil der Vollaussteuerung)
ANN_MAX_GAIN = 8.0        # Begrenzung, damit sehr leise/Stille nicht überhöht wird


class BoxMixerOutput:
    """Ein Ausgabestrom mit zwei Lanes (Empfang + Ansage), selbst gemischt."""

    def __init__(
        self,
        *,
        device_index: int | None = None,
        output_sample_rate: int | None = None,
        rx_sample_rate: int = 8000,
        rx_buffer_seconds: float = 2.0,
        announce_buffer_seconds: float = 20.0,
        sounddevice_module: Any | None = None,
        rx_muted: Callable[[], bool] | None = None,
        rx_volume: Callable[[], float] | None = None,
        rx_agc_enabled: Callable[[], bool] | None = None,
        rx_level_callback: Callable[[float], None] | None = None,
    ) -> None:
        self._device_index = device_index
        self._out_rate = int(output_sample_rate) if output_sample_rate else 0
        self._rx_rate = int(rx_sample_rate)
        self._rx_buffer_seconds = float(rx_buffer_seconds)
        self._announce_buffer_seconds = float(announce_buffer_seconds)
        self._sd = sounddevice_module
        self._rx_muted = rx_muted or (lambda: False)
        self._rx_volume = rx_volume or (lambda: 1.0)
        self._rx_agc_enabled = rx_agc_enabled or (lambda: False)
        self._rx_level_callback = rx_level_callback
        self._stream: Any | None = None
        self._rx_buf = bytearray()
        self._ann_buf = bytearray()
        self._lock = threading.Lock()
        self._agc_gain = 1.0
        # Diagnose-Zähler (wie BufferedPcmOutput).
        self.underrun_callbacks = 0
        self.rx_dropped_samples = 0
        self.ann_dropped_samples = 0

    # ----------------------------------------------------------- Einrichtung
    def configure_device(self, device_index: int | None, output_sample_rate: int | None) -> None:
        """Übernimmt Gerät und native Rate (z. B. aus ``create_pcm_output``)."""
        self._device_index = device_index
        if output_sample_rate:
            self._out_rate = int(output_sample_rate)

    def attach_receive_service(self, receive_service: Any) -> None:
        """Verbindet die RX-Lane mit Stumm/Lautstärke/AGC/Pegel des Empfangsdienstes."""
        self._rx_muted = lambda: receive_service.audio_output_muted
        self._rx_volume = lambda: receive_service.output_volume_factor
        self._rx_agc_enabled = lambda: receive_service.agc_enabled
        self._rx_level_callback = receive_service._on_output_level

    def rx_output_factory(self) -> Callable[..., "_RxSessionShim"]:
        """Factory für ``ReceiveService.set_output_factory``: schreibt in die RX-Lane.

        Der zurückgegebene Shim öffnet/schließt NICHT die Karte (das macht der
        Mischer dauerhaft), sondern meldet nur Sitzungsbeginn/-ende und reicht die
        PCM-Samples an die RX-Lane weiter.
        """
        def factory(**_kwargs: Any) -> "_RxSessionShim":
            return _RxSessionShim(self)
        return factory

    @property
    def is_open(self) -> bool:
        return self._stream is not None

    @property
    def output_sample_rate(self) -> int:
        return self._out_rate

    def _module(self) -> Any:
        if self._sd is None:
            import sounddevice as sd
            self._sd = sd
        return self._sd

    def start(self) -> None:
        if self._stream is not None:
            return
        sd = self._module()
        if not self._out_rate:
            # Native Rate des Geräts bestimmen (USB-Karten oft nur 48000 Hz).
            try:
                info = sd.query_devices(
                    self._device_index if self._device_index is not None else None, "output"
                )
                self._out_rate = int(round(float(info["default_samplerate"]))) or self._rx_rate
            except Exception:
                self._out_rate = 48000
        blocksize = max(1, int(round(self._out_rate * 0.02)))
        stream = sd.RawOutputStream(
            samplerate=self._out_rate,
            channels=1,
            dtype="int16",
            callback=self._callback,
            blocksize=blocksize,
            device=self._device_index,
        )
        stream.start()
        self._stream = stream

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()
        with self._lock:
            self._rx_buf.clear()
            self._ann_buf.clear()

    # --------------------------------------------------------------- Schreiben
    def _encode(self, samples: Any, src_rate: int, *, normalized: bool) -> bytes:
        """Resampelt auf die Geräterate und gibt little-endian int16-Bytes zurück."""
        import numpy as np

        arr = np.asarray(samples, dtype=np.float32).reshape(-1)
        if arr.size == 0:
            return b""
        if normalized:
            arr = arr * 32767.0
        if self._out_rate and src_rate and src_rate != self._out_rate:
            from math import gcd
            from scipy.signal import resample_poly

            divisor = gcd(int(src_rate), int(self._out_rate))
            arr = resample_poly(arr, self._out_rate // divisor, src_rate // divisor)
        arr = np.clip(np.rint(arr), -32768, 32767).astype("<i2")
        return arr.tobytes()

    def _append(self, buffer: bytearray, data: bytes, bound: int, *, is_rx: bool) -> None:
        if not data:
            return
        with self._lock:
            excess = len(buffer) + len(data) - bound
            if excess > 0:
                drop = min(len(buffer), excess + (excess % 2))
                del buffer[:drop]
                if is_rx:
                    self.rx_dropped_samples += drop // 2
                else:
                    self.ann_dropped_samples += drop // 2
            buffer.extend(data)

    def write_rx(self, samples: Any, src_rate: int | None = None) -> None:
        """Empfangs-PCM (int16) in die RX-Lane schreiben.

        ``src_rate``: Abtastrate der Samples; Vorgabe ``rx_sample_rate`` (DMR 8 kHz).
        Das FM-Funknetz liefert 16 kHz (0.2.1.196).
        """
        data = self._encode(samples, int(src_rate or self._rx_rate), normalized=False)
        bound = int(self._out_rate * self._rx_buffer_seconds * 2) or (len(data) + 2)
        self._append(self._rx_buf, data, bound, is_rx=True)

    def clear_rx(self) -> None:
        with self._lock:
            self._rx_buf.clear()

    def _level_announcement(self, arr: Any) -> Any:
        """Hebt eine Ansage auf ein gleichmäßiges Niveau – nur wenn AGC an ist."""
        import numpy as np

        if arr.size == 0 or not self._rx_agc_enabled():
            return arr
        peak = float(np.max(np.abs(arr)))
        if peak <= 1e-4:
            return arr
        gain = min(ANN_MAX_GAIN, ANN_TARGET_PEAK / peak)
        return arr * gain

    def write_announcement(self, samples: Any, src_rate: int, *, gain: float = 1.0) -> None:
        """Ansage/Ton (float [-1, 1], beliebige Rate) in die Ansage-Lane schreiben.

        ``gain`` wirkt NACH der Angleichung (sonst hebt die AGC einen leiseren Ton wieder an);
        Vorgabe 1,0 = unverändert."""
        import numpy as np

        arr = self._level_announcement(np.asarray(samples, dtype=np.float32).reshape(-1))
        if gain != 1.0:
            arr = arr * float(gain)
        data = self._encode(arr, int(src_rate), normalized=True)
        bound = int(self._out_rate * self._announce_buffer_seconds * 2) or (len(data) + 2)
        self._append(self._ann_buf, data, bound, is_rx=False)

    def stop_announcement(self) -> None:
        with self._lock:
            self._ann_buf.clear()

    def announcement_backlog(self) -> int:
        with self._lock:
            return len(self._ann_buf) // 2

    def play_announcement(self, samples: Any, src_rate: int,
                          stop: threading.Event | None = None, *, block: bool = True,
                          gain: float = 1.0) -> None:
        """Schreibt eine Ansage/einen Ton und wartet (blockierend), bis er abgespielt ist.

        Blockierend, damit der Ansager-Thread die Ansagen – wie bisher mit
        ``sd.wait()`` – nacheinander abarbeitet und das Ducking erst danach endet.
        """
        self.write_announcement(samples, src_rate, gain=gain)
        if not block:
            return
        # Warten, bis die Ansage-Lane leer ist (oder Abbruch gewünscht).
        while self.announcement_backlog() > 0:
            if stop is not None and stop.is_set():
                self.stop_announcement()
                return
            time.sleep(0.02)

    # ---------------------------------------------------------------- Callback
    def _callback(self, outdata: Any, frames: int, _time: object, _status: object) -> None:
        import numpy as np

        need_bytes = frames * 2
        muted = bool(self._rx_muted())
        with self._lock:
            if muted:
                self._rx_buf.clear()
                rx_bytes = b""
            else:
                n = min(need_bytes, len(self._rx_buf))
                rx_bytes = bytes(self._rx_buf[:n])
                del self._rx_buf[:n]
            m = min(need_bytes, len(self._ann_buf))
            ann_bytes = bytes(self._ann_buf[:m])
            del self._ann_buf[:m]

        out = np.zeros(frames, dtype=np.float32)

        rx_short = False
        if not muted:
            if rx_bytes:
                rx = np.frombuffer(rx_bytes, dtype="<i2").astype(np.float32)
                rx = self._process_rx(rx)
                out[: rx.size] += rx
                if rx.size < frames:
                    rx_short = True
            else:
                rx_short = True
                if self._rx_level_callback is not None:
                    self._rx_level_callback(0.0)
        else:
            if self._rx_level_callback is not None:
                self._rx_level_callback(0.0)

        if ann_bytes:
            ann = np.frombuffer(ann_bytes, dtype="<i2").astype(np.float32)
            out[: ann.size] += ann

        np.clip(out, -32768.0, 32767.0, out=out)
        packed = out.astype("<i2").tobytes()
        outdata[:need_bytes] = packed

        # Unterlauf nur zählen, wenn RX aktiv ist und keine Ansage die Lücke füllte.
        if rx_short and not muted and not ann_bytes:
            self.underrun_callbacks += 1

    def _process_rx(self, values: Any) -> Any:
        """AGC + Lautstärke für die RX-Lane (wie der erprobte ``BufferedPcmOutput``)."""
        import numpy as np

        if self._rx_agc_enabled() and values.size:
            rms = float(np.sqrt(np.mean(values * values)))
            if rms < 80.0:
                # Stille/Rauschen nicht hochregeln.
                target = self._agc_gain
            else:
                # Zielpegel ~6500 RMS. Weiter Bereich (0,3–6,0), damit leise Stationen
                # deutlich angehoben und laute abgesenkt werden – ein Lautstärke-Wert
                # passt dann für beide. Laute schneller absenken (kein kurzer Knall).
                target = max(AGC_MIN_GAIN, min(AGC_MAX_GAIN, AGC_TARGET_RMS / rms))
            rate = AGC_DECAY if target < self._agc_gain else AGC_ATTACK
            self._agc_gain += (target - self._agc_gain) * rate
        else:
            self._agc_gain += (1.0 - self._agc_gain) * 0.05
        factor = max(0.0, min(MAX_VOLUME_FACTOR, float(self._rx_volume())))
        if self._rx_agc_enabled():
            # Lautstärke = Zielpegel der AGC (relativ, nicht zusätzlich obendrauf).
            factor *= AGC_VOLUME_SCALE
        gained = soft_limit(values * (self._agc_gain * factor))
        if self._rx_level_callback is not None:
            peak = float(np.max(np.abs(gained))) / 32767.0 * 100.0 if gained.size else 0.0
            self._rx_level_callback(max(0.0, min(100.0, peak)))
        return gained


def soft_limit(values: Any) -> Any:
    """Weicher Begrenzer: unter ``LIMITER_KNEE`` linear, darüber tanh-Kurve bis
    ``LIMITER_CEILING`` – laute Spitzen werden gerundet statt abgeschnitten."""
    import numpy as np

    mag = np.abs(values)
    over = mag > LIMITER_KNEE
    if not np.any(over):
        return values
    span = LIMITER_CEILING - LIMITER_KNEE
    out = values.copy()
    out[over] = np.sign(values[over]) * (
        LIMITER_KNEE + span * np.tanh((mag[over] - LIMITER_KNEE) / span))
    return out


class _RxSessionShim:
    """Von ``listen`` je Empfangssitzung benutzt; schreibt in die RX-Lane.

    Öffnet/schließt NICHT die Karte: der ``BoxMixerOutput`` hält den einen Strom
    dauerhaft offen. ``is_open`` bezieht sich daher auf die Sitzung, nicht auf das
    Gerät – damit meldet ``listen`` einen sauberen Abschluss, obwohl der Strom
    weiterläuft.
    """

    def __init__(self, mixer: BoxMixerOutput) -> None:
        self._mixer = mixer
        self._session_open = False

    def start(self) -> None:
        self._mixer.start()
        self._session_open = True

    def write(self, samples: Any) -> None:
        self._mixer.write_rx(samples)

    def close(self) -> None:
        self._session_open = False
        # Rest-PCM der beendeten Sitzung verwerfen, damit beim nächsten Verbinden
        # kein alter Ton nachklingt.
        self._mixer.clear_rx()

    @property
    def is_open(self) -> bool:
        return self._session_open
