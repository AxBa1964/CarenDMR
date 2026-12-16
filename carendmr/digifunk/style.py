"""Gemeinsamer Qt-Stil von DigiFunk (Hauptansicht, Menü, Seiten und Dialoge).

„Aus einem Guss“ (Wunsch 06.12.2026, Konzept „Oberfläche aus einem Guss“): Das
Kachelmenü ist die Vorlage. Jede Seite trägt Farbe und Symbol ihrer Kachel in der
Kopfzeile, Knöpfe haben kleine Symbole (``look.py``), der goldene Rahmen zeigt
überall die Auswahl. Bedeutung der Farben:

- Gold: Fokus/markiert (Drehregler, Pfeiltasten) und gewählter Listeneintrag.
- Grün: eingeschaltet (Schalter) bzw. Empfang. Rot: Gefahr (Herunterfahren,
  Löschen) bzw. Senden. Blau: Hauptaktion einer Seite (z. B. „Wählen“, „OK“).
"""
from __future__ import annotations

# DigiFunk-Bildschirm (Elecrow 7" Display-C, docs/digifunk/hardware/HARDWARE_DIGIFUNK.md), 0.2.1.379:
# verbindliche Höchstgröße jeder Maske – Listen scrollen, Knopfreihen bleiben fest sichtbar.
SCREEN_WIDTH = 1024
SCREEN_HEIGHT = 600
TOUCH_HEIGHT = 64          # ca. 10 mm auf dem 7-Zoll-Display
MAX_TALKGROUP_DIGITS = 8

GOLD = "#f0c040"
# Kachelfarben (oben, unten) – Menü-Kacheln und Kopfzeilen der Seiten.
TILE_COLORS: dict[str, tuple[str, str]] = {
    "favorites": ("#5a4a12", "#2e260a"),
    "audio": ("#12445a", "#0a2430"),
    "logbook": ("#1d4d22", "#0e2811"),
    "keys": ("#5a3612", "#2e1c0a"),
    "system": ("#163a5c", "#0b1e30"),
    "settings": ("#46195a", "#240d2e"),
    "contacts": ("#124d48", "#0a2826"),
    "friends": ("#124d48", "#0a2826"),
    "watch": ("#2c3e6a", "#151f36"),
    "recordings": ("#5a1a24", "#2e0d12"),
    "activity": ("#1f4d3a", "#0f271d"),
    "sound": ("#12445a", "#0a2430"),
    "assist": ("#3a2a6a", "#1d1536"),
    "display": ("#2a4a5a", "#15252e"),
    "updates": ("#1d4d4d", "#0e2828"),
    "setup": ("#4d4012", "#272009"),
    "operation": ("#5c3a1a", "#2e1d0d"),
    "rounds": ("#5c2a1a", "#2e150d"),
    "packages": ("#4d3a14", "#271d0a"),
    "dialog": ("#2a3340", "#171c23"),
}


def _gradient(top: str, bottom: str) -> str:
    return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {top}, stop:1 {bottom})"


def _tile_rules() -> str:
    rules = []
    for key, (top, bottom) in TILE_COLORS.items():
        rules.append(f'QToolButton#tile[tile="{key}"] {{ background: {_gradient(top, bottom)}; }}')
        rules.append(f'QFrame#pagehead[tile="{key}"] {{ background: '
                     f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {top}, stop:1 {bottom}); }}")
    return "\n".join(rules)


