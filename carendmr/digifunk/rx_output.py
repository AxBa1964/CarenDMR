"""Empfangs-Tonausgabe von DigiFunk: AGC passend zur Lautstärke (Wunsch 06.12.2026).

DigiFunk nutzte bisher die PC-Ausgabe (``audio/pcm_output.py``): Die AGC hob jede
Station auf ~6500 RMS (−14 dBFS), die Lautstärke kam obendrauf. Mit AGC an wurde es
dadurch deutlich lauter als ohne. Hier dieselbe Ausgabe mit zwei Änderungen, nur für
DigiFunk (Desktop und Box bleiben unverändert):

- Die AGC gleicht auf einen **normalen Sprecherpegel** an (``AGC_REFERENCE_RMS``).
  Danach wirkt die Lautstärke wie bei AGC aus: 100 % = dieser Pegel.
- **Weicher Begrenzer** statt hartem Abschneiden (wie die Box, 0.2.1.200).
- **Ansagen** (Quittung des Sprachassistenten, 0.2.1.238): Der Empfang hält die
  Soundkarte während der ganzen Verbindung offen; ein zweiter Wiedergabestrom bekam
  am Pi „Device unavailable“. Darum mischt ``announce`` die Ansage in diesen Ausgang –
  in Geräterate, an AGC und Stummschaltung vorbei.
- **Absenken** (0.2.1.239): ``duck(seconds)`` senkt den Empfang auf ``DUCK_LEVEL``,
  solange man mit dem Sprachassistenten spricht (wie im Auto).
- **Bezug für die Echo-Unterdrückung** (0.2.1.239): Was tatsächlich abgespielt wird,
  geht an ``set_reference_sink`` (siehe ``digifunk/echo.py``).
"""
from __future__ import annotations

import math
import threading
from typing import Callable

from carendmr.audio.pcm_output import BufferedPcmOutput

# Stellschraube: Pegel, auf den die AGC bei Lautstärke 100 % angleicht. Startwert wie
# die Box bei Lautstärke-Faktor 1,0 (9000 RMS bei Faktor 4,0 → 2250 RMS, ca. −23 dBFS).
# Nach Gehör am Pi nachstellen: größer = AGC an lauter.
AGC_REFERENCE_RMS = 2250.0
AGC_MIN_GAIN = 0.3          # laute Stationen so weit absenken
AGC_MAX_GAIN = 6.0          # leise Stationen so weit anheben
AGC_SILENCE_RMS = 80.0      # darunter (Pause) Verstärkung halten
AGC_ATTACK = 0.025          # leiser → lauter: ruhig, kein „Pumpen“
AGC_DECAY = 0.08            # lauter → leiser: schneller, gegen „Knall“

ANNOUNCE_LEVEL = 0.7           # Ansage bei Lautstärke 100 % (Anteil der Vollaussteuerung)
ANNOUNCE_MIN_FACTOR = 0.3      # auch bei kleiner Lautstärke noch hörbar

_active: list["DigiFunkPcmOutput"] = []
_active_lock = threading.Lock()

DUCK_LEVEL = 0.15              # Empfang beim Sprechen mit dem Assistenten (−16 dB)
DUCK_STEP = 0.2                # je Ausgabeblock (20 ms) → weicher Übergang ~0,1 s
_duck_until = 0.0
_duck_factor = 1.0
_reference_sink: Callable | None = None
_block_check: Callable[[], bool] | None = None


def set_block_check(check: Callable[[], bool] | None) -> None:
    """``check()`` True = gesperrte Station sendet → nichts ausgeben (Sperrliste, 0.2.1.257)."""
    global _block_check
    _block_check = check


def blocked_now() -> bool:
    check = _block_check
    if check is None:
        return False
    try:
        return bool(check())
    except Exception:
        return False


def duck(seconds: float) -> None:
    """Empfang für ``seconds`` absenken (verlängert, nie verkürzt)."""
    global _duck_until
    import time

    _duck_until = max(_duck_until, time.monotonic() + float(seconds))


def release_duck() -> None:
    global _duck_until
    _duck_until = 0.0


def ducking() -> bool:
    import time

    return time.monotonic() < _duck_until


def duck_factor() -> float:
    """Aktueller Faktor; nähert sich dem Ziel weich (einmal je Ausgabeblock aufrufen)."""
    global _duck_factor
    target = DUCK_LEVEL if ducking() else 1.0
    if abs(target - _duck_factor) <= DUCK_STEP:
        _duck_factor = target
    else:
        _duck_factor += DUCK_STEP if target > _duck_factor else -DUCK_STEP
    return _duck_factor


