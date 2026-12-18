"""DigiFunkPortable – tragbares Handgerät für Sehende (Pi Zero 2 W, 3,5"-Touch, hochkant 320 × 480).

Eigenes Gerät neben Box und DigiFunk. Die Bedienlogik (Gesten, Aktionen, Funkkern,
Mischer) ist der unveränderte Box-Code; ausgetauscht wird nur die Hardware-Schicht
(``BoxHardware``): Anzeige auf dem Framebuffer des Displays (automatisch gesucht), Touch mit Kalibrierung und Halten,
nur die PTT-Taste am GPIO, keine Vibration (GPIO7 ist dort die Touch-Leitung CE1).
``carendmr/box/`` wird dafür nicht geändert.
"""
