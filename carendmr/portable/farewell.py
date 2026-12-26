"""Zeichen zum Ausschalten des DigiFunkPortable (0.2.1.447).

Axel 26.12.: Beim Ausschalten versprach die (Box-)Ansage einen Ton, der nie kam; danach wurde das Display
weiß, flackerte und zeigte Konsolentext. Das Zeichen „jetzt darf der Strom weg“ darf erst kommen,
wenn das System die Karte nur noch lesend eingehängt hat – dann läuft das Programm längst nicht mehr.

Darum legt das Programm beim Start **fertige Dateien** ab (Ordner ``config/ausschalten``):

- ``bild.fb``  – grünes Bild „Jetzt ausschalten“, schon im Pixelformat des Displays
- ``geraet``   – Framebuffer des Displays (z. B. ``/dev/fb0``)
- ``ton.wav``  – Doppelton

Den Rest erledigen zwei kleine Shell-Skripte ohne Python (``packaging/portable_ausschalten.sh``):
Beim Programmende (Exit 42) wird die Konsole vom Display gelöst – dann bleibt „Gerät fährt herunter“
stehen statt Konsolentext. Ganz am Ende, in ``/usr/lib/systemd/system-shutdown/`` (Dateisystem schon
nur lesbar), zeigt das Skript das Bild und spielt den Ton.
"""

from __future__ import annotations

import logging
import math
import struct
import wave
from pathlib import Path

_log = logging.getLogger(__name__)

FOLDER = Path("config") / "ausschalten"
IMAGE_FILE = "bild.fb"
DEVICE_FILE = "geraet"
TONE_FILE = "ton.wav"

TONE_RATE = 48000
TONE_HZ = 880.0
TONE_LEVEL = 0.25            # deutlich, aber nicht laut (Quittungstöne „laut“ liegen ähnlich)


def folder(project_root: Path) -> Path:
    return Path(project_root) / FOLDER


def double_tone_frames(rate: int = TONE_RATE) -> bytes:
    """Zwei kurze Töne (je 0,15 s, 0,12 s Pause), 16 Bit Stereo, weich ein- und ausgeblendet."""
    beep = int(rate * 0.15)
    gap = int(rate * 0.12)
    fade = int(rate * 0.01)
    samples: list[int] = []
    for part in range(2):
        for n in range(beep):
            ramp = min(1.0, n / fade, (beep - 1 - n) / fade)
            value = int(32767 * TONE_LEVEL * ramp * math.sin(2 * math.pi * TONE_HZ * n / rate))
            samples.extend((value, value))
        if part == 0:
            samples.extend([0] * (2 * gap))
    return struct.pack(f"<{len(samples)}h", *samples)


def write_tone(path: Path) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(TONE_RATE)
        handle.writeframes(double_tone_frames())


def prepare(project_root: Path, framebuffer, rotation: int) -> bool:
    """Dateien für das Ende ablegen; ``framebuffer`` wie ``box.display.framebuffer.Framebuffer``."""
    from .render import render_notice, to_panel

    target = folder(project_root)
    try:
        target.mkdir(parents=True, exist_ok=True)
        image = to_panel(render_notice("off"), rotation, framebuffer.width, framebuffer.height)
        _write_if_changed(target / IMAGE_FILE, framebuffer.encode(image))
        _write_if_changed(target / DEVICE_FILE, f"{framebuffer.device}\n".encode())
        if not (target / TONE_FILE).exists():
            write_tone(target / TONE_FILE)
        return True
    except Exception as error:                     # Anzeige/Funk dürfen daran nie scheitern
        _log.warning("Zeichen zum Ausschalten nicht vorbereitet: %s", error)
        return False


def _write_if_changed(path: Path, data: bytes) -> None:
    """Nur schreiben, wenn sich etwas geändert hat – schont die SD-Karte."""
    try:
        if path.read_bytes() == data:
            return
    except OSError:
        pass
    temp = path.with_suffix(path.suffix + ".neu")
    temp.write_bytes(data)
    temp.replace(path)
