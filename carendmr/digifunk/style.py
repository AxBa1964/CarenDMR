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
QLabel#station { font-size: 20px; color: #cfd8dc; padding: 0 10px; }
QPushButton#slot { text-align: left; padding-left: 14px; }
QPushButton#small { font-size: 16px; }
QScrollArea { border: none; }
QProgressBar { border: 1px solid #3c434c; border-radius: 6px; min-height: 26px; text-align: center; }
QProgressBar::chunk { background: #3d6db5; }
QProgressBar#slider { border: 2px solid #3c434c; border-radius: 8px; min-height: 52px; }
QProgressBar#slider:focus { border-color: #f0c040; }
QProgressBar#slider[editing="true"] { border: 3px solid #2ecc71; }
QLabel#menutitle { font-size: 34px; font-weight: bold; }
QLabel#menustatus { font-size: 22px; color: #2ecc71; font-weight: bold; }
QToolButton#tile { border: 3px solid #3c434c; border-radius: 16px; font-size: 22px; font-weight: bold;
                   padding: 8px; color: #ffffff; min-height: 150px; }
QToolButton#tile:focus { border: 4px solid #4fc3f7; }
QToolButton#tile:pressed { border: 4px solid #ffffff; }
QToolButton#tile:disabled { color: #6b737c; }
QToolButton#tile[tile="favorites"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #5a4a12, stop:1 #2e260a); }
QToolButton#tile[tile="audio"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #12445a, stop:1 #0a2430); }
QToolButton#tile[tile="logbook"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1d4d22, stop:1 #0e2811); }
QToolButton#tile[tile="keys"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #5a3612, stop:1 #2e1c0a); }
QToolButton#tile[tile="system"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #163a5c, stop:1 #0b1e30); }
QToolButton#tile[tile="settings"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #46195a, stop:1 #240d2e); }
QToolButton#tile[tile="contacts"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #124d48, stop:1 #0a2826); }
QToolButton#tile[tile="rounds"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #5c2a1a, stop:1 #2e150d); }
""" % TOUCH_HEIGHT
