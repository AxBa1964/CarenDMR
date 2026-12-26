"""Rauschunterdrückung beim Senden (Qt-frei, Idee 11, 0.2.1.267).

WebRTC-Rauschunterdrückung aus dem Paket ``livekit`` (Apache-2.0) – dasselbe Paket,
das schon die Echo-Unterdrückung des Sprachassistenten liefert (``echo.py``). Probe
06.12. (Sinus + weißes Rauschen, 16 kHz): Rauschen etwa −12 dB, Stimme etwa −1,5 dB.

Der Sendeweg ist gemeinsamer Code (``application/audio_send_service.py``) und bleibt
**unverändert**. DigiFunk hängt sich nur an die Mikrofon-Funktion seines eigenen
Audio-Backends (``stream_input_blocks_until``, nur diese eine Instanz) und reicht die
Blöcke gefiltert weiter – vor Pegel, 16→8-kHz-Wandlung und Codec.

- Abschaltbar (Menü → Audio), Vorgabe **aus**, wirkt ab dem nächsten Drücken der PTT.
- Die ersten ``BYPASS_SECONDS`` gehen ungefiltert durch: Der Sendeweg prüft am Anfang,
  ob das Mikrofon überhaupt etwas liefert – das soll die echte Stille des Geräts sehen,
  nicht die Ausgabe des Filters. Der Filter lernt in dieser Zeit schon das Rauschen.
- Fehlt ``livekit`` oder scheitert der Filter, wird ungefiltert gesendet.
"""
from __future__ import annotations

import logging
from typing import Any, Callable

_log = logging.getLogger("carendmr.digifunk")

RATE = 16_000
FRAME = 160                     # 10 ms – Rahmen der WebRTC-Audioverarbeitung
BYPASS_SECONDS = 0.1


def available() -> bool:
    try:
        from livekit import rtc  # noqa: F401
    except Exception:
        return False
    return True


class NoiseSuppressor:
    """16-kHz-Float-Blöcke → gefilterte Blöcke (Reste < 10 ms kommen mit dem nächsten Block)."""

    def __init__(self, processor: Any | None = None,
                 frame_factory: Callable[[bytes], Any] | None = None, *, high_pass: bool = True) -> None:
        if processor is None:
            from livekit import rtc

            # ``high_pass=False`` (Portable 0.2.1.441): ohne eingebauten Tiefenschnitt.
            processor = rtc.AudioProcessingModule(noise_suppression=True, high_pass_filter=high_pass)
            frame_factory = lambda data: rtc.AudioFrame(data, RATE, 1, FRAME)  # noqa: E731
        self._apm = processor
        self._frame = frame_factory
        self._pending = None

    def process(self, block):
        import numpy as np

        data = np.asarray(block, dtype="float32").reshape(-1)
        if self._pending is not None and self._pending.size:
            data = np.concatenate([self._pending, data])
        usable = data.size - data.size % FRAME
        self._pending = data[usable:].copy()
        out = []
        for start in range(0, usable, FRAME):
            pcm = (np.clip(data[start:start + FRAME], -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
            frame = self._frame(pcm)
            self._apm.process_stream(frame)
            out.append(np.frombuffer(bytes(frame.data), dtype="<i2").astype("float32") / 32768.0)
        return np.concatenate(out) if out else np.zeros(0, dtype="float32")

    def drop_pending(self) -> None:
        self._pending = None


class TxNoiseFilter:
    """Hängt sich an das Mikrofon des Sendewegs; ``enabled`` wird bei jeder PTT gefragt."""

    def __init__(self, enabled: Callable[[], bool],
                 factory: Callable[[], NoiseSuppressor] | None = None, *,
                 gain: Callable[[], float] | None = None, max_load: float | None = None,
                 clock: Callable[[], float] | None = None) -> None:
        """``gain`` (Portable 0.2.1.441): Mikrofon-Verstärkung, die der Sendeweg NACH dem Filter
        anwendet – der Filter rechnet dann mit dem verstärkten Signal und teilt danach wieder.
        ``max_load``: braucht der Filter im Mittel mehr als diesen Anteil der Blockdauer, geht der
        Rest des Durchgangs ungefiltert. Beide ``None`` = Verhalten wie bisher (DigiFunk)."""
        import time

        self._enabled = enabled
        self._factory = factory or NoiseSuppressor
        self._gain = gain
        self._max_load = max_load
        self._clock = clock or time.perf_counter
        self.overloaded = False
        self.active = False                 # filtert gerade (für Anzeige/Tests)
        self.last_error = ""

    def install(self, audio_send_service) -> bool:
        backend = getattr(audio_send_service, "backend", None)
        original = getattr(backend, "stream_input_blocks_until", None)
        if backend is None or original is None:
            return False
        if getattr(backend, "_digifunk_tx_noise", None) is self:
            return True

        def stream(*args, block_callback, **kwargs):
            return original(*args, block_callback=self.wrap(block_callback, kwargs.get("sample_rate", RATE)),
                            **kwargs)

        backend.stream_input_blocks_until = stream
        backend._digifunk_tx_noise = self
        return True

    def wrap(self, block_callback: Callable[[Any], None], sample_rate: int = RATE):
        """Gefilterter Ersatz für ``block_callback`` – oder das Original (aus / nicht möglich)."""
        self.active = False
        try:
            wanted = bool(self._enabled())
        except Exception:
            wanted = False
        if not wanted or int(sample_rate or 0) != RATE:
            return block_callback
        try:
            suppressor = self._factory()
        except Exception as error:
            self.last_error = str(error)
            _log.warning("Rauschunterdrückung nicht verfügbar: %s", error)
            return block_callback
        self.active = True
        bypass = [int(RATE * BYPASS_SECONDS)]
        state = {"off": False, "busy": 0.0, "audio": 0.0}

        def filtered(block) -> None:
            import numpy as np

            mono = np.asarray(block, dtype="float32")
            if mono.ndim > 1:
                mono = mono[:, 0]
            mono = mono.reshape(-1)
            if bypass[0] > 0:
                bypass[0] -= mono.size
                try:
                    suppressor.process(mono)        # lernt das Rauschen, Ausgabe verworfen
                    if bypass[0] <= 0:
                        suppressor.drop_pending()   # schon ungefiltert gesendet
                except Exception:
                    pass
                block_callback(mono)
                return
            if state["off"]:
                block_callback(mono)
                return
            factor = 1.0
            if self._gain is not None:
                try:
                    factor = max(1.0, float(self._gain()))
                except Exception:
                    factor = 1.0
            started = self._clock()
            try:
                out = suppressor.process(mono * factor) if factor != 1.0 else suppressor.process(mono)
            except Exception as error:              # nie den Sendeweg abbrechen
                self.last_error = str(error)
                block_callback(mono)
                return
            if self._max_load is not None and mono.size:
                state["busy"] += self._clock() - started
                state["audio"] += mono.size / float(RATE)
                if state["audio"] >= 0.5 and state["busy"] > self._max_load * state["audio"]:
                    state["off"] = True
                    self.overloaded = True
                    self.active = False
                    _log.warning("Rauschfilter zu langsam (%.0f %% der Zeit) – Rest ungefiltert",
                                 100.0 * state["busy"] / state["audio"])
            if factor != 1.0:
                out = out / factor
            if out.size:
                block_callback(out)

        return filtered
