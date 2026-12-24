"""DigiFunkPortable – portable Box für Sehende (Pi Zero 2 W, 3,5"-Touch, quer 480 × 320 seit 0.2.1.413).

Eigenes Gerät neben Box und DigiFunk. Die Bedienlogik (Gesten, Aktionen, Funkkern,
Mischer) ist der unveränderte Box-Code; ausgetauscht wird nur die Hardware-Schicht
(``BoxHardware``): Anzeige auf dem Framebuffer des Displays (automatisch gesucht), Touch mit Kalibrierung und Halten,
PTT und 9 Tasten am GPIO (``KeyRouter``, Belegung änderbar), keine Vibration (GPIO7 ist dort die Touch-Leitung CE1).
``carendmr/box/`` wird dafür nicht geändert.
"""
