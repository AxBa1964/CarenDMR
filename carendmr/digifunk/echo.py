"""Echo-Unterdrückung für den Sprachassistenten von DigiFunk (0.2.1.239, Qt-frei).

Damit „Hey Digi“ auch während eines Empfangs ankommt (Wunsch 06.12.2026, „wie im
Auto“): Der Ton, den DigiFunk gerade abspielt (Empfang, Quittung, Ton), ist bekannt.
Er wird als **Bezug** mitgeschrieben und aus dem Mikrofon herausgerechnet
(WebRTC-Audioverarbeitung AEC3 aus dem Paket ``livekit``, Apache-2.0).

Probe vorab (Testsätze mit nachgebildetem Raumhall, 06.12.): Der Funk verschwindet fast
ganz, beim Gleichzeitig-Sprechen leidet aber auch die eigene Stimme. Darum zusätzlich
**Absenken** (``rx_output.duck``): Bleibt nach der Echo-Unterdrückung Sprache übrig, wird
der Empfang sofort leiser – dann kommt der Befehl sauber an.

``livekit`` ist optional: Fehlt es, hört der Assistent während eines Empfangs nicht zu
(wie bisher); die Sprechtaste geht mit Absenken trotzdem.
"""
from __future__ import annotations

import threading
from collections import deque
from typing import Any, Callable

RATE = 16_000
FRAME = 160                    # 10 ms – Rahmengröße der WebRTC-Audioverarbeitung
MAX_REFERENCE_SECONDS = 1.0    # älterer Bezug wird verworfen (Mikrofon hängt hinterher)


def available() -> bool:
    try:
        from livekit import rtc  # noqa: F401
    except Exception:
        return False
    return True


def to_rate(samples, src_rate: int, dst_rate: int = RATE):
    """Mono-Float/Int → Float in ``dst_rate`` (einfach, für Bezug und Töne)."""
    import numpy as np

    data = np.asarray(samples, dtype="float32").reshape(-1)
    if int(src_rate) == dst_rate or data.size == 0:
        return data
    if int(src_rate) % dst_rate == 0:            # 48000 → 16000: Mittelwert je 3 Werte
        step = int(src_rate) // dst_rate
        usable = data.size - data.size % step
        return data[:usable].reshape(-1, step).mean(axis=1)
    count = max(1, int(round(data.size * dst_rate / float(src_rate))))
    old = np.linspace(0.0, 1.0, data.size, endpoint=False)
    new = np.linspace(0.0, 1.0, count, endpoint=False)
    return np.interp(new, old, data).astype("float32")


class EchoCanceller:
    """Mikrofon minus abgespielter Ton. Thread-sicher: Bezug kommt aus dem Audio-Thread
    der Wiedergabe, Mikrofon aus dem der Aufnahme.

    ``processor``: Objekt mit ``process_reverse_stream(frame)`` und
    ``process_stream(frame)`` (livekit ``AudioProcessingModule``), einspritzbar für Tests;
    ``frame_factory(bytes) → frame`` mit Attribut ``data``.
    """

    def __init__(self, processor: Any | None = None,
                 frame_factory: Callable[[bytes], Any] | None = None) -> None:
        if processor is None:
            from livekit import rtc

            processor = rtc.AudioProcessingModule(echo_cancellation=True, noise_suppression=False,
                                                  high_pass_filter=True)
            frame_factory = lambda data: rtc.AudioFrame(data, RATE, 1, FRAME)  # noqa: E731
        self._apm = processor
        self._frame = frame_factory
        self._reference: deque[float] = deque(maxlen=int(RATE * MAX_REFERENCE_SECONDS))
        self._mic: list[float] = []
        self._lock = threading.Lock()
        self._apm_lock = threading.Lock()

    def push_reference(self, samples, src_rate: int) -> None:
        """Abgespielten Ton melden (Float −1…1 oder PCM16)."""
        import numpy as np

        data = np.asarray(samples)
        if data.dtype.kind in "iu":
            data = data.astype("float32") / 32768.0
        data = to_rate(data, src_rate)
        with self._lock:
            self._reference.extend(data.tolist())

    def reset_reference(self) -> None:
        """Beim Öffnen des Mikrofons: alten Bezug verwerfen (sonst läge er zu weit vorn)."""
        with self._lock:
            self._reference.clear()
        self._mic.clear()

    def _take_reference(self):
        import numpy as np

        with self._lock:
            count = min(FRAME, len(self._reference))
            values = [self._reference.popleft() for _ in range(count)]
        frame = np.zeros(FRAME, dtype="float32")
        frame[:count] = values
        return frame

    def process(self, block):
        """Mikrofon-Block (Float, 16 kHz) → bereinigter Block (Float, gleiche Länge
        bis auf Reste < 10 ms, die mit dem nächsten Block kommen)."""
        import numpy as np

        self._mic.extend(np.asarray(block, dtype="float32").reshape(-1).tolist())
        out = []
        with self._apm_lock:
            while len(self._mic) >= FRAME:
                mic = np.asarray(self._mic[:FRAME], dtype="float32")
                del self._mic[:FRAME]
                ref = self._take_reference()
                reverse = self._frame(_pcm(ref))
                self._apm.process_reverse_stream(reverse)
                frame = self._frame(_pcm(mic))
                self._apm.process_stream(frame)
                out.append(np.frombuffer(bytes(frame.data), dtype="<i2").astype("float32") / 32768.0)
        return np.concatenate(out) if out else np.zeros(0, dtype="float32")


def _pcm(data) -> bytes:
    import numpy as np

    return (np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def create() -> EchoCanceller | None:
    """Echo-Unterdrückung oder None (``livekit`` fehlt / startet nicht)."""
    if not available():
        return None
    try:
        return EchoCanceller()
    except Exception:
        return None
