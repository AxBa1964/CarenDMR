"""Hardware-Schicht des DigiFunkPortable für ``run_box_keypad`` (``BoxHardware``)."""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Callable

from carendmr.box.hardware import BoxHardware
from carendmr.box.keypad.controller import PTT

from .config import PortableConfig, load_portable_config
from .sound import AnnounceSetting, make_voice_factory, start_connection_tones

_log = logging.getLogger("carendmr.portable")
STOP_MESSAGE = "DigiFunkPortable beendet"


class _NoButtons:
    def __init__(self, errors):
        self.errors = errors

    def close(self) -> None:
        pass


def make_button_source(config: PortableConfig, gpio_factory=None):
    """Nur die PTT-Taste am GPIO (die Box-Belegung kollidiert mit dem Display).

    Fehlt gpiozero/lgpio, läuft das Gerät trotzdem – PTT dann nur am Bildschirm."""

    def factory(_box_gpio_map: dict[str, int], feed: Callable[[str, bool, float], None]):
        try:
            if gpio_factory is None:
                from carendmr.box.keypad.gpio_source import GpioButtonSource as source
            else:
                source = gpio_factory
            return source({PTT: config.ptt_gpio}, feed)
        except Exception as error:
            _log.warning("PTT-Taste GPIO%s nicht verfügbar: %s", config.ptt_gpio, error)
            return _NoButtons([(PTT, config.ptt_gpio, str(error))])
    return factory


def no_vibration(_gpio_pin: int):
    """Keine Vibration: GPIO7 der Box ist hier die Chip-Select-Leitung des Touch."""
    return (lambda: None), (lambda: None)


def make_status_display(config: PortableConfig, setting: AnnounceSetting | None = None):
    """Anzeige 320 × 480 (hochkant) auf ``config.framebuffer`` plus Touch (gleiche Signatur wie die Box)."""

    def start(project_root: Path, actions, controller=None) -> Callable[[str], None]:
        if os.environ.get("CARENDMR_BOX_DISPLAY", "").strip() == "0":
            return lambda message="": None
        try:
            import PIL  # noqa: F401
        except ImportError:
            _log.info("Anzeige aus: Pillow fehlt (.venv/bin/pip install -r requirements-box.txt)")
            return lambda message="": None

        from carendmr.box.display.framebuffer import Framebuffer
        from carendmr.box.display.service import StatusDisplay
        from carendmr.box.display.status import collect_status
        from carendmr.box.keypad.status_info import box_status
        from carendmr.box.talkgroup_names import TalkgroupNames

        from .render import render_image, render_message
        from .touch import PortableTouchReader

        names = TalkgroupNames(project_root)
        cache = {"ip": "", "ip_at": -1e9, "fav_at": -1e9}

        def ip_address() -> str:
            now = time.monotonic()
            if now - cache["ip_at"] > 60.0:
                cache["ip"] = box_status().ip_address or ""
                cache["ip_at"] = now
            return cache["ip"]

        from .ui import PortableUi, install_save_current

        ui = None
        if controller is not None:
            install_save_current(actions)
            ui = PortableUi(actions, controller.feed, announce=setting)

        def collect():
            now = time.monotonic()
            reload = now - cache["fav_at"] > 10.0
            if reload:
                cache["fav_at"] = now
            status = collect_status(actions, talkgroup_name=names.cached, ip_address=ip_address,
                                    reload_hotlist=reload)
            return (status, ui.view()) if ui is not None else status

        device = config.device
        display = StatusDisplay(
            collect,
            framebuffer_factory=lambda: Framebuffer(device, Path("/sys/class/graphics") / device.name),
            connected=device.exists,
            render=render_image,
        )
        display.start()
        _log.info("Anzeige: %s", device)

        touch = None
        if ui is not None and os.environ.get("CARENDMR_BOX_TOUCH", "").strip() != "0":
            touch = PortableTouchReader(config.touch, target=ui)
            touch.start()

        def stop(message: str = "") -> None:
            if touch is not None:
                touch.close()
            display.close("")
            if message:
                try:
                    Framebuffer(device, Path("/sys/class/graphics") / device.name).show(
                        render_message(STOP_MESSAGE))
                except Exception:
                    pass
        return stop
    return start


def portable_hardware(project_root: Path, config: PortableConfig | None = None) -> BoxHardware:
    config = config or load_portable_config(project_root)
    setting = AnnounceSetting(project_root, config.announcements)
    return BoxHardware(
        button_source=make_button_source(config),
        vibration=no_vibration,
        voice=make_voice_factory(setting),          # Ansagen schaltbar, Vorgabe aus
        status_display=make_status_display(config, setting),
        on_started=start_connection_tones,          # Doppelpiep verbunden, tiefer Ton weg
        remote_maintenance=False,   # keine Fernwartung (Tailscale) im ersten Schritt
        self_update=False,          # Update-Weg der Box (box-stabil) gilt hier nicht
    )


def run_portable(project_root: Path, *, say: Callable[[str], None] = print) -> int:
    from carendmr.box.keypad.runner import run_box_keypad

    return run_box_keypad(project_root, say=say, hardware=portable_hardware(project_root))


def _show_test_screen(config: PortableConfig, say: Callable[[str], None]) -> None:
    """Zeichnet die Bedienoberfläche mit Beispielwerten, damit man Felder gezielt trifft."""
    try:
        from carendmr.box.display.framebuffer import Framebuffer
        from carendmr.box.display.status import DisplayStatus, HotSlot

        from .render import render_image

        status = DisplayStatus(talkgroup=262, talkgroup_name="Touch-Test", ready=True,
                               clock=time.strftime("%H:%M"), volume_level=5,
                               hotlist=tuple(HotSlot(i) for i in range(1, 5)))
        device = config.device
        Framebuffer(device, Path("/sys/class/graphics") / device.name).show(render_image(status))
        say(f"Testbild auf {device} gezeichnet.")
    except Exception as error:
        say(f"Testbild nicht gezeichnet: {error}")


def run_touch_test(project_root: Path, *, say: Callable[[str], None] = print,
                   seconds: float | None = None) -> int:
    """Touch prüfen: zeigt je Fingerdruck Bildschirm-Punkt und Knopf (Strg+C beendet)."""
    import threading

    from .render import key_at
    from .touch import PortableTouchReader

    config = load_portable_config(project_root)
    say(f"Touch-Test, Kalibrierung: {config.touch}")
    _show_test_screen(config, say)
    say("Bitte die Felder auf dem Display antippen (z. B. 1, 4, −, ◯, PTT). Strg+C beendet.")

    def feed(key: str, pressed: bool, _now: float) -> None:
        if pressed:
            say(f"gedrückt: {key}")

    reader = PortableTouchReader(config.touch, feed,
                                 on_raw=lambda rx, ry: say(f"roh X={rx} Y={ry}"))
    original_press = reader.keys.press

    def press(x: float, y: float) -> None:
        say(f"Punkt x={x:.0f} y={y:.0f} → {key_at(x, y) or 'kein Feld'}")
        original_press(x, y)
    reader.keys.press = press
    reader.start()
    stop = threading.Event()
    try:
        stop.wait(seconds)
    except KeyboardInterrupt:
        pass
    finally:
        reader.close()
    return 0
