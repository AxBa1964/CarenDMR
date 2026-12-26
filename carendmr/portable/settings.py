"""Einstellungsseite des DigiFunkPortable (0.2.1.419, Axel 25.12.2026).

Abgespeckt wie beim DigiFunk: Mikrofon (dB), Lautstärke (Stufe), AGC des Empfangs, Töne
(leise/laut/aus) und Sprachansagen. Die Soundkarte bleibt fest die Sabrent.

Lautstärke und AGC gehen über die Box-Aktionen (``volume_step``, ``toggle_agc``), wirken sofort
und werden gespeichert. Das Mikrofon geht wie beim DigiFunk über „Mikrofon-Lautstärke (dB)“
des Audio-Dienstes (``tx_input_gain_db``, gespeichert in ``audio_send.local.json``) und gilt
ab dem nächsten Senden.
"""
from __future__ import annotations

import logging

_log = logging.getLogger("carendmr.portable")

MIC_STEP_DB = 2.0
MIC_MIN_DB, MIC_MAX_DB = -20.0, 30.0       # wie AudioSendService (bis +30 dB seit 0.2.1.335; Portable ab 0.2.1.426)
TONE_LABELS = {"leise": "Leise", "laut": "Laut", "aus": "Aus"}

# Zeilen der Seite: (Schlüssel, Beschriftung, Art) – „step“ hat − und +, „toggle“ einen Knopf.
ROWS = (("mic", "Mikrofon", "step"), ("vol", "Lautstärke", "step"),
        ("rxextra", "Empfang extra", "toggle"),            # 0.2.1.434: 0/+3/+6 dB
        ("agc", "AGC (Empfang)", "toggle"), ("tones", "Töne", "toggle"),
        ("announce", "Ansagen", "toggle"), ("mictest", "Mikrofontest", "toggle"))
MIC_TEST_SECONDS = 3.0           # 0.2.1.426: 3 s sprechen, danach Spitze in % (gut etwa 40–80 %)


class PortableSettings:
    def __init__(self, actions, *, announce=None, tones=None, rx_boost=None) -> None:
        self._actions = actions
        self._rx_boost = rx_boost          # rx_boost.RxBoost (0.2.1.434)
        self._announce = announce          # AnnounceSetting
        self._tones = tones                # ToneSetting
        self.mic_test = ""                 # Ergebnis bzw. „spricht …“ (0.2.1.426)

    # ----------------------------------------------------------- Werte
    def _audio(self):
        core = getattr(self._actions.operation, "_core", None)
        return getattr(core, "audio_send_service", None)

    def mic_db(self) -> float | None:
        audio = self._audio()
        try:
            return float(audio.tx_input_gain_db)
        except Exception:
            return None

    def values(self) -> tuple[tuple[str, str, bool], ...]:
        """(Schlüssel, angezeigter Wert, hervorgehoben) je Zeile."""
        mic = self.mic_db()
        mic_text = "?" if mic is None else f"{mic:+.0f} dB"
        try:
            level = self._actions.volume_level          # Methode der Box-Aktionen
            level, levels = level() if callable(level) else level
            vol_text = f"{level}/{levels}"
        except Exception:
            vol_text = "?"
        agc = bool(getattr(self._actions.operation, "agc_enabled", False))
        tones = getattr(self._tones, "level", "leise")
        from .sound import ANNOUNCE_LABELS

        level = getattr(self._announce, "level", "aus")
        boost = self._rx_boost
        extra = (("rxextra", boost.label(), boost.db > 0),) if boost is not None else (("rxextra", "-", False),)
        return (("mic", mic_text, False), ("vol", vol_text, False), *extra,
                ("agc", "Ein" if agc else "Aus", agc),
                ("tones", TONE_LABELS.get(tones, tones), tones != "aus"),
                ("announce", ANNOUNCE_LABELS.get(level, level), level != "aus"),
                ("mictest", self.mic_test or "Starten (3 s)", self.mic_test.startswith("Sprechen")))

    # ----------------------------------------------------------- Ändern
    def change(self, key: str, step: int = 0) -> None:
        if key == "mic":
            self._change_mic(step)
        elif key == "vol":
            self._actions.volume_step(1 if step > 0 else -1)
        elif key == "rxextra" and self._rx_boost is not None:
            self._rx_boost.cycle()
        elif key == "agc":
            self._actions.toggle_agc()
        elif key == "tones" and self._tones is not None:
            self._tones.cycle()
        elif key == "mictest":
            self._run_mic_test()
        elif key == "announce" and self._announce is not None:
            cycle = getattr(self._announce, "cycle", None)
            cycle() if callable(cycle) else self._announce.toggle()

    def _change_mic(self, step: int) -> None:
        audio = self._audio()
        current = self.mic_db()
        if audio is None or current is None:
            return
        value = max(MIC_MIN_DB, min(MIC_MAX_DB, current + (MIC_STEP_DB if step > 0 else -MIC_STEP_DB)))
        try:
            audio.set_tx_input_gain_db(value)
            # Der Audio-Dienst speichert auch „agc_enabled“ – vorher mit dem Empfang abgleichen.
            audio.set_agc_enabled(bool(getattr(self._actions.operation, "agc_enabled", True)))
            audio.save_settings()
        except Exception as error:
            _log.warning("Mikrofon nicht geändert: %s", error)
            return
        _log.info("Mikrofon: %+.0f dB", value)

    def _run_mic_test(self) -> None:
        """3 s aufnehmen (es wird nicht gesendet), Spitze mit Mikrofon-Verstärkung in Prozent."""
        operation = getattr(self._actions, "operation", None)
        record = getattr(operation, "record_microphone", None)
        if not callable(record) or getattr(operation, "transmitting", False) or self.mic_test.startswith("Sprechen"):
            return
        import threading

        self.mic_test = "Sprechen ..."
        try:
            samples = record(threading.Event(), MIC_TEST_SECONDS)
            factor = float(getattr(self._audio(), "tx_input_gain_factor", 1.0) or 1.0)
            peak = float(abs(samples).max()) * factor if len(samples) else 0.0
            percent = min(100, int(round(peak * 100)))
            hint = "gut" if 40 <= percent <= 80 else "zu leise" if percent < 40 else "zu laut"
            self.mic_test = f"Spitze {percent} % ({hint})"
        except Exception as error:
            self.mic_test = "nicht möglich"
            _log.warning("Mikrofontest: %s", error)
        _log.info("Mikrofontest: %s", self.mic_test)
