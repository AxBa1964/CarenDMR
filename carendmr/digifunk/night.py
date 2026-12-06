"""Nachtbetrieb von DigiFunk (Qt-frei, Idee 8, 0.2.1.259).

Zwischen Beginn und Ende (z. B. 22:00–07:00, auch über Mitternacht) wird der
Empfang auf die Nacht-Lautstärke begrenzt und auf Wunsch das Display gedimmt.
Morgens kommt die Tag-Lautstärke zurück – aber nur, wenn man nachts nichts
verstellt hat (dann gilt, was man selbst eingestellt hat).

Display: Der Weg über ``/sys/class/backlight/*/brightness`` ist am Pi-Display
**nicht geprüft** (Pi-Test). Ist die Datei nicht beschreibbar, meldet DigiFunk
das einmal und dimmt nicht.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

NIGHT_VOLUMES = (10, 20, 30, 50)
DIM_PERCENT = 20                  # so hell bleibt das Display nachts (Anteil vom Höchstwert)
BACKLIGHT_DIR = Path("/sys/class/backlight")


def in_window(now: time, start: time, end: time) -> bool:
    """Liegt ``now`` zwischen Beginn (einschließlich) und Ende? Über Mitternacht möglich."""
    if start == end:
        return False
    if start < end:
        return start <= now < end
    return now >= start or now < end


class Backlight:
    """Displayhelligkeit über sysfs (erstes Gerät unter ``/sys/class/backlight``)."""

    def __init__(self, base: Path = BACKLIGHT_DIR) -> None:
        self.base = Path(base)

    def device(self) -> Path | None:
        try:
            devices = sorted(p for p in self.base.iterdir() if (p / "brightness").is_file())
        except OSError:
            return None
        return devices[0] if devices else None

    @property
    def available(self) -> bool:
        return self.device() is not None

    def _read(self, name: str) -> int:
        device = self.device()
        if device is None:
            raise OSError("Kein Display mit einstellbarer Helligkeit gefunden.")
        return int((device / name).read_text(encoding="ascii").strip())

    def brightness(self) -> int:
        return self._read("brightness")

    def maximum(self) -> int:
        return self._read("max_brightness")

    def set(self, value: int) -> int:
        device = self.device()
        if device is None:
            raise OSError("Kein Display mit einstellbarer Helligkeit gefunden.")
        value = max(1, min(self.maximum(), int(value)))
        (device / "brightness").write_text(str(value), encoding="ascii")
        return value


@dataclass(frozen=True)
class NightChange:
    night: bool                     # True = Nacht beginnt, False = Nacht endet
    volume: int | None = None       # neue Lautstärke (None = unverändert)
    dim_error: str = ""             # Display ließ sich nicht dimmen/aufhellen


class NightMode:
    """Prüft regelmäßig (``tick``) und schaltet Lautstärke/Display um.

    ``settings`` liefert die aktuellen ``DigiFunkSettings``; ``save`` speichert
    Änderungen (Tag-Lautstärke merken). ``volume``/``set_volume`` greifen auf den Funk zu.
    """

    def __init__(self, settings: Callable[[], object], save: Callable[..., object],
                 volume: Callable[[], int], set_volume: Callable[[int], int],
                 backlight: Backlight | None = None) -> None:
        self._settings = settings
        self._save = save
        self._volume = volume
        self._set_volume = set_volume
        self.backlight = backlight or Backlight()
        self.active: bool | None = None     # None = noch nicht geprüft
        self._day_brightness: int | None = None

    def _window(self) -> tuple[time, time] | None:
        from carendmr.digifunk.rounds import RoundsError, parse_time

        current = self._settings()
        try:
            return parse_time(current.night_start), parse_time(current.night_end)
        except RoundsError:
            return None

    def is_night(self, now: datetime) -> bool:
        current = self._settings()
        window = self._window()
        return bool(current.night_enabled and window and in_window(now.time(), *window))

    def tick(self, now: datetime | None = None) -> NightChange | None:
        """Bei Wechsel Tag ↔ Nacht umschalten; sonst None."""
        night = self.is_night(now or datetime.now())
        if night == self.active:
            return None
        first = self.active is None
        self.active = night
        if first and not night:
            # Start am Tag: nur aufräumen, falls DigiFunk nachts beendet wurde
            return self._leave() if self._settings().night_saved_volume else None
        return self._enter() if night else self._leave()

    def _enter(self) -> NightChange:
        current = self._settings()
        limit = int(current.night_volume)
        volume = None
        try:
            day = int(self._volume())
        except Exception:
            day = None
        if day is not None and day > limit:
            self._save(night_saved_volume=day)       # auch über einen Neustart in der Nacht
            volume = self._set_volume(limit)
        _log.info("Nachtbetrieb beginnt (Lautstärke %s → %s)", day, volume)
        error = self._dim() if current.night_dim else ""
        return NightChange(True, volume, error)

    def _leave(self) -> NightChange:
        current = self._settings()
        saved = int(current.night_saved_volume or 0)
        volume = None
        if saved:
            try:
                untouched = int(self._volume()) == int(current.night_volume)
            except Exception:
                untouched = False
            if untouched:                             # nachts selbst verstellt: so lassen
                volume = self._set_volume(saved)
            self._save(night_saved_volume=0)
        _log.info("Nachtbetrieb endet (Lautstärke → %s)", volume)
        error = self._undim()
        return NightChange(False, volume, error)

    def _dim(self) -> str:
        try:
            self._day_brightness = self.backlight.brightness()
            self.backlight.set(self.backlight.maximum() * DIM_PERCENT // 100)
        except (OSError, ValueError) as error:
            self._day_brightness = None
            _log.warning("Display nicht gedimmt: %s", error)
            return str(error)
        return ""

    def _undim(self) -> str:
        if self._day_brightness is None:
            return ""
        try:
            self.backlight.set(self._day_brightness)
        except (OSError, ValueError) as error:
            _log.warning("Display nicht aufgehellt: %s", error)
            return str(error)
        finally:
            self._day_brightness = None
        return ""

    def stop(self) -> None:
        """Beim Beenden: Display wieder hell (Lautstärke bleibt gespeichert)."""
        self._undim()
