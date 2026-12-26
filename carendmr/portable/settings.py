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
# 0.2.1.439: Klang = Empfang und Töne; Mikrofon, Rauschfilter und Mikrofontest auf eigener Seite
# (Einstellungen → Mikrofon), „Ansagen“ (was angesagt wird) unter Betrieb.
ROWS = (("vol", "Lautstärke", "step"), ("annvol", "Ansagen laut", "step"),
        ("agc", "AGC (Empfang)", "toggle"), ("bass", "Tiefen", "step"), ("treble", "Höhen", "step"),
        ("rxextra", "Empfang extra", "toggle"),            # 0.2.1.434: 0/+3/+6 dB
        ("tones", "Töne", "toggle"))
# 0.2.1.441 (Axel: Modulation zu hell): Klangregler fürs Senden – derselbe 4-Band-Regler wie am PC
# (``audio/tuner.py``, gespeichert in ``audio_send.local.json`` → ``tx_audio_tuner``).
MIC_ROWS = (("mic", "Mikrofon", "step"), ("txprof", "Klangprofil", "toggle"),
            ("txlow", "Tiefen", "step"), ("txpres", "Präsenz", "step"), ("txhigh", "Höhen", "step"),
            ("noise", "Rauschfilter", "toggle"), ("mictest", "Mikrofontest", "toggle"))
TX_PROFILES = ("Neutral", "Klar", "Warm", "DX")
TX_BANDS = {"txlow": "low_db", "txpres": "presence_db", "txhigh": "high_db"}
TX_STEP_DB, TX_MAX_DB = 2.0, 12.0
MIC_TEST_SECONDS = 3.0           # 0.2.1.426: 3 s sprechen, danach Spitze in % (gut etwa 40–80 %)


class PortableSettings:
    def __init__(self, actions, *, announce=None, tones=None, rx_boost=None, extras=None) -> None:
        self._actions = actions
        self._extras = extras              # audio_levels.SoundExtras (0.2.1.439)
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
        """(Schlüssel, angezeigter Wert, hervorgehoben) je Zeile der Seite Klang."""
        try:
            level = self._actions.volume_level          # Methode der Box-Aktionen
            level, levels = level() if callable(level) else level
            vol_text = f"{level}/{levels}"
        except Exception:
            vol_text = "?"
        agc = bool(getattr(self._actions.operation, "agc_enabled", False))
        tones = getattr(self._tones, "level", "leise")
        boost = self._rx_boost
        extra = (("rxextra", boost.label(), boost.db > 0),) if boost is not None else (("rxextra", "-", False),)
        ex = self._extras
        if ex is not None:
            sound = (("annvol", f"{ex.announce_volume}/10", False),
                     ("bass", ex.tone_label(ex.bass), ex.bass != 0),
                     ("treble", ex.tone_label(ex.treble), ex.treble != 0))
        else:
            sound = (("annvol", "-", False), ("bass", "-", False), ("treble", "-", False))
        return (("vol", vol_text, False), sound[0], ("agc", "Ein" if agc else "Aus", agc), sound[1], sound[2],
                *extra, ("tones", TONE_LABELS.get(tones, tones), tones != "aus"))

    def mic_values(self) -> tuple[tuple[str, str, bool], ...]:
        """Seite Mikrofon (0.2.1.439)."""
        mic = self.mic_db()
        mic_text = "?" if mic is None else f"{mic:+.0f} dB"
        ex = self._extras
        noise = (ex.noise_label(), ex.tx_noise and ex.noise_available is not False) if ex is not None else ("-", False)
        tuner = self.tx_tuner()
        if tuner is None:
            sound = (("txprof", "-", False), ("txlow", "-", False), ("txpres", "-", False), ("txhigh", "-", False))
        else:
            sound = (("txprof", tuner.profile, tuner.profile != "Neutral"),
                     *((key, f"{getattr(tuner, field):+.0f} dB" if getattr(tuner, field) else "0 dB",
                        bool(getattr(tuner, field))) for key, field in TX_BANDS.items()))
        return (("mic", mic_text, False), *sound, ("noise", *noise),
                ("mictest", self.mic_test or "Starten (3 s)", self.mic_test.startswith("Sprechen")))

    def tx_tuner(self):
        try:
            return self._audio().tx_audio_tuner_settings
        except Exception:
            return None

    def announce_value(self) -> tuple[str, str, bool]:
        from .sound import ANNOUNCE_LABELS

        level = getattr(self._announce, "level", "aus")
        return ("announce", ANNOUNCE_LABELS.get(level, level), level != "aus")

    # ----------------------------------------------------------- Ändern
    def change(self, key: str, step: int = 0) -> None:
        if key == "mic":
            self._change_mic(step)
        elif key == "vol":
            self._actions.volume_step(1 if step > 0 else -1)
        elif key == "annvol" and self._extras is not None:
            self._extras.step_announce(step)
        elif key in ("bass", "treble") and self._extras is not None:
            if step:
                self._extras.step_tone(key, step)
            else:
                self._extras.cycle_tone(key)
        elif key == "txprof":
            self._cycle_tx_profile()
        elif key in TX_BANDS:
            self._step_tx_band(TX_BANDS[key], step or 1)
        elif key == "noise" and self._extras is not None:
            if self._extras.noise_available is not False:
                self._extras.toggle_noise()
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

    def _save_tuner(self, settings) -> None:
        audio = self._audio()
        if audio is None:
            return
        try:
            audio.set_tx_audio_tuner_settings(settings)
            audio.set_agc_enabled(bool(getattr(self._actions.operation, "agc_enabled", True)))
            audio.save_settings()
        except Exception as error:
            _log.warning("Klangregler nicht geändert: %s", error)
            return
        _log.info("Mikrofon-Klang: %s (Tiefen %+.0f, Präsenz %+.0f, Höhen %+.0f dB)", settings.profile,
                  settings.low_db, settings.presence_db, settings.high_db)

    def _cycle_tx_profile(self) -> None:
        from carendmr.audio.tuner import preset

        current = self.tx_tuner()
        name = getattr(current, "profile", "Neutral")
        nxt = TX_PROFILES[(TX_PROFILES.index(name) + 1) % len(TX_PROFILES)] if name in TX_PROFILES else "Neutral"
        self._save_tuner(preset(nxt))

    def _step_tx_band(self, field: str, step: int) -> None:
        from dataclasses import replace

        from carendmr.audio.tuner import TxAudioTunerSettings

        current = self.tx_tuner() or TxAudioTunerSettings()
        value = max(-TX_MAX_DB, min(TX_MAX_DB, float(getattr(current, field)) + (TX_STEP_DB if step > 0 else -TX_STEP_DB)))
        self._save_tuner(replace(current, profile="Eigene", **{field: value}).normalized())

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


class MicSettings:
    """Seite Mikrofon: Werte und Änderungen über ``PortableSettings`` (0.2.1.439)."""

    def __init__(self, settings: PortableSettings) -> None:
        self._settings = settings

    def values(self):
        return self._settings.mic_values()

    def change(self, key: str, step: int = 0) -> None:
        self._settings.change(key, step)
