"""Hardware-Schicht des Box-Simulators (ohne Qt, testbar).

``SimBridge`` verbindet die Box (läuft in einem eigenen Thread, genau wie auf dem
Pi) mit dem Fenster: Tastendrücke gehen über ``press``/``release`` in den
``KeypadController`` – wie die GPIO-Rückrufe auf dem Pi, die ebenfalls aus einem
anderen Thread kommen. In die Gegenrichtung meldet die Box Ansagen, Vibration,
das Statusbild und das Ausschalten über Rückrufe, die das Fenster setzt.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable

from carendmr.box.hardware import BoxHardware

_log = logging.getLogger("carendmr.box.keypad")

TESTREFLEKTOR_CONFIG = Path("config") / "fm_testreflektor.local.json"
FM_FUNKNETZ_CONFIG = Path("config") / "fm_funknetz.local.json"


def _noop(*_args, **_kwargs) -> None:
    return None


class SimButtonSource:
    """Ersatz für ``GpioButtonSource``: Drücken/Loslassen kommt vom Fenster."""

    def __init__(self, bridge: "SimBridge", feed: Callable[[str, bool, float], None]) -> None:
        self.errors: list[tuple[str, int, str]] = []
        self._bridge = bridge
        self._feed = feed
        bridge._attach_feed(feed)

    def close(self) -> None:
        self._bridge._attach_feed(None)


class _WindowFramebuffer:
    """„HDMI-Bildschirm“ im Fenster: gleiche Größe wie das Box-Display."""

    def __init__(self, show: Callable[[Any], None]) -> None:
        from carendmr.box.display.render import HEIGHT, WIDTH

        self.width, self.height, self.bits_per_pixel = WIDTH, HEIGHT, 32
        self._show = show

    def show(self, image) -> None:
        self._show(image)


class SimBridge:
    """Verbindung Box ↔ Fenster. Alle Rückrufe kommen aus Box-Threads."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._feed: Callable[[str, bool, float], None] | None = None
        self._lock = threading.Lock()
        self._pressed: set[str] = set()
        self.stop_event = threading.Event()
        self.context: dict[str, Any] = {}
        # Vom Fenster gesetzt:
        self.on_log: Callable[[str], None] = _noop
        self.on_announce: Callable[[str], None] = _noop
        self.on_vibrate: Callable[[], None] = _noop
        self.on_image: Callable[[Any], None] = _noop
        self.on_ready: Callable[[], None] = _noop
        self.on_power_off: Callable[[], None] = _noop

    # ------------------------------------------------------------ Tasten
    def _attach_feed(self, feed) -> None:
        with self._lock:
            self._feed = feed
            self._pressed.clear()

    @property
    def ready(self) -> bool:
        return self._feed is not None

    def press(self, key: str) -> None:
        self._send(key, True)

    def release(self, key: str) -> None:
        self._send(key, False)

    def is_pressed(self, key: str) -> bool:
        return key in self._pressed

    def _send(self, key: str, pressed: bool) -> None:
        with self._lock:
            feed = self._feed
            if feed is None:
                return
            if pressed == (key in self._pressed):
                return  # doppelte Meldung (Tastatur-Wiederholung) – wie entprellt
            if pressed:
                self._pressed.add(key)
            else:
                self._pressed.discard(key)
        try:
            feed(key, pressed, self._clock())
        except Exception:
            _log.exception("Tasten-Fehler: %s", key)

    def release_all(self) -> None:
        for key in list(self._pressed):
            self.release(key)

    # ------------------------------------------------------ Hardware-Teile
    def button_source(self, _gpio_map, feed) -> SimButtonSource:
        return SimButtonSource(self, feed)

    def vibration(self, _pin: int):
        return (lambda: self.on_vibrate()), _noop

    def status_display(self, project_root, actions, controller=None):
        from carendmr.box.display.service import start_status_display

        return start_status_display(
            project_root, actions, controller,
            framebuffer_factory=lambda: _WindowFramebuffer(lambda image: self.on_image(image)),
            connected=lambda: True, touch=False)

    def shutdown(self) -> None:
        """Aus-Taste (Kreis lang): im Simulator nur die Box-Software beenden."""
        self.on_log("Simulator: Die Box würde jetzt herunterfahren. Der PC bleibt an.")
        self.stop_event.set()
        try:
            self.on_power_off()
        except Exception:
            pass

    def started(self, context: dict[str, Any]) -> None:
        self.context = dict(context)
        self.on_ready()

    def network_label(self) -> str:
        """Kurzer Zustand für die Titelzeile (Netz, Talkgroup, Senden)."""
        switcher = self.context.get("switcher")
        if switcher is None:
            return "Box startet …"
        try:
            op = switcher.operation
            net = {"dmr": "DMR", "ysf": "YSF", "fm": "FM-Funknetz"}.get(switcher.network,
                                                                        switcher.network)
            tg = getattr(op, "talkgroup", None)
            parts = [net]
            if tg is not None:
                room = getattr(op, "room", None) if switcher.network == "ysf" else None
                parts.append(f"TG {tg}" + (f" Raum {room}" if room else ""))
            if getattr(op, "transmitting", False):
                parts.append("SENDEN")
            elif not getattr(op, "ready", False):
                parts.append("nicht verbunden")
            return " · ".join(parts)
        except Exception:
            return ""


def resolve_fm_config(project_root: Path, fm_config: str | None) -> Path | None:
    """FM-Zugang für ``--box-sim --fm``: eigene Datei, sonst Testreflektor, sonst Funknetz."""
    if fm_config:
        path = Path(fm_config)
        return path if path.is_absolute() else Path(project_root) / path
    for candidate in (TESTREFLEKTOR_CONFIG, FM_FUNKNETZ_CONFIG):
        if (Path(project_root) / candidate).is_file():
            return Path(project_root) / candidate
    return Path(project_root) / TESTREFLEKTOR_CONFIG   # fehlt → klare Ansage beim Wechsel


def build_sim_hardware(project_root: Path, bridge: SimBridge, *,
                       second_network: str | None = None,
                       fm_config_path: Path | None = None,
                       only_fm: bool = False) -> BoxHardware:
    from .voice import LoggingVoice, build_pc_voice

    def voice(tts, player, say):
        return LoggingVoice(build_pc_voice(project_root, tts, player, say),
                            lambda text: bridge.on_announce(text))

    return BoxHardware(
        button_source=bridge.button_source,
        vibration=bridge.vibration,
        voice=voice,
        status_display=bridge.status_display,
        shutdown=bridge.shutdown,
        network_setup=False,
        reboot=False,
        remote_maintenance=False,
        self_update=False,
        second_network=second_network,
        fm_config_path=fm_config_path,
        # Senden nur, wenn der FM-Reflektor im Heimnetz liegt (Prüfung beim Aufbau).
        fm_transmit=fm_config_path is not None,
        # Nur FM: gleich im FM-Netz starten, keine DMR-Station nötig (Prüfer ohne DMR).
        start_in_second_network=only_fm and fm_config_path is not None,
        stop_event=bridge.stop_event,
        on_started=bridge.started,
    )
