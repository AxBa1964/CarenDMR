"""Empfangs-Tonausgabe von DigiFunk: AGC passend zur Lautstärke (Wunsch 06.12.2026).

DigiFunk nutzte bisher die PC-Ausgabe (``audio/pcm_output.py``): Die AGC hob jede
Station auf ~6500 RMS (−14 dBFS), die Lautstärke kam obendrauf. Mit AGC an wurde es
dadurch deutlich lauter als ohne. Hier dieselbe Ausgabe mit zwei Änderungen, nur für
DigiFunk (Desktop und Box bleiben unverändert):

- Die AGC gleicht auf einen **normalen Sprecherpegel** an (``AGC_REFERENCE_RMS``).
  Danach wirkt die Lautstärke wie bei AGC aus: 100 % = dieser Pegel.
- **Weicher Begrenzer** statt hartem Abschneiden (wie die Box, 0.2.1.200).
"""
from __future__ import annotations

import math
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