def set_reference_sink(sink: Callable | None) -> None:
    """``sink(pcm16_mono_numpy, rate)`` bekommt alles, was abgespielt wird."""
    global _reference_sink
    _reference_sink = sink


def active_output() -> "DigiFunkPcmOutput | None":
    """Der gerade offene Empfangs-Ausgang (oder None ohne Verbindung)."""
    with _active_lock:
        return _active[-1] if _active else None


# ------------------------------------------------- Klangregler (Idee 7, 0.2.1.258)
# Zwei Kuhschwanz-Filter (RBJ-Kochbuch) bei 8 kHz, vor AGC und Lautstärke: Tiefen
# unter ``BASS_HZ``, Höhen über ``TREBLE_HZ``. Höhen anheben hilft der Verständlichkeit
# an kleinen Lautsprechern, Tiefen absenken nimmt Dröhnen weg.
TONE_CHOICES = (0, 3, 6, -6, -3)   # dB, Reihenfolge beim Weiterschalten
TONE_RATE = 8000
BASS_HZ = 300.0
TREBLE_HZ = 2000.0
_tone = (0, 0)                     # (Tiefen, Höhen) in dB


def set_tone(bass_db: int, treble_db: int) -> tuple[int, int]:
    """Klangregler für alle Empfangsausgänge setzen (wirkt sofort)."""
    global _tone
    _tone = (int(bass_db), int(treble_db))
    return _tone


def tone() -> tuple[int, int]:
    return _tone


def shelf_coefficients(kind: str, frequency: float, gain_db: float, rate: int = TONE_RATE):
    """Biquad-Kuhschwanzfilter (``low``/``high``), Steilheit S = 1 → (b, a) normiert."""
    a_gain = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * frequency / rate
    cos_w, alpha = math.cos(w0), math.sin(w0) / 2.0 * math.sqrt(2.0)
    root = 2.0 * math.sqrt(a_gain) * alpha
    ap, am = a_gain + 1.0, a_gain - 1.0
    if kind == "low":
        b = (a_gain * (ap - am * cos_w + root), 2 * a_gain * (am - ap * cos_w), a_gain * (ap - am * cos_w - root))
        a = (ap + am * cos_w + root, -2 * (am + ap * cos_w), ap + am * cos_w - root)
    else:
        b = (a_gain * (ap + am * cos_w + root), -2 * a_gain * (am + ap * cos_w), a_gain * (ap + am * cos_w - root))
        a = (ap - am * cos_w + root, 2 * (am - ap * cos_w), ap - am * cos_w - root)
    return tuple(x / a[0] for x in b), tuple(x / a[0] for x in a)


class ToneFilter:
    """Filtert 8-kHz-PCM blockweise mit Gedächtnis (keine Knackser an Blockgrenzen)."""

    def __init__(self) -> None:
        self._setting: tuple[int, int] | None = None
        self._sos = None
        self._state = None

    def process(self, samples):
        setting = _tone
        if setting == (0, 0):
            self._setting = setting
            return samples
        import numpy as np
        from scipy.signal import sosfilt

        if setting != self._setting:
            rows = []
            for kind, frequency, gain in (("low", BASS_HZ, setting[0]), ("high", TREBLE_HZ, setting[1])):
                if gain:
                    b, a = shelf_coefficients(kind, frequency, gain)
                    rows.append([*b, *a])
            self._sos = np.asarray(rows, dtype="float64")
            self._state = np.zeros((len(rows), 2))
            self._setting = setting
        data = np.asarray(samples, dtype="float64")
        if data.size == 0:
            return samples
        out, self._state = sosfilt(self._sos, data, zi=self._state)
        return tuple(int(v) for v in np.clip(np.rint(out), -32768, 32767))


LIMITER_KNEE = 0.6 * 32767.0
LIMITER_CEILING = 0.98 * 32767.0


def soft_limit_sample(value: float) -> int:
    """Unter dem Knie unverändert, darüber sanft (tanh) gegen Vollaussteuerung."""
    magnitude = abs(value)
    if magnitude <= LIMITER_KNEE:
        return int(round(value))
    span = LIMITER_CEILING - LIMITER_KNEE
    limited = LIMITER_KNEE + span * math.tanh((magnitude - LIMITER_KNEE) / span)
    return int(round(math.copysign(limited, value)))


