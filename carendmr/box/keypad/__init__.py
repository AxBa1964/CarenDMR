"""Tastatur-Steuerung der CarenDMR-Box (GPIO-Tasten, Qt-frei, hardwarefrei testbar).

0.2.1.117: Gestenerkennung (kurz/lang/doppelt/halten) und Dispatch je Taste.
Sprachausgabe, GPIO-Quelle und kopfloser Betrieb folgen in den nächsten Schritten.
"""
from __future__ import annotations

from .controller import (
    FAV,
    INFO,
    LOUDER,
    NEXT,
    POWER,
    PREV,
    PTT,
    QUIETER,
    X,
    KeypadActions,
    KeypadController,
    default_key_configs,
)
from .gestures import Gesture, GestureRecognizer, KeyConfig
from .source import ButtonEvent, ButtonSource, FakeButtonSource, pump

__all__ = [
    "Gesture", "GestureRecognizer", "KeyConfig",
    "KeypadController", "KeypadActions", "default_key_configs",
    "ButtonEvent", "ButtonSource", "FakeButtonSource", "pump",
    "PTT", "FAV", "PREV", "NEXT", "LOUDER", "QUIETER", "INFO", "X", "POWER",
]
