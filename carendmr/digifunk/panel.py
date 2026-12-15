"""Bedienfeld von DigiFunk am GPIO des Pi 5 (Qt-frei, Tischaufbau 0.2.1.225).

Tasten, Drück-Drehregler, PTT oben, Mikrofon-PTT/UP/DOWN und zwei LEDs.
Belegung: ``docs/digifunk/DIGIFUNK_KONZEPT.md``, Abschnitt F2. Das RT95-Ziffernfeld
(serielle Leitung) kommt zum Schluss und fehlt hier bewusst.

Aufbau:
- ``PanelLogic`` nimmt Drücken/Loslassen/Drehen aus den GPIO-Fäden entgegen
  (fadensicher) und macht daraus beim Abholen (``poll``) Ereignisse: Taste
  kurz/lang, PTT an/aus, Drehen, Drehregler kurz/lang und den Tastengriff
  „zum Desktop“ (R1 + R6 zusammen 5 s halten, Konzept E11, 0.2.1.252;
  Gehäuse: F1 + F9, 0.2.1.312).
- ``led_pattern`` rechnet aus dem Funkzustand die beiden LEDs aus (Blinkcodes).
- ``GpioPanelHardware`` verbindet die Pins über ``gpiozero`` (nur auf dem Pi);
  Tasten über die ``GpioButtonSource`` der Box (nur benutzt, nicht geändert).
- ``Panel`` fasst beides zusammen; ohne Pi gibt ``open_panel`` ``None`` zurück.
- ``run_gpio_test`` ist das Prüfwerkzeug ``python main.py --digifunk-gpio-test``.
- Gehäuse (0.2.1.312): 22 Tasten an zwei MCP23017 (``expander``). Antworten die
  Expander, liest das Bedienfeld GPIO17/27 nicht mehr als Tasten (dort hängt INTA).
- Mikrofon-Relais (0.2.1.334): Yaesu-Mikrofon (M-70, SSM-75E) an der RJ45-Buchse.
  PTT am Mikrofon (GPIO25) schaltet das Relais an GPIO26 auf das RJ45-Mikrofon;
  es fällt erst zurück, wenn losgelassen **und** das Senden beendet ist. Jede andere
  PTT sendet über die eingebaute Kapsel (Relais in Ruhe, NC).
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

# ------------------------------------------------------------ Belegung (F2)
# Frei belegbare Tasten (Namen wie in ``bindings``) → GPIO.
BUTTON_PINS: dict[str, int] = {
    "R1": 17, "R2": 27, "R3": 22, "R4": 10, "R5": 9, "R6": 11,
    "L1": 23, "L2": 24,
    "MU": 8, "MD": 7,          # Mikrofon UP / DOWN (Yaesu-RJ45 Pin 2/1)
}
PTT_PINS: dict[str, int] = {"PTT_TOP": 4, "PTT_MIC": 25}   # PTT_MIC = Yaesu-RJ45 Pin 6
# Relais HW-482 (KY-019, aktiv high): S an GPIO26 (Pin 37). In Ruhe NC = eingebaute Kapsel,
# angezogen NO = RJ45-Mikrofon. GPIO26 hat beim Booten Pull-down, dazu 10 kΩ S → GND.
MIC_RELAY_PIN = 26
MIC_PTT = "PTT_MIC"
KNOB = "KNOB"
KNOB_PINS = {"clk": 5, "dt": 6, "sw": 13}
LED_PINS = {"rx": 12, "tx": 16}   # grün = Empfang, rot = Senden
# Helligkeit der LEDs in Prozent (Einstellungen → Anzeige, 0.2.1.316). Unter 100 % per PWM gedimmt.
LED_BRIGHTNESS_CHOICES = (100, 60, 30, 15, 5)
LED_PWM_HZ = 200                   # schnell genug, dass nichts flackert

# Platz auf der Labor-Tastenplatte und Aufdruck des Steckbrett-Adapters.
PLATE: dict[str, str] = {
    "R1": "1", "R2": "2", "R3": "3", "R4": "4", "R5": "5", "R6": "6",
    "L1": "7", "L2": "8", "PTT_TOP": "9", "PTT_MIC": "10", "MU": "11", "MD": "12",
    KNOB: "D",
}
ADAPTER_LABEL: dict[int, str] = {10: "SPIMOSI", 9: "SPIMISO", 11: "SPISCLK", 8: "SPICE0", 7: "SPICE1"}
# Gehäuse-Tasten (Expander): Aufdruck/Funktion für Prüfwerkzeug und Protokoll.
EXPANDER_NAME: dict[str, str] = {
    "MUTE": "Stumm", "REC": "REC", "TG_PREV": "TG zurück", "TG_NEXT": "TG vor",
    "VOL_DOWN": "leiser", "VOL_UP": "lauter", "SAVE": "speichern", "BUDDY": "Buddy",
    "DMR": "DMR", "YSF": "YSF", "FN": "FN", "FUNC": "FUNC", "AGC": "AGC",
}
INT_PINS = (17, 27)         # INTA von E1/E2 – keine Tasten, sobald die Expander antworten
FUNCTION_NAME: dict[str, str] = {
    "R1": "R1", "R2": "R2", "R3": "R3", "R4": "R4",
    "R5": "R5", "R6": "R6", "L1": "L1", "L2": "L2",
    "MU": "Mikrofon UP", "MD": "Mikrofon DOWN", "PTT_TOP": "PTT oben",
    "PTT_MIC": "PTT Mikrofon", KNOB: "Drehregler-Taste",
}

LONG_SECONDS = 0.7          # wie die Tasten der Box
DOUBLE_SECONDS = 0.3        # Drehregler: zweiter Klick innerhalb dieser Zeit = Doppelklick
ALERT_SECONDS = 3.0         # rot schnell blinken nach abgelehntem Senden
SLOW_BLINK_HZ = 1.0
# Tastengriff „zum Desktop“ (E11): beide Tasten zusammen halten. Solange beide
# gedrückt sind, lösen sie weder kurz noch lang aus; PTT gehört bewusst nicht dazu.
DESKTOP_CHORD = ("R1", "R6")
DESKTOP_CHORD_CASE = ("F1", "F9")      # Gehäuse: F-Block oben links + unten rechts
DESKTOP_CHORDS = (DESKTOP_CHORD, DESKTOP_CHORD_CASE)
CHORD_SECONDS = 5.0
FAST_BLINK_HZ = 4.0


def input_pins() -> dict[str, int]:
    """Alle Eingänge (Tasten, PTT, Drehregler-Taste) mit Namen."""
    return {**BUTTON_PINS, **PTT_PINS, KNOB: KNOB_PINS["sw"]}


def describe(name: str) -> str:
    """„Platz 1 · R1 · GPIO17“ bzw. „Stumm · E1 GPB2“ – für Prüfwerkzeug und Protokoll."""
    from carendmr.digifunk.expander import EXPANDER_KEYS, describe_key

    if name in EXPANDER_KEYS:
        return f"{EXPANDER_NAME.get(name, name)} · {describe_key(name)}"
    pin = input_pins().get(name)
    parts = [f"Platz {PLATE[name]}" if name in PLATE else "", FUNCTION_NAME.get(name, name)]
    if pin is not None:
        label = ADAPTER_LABEL.get(pin)
        parts.append(f"GPIO{pin}" + (f" (Aufdruck {label})" if label else ""))
    return " · ".join(p for p in parts if p)


# ------------------------------------------------------------ Ereignisse
@dataclass(frozen=True)
class PanelEvent:
    kind: str            # "button", "ptt", "rotate", "knob", "chord"
    name: str = ""       # Taste (R1 …) bzw. PTT-Quelle
    press: str = ""      # "short"/"long" (button, knob), "double" (knob), "down"/"up" (ptt)
    steps: int = 0       # +1 rechts, −1 links (rotate)


class PanelLogic:
    """Rohsignale → Ereignisse. ``on_input``/``on_rotate`` dürfen aus jedem Faden kommen."""

    def __init__(self, long_seconds: float = LONG_SECONDS, *, reverse: bool = False,
                 double_seconds: float = DOUBLE_SECONDS,
                 chord_seconds: float = CHORD_SECONDS) -> None:
        self.long_seconds = long_seconds
        self.chord_seconds = chord_seconds
        self.double_seconds = double_seconds
        self.reverse = reverse
        self._lock = threading.Lock()
        self._raw: list[tuple[str, str, bool, float, int]] = []
        self._down: dict[str, float] = {}       # Taste → Zeit des Drückens
        self._long_done: set[str] = set()
        self._ptt_held: set[str] = set()
        self._knob_pending: float | None = None   # erster kurzer Klick, wartet auf zweiten
        self._knob_swallow = False                # zweiter Klick: Loslassen nicht auswerten
        self._chord_since: float | None = None    # seit wann beide Griff-Tasten gedrückt sind
        self._chord_done = False
        self._chord_keys: set[str] = set()        # Tasten im Griff: Loslassen ohne Ereignis

    # Aus den GPIO-Fäden
    def on_input(self, name: str, pressed: bool, now: float | None = None) -> None:
        stamp = time.monotonic() if now is None else now
        with self._lock:
            self._raw.append(("input", name, pressed, stamp, 0))

    def on_rotate(self, direction: int) -> None:
        with self._lock:
            self._raw.append(("rotate", "", False, 0.0, 1 if direction > 0 else -1))

    # Aus dem Qt-Faden (Zeitgeber)
    def poll(self, now: float | None = None) -> list[PanelEvent]:
        now = time.monotonic() if now is None else now
        with self._lock:
            raw, self._raw = self._raw, []
        events: list[PanelEvent] = []
        for kind, name, pressed, stamp, steps in raw:
            if kind == "rotate":
                events.append(PanelEvent("rotate", steps=-steps if self.reverse else steps))
            elif name in PTT_PINS:
                self._ptt(name, pressed, events)
            else:
                self._key(name, pressed, stamp, events)
        if (self._chord_since is not None and not self._chord_done
                and now - self._chord_since >= self.chord_seconds):
            self._chord_done = True
            events.append(PanelEvent("chord", "desktop"))
        for name, since in list(self._down.items()):
            if name in self._chord_keys:
                continue
            if name not in self._long_done and now - since >= self.long_seconds:
                self._long_done.add(name)
                events.append(self._press_event(name, "long"))
        if self._knob_pending is not None and now - self._knob_pending > self.double_seconds:
            self._knob_pending = None
            events.append(PanelEvent("knob", KNOB, "short"))
        return events

    def _ptt(self, name: str, pressed: bool, events: list[PanelEvent]) -> None:
        before = bool(self._ptt_held)
        if pressed:
            self._ptt_held.add(name)
        else:
            self._ptt_held.discard(name)
        after = bool(self._ptt_held)
        if after != before:   # sendet, solange irgendeine PTT gedrückt ist
            events.append(PanelEvent("ptt", name, "down" if after else "up"))

    def _key(self, name: str, pressed: bool, stamp: float, events: list[PanelEvent]) -> None:
        if name == KNOB:
            if pressed and self._knob_pending is not None:
                if stamp - self._knob_pending <= self.double_seconds:
                    self._knob_pending = None
                    self._knob_swallow = True
                    events.append(PanelEvent("knob", KNOB, "double"))
                    return
                self._knob_pending = None
                events.append(PanelEvent("knob", KNOB, "short"))
            if not pressed and self._knob_swallow:
                self._knob_swallow = False
                return
        if pressed:
            if name not in self._down:
                self._down[name] = stamp
                self._long_done.discard(name)
            for chord in DESKTOP_CHORDS:
                if name in chord and all(key in self._down for key in chord):
                    self._chord_keys.update(chord)
                    if self._chord_since is None:
                        self._chord_since = stamp
                        self._chord_done = False
            return
        since = self._down.pop(name, None)
        if since is None:
            return
        if name in self._chord_keys:            # Griff losgelassen: keine Tasten-Ereignisse
            self._chord_keys.discard(name)
            self._chord_since = None
            self._long_done.discard(name)
            return
        if name in self._long_done:
            self._long_done.discard(name)
            return
        press = "long" if stamp - since >= self.long_seconds else "short"
        if name == KNOB and press == "short":
            self._knob_pending = stamp   # erst nach DOUBLE_SECONDS als „kurz“ melden
            return
        events.append(self._press_event(name, press))

    @staticmethod
    def _press_event(name: str, press: str) -> PanelEvent:
        return PanelEvent("knob" if name == KNOB else "button", name, press)

    @property
    def ptt_held(self) -> bool:
        return bool(self._ptt_held)


# ------------------------------------------------------------ LEDs
def _blink(now: float, hz: float) -> bool:
    return int(now * hz * 2) % 2 == 0


def led_pattern(state: str, transmitting: bool, receiving: bool, now: float,
                alert_until: float = 0.0) -> tuple[bool, bool]:
    """(grün, rot) – Blinkcodes passend zum Statustext auf dem Display.

    - rot schnell blinkend (3 s): Senden abgelehnt (keine Verbindung)
    - rot an: Senden · grün an: Empfang
    - grün langsam blinkend: Verbindung wird aufgebaut
    - grün und rot abwechselnd: keine Verbindung / Fehler
    - beide aus: verbunden, Ruhe
    """
    if now < alert_until:
        return False, _blink(now, FAST_BLINK_HZ)
    if transmitting or state == "transmitting":
        return False, True
    if receiving:
        return True, False
    if state in ("connecting", "disconnecting"):
        return _blink(now, SLOW_BLINK_HZ), False
    if state in ("disconnected", "error"):
        on = _blink(now, SLOW_BLINK_HZ)
        return on, not on
    return False, False


# ------------------------------------------------------------ Hardware
class GpioPanelHardware:
    """Pins über gpiozero (Pi 5: lgpio). Fehlende Pins landen in ``errors``."""

    def __init__(self, on_input: Callable[[str, bool, float], None],
                 on_rotate: Callable[[int], None], *, bounce_time: float = 0.05,
                 expander_factory=None) -> None:
        from gpiozero import LED, PWMLED, DigitalOutputDevice, RotaryEncoder  # nur auf dem Pi

        from carendmr.box.keypad.gpio_source import GpioButtonSource
        from carendmr.digifunk.expander import ExpanderKeySource

        self.errors: list[tuple[str, int, str]] = []
        # Erst die Expander: antworten sie, sind GPIO17/27 INTA-Leitungen und keine Tasten.
        self.expander = None
        try:
            self.expander = (expander_factory or ExpanderKeySource)(on_input)
        except Exception as error:  # pragma: no cover - hardwareabhängig
            _log.info("Expander nicht nutzbar: %s", error)
        if self.expander is not None and self.expander.working:
            for name, address, error in self.expander.errors:
                self.errors.append((f"Expander {name} (0x{address:02x})", 2, error))
            pins = {name: pin for name, pin in input_pins().items() if pin not in INT_PINS}
        else:
            if self.expander is not None:
                self.expander.close()
            self.expander = None
            pins = input_pins()
        self.buttons = GpioButtonSource(pins, on_input, bounce_time=bounce_time)
        self.errors.extend(self.buttons.errors)
        self.encoder = None
        try:
            self.encoder = RotaryEncoder(KNOB_PINS["clk"], KNOB_PINS["dt"], max_steps=0)
            self.encoder.when_rotated_clockwise = lambda: on_rotate(1)
            self.encoder.when_rotated_counter_clockwise = lambda: on_rotate(-1)
        except Exception as error:  # pragma: no cover - hardwareabhängig
            self.errors.append(("Drehgeber CLK/DT", KNOB_PINS["clk"], str(error)))
        self.leds: dict[str, object] = {}
        self.brightness = 1.0                     # 0.2.1.316: per PWM dimmbar
        for name, pin in LED_PINS.items():
            try:
                self.leds[name] = PWMLED(pin, frequency=LED_PWM_HZ)
            except Exception as error:  # pragma: no cover - hardwareabhängig
                _log.info("LED %s ohne PWM (%s) – nur ein/aus", name, error)
                try:
                    self.leds[name] = LED(pin)
                except Exception as error2:
                    self.errors.append((f"LED {name}", pin, str(error2)))
        self._lit = (False, False)
        self.mic_relay = None
        try:
            self.mic_relay = DigitalOutputDevice(MIC_RELAY_PIN, active_high=True, initial_value=False)
        except Exception as error:  # pragma: no cover - hardwareabhängig
            self.errors.append(("Mikrofon-Relais", MIC_RELAY_PIN, str(error)))

    @property
    def working(self) -> bool:
        return (bool(self.buttons._buttons) or self.encoder is not None or bool(self.leds)
                or self.expander is not None)

    def set_leds(self, green: bool, red: bool) -> None:
        self._lit = (green, red)
        for name, on in (("rx", green), ("tx", red)):
            led = self.leds.get(name)
            if led is not None:
                led.value = led_value(on, self.brightness, pwm=led.__class__.__name__ == "PWMLED")

    def set_mic_relay(self, on: bool) -> None:
        """Relais an = RJ45-Mikrofon, aus = eingebaute Kapsel."""
        if self.mic_relay is not None:
            self.mic_relay.value = 1 if on else 0

    def set_brightness(self, percent: int) -> None:
        """LED-Helligkeit in Prozent; wirkt sofort auf leuchtende LEDs."""
        self.brightness = max(1, min(100, int(percent))) / 100
        self.set_leds(*self._lit)

    def close(self) -> None:
        self.set_leds(False, False)
        self.set_mic_relay(False)
        self.buttons.close()
        if self.expander is not None:
            self.expander.close()
        for part in (self.encoder, self.mic_relay, *self.leds.values()):
            try:
                if part is not None:
                    part.close()
            except Exception:  # pragma: no cover
                pass


def led_value(on: bool, brightness: float, *, pwm: bool = True) -> float:
    """Wert für gpiozero: aus = 0; an = Helligkeit (ohne PWM immer 1)."""
    if not on:
        return 0
    return max(0.01, min(1.0, brightness)) if pwm else 1


class Panel:
    """Bedienfeld für das Fenster: Ereignisse abholen, LEDs setzen."""

    def __init__(self, logic: PanelLogic, hardware=None) -> None:
        self.logic = logic
        self.hardware = hardware
        self._alert_until = 0.0
        self._leds: tuple[bool, bool] | None = None
        self._mic_wanted = False      # PTT am RJ45-Mikrofon hat das Senden begonnen
        self._transmitting = False
        self.mic_relay_on = False
        # Meldet jeden Wechsel (0.2.1.335): das Fenster stellt damit den Mikrofon-Pegel um.
        self.on_mic_relay: Callable[[bool], None] | None = None

    def poll(self, now: float | None = None) -> list[PanelEvent]:
        events = self.logic.poll(now)
        for event in events:
            if event.kind != "ptt":
                continue
            if event.press == "down":
                # Vor dem Senden umschalten (das Ereignis läuft erst danach zum Funk).
                self._mic_wanted = event.name == MIC_PTT
            else:
                self._mic_wanted = False
        self._update_relay()
        return events

    def _update_relay(self) -> None:
        """An, solange die Mikrofon-PTT gilt; zurück erst, wenn das Senden vorbei ist."""
        on = self._mic_wanted or (self.mic_relay_on and self._transmitting)
        if on == self.mic_relay_on:
            return
        self.mic_relay_on = on
        _log.info("Mikrofon-Relais: %s", "RJ45-Mikrofon" if on else "eingebaute Kapsel")
        if self.on_mic_relay is not None:
            try:
                self.on_mic_relay(on)          # Pegel zuerst, dann umschalten
            except Exception:
                _log.exception("Mikrofon-Pegel umschalten")
        setter = getattr(self.hardware, "set_mic_relay", None)
        if setter is not None:
            setter(on)

    def alert(self, now: float | None = None) -> None:
        self._alert_until = (time.monotonic() if now is None else now) + ALERT_SECONDS

    def update_leds(self, state: str, transmitting: bool, receiving: bool,
                    now: float | None = None) -> tuple[bool, bool]:
        now = time.monotonic() if now is None else now
        self._transmitting = bool(transmitting or state == "transmitting")
        self._update_relay()
        leds = led_pattern(state, transmitting, receiving, now, self._alert_until)
        if leds != self._leds and self.hardware is not None:
            self.hardware.set_leds(*leds)
        self._leds = leds
        return leds

    def set_brightness(self, percent: int) -> None:
        setter = getattr(self.hardware, "set_brightness", None)
        if setter is not None:
            setter(percent)

    def close(self) -> None:
        self._mic_wanted = self._transmitting = False
        self._update_relay()
        if self.hardware is not None:
            self.hardware.close()


def open_panel(*, reverse: bool = False) -> Panel | None:
    """Bedienfeld öffnen; ohne gpiozero oder ohne Pi ``None`` (DigiFunk läuft weiter)."""
    try:
        import gpiozero  # noqa: F401
    except ImportError:
        _log.info("Bedienfeld: gpiozero fehlt – ohne GPIO weiter")
        return None
    logic = PanelLogic(reverse=reverse)
    try:
        hardware = GpioPanelHardware(logic.on_input, logic.on_rotate)
    except Exception as error:
        _log.info("Bedienfeld nicht verfügbar: %s", error)
        return None
    for name, pin, error in hardware.errors:
        _log.warning("Bedienfeld: %s (GPIO%s) nicht belegbar: %s", name, pin, error)
    if not hardware.working:
        hardware.close()
        _log.info("Bedienfeld: kein GPIO nutzbar (kein Pi?) – ohne GPIO weiter")
        return None
    if spi_enabled():
        _log.warning("Bedienfeld: SPI ist eingeschaltet – GPIO7–11 (Tasten 4–6, UP, DOWN) "
                     "gehen dann nicht. In /boot/firmware/config.txt dtparam=spi=on auskommentieren.")
    _log.info("Bedienfeld bereit")
    return Panel(logic, hardware)


# ------------------------------------------------------------ SPI-Prüfung
CONFIG_FILES = (Path("/boot/firmware/config.txt"), Path("/boot/config.txt"))


def spi_enabled(config_files=CONFIG_FILES, dev_dir: Path = Path("/dev")) -> bool:
    """SPI belegt GPIO7–11. An, wenn ``/dev/spidev*`` da ist oder config.txt es einschaltet."""
    try:
        if any(Path(dev_dir).glob("spidev*")):
            return True
    except OSError:
        pass
    for path in config_files:
        try:
            lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            text = line.split("#", 1)[0].replace(" ", "").lower()
            if text == "dtparam=spi=on":
                return True
    return False


# ------------------------------------------------------------ Prüfwerkzeug
def run_gpio_test(*, out=print, sleep=time.sleep, stop: threading.Event | None = None,
                  hardware_factory=None) -> int:
    """``python main.py --digifunk-gpio-test``: jede Leitung einzeln prüfen.

    LEDs blinken nacheinander; danach wird jede gedrückte Taste mit Platz, Funktion
    und GPIO angezeigt, Drehen mit Richtung. Grün leuchtet, solange eine Taste
    gedrückt ist; rot wechselt bei jedem Drehschritt. Ende mit Strg+C.
    """
    stop = stop or threading.Event()
    out("DigiFunk – Prüfung des Bedienfelds (Ende mit Strg+C)")
    if spi_enabled():
        out("ACHTUNG: SPI ist eingeschaltet – GPIO7–11 (Tasten 4, 5, 6, 11, 12) gehen dann nicht.")
        out("         In /boot/firmware/config.txt die Zeile dtparam=spi=on auskommentieren, neu starten.")
    held: set[str] = set()
    red = [False]
    hardware_box: list = []

    def relay(on: bool) -> None:
        setter = getattr(hardware_box[0], "set_mic_relay", None) if hardware_box else None
        if setter is not None:
            setter(on)

    def on_input(name: str, pressed: bool, _now: float = 0.0) -> None:
        if pressed:
            held.add(name)
        else:
            held.discard(name)
        out(f"{'gedrückt   ' if pressed else 'losgelassen'}  {describe(name)}")
        if name == MIC_PTT:
            relay(pressed)          # Mikrofon-PTT: Relais klickt mit
        if hardware_box:
            hardware_box[0].set_leds(bool(held), red[0])

    def on_rotate(direction: int) -> None:
        red[0] = not red[0]
        out(f"Drehregler {'rechts herum (+1)' if direction > 0 else 'links herum (−1)'}")
        if hardware_box:
            hardware_box[0].set_leds(bool(held), red[0])

    try:
        if hardware_factory is not None:
            hardware = hardware_factory(on_input, on_rotate)
        else:
            hardware = GpioPanelHardware(on_input, on_rotate)
    except ImportError:
        out("gpiozero fehlt. Am Pi: .venv/bin/python -m pip install lgpio gpiozero")
        return 1
    except Exception as error:
        out(f"GPIO nicht nutzbar: {error}")
        return 1
    hardware_box.append(hardware)
    for name, pin, error in hardware.errors:
        if name.startswith("Expander"):
            out(f"FEHLER: {name} antwortet nicht: {error} – Kabel/Clips prüfen, i2cdetect -y 1")
        else:
            out(f"FEHLER: {name} (GPIO{pin}) nicht belegbar: {error}")
    expander = getattr(hardware, "expander", None)
    if expander is not None:
        from carendmr.digifunk.expander import EXPANDERS

        chips = ", ".join(f"{chip} (0x{EXPANDERS[chip]:02x})" for chip in expander.found)
        out(f"Expander gefunden: {chips} – {len(expander.keys())} Tasten; GPIO17/27 sind INTA, keine Tasten.")
    else:
        out("Keine Expander gefunden (Tischaufbau oder I2C aus: sudo raspi-config nonint do_i2c 0).")
    if not hardware.working:
        out("Kein GPIO nutzbar – läuft das auf dem Pi?")
        hardware.close()
        return 1
    try:
        for text, leds in ((f"LED grün (Empfang, GPIO{LED_PINS['rx']}) an", (True, False)),
                           (f"LED rot (Senden, GPIO{LED_PINS['tx']}) an", (False, True))):
            out(text)
            hardware.set_leds(*leds)
            sleep(1.0)
        hardware.set_leds(False, False)
        if getattr(hardware, "set_mic_relay", None) is not None:
            out(f"Mikrofon-Relais (GPIO{MIC_RELAY_PIN}) an – es klickt, LED am Relais leuchtet")
            relay(True)
            sleep(1.0)
            relay(False)
            out("Mikrofon-Relais aus – PTT am Mikrofon schaltet es jetzt mit.")
        out("Jetzt jede Taste drücken und den Drehregler drehen und drücken.")
        out("Rechts herum muss +1 ergeben – sonst im Menü „Tasten belegen“ die Drehrichtung umkehren.")
        while not stop.is_set():
            sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        hardware.close()
    out("Prüfung beendet.")
    return 0