STYLE = """
QWidget { background: #111418; color: #e8eaed; font-size: 20px; }
QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2d333b, stop:1 #23282f);
              border: 2px solid #3a424c; border-radius: 12px;
              min-height: %(touch)dpx; padding: 4px 14px; }
QPushButton:pressed { background: #3a4350; }
QPushButton:checked { background: #4a3c10; border-color: #8a7020; }
QPushButton[role="toggle"]:checked { background: #1d4a2a; border-color: #2e7d46; }
QPushButton[home="true"] { border: 2px solid #66bb6a; }
QPushButton[role="toggle"]:checked:disabled { background: #1b1f24; border-color: #2a3038; }
QPushButton[role="mute"]:checked { background: #6b1f1f; border-color: #a03030; }
QPushButton[role="danger"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #5a1e1e, stop:1 #3e1414);
                             border-color: #7a2a2a; }
QPushButton[role="primary"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2f5f9e, stop:1 #234a7c);
                              border-color: #3d6db5; }
QPushButton[role="menu"] { background: %(keys)s; border-color: #7a5020; font-weight: bold; }
QPushButton#hot { background: %(favorites)s; border-color: #6e5a18; }
QPushButton:focus, QPushButton[marked="true"] { border: 3px solid %(gold)s; }
QPushButton:disabled { color: #6b737c; background: #1b1f24; border-color: #2a3038; }
QPushButton#ptt { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #8a2626, stop:1 #5c1818);
                  border-color: #a03030; font-size: 28px; font-weight: bold; min-width: 200px; }
QPushButton#ptt:pressed { background: #d03030; }
QFrame#topbar { background: #1a1f26; border-radius: 12px; }
QFrame#topbar QLabel { background: transparent; }
QToolButton#maintab { background: #1a1f26; border: 2px solid #2c3540; border-radius: 10px; padding: 0px; }
QToolButton#maintab:checked { background: #22303d; border-color: #f0c040; }
QPushButton#recbutton { min-height: 0px; padding: 0px; font-size: 24px; border-radius: 20px;
    background: #2a2f36; border: 2px solid #4a4f56; color: #e53935; }
QPushButton#recbutton[rec="on"] { color: #ffffff; background: #c62828; border-color: #ff6f60; }
QPushButton#recbutton[rec="dim"] { color: #c62828; background: #2a2f36; border-color: #c62828; }
QPushButton#logbutton { min-height: 0px; padding: 0px; border-radius: 20px;
    background: #2a2f36; border: 2px solid #4a4f56; }
QLabel#channel { font-size: 30px; font-weight: bold; }
QLabel#call { font-size: 28px; padding: 10px 14px; border-radius: 12px; background: #1b1f24;
              border: 2px solid #2a3038; }
QLabel#call[active="rx"] { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #237a3d, stop:1 #17522a);
                           border-color: #2e9a4e; padding-right: 130px; }
QLabel#call[active="tx"] { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b02c2c, stop:1 #761d1d);
                           border-color: #d03030; }
QLabel#recent { background: #171b21; border-radius: 12px; padding: 8px 12px; }
QLabel#message { color: %(gold)s; background: transparent; }
QLabel#title { font-size: 26px; font-weight: bold; background: transparent; }
QFrame#pagehead { border-radius: 12px; min-height: 52px; }
QFrame#pagehead QLabel { background: transparent; }
QLabel#display { font-size: 44px; font-weight: bold; }
QLabel#question { font-size: 26px; }
QLabel#keyname { font-size: 24px; font-weight: bold; }
QLabel#infoname { color: #aab0b8; }
QLabel#hint { font-size: 18px; color: #b8c0c8; }
QLabel#station { font-size: 20px; color: #cfd8dc; padding: 0 10px; }
QPushButton#slot { text-align: left; padding-left: 14px; }
QWidget#body QPushButton { text-align: left; padding-left: 16px; }
QWidget#scrolllist QPushButton { text-align: left; padding-left: 16px; }
QWidget#body QPushButton[center="true"] { text-align: center; padding-left: 14px; }
QPushButton[role="toggle"] { padding-right: 76px; }
QLabel#switch { background: transparent; }
QLabel#section { font-size: 17px; font-weight: bold; color: #9fb4c8; padding: 4px 2px 0 2px; }
QFrame#group { background: #181d24; border: 2px solid #2a3440; border-radius: 14px; }
QFrame#group QLabel { background: transparent; }
QLabel#grouptitle { font-size: 19px; font-weight: bold; color: #9fc4e8; padding: 0 4px; }
QFrame#powerbar QPushButton { font-size: 18px; padding: 4px 8px; }
QPushButton#qsobutton { background: rgba(0, 0, 0, 60); color: #ffffff; font-size: 22px; font-weight: bold;
                        border: 2px solid #c8f0d2; border-radius: 10px; min-height: 40px; min-width: 96px;
                        padding: 2px 14px; }
QPushButton#qsobutton:pressed { background: rgba(0, 0, 0, 120); }
QPushButton[rlog="speaking"] { background: #237a3d; border-color: #49c06a; font-weight: bold; }
QPushButton[rlog="next"] { background: #6b5a14; border-color: %(gold)s; }
QPushButton#roundrow { padding: 0; min-height: 40px; }
QFrame#roundnew { background: #171b21; border: 2px solid %(gold)s; border-radius: 12px; }
QFrame#roundnew QLabel { background: transparent; }
QFrame#roundnew QPushButton { min-height: 38px; padding: 2px 10px; }
QWidget#roundcontrols QPushButton { padding: 4px 8px; }
QWidget#roundcontrols QPushButton#ptt { min-width: 140px; }
QPushButton#roundrow QLabel { background: transparent; font-size: 20px; }
QLabel#roundcall { font-weight: bold; }
QLabel#roundabout { color: #d6dde3; }
QFrame#roundspeaking { background: #1b1f24; border-radius: 12px; }
QFrame#roundspeaking[active="rx"] { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #237a3d, stop:1 #17522a); }
QFrame#roundspeaking[active="tx"] { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b02c2c, stop:1 #761d1d); }
QFrame#roundspeaking QLabel { background: transparent; }
QLabel#roundbigcall { font-size: 30px; font-weight: bold; padding-right: 10px; }
QLabel#roundbigabout { font-size: 22px; }
QLabel#roundbigtime { font-size: 28px; font-weight: bold; }
QLabel#roundnext { font-size: 17px; color: %(gold)s; }
QLabel#qsophoto { background: #1e2530; border: 2px solid #4a6a8a; border-radius: 10px; color: #8a94a0; }
QLabel#qsobigphoto { background: #000000; }
QLabel#qsocall { font-size: 40px; font-weight: bold; color: #ffffff; }
QLabel#qsoname { font-size: 26px; color: #e8edf2; }
QLabel#qsoextra { color: #c8d0da; }
QLabel#qsospeaking { font-size: 22px; padding: 4px 10px; border-radius: 8px; }
QLabel#qsospeaking[active="rx"] { background: #237a3d; color: #ffffff; }
QPushButton#tab { background: #161a20; color: #9aa4ae; border: 2px solid #2c3540; border-bottom: 2px solid #4a6a8a;
                  border-top-left-radius: 12px; border-top-right-radius: 12px; border-bottom-left-radius: 0px;
                  border-bottom-right-radius: 0px; padding: 2px 26px; min-width: 190px; min-height: 46px; }
QPushButton#tab:checked { background: #1e2530; color: #ffffff; font-weight: bold; border-color: #4a6a8a;
                          border-bottom: 2px solid #1e2530; }
QPushButton#tab:focus { border-top: 3px solid %(gold)s; border-left: 3px solid %(gold)s; border-right: 3px solid %(gold)s; }
QWidget#tabside QPushButton { min-height: 54px; }
QPushButton[compact="true"] { min-height: 52px; }
QFrame#tabrest { background: transparent; border: none; border-bottom: 2px solid #4a6a8a; }
QFrame#tabrest QLabel { background: transparent; }
QFrame#tabpanel { background: #1e2530; border: 2px solid #4a6a8a; border-top: none;
                  border-bottom-left-radius: 12px; border-bottom-right-radius: 12px; }
QFrame#tabpanel QScrollArea, QWidget#tabview, QFrame#tabpanel QWidget#scrolllist, QWidget#tabside {
    background: #1e2530; }
QFrame#history { background: #182230; border: 2px solid #2c3d52; border-radius: 12px; }
QFrame#history QLabel { background: transparent; }
QLabel#historyhead { font-size: 18px; font-weight: bold; color: #9fc3e6; }
QLabel#historyage { color: #9aa8b6; }
QScrollArea#historyarea, QWidget#historyrows { background: transparent; border: none; }
QPushButton#small { font-size: 18px; }
QScrollArea { border: none; }
QScrollBar:vertical { background: #171b21; width: 12px; border-radius: 6px; }
QScrollBar::handle:vertical { background: #4a525c; border-radius: 6px; min-height: 40px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QProgressBar { border: 1px solid #3a424c; border-radius: 8px; min-height: 26px; text-align: center; }
QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2f6fae, stop:1 #4f9be0);
                      border-radius: 7px; }
QProgressBar#slider { border: 2px solid #3a424c; border-radius: 12px; min-height: 52px; }
QProgressBar#slider:focus { border: 3px solid %(gold)s; }
QProgressBar#slider[editing="true"] { border: 3px solid #2ecc71; }
QLineEdit { background: #1b1f24; border: 2px solid #3a424c; border-radius: 10px; padding: 6px 10px;
            min-height: 44px; }
QLineEdit:focus { border-color: %(gold)s; }
QLabel#menutitle { font-size: 34px; font-weight: bold; }
QLabel#menustatus { font-size: 22px; color: #2ecc71; font-weight: bold; }
QToolButton#tile { border: 3px solid #3c434c; border-radius: 16px; font-size: 22px; font-weight: bold;
                   padding: 8px; color: #ffffff; min-height: 150px; }
QToolButton#tile:focus { border: 4px solid %(gold)s; }
QToolButton#tile:pressed { border: 4px solid #ffffff; }
QToolButton#tile:disabled { color: #6b737c; }
""" % {
    "touch": TOUCH_HEIGHT, "gold": GOLD,
    "keys": _gradient(*TILE_COLORS["keys"]), "favorites": _gradient(*TILE_COLORS["favorites"]),
} + _tile_rules() + "\n"
