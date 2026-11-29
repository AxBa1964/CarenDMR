"""Hardware-Selbsttest der CarenDMR-Box (ohne BrandMeister).

Prüft Lautsprecher, Mikrofon, Tasten (GPIO) und Vibrationsmodul einzeln, damit
man Verkabelung und Verstärker sicher hat, bevor man den Funk testet.

Start: ``python main.py --box-selftest``

Tasten-GPIOs (BCM) nach docs/CARENDMR_BOX_KONZEPT.md. Für GPIO braucht die Box
``gpiozero`` (+ ``lgpio``), für Audio ``sounddevice``.
"""
from __future__ import annotations

import math
from typing import Callable

SAMPLE_RATE = 48000

# Name -> BCM-GPIO (physischer Pin siehe Konzept). Reihenfolge wie auf der Box.
BUTTONS: dict[str, int] = {
    "Ein/Aus": 3,
    "PTT": 4,
    "Taste 1": 17,
    "Taste 2": 27,
    "Taste 3": 22,
    "Taste 4": 5,
    "Pfeil links": 6,
    "Pfeil rechts": 13,
    "Leiser": 19,
    "Lauter": 26,
    "Info": 23,
    "Netz": 24,
    "Wer war das?": 25,
    "Wiederholen": 12,
}
VIBRATION_GPIO = 16
USB_DEVICE_HINT = "USB Audio Device"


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


def find_device_index(*, output: bool, hint: str = USB_DEVICE_HINT):
    """Index der USB-Soundkarte (nach Name); sonst None (Standardgerät)."""
    import sounddevice as sd

    channels_key = "max_output_channels" if output else "max_input_channels"
    for index, device in enumerate(sd.query_devices()):
        if hint in device["name"] and int(device[channels_key]) > 0:
            return index
    return None


# --------------------------------------------------------------- Einzeltests

def test_speaker(say: Callable[[str], None] = print) -> None:
    import sounddevice as sd
    import numpy as np

    index = find_device_index(output=True)
    say(f"Lautsprecher-Test über {'USB-Soundkarte' if index is not None else 'Standardgerät'} …")
    melody = np.concatenate([make_tone(f, 0.3) for f in (440, 660, 880, 660, 440)])
    sd.play(melody, SAMPLE_RATE, device=index)
    sd.wait()
    say("Fertig. Hast du die Tonfolge aus dem Lautsprecher gehört?")


def test_microphone(say: Callable[[str], None] = print, *, seconds: float = 4.0) -> None:
    import sounddevice as sd

    in_index = find_device_index(output=False)
    out_index = find_device_index(output=True)
    say(f"Mikrofon-Test: {seconds:.0f} Sekunden Aufnahme – jetzt sprechen …")
    recording = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, device=in_index)
    sd.wait()
    say("Aufnahme fertig, wird abgespielt …")
    sd.play(recording, SAMPLE_RATE, device=out_index)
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
        for name, pin in BUTTONS.items():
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

    say(f"Vibration-Test: GPIO{VIBRATION_GPIO} – drei kurze Impulse …")
    motor = OutputDevice(VIBRATION_GPIO, active_high=True, initial_value=False)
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
