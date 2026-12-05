"""Logik der DigiFunk-Ersteinrichtung (Qt-frei, testbar).

Ablauf (Entscheidung 04.12.2026): Sprache → Station mit Verbindungstest →
Sprach-Codec → Audio (USB vor HDMI, Pegel) → fertig mit Autostart-Schalter.
WLAN richtet man über den Pi-Desktop ein; eine Station.

Genutzt werden die Einrichtungsdienste des Desktops
(``bootstrap.build_first_run_services``) – nur benutzt, nicht geändert.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field, replace

from carendmr.digifunk.menu_services import BackgroundJob

MIC_TEST_SECONDS = 15.0
SAMPLE_RATE = 16_000
CHANNELS = 1
STEPS = ("language", "station", "codec", "audio", "done")


def needs_first_run(station, codec, settings) -> bool:
    """Einrichtung zeigen, wenn angefordert, keine Station gespeichert oder Codec fehlt."""
    if getattr(settings, "setup_requested", False):
        return True
    try:
        if station.needs_setup():
            return True
    except Exception:
        return True
    try:
        return not codec.status().ready
    except Exception:
        return True


# ----------------------------------------------------------------- Station
@dataclass(frozen=True)
class StationDraft:
    callsign: str = ""
    dmr_id: str = ""
    password: str = ""
    host: str = ""
    port: int = 62031
    # Unverändert durchgereicht, damit ein vorhandener Standort erhalten bleibt.
    location: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    tested: bool = field(default=False, compare=False)

    @classmethod
    def from_service(cls, station) -> "StationDraft":
        data = station.draft()
        return cls(
            callsign=str(data.get("callsign", "")),
            dmr_id=str(data.get("dmr_id") or ""),
            password=str(data.get("password", "")),
            host=str(data.get("host", "")),
            port=int(data.get("port", 62031)),
            location=str(data.get("location", "")),
            latitude=float(data.get("latitude", 0.0) or 0.0),
            longitude=float(data.get("longitude", 0.0) or 0.0),
        )

    def changed(self, **values) -> "StationDraft":
        """Geänderte Eingabe → Verbindungstest gilt nicht mehr."""
        return replace(self, tested=False, **values)

    def values(self) -> dict:
        """Werte für ``StationSettingsService.build_config``; ValueError mit Klartext."""
        callsign = self.callsign.strip().upper()
        if not callsign:
            raise ValueError("Bitte das Rufzeichen eintragen.")
        dmr = self.dmr_id.strip()
        if not dmr.isdigit():
            raise ValueError("Die DMR-ID darf nur aus Ziffern bestehen.")
        if not self.password:
            raise ValueError("Bitte das Hotspot-Kennwort aus BrandMeister SelfCare eintragen.")
        if not self.host.strip():
            raise ValueError("Bitte einen Server wählen.")
        return {"callsign": callsign, "dmr_id": int(dmr), "password": self.password,
                "host": self.host.strip(), "port": int(self.port), "location": self.location,
                "latitude": self.latitude, "longitude": self.longitude}


def masked(password: str) -> str:
    return "•" * len(password)


# ------------------------------------------------------------------- Audio
def _is_hdmi(label: str) -> bool:
    return "hdmi" in label.casefold()


def recommended_choice(choices) -> str | None:
    """USB-Gerät zuerst, HDMI nie als Vorgabe (kann das Tonformat nicht, Befund 04.12.)."""
    usable = [c for c in choices if not _is_hdmi(c.label) and not _is_hdmi(c.key)]
    usb = [c for c in usable if "usb" in c.label.casefold() or "usb" in c.key.casefold()]
    for group in (usb, usable):
        if group:
            return group[0].key
    return None


def initial_audio_keys(audio_setup) -> tuple[str | None, str | None]:
    """Gespeicherte Auswahl behalten; sonst USB-Empfehlung."""
    inputs, outputs = audio_setup.scan()
    saved_in, saved_out = (None, None)
    if not audio_setup.needs_setup():
        saved_in, saved_out = audio_setup.saved_keys()
    keys_in = {c.key for c in inputs}
    keys_out = {c.key for c in outputs}
    chosen_in = saved_in if saved_in in keys_in else recommended_choice(inputs)
    chosen_out = saved_out if saved_out in keys_out else recommended_choice(outputs)
    return chosen_in, chosen_out


class MicLevelMeter:
    """Mikrofon-Pegel messen, ohne zu senden (Ersteinrichtung, vor dem Funkkern)."""

    def __init__(self, audio_setup, *, run_async=None) -> None:
        self._audio = audio_setup
        self.level = 0.0
        self.peak = 0.0
        self._stop: threading.Event | None = None
        self.job = BackgroundJob(run_async)

    @property
    def running(self) -> bool:
        return self.job.running

    def start(self, input_key: str, seconds: float = MIC_TEST_SECONDS) -> bool:
        from carendmr.audio.devices import AudioDirection, match_device

        manager = self._audio.manager
        device = match_device(manager.list_devices(AudioDirection.INPUT), input_key)
        if device is None:
            raise ValueError("Das gewählte Mikrofon ist nicht mehr vorhanden.")
        stop = threading.Event()
        self._stop = stop
        self.level = self.peak = 0.0

        def level(value: float) -> None:
            self.level = float(value)
            self.peak = max(self.peak, self.level)

        def work() -> None:
            try:
                manager.backend.stream_input_blocks_until(
                    input_index=device.index, stop_event=stop,
                    max_duration_seconds=float(seconds), sample_rate=SAMPLE_RATE,
                    channels=CHANNELS, block_callback=lambda _block: None, level_callback=level)
            finally:
                self.level = 0.0

        return self.job.start("Mikrofon-Test", work)

    def stop(self) -> None:
        if self._stop is not None:
            self._stop.set()