class DigiFunkPcmOutput(BufferedPcmOutput):
    """``BufferedPcmOutput`` mit DigiFunk-AGC und weichem Begrenzer."""

    reference_rms = AGC_REFERENCE_RMS

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._tone_filter = ToneFilter()     # Klangregler (0.2.1.258)
        self._announcement = bytearray()     # PCM16 mono in Geräterate
        self._announce_lock = threading.Lock()
        user_volume = self._volume
        self._user_volume = user_volume
        self._volume = lambda: user_volume() * duck_factor()   # Absenken (0.2.1.239)

    def start(self) -> None:
        super().start()
        with _active_lock:
            if self not in _active:
                _active.append(self)

    def close(self) -> None:
        with _active_lock:
            if self in _active:
                _active.remove(self)
        with self._announce_lock:
            self._announcement.clear()
        super().close()

    def write(self, samples) -> None:
        if blocked_now():
            return                            # Sperrliste: gesperrte Station bleibt stumm
        tone_filter = getattr(self, "_tone_filter", None)
        if tone_filter is not None:
            samples = tone_filter.process(samples)
        super().write(samples)

    def clear_announcement(self) -> None:
        """Laufende Ansage/Wiedergabe abbrechen (Mitschnitt „Stopp“, 0.2.1.261)."""
        with self._announce_lock:
            self._announcement.clear()

    def announce(self, samples, src_rate: int) -> float:
        """Ansage (Float −1…1) einmischen; Rückgabe: Dauer in Sekunden."""
        import numpy as np
        from math import gcd

        from scipy.signal import resample_poly

        data = np.asarray(samples, dtype="float32").reshape(-1)
        if data.size == 0:
            return 0.0
        rate = int(self._output_sample_rate)
        if int(src_rate) != rate:
            divisor = gcd(int(src_rate), rate)
            data = resample_poly(data, rate // divisor, int(src_rate) // divisor)
        try:
            factor = max(ANNOUNCE_MIN_FACTOR, min(2.0, float(self._user_volume())))
        except Exception:
            factor = 1.0
        pcm = np.clip(data * (ANNOUNCE_LEVEL * factor * 32767.0), -32768, 32767).astype("<i2")
        with self._announce_lock:
            self._announcement.extend(pcm.tobytes())
        return pcm.size / float(rate)

    def _callback(self, outdata, frames, _time, _status) -> None:
        super()._callback(outdata, frames, _time, _status)
        with self._announce_lock:
            take = min(len(self._announcement), frames * 2)
            chunk = bytes(self._announcement[:take])
            del self._announcement[:take]
        sink = _reference_sink
        if not chunk and sink is None:
            return
        import numpy as np

        size = frames * 2 * self._channels
        played = np.frombuffer(bytes(outdata[:size]), dtype="<i2").astype("int32")
        if chunk:
            voice = np.frombuffer(chunk, dtype="<i2").astype("int32")
            if self._channels == 2:
                voice = np.repeat(voice, 2)
            played[:voice.size] += voice
            played = np.clip(played, -32768, 32767)
            outdata[:size] = played.astype("<i2").tobytes()
        if sink is not None:
            mono = played[0::2] if self._channels == 2 else played
            try:
                sink(mono.astype("<i2"), int(self._output_sample_rate))
            except Exception:
                pass                          # Echo-Unterdrückung darf den Empfang nie stören

    @staticmethod
    def _limit_pcm16(value: float) -> int:  # überschreibt das harte Kappen
        return soft_limit_sample(value)

    def _apply_agc(self, values: tuple[int, ...]) -> tuple[int, ...]:
        if not values or not self._agc_enabled():
            self._agc_gain += (1.0 - self._agc_gain) * 0.05
            return values
        rms = math.sqrt(sum(float(v) * float(v) for v in values) / len(values))
        if rms < AGC_SILENCE_RMS:
            target = self._agc_gain
        else:
            target = max(AGC_MIN_GAIN, min(AGC_MAX_GAIN, self.reference_rms / rms))
        rate = AGC_DECAY if target < self._agc_gain else AGC_ATTACK
        self._agc_gain += (target - self._agc_gain) * rate
        # Kein Kappen hier: Lautstärke und weicher Begrenzer folgen im Callback.
        return tuple(int(round(v * self._agc_gain)) for v in values)


def digifunk_output_factory(audio_send_service) -> Callable[..., DigiFunkPcmOutput]:
    """Wie ``AudioSendService.create_pcm_output``, nur mit ``DigiFunkPcmOutput``."""

    def create(**kwargs) -> DigiFunkPcmOutput:
        manager = audio_send_service.manager
        if not manager.devices:
            manager.scan()
        from carendmr.audio.devices import AudioDirection

        output = manager.resolve(AudioDirection.OUTPUT).device
        return DigiFunkPcmOutput(output_device_index=output.index,
                                 output_sample_rate=int(round(output.default_sample_rate)),
                                 **kwargs)

    return create


def install(core) -> bool:
    """Empfang des Funkkerns auf die DigiFunk-Ausgabe umstellen. True bei Erfolg."""
    try:
        core.receive_service.set_output_factory(digifunk_output_factory(core.audio_send_service))
    except Exception:
        return False
    return True
