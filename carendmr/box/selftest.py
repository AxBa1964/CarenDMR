"""Hardware-Selbsttest der CarenDMR-Box (ohne BrandMeister).

Prüft Lautsprecher, Mikrofon, Tasten (GPIO) und Vibrationsmodul einzeln, damit
man Verkabelung und Verstärker sicher hat, bevor man den Funk testet.

Start: ``python main.py --box-selftest`` (vorher ``sudo systemctl stop carendmr-box``).

Seit 0.2.1.187 nimmt der Test dieselbe Belegung wie der Betrieb: Tasten und
Vibration aus ``config/keypad.local.json`` (sonst die Vorgaben im Programm),
Lautsprecher und Mikrofon wie in der Web-Verwaltung gewählt (sonst die
I2S-Karte bzw. die USB-Soundkarte). Für GPIO braucht die Box ``gpiozero``
(+ ``lgpio``), für Audio ``sounddevice``.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

SAMPLE_RATE = 48000

# Anzeige-Namen der Tasten (interne Namen wie in keypad.local.json)
KEY_LABELS: dict[str, str] = {
    "ptt": "PTT",
    "fav1": "Taste 1", "fav2": "Taste 2", "fav3": "Taste 3", "fav4": "Taste 4",
    "prev": "◀ links", "next": "▶ rechts",
    "louder": "+ lauter", "quieter": "− leiser",
    "info": "Info", "x": "X", "power": "großer Kreis",
}
# Rückfall, wenn in der Web-Verwaltung nichts gewählt ist: zuerst die I2S-Karte
DEVICE_HINTS = ("googlevoicehat", "max98357", "USB Audio Device")

_ROOT: Path | None = None  # von run_selftest gesetzt


def _keypad_config():
    from carendmr.box.keypad.config import load_keypad_config
    return load_keypad_config(_ROOT or Path("."))


def buttons() -> dict[str, int]:
    """Anzeige-Name → BCM-GPIO, wie im Betrieb (keypad.local.json)."""
    gpio = _keypad_config().gpio
    return {KEY_LABELS.get(name, name): pin for name, pin in gpio.items()}


def vibration_gpio() -> int:
    return int(_keypad_config().vibration_gpio)


def make_tone(frequency: float, seconds: float, *, sample_rate: int = SAMPLE_RATE, amplitude: float = 0.3):
    """Sinuston mit weichem Ein-/Ausblenden (gegen Knacken). Gibt float32 zurück."""
    import numpy as np

    count = int(sample_rate * seconds)
    t = np.arange(count, dtype="float32") / sample_rate
    tone = (amplitude * np.sin(2.0 * math.pi * frequency * t)).astype("float32")
    fade = max(1, int(sample_rate * 0.02))
    ramp = np.linspace(0.0, 1.0, fade, dtype="float32")
    tone[:fade] *= ramp
    tone[-fade:] *= ramp[::-1]
    return tone


def find_device_index(*, output: bool, hints=DEVICE_HINTS):
    """Index des ersten Geräts, dessen Name einen der Hinweise enthält; sonst None."""
    import sounddevice as sd

    channels_key = "max_output_channels" if output else "max_input_channels"
    devices = list(sd.query_devices())
    for hint in hints:
        for index, device in enumerate(devices):
            if hint.lower() in str(device["name"]).lower() and int(device[channels_key]) > 0:
                return index
    return None


def _saved_device_index(*, output: bool):
    """Gerät wie in der Web-Verwaltung gewählt (Index für sounddevice) oder None."""
    try:
        from carendmr.application.audio_setup_service import AudioSetupService
        from carendmr.audio import AudioDirection

        service = AudioSetupService(_ROOT or Path("."))
        key = service.saved_keys()[1 if output else 0]
        if not key:
            return None
        direction = AudioDirection.OUTPUT if output else AudioDirection.INPUT
        from carendmr.audio.devices import match_device

        device = match_device(service.manager.list_devices(direction), key)
        if device is not None:
            return device.index
    except Exception:
        return None
    return None


def choose_device(*, output: bool):
    index = _saved_device_index(output=output)
    if index is not None:
        return index, "wie in der Web-Verwaltung gewählt"
    index = find_device_index(output=output)
    if index is not None:
        return index, "automatisch gefunden"
    return None, "Standardgerät"


def _rate(index) -> int:
    import sounddevice as sd
    try:
        rate = int(round(float(sd.query_devices(index)["default_samplerate"])))
        return rate or SAMPLE_RATE
    except Exception:
        return SAMPLE_RATE


def _name(index) -> str:
    import sounddevice as sd
    try:
        return str(sd.query_devices(index)["name"])
    except Exception:
        return "?"


# --------------------------------------------------------------- Einzeltests

def test_speaker(say: Callable[[str], None] = print) -> None:
    import sounddevice as sd
    import numpy as np

    index, how = choose_device(output=True)
    rate = _rate(index)
    say(f"Lautsprecher-Test über „{_name(index)}“ ({how}) …")
    melody = np.concatenate([make_tone(f, 0.3, sample_rate=rate) for f in (440, 660, 880, 660, 440)])
    sd.play(melody, rate, device=index)
    sd.wait()
    say("Fertig. Hast du die Tonfolge aus dem Lautsprecher gehört?")


def test_microphone(say: Callable[[str], None] = print, *, seconds: float = 4.0) -> None:
    import sounddevice as sd
    import numpy as np

    in_index, how = choose_device(output=False)
    out_index, _ = choose_device(output=True)
    rate = _rate(in_index)
    try:
        channels = max(1, min(2, int(sd.query_devices(in_index)["max_input_channels"])))
    except Exception:
        channels = 1
    say(f"Mikrofon-Test über „{_name(in_index)}“ ({how}): "
        f"{seconds:.0f} Sekunden Aufnahme – jetzt sprechen …")
    recording = sd.rec(int(seconds * rate), samplerate=rate, channels=channels, device=in_index)
    sd.wait()
    data = np.asarray(recording, dtype="float32").reshape(len(recording), -1)
    # I2S-Mikrofon mit L/R an Masse liefert nur links: lauteren Kanal nehmen
    energy = np.sqrt(np.mean(np.square(data, dtype="float64"), axis=0))
    mono = data[:, int(np.argmax(energy))]
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    say(f"Aufnahme fertig (Spitzenpegel {peak * 100:.0f} %), wird abgespielt …")
    out_rate = _rate(out_index)
    if out_rate != rate and len(mono):
        positions = np.linspace(0, len(mono) - 1, int(len(mono) * out_rate / rate))
        mono = np.interp(positions, np.arange(len(mono)), mono).astype("float32")
    sd.play(mono, out_rate, device=out_index)
    sd.wait()
    say("Fertig. Hast du deine Stimme gehört? Wie laut und sauber?")


def test_buttons(say: Callable[[str], None] = print) -> None:
    try:
        from gpiozero import Button
    except Exception as error:  # pragma: no cover - nur auf dem Pi
        say(f"Tasten-Test nicht möglich (gpiozero fehlt oder kein GPIO): {error}")
        say("Auf dem Pi installieren: .venv/bin/pip install gpiozero lgpio")
        return

    import time

    buttons = {}
    try:
        for name, pin in buttons().items():
            try:
                button = Button(pin, pull_up=True, bounce_time=0.05)
            except Exception as error:  # pragma: no cover
                say(f"  {name} (GPIO{pin}) konnte nicht belegt werden: {error}")
                continue
            button.when_pressed = (lambda n=name, p=pin: say(f"✓ erkannt: {n} (GPIO{p})"))
            buttons[name] = button
        say(f"{len(buttons)} Tasten bereit. Drücke nacheinander jede Taste. "
            "Jede gedrückte Taste wird gemeldet. Beenden mit Strg+C.")
        while True:
            time.sleep(0.2)
    except KeyboardInterrupt:
        say("Tasten-Test beendet.")
    finally:
        for button in buttons.values():
            button.close()


def test_vibration(say: Callable[[str], None] = print) -> None:
    try:
        from gpiozero import OutputDevice
    except Exception as error:  # pragma: no cover
        say(f"Vibrations-Test nicht möglich (gpiozero fehlt): {error}")
        return

    import time

    pin = vibration_gpio()
    say(f"Vibration-Test: GPIO{pin} – drei kurze Impulse …")
    motor = OutputDevice(pin, active_high=True, initial_value=False)
    try:
        for _ in range(3):
            motor.on()
            time.sleep(0.3)
            motor.off()
            time.sleep(0.3)
    finally:
        motor.close()
    say("Fertig. Hat das Modul dreimal vibriert?")


MENU = (
    "\nHardware-Selbsttest der Box\n"
    "  1 = Lautsprecher (Tonfolge)\n"
    "  2 = Mikrofon (aufnehmen und abspielen)\n"
    "  3 = Tasten (jede drücken)\n"
    "  4 = Vibration\n"
    "  q = Ende"
)


def run_selftest(project_root, *, reader: Callable[[], str] | None = None,
                 say: Callable[[str], None] = print) -> int:
    global _ROOT
    _ROOT = Path(project_root)
    say("CarenDMR-Box – Hardware-Selbsttest (ohne Funk).")
    actions = {
        "1": test_speaker,
        "2": test_microphone,
        "3": test_buttons,
        "4": test_vibration,
    }
    read = reader or (lambda: input("Auswahl: "))
    while True:
        say(MENU)
        try:
            choice = read().strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        if choice == "q":
            break
        action = actions.get(choice)
        if action is None:
            say("Unbekannte Auswahl.")
            continue
        try:
            action(say)
        except Exception as error:
            say(f"Test fehlgeschlagen: {error}")
    say("Selbsttest beendet.")
    return 0
