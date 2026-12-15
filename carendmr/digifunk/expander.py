"""Tasten an den Portexpandern MCP23017 (Gehäuse mit L-Tastenfeld, Qt-frei).

Belegung wie ``docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md`` Abschnitt 4: E1 (0x20) F-Block und
die zwei linken Tasten, E2 (0x21) das rechte Tastenfeld 2 × 6. Jede Taste
schaltet ihren Eingang gegen GND; die Pull-ups des Chips schaltet dieses Modul ein.

Gelesen wird zyklisch (alle 10 ms beide Ports je Baustein). Die INTA-Leitungen
(GPIO17/27) sind verdrahtet, werden aber nicht gebraucht – Abfragen ist einfacher
und reicht für Tasten. Zugriff direkt über ``/dev/i2c-1`` (keine zusätzliche
Bibliothek). Ohne I2C oder ohne Expander bleibt ``working`` falsch und DigiFunk
läuft mit den Tasten am GPIO weiter (Tischaufbau).
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

I2C_DEVICE = "/dev/i2c-1"
I2C_SLAVE = 0x0703          # ioctl: Zieladresse setzen

EXPANDERS: dict[str, int] = {"E1": 0x20, "E2": 0x21}

# Register (IOCON.BANK = 0, Vorgabe nach dem Einschalten)
IODIRA, IODIRB = 0x00, 0x01
GPPUA, GPPUB = 0x0C, 0x0D
GPIOA = 0x12                # GPIOB = 0x13 folgt beim Lesen von 2 Byte

# Taste → (Expander, Port, Bit). GPA7/GPB7 bleiben frei (Konzept).
EXPANDER_KEYS: dict[str, tuple[str, str, int]] = {
    "F1": ("E1", "A", 0), "F2": ("E1", "A", 1), "F3": ("E1", "A", 2),
    "F4": ("E1", "A", 3), "F5": ("E1", "A", 4), "F6": ("E1", "A", 5),
    "F7": ("E1", "A", 6), "F8": ("E1", "B", 0), "F9": ("E1", "B", 1),
    "MUTE": ("E1", "B", 2), "REC": ("E1", "B", 3),
    "TG_PREV": ("E2", "A", 0), "VOL_DOWN": ("E2", "A", 1), "SAVE": ("E2", "A", 2),
    "DMR": ("E2", "A", 3), "FN": ("E2", "A", 4), "FUNC": ("E2", "A", 5),
    "TG_NEXT": ("E2", "B", 0), "VOL_UP": ("E2", "B", 1), "BUDDY": ("E2", "B", 2),
    "YSF": ("E2", "B", 3), "AGC": ("E2", "B", 4),
}

PULLUPS = 0x7F              # Bit 0–6 je Port; Bit 7 nicht benutzt
POLL_SECONDS = 0.01
STABLE_READS = 2            # Entprellen: 2 gleiche Lesungen hintereinander (20 ms)
RETRY_SECONDS = 1.0


def describe_key(name: str) -> str:
    """„E1 GPA0“ – für Prüfwerkzeug und Protokoll."""
    chip, port, bit = EXPANDER_KEYS[name]
    return f"{chip} GP{port}{bit}"


def _mask(port: str, bit: int) -> int:
    return 1 << (bit + (8 if port == "B" else 0))


class I2CBus:
    """Kleinster I2C-Zugriff über das Linux-Gerät (Schreiben, Register lesen)."""

    def __init__(self, device: str = I2C_DEVICE) -> None:
        self._fd = os.open(device, os.O_RDWR)
        self._address: int | None = None

    def _select(self, address: int) -> None:
        if self._address != address:
            import fcntl

            fcntl.ioctl(self._fd, I2C_SLAVE, address)
            self._address = address

    def write(self, address: int, data: bytes) -> None:
        self._select(address)
        os.write(self._fd, data)

    def read(self, address: int, register: int, count: int) -> bytes:
        self._select(address)
        os.write(self._fd, bytes([register]))
        data = os.read(self._fd, count)
        if len(data) != count:
            raise OSError(f"I2C 0x{address:02x}: {len(data)} statt {count} Byte")
        return data

    def close(self) -> None:
        try:
            os.close(self._fd)
        except OSError:
            pass


class ExpanderKeySource:
    """Liest die Expander in einem eigenen Faden und meldet Drücken/Loslassen.

    ``on_input(name, pressed, zeit)`` wie die GPIO-Tasten. ``found`` nennt die
    Expander, die antworten; ``errors`` die, die fehlen (Name, Adresse, Text).
    """

    def __init__(self, on_input: Callable[[str, bool, float], None], *,
                 bus_factory: Callable[[], object] = I2CBus,
                 poll_seconds: float = POLL_SECONDS, start: bool = True) -> None:
        self._on_input = on_input
        self._poll_seconds = poll_seconds
        self.found: list[str] = []
        self.errors: list[tuple[str, int, str]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._state: dict[str, int] = {}      # Expander → gemeldete Bits (1 = gedrückt)
        self._last: dict[str, int] = {}       # letzte Lesung
        self._count: dict[str, int] = {}      # wie oft gleich hintereinander
        try:
            self._bus = bus_factory()
        except OSError as error:
            self._bus = None
            self.errors.append(("I2C", 0, str(error)))
            return
        for chip, address in EXPANDERS.items():
            try:
                self._setup(address)
                pressed = self._read(chip)
            except OSError as error:
                self.errors.append((chip, address, str(error)))
                continue
            self.found.append(chip)
            self._state[chip] = pressed       # beim Start gehaltene Tasten nicht melden
            self._last[chip] = pressed
            self._count[chip] = STABLE_READS
        if self.found and start:
            self._thread = threading.Thread(target=self._run, name="digifunk-expander", daemon=True)
            self._thread.start()

    @property
    def working(self) -> bool:
        return bool(self.found)

    def keys(self) -> list[str]:
        """Tasten der gefundenen Expander."""
        return [name for name, (chip, _p, _b) in EXPANDER_KEYS.items() if chip in self.found]

    def _setup(self, address: int) -> None:
        self._bus.write(address, bytes([IODIRA, 0xFF, 0xFF]))      # alle Eingang
        self._bus.write(address, bytes([GPPUA, PULLUPS, PULLUPS]))  # Pull-ups 0–6

    def _read(self, chip: str) -> int:
        """Gedrückte Tasten als Bits (Port A unten, Port B oben), nur belegte Eingänge."""
        low, high = self._bus.read(EXPANDERS[chip], GPIOA, 2)
        level = low | (high << 8)
        used = 0
        for key_chip, port, bit in EXPANDER_KEYS.values():
            if key_chip == chip:
                used |= _mask(port, bit)
        return ~level & used                  # gegen GND = gedrückt

    def poll_once(self, now: float | None = None) -> None:
        """Einmal lesen, entprellen, Änderungen melden (auch für Tests)."""
        for chip in self.found:
            reading = self._read(chip)
            if reading == self._last[chip]:
                self._count[chip] += 1
            else:
                self._last[chip] = reading
                self._count[chip] = 1
            if self._count[chip] < STABLE_READS or reading == self._state[chip]:
                continue
            changed = reading ^ self._state[chip]
            self._state[chip] = reading
            stamp = time.monotonic() if now is None else now
            for name, (key_chip, port, bit) in EXPANDER_KEYS.items():
                mask = _mask(port, bit)
                if key_chip == chip and changed & mask:
                    self._emit(name, bool(reading & mask), stamp)

    def _emit(self, name: str, pressed: bool, stamp: float) -> None:
        try:
            self._on_input(name, pressed, stamp)
        except Exception:  # darf den Lese-Faden nie beenden
            _log.exception("Expander-Taste %s", name)

    def _run(self) -> None:
        failing = False
        while not self._stop.is_set():
            try:
                self.poll_once()
                if failing:
                    _log.info("Expander lesen wieder möglich")
                    failing = False
                self._stop.wait(self._poll_seconds)
            except OSError as error:
                if not failing:
                    _log.warning("Expander lesen fehlgeschlagen (Kontakt? Clips?): %s", error)
                    failing = True
                self._stop.wait(RETRY_SECONDS)
                for chip in self.found:      # z. B. nach Wackler neu einrichten
                    try:
                        self._setup(EXPANDERS[chip])
                    except OSError:
                        pass

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._bus is not None:
            self._bus.close()
