"""PC-Simulator der CarenDMR-Box (0.2.1.363): ``python main.py --box-sim``.

Derselbe Box-Code wie auf dem Pi (``run_box_keypad``); ersetzt wird nur die
Hardware-Schicht (``carendmr/box/hardware.py``): Bildschirm-Tastenfeld statt GPIO,
PC-Audio statt I2S, Statusbild im Fenster statt HDMI, Windows-Stimme statt espeak.
"""
