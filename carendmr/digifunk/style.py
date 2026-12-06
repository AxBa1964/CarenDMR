"""Gemeinsamer Qt-Stil von DigiFunk (Hauptansicht und Menüseiten)."""
from __future__ import annotations

TOUCH_HEIGHT = 64          # ca. 10 mm auf dem 7-Zoll-Display
MAX_TALKGROUP_DIGITS = 8

STYLE = """
QWidget { background: #111418; color: #e8eaed; font-size: 20px; }
QPushButton { background: #2a2f36; border: 2px solid #3c434c; border-radius: 10px;
              min-height: %dpx; padding: 4px 12px; }
QPushButton:pressed, QPushButton:checked { background: #3d6db5; }
QPushButton:focus, QPushButton[marked="true"] { border-color: #f0c040; }
QPushButton#ptt { background: #6b1f1f; font-size: 28px; font-weight: bold; min-width: 180px; }
QPushButton#ptt:pressed { background: #d03030; }
QLabel#channel { font-size: 30px; font-weight: bold; }
QLabel#call { font-size: 28px; padding: 10px; border-radius: 10px; background: #1b1f24; }
QLabel#call[active="rx"] { background: #1e6b35; }
QLabel#call[active="tx"] { background: #a02828; }
QLabel#message { color: #f0c040; }
QLabel#title { font-size: 26px; font-weight: bold; }
QLabel#keyname { font-size: 24px; font-weight: bold; }
QLabel#infoname { color: #aab0b8; }
QLabel#hint { font-size: 16px; color: #aab0b8; }
QPushButton#slot { text-align: left; padding-left: 14px; }
QPushButton#small { font-size: 16px; }
QScrollArea { border: none; }
QProgressBar { border: 1px solid #3c434c; border-radius: 6px; min-height: 26px; text-align: center; }
QProgressBar::chunk { background: #3d6db5; }
QProgressBar#slider { border: 2px solid #3c434c; border-radius: 8px; min-height: 52px; }
QProgressBar#slider:focus { border-color: #f0c040; }
QProgressBar#slider[editing="true"] { border: 3px solid #2ecc71; }
""" % TOUCH_HEIGHT
