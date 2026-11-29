"""GPIO-Tastenquelle über ``gpiozero`` (nur auf dem Pi).

Belegt je Taste einen Eingang (Pull-up, aktiv bei LOW) und meldet Drücken/Loslassen
an einen Callback ``on_event(name, pressed, now)``. Nicht belegbare Pins werden in
``errors`` gesammelt, damit der Start trotzdem gelingt.
"""
from __future__ import annotations

import time
from typing import Callable


class GpioButtonSource:
    def __init__(
        self,
        gpio_map: dict[str, int],
        on_event: Callable[[str, bool, float], None],
        *,
        bounce_time: float = 0.05,
    ) -> None:
        from gpiozero import Button  # nur auf dem Pi vorhanden

        self._on_event = on_event
        self._buttons: dict[str, object] = {}
        self.errors: list[tuple[str, int, str]] = []
        for name, pin in gpio_map.items():
            try:
                button = Button(pin, pull_up=True, bounce_time=bounce_time)
            except Exception as error:  # pragma: no cover - hardwareabhängig
                self.errors.append((name, pin, str(error)))
                continue
            button.when_pressed = (lambda n=name: self._emit(n, True))
            button.when_released = (lambda n=name: self._emit(n, False))
            self._buttons[name] = button

    def _emit(self, name: str, pressed: bool) -> None:
        try:
            self._on_event(name, pressed, time.monotonic())
        except Exception:  # pragma: no cover - darf den GPIO-Thread nie beenden
            import logging
            logging.getLogger("carendmr.box.keypad").exception("Tasten-Fehler: %s", name)

    def close(self) -> None:
        for button in self._buttons.values():
            try:
                button.close()
            except Exception:  # pragma: no cover
                pass
