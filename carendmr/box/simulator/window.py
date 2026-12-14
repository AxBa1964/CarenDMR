"""Fenster des Box-Simulators: Tastenfeld, Statusbild (wie HDMI) und Protokoll.

Bedienung wie an der Box: Taste drücken und loslassen – kurz, lang und doppelt
ergeben sich aus der echten Drückzeit. Kombinationen (z. B. ◀ + ▶, Info + Kreis)
mit der PC-Tastatur (mehrere Tasten gleichzeitig) oder per Rechtsklick: Eine
Taste rastet ein (bleibt gedrückt), bis man sie noch einmal rechts anklickt.
"""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QImage, QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from carendmr.box.keypad.controller import FAV, INFO, LOUDER, NEXT, POWER, PREV, PTT, QUIETER, X

from .hardware import SimBridge

# Taste → (Beschriftung, PC-Tastatur-Hinweis)
KEY_LABELS: dict[str, tuple[str, str]] = {
    FAV[0]: ("1", "1"), FAV[1]: ("2", "2"), FAV[2]: ("3", "3"), FAV[3]: ("4", "4"),
    PREV: ("◀", "←"), NEXT: ("▶", "→"),
    LOUDER: ("+", "+ / ↑"), QUIETER: ("−", "− / ↓"),
    INFO: ("• Info", "I"), X: ("X", "X"),
    POWER: ("◯", "K / Enter"), PTT: ("PTT", "Leertaste"),
}

# PC-Taste → Box-Taste
KEYBOARD: dict[int, str] = {
    Qt.Key_1: FAV[0], Qt.Key_2: FAV[1], Qt.Key_3: FAV[2], Qt.Key_4: FAV[3],
    Qt.Key_Left: PREV, Qt.Key_Right: NEXT,
    Qt.Key_Plus: LOUDER, Qt.Key_Up: LOUDER,
    Qt.Key_Minus: QUIETER, Qt.Key_Down: QUIETER,
    Qt.Key_I: INFO, Qt.Key_X: X,
    Qt.Key_K: POWER, Qt.Key_Return: POWER, Qt.Key_Enter: POWER,
    Qt.Key_Space: PTT,
}

# Statusbild verkleinert (Box-Display 1024 × 600).
DISPLAY_WIDTH, DISPLAY_HEIGHT = 512, 300

HELP_TEXT = (
    "Kurz/lang/doppelt wie an der Box (lang = 3 s beim Kreis). Kombinationen: "
    "mehrere PC-Tasten gleichzeitig halten oder eine Box-Taste per Rechtsklick einrasten. "
    "Beispiele: ◀ + ▶ halten = Sprachbefehl, + und − = AGC, X halten = Talkgroup eingeben, "
    "X doppelt = Netz wechseln, ◯ lang = Box „ausschalten“ (nur die Software, nicht der PC)."
)


class _Signals(QObject):
    log = Signal(str)
    announce = Signal(str)
    image = Signal(object)
    vibrate = Signal()
    ready = Signal()
    power_off = Signal()
    finished = Signal(int)


# Messwerte je FM-Sendung (Pegel, Dauer) kommen als INFO von diesem Logger.
TX_REPORT_LOGGER = "carendmr.box.fm.tx"


class _QtLogHandler(logging.Handler):
    def __init__(self, emit) -> None:
        super().__init__(level=logging.INFO)
        self._emit_text = emit

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if record.name == TX_REPORT_LOGGER:
                self._emit_text(f"📏 {record.getMessage()}")
            elif record.levelno >= logging.WARNING:
                self._emit_text(f"Warnung: {record.getMessage()}")
        except Exception:
            pass


class BoxSimulatorWindow(QMainWindow):
    def __init__(self, bridge: SimBridge, *, title_extra: str = "") -> None:
        super().__init__()
        self._bridge = bridge
        self._signals = _Signals()
        self._buttons: dict[str, QPushButton] = {}
        self._latched: set[str] = set()
        self._closing = False
        self.setWindowTitle("CarenDMR-Box Simulator" + (f" – {title_extra}" if title_extra else ""))

        s = self._signals
        s.log.connect(self._append_log)
        s.announce.connect(lambda text: self._append_log(f"🔊 {text}"))
        s.image.connect(self._show_image)
        s.vibrate.connect(self._flash_vibration)
        s.ready.connect(self._on_ready)
        s.power_off.connect(self._on_power_off)
        s.finished.connect(self._on_finished)
        bridge.on_log = s.log.emit
        bridge.on_announce = s.announce.emit
        bridge.on_image = s.image.emit
        bridge.on_vibrate = s.vibrate.emit
        bridge.on_ready = s.ready.emit
        bridge.on_power_off = s.power_off.emit
        self._log_handler = _QtLogHandler(s.log.emit)
        logging.getLogger("carendmr.box").addHandler(self._log_handler)

        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_state)
        self._timer.start(500)

    # ------------------------------------------------------------ Aufbau
    def _make_button(self, key: str, *, big: bool = False) -> QPushButton:
        label, hint = KEY_LABELS[key]
        button = QPushButton(f"{label}\n[{hint}]")
        button.setFocusPolicy(Qt.NoFocus)   # Tastatur geht an das Fenster, nicht an Knöpfe
        button.setAccessibleName(f"Box-Taste {label}")
        if big:
            button.setFixedSize(150, 150)
        else:
            button.setMinimumSize(96, 64)
        font = QFont()
        font.setPointSize(16 if big else 13)
        font.setBold(True)
        button.setFont(font)
        if big:
            button.setStyleSheet("QPushButton { border-radius: 75px; border: 3px solid #555; }"
                                 "QPushButton:pressed, QPushButton[latched=\"true\"]"
                                 " { background: #f0c040; }")
        else:
            button.setStyleSheet("QPushButton:pressed, QPushButton[latched=\"true\"]"
                                 " { background: #f0c040; }")
        button.pressed.connect(lambda k=key: self._mouse_press(k))
        button.released.connect(lambda k=key: self._mouse_release(k))
        button.setContextMenuPolicy(Qt.CustomContextMenu)
        button.customContextMenuRequested.connect(lambda _pos, k=key: self._toggle_latch(k))
        self._buttons[key] = button
        return button

    def _build(self) -> None:
        central = QWidget()
        root = QHBoxLayout(central)

        left = QVBoxLayout()
        self._state = QLabel("Box startet …")
        self._state.setFont(QFont("", 13, QFont.Bold))
        left.addWidget(self._state)

        pad = QGridLayout()
        for column, key in enumerate(FAV):
            pad.addWidget(self._make_button(key), 0, column)
        pad.addWidget(self._make_button(PREV), 1, 0)
        pad.addWidget(self._make_button(INFO), 1, 1, 1, 2)
        pad.addWidget(self._make_button(NEXT), 1, 3)
        pad.addWidget(self._make_button(QUIETER), 2, 0)
        pad.addWidget(self._make_button(X), 2, 1, 1, 2)
        pad.addWidget(self._make_button(LOUDER), 2, 3)
        left.addLayout(pad)

        bottom = QHBoxLayout()
        ptt = self._make_button(PTT)
        ptt.setMinimumSize(150, 150)
        bottom.addWidget(ptt)
        bottom.addWidget(self._make_button(POWER, big=True))
        left.addLayout(bottom)

        self._vibration = QLabel("")
        self._vibration.setAlignment(Qt.AlignCenter)
        left.addWidget(self._vibration)
        help_label = QLabel(HELP_TEXT)
        help_label.setWordWrap(True)
        help_label.setMaximumWidth(460)
        left.addWidget(help_label)
        left.addStretch(1)
        root.addLayout(left)

        right = QVBoxLayout()
        right.addWidget(QLabel("Statusanzeige (wie HDMI-Display der Box):"))
        self._display = QLabel("noch kein Bild")
        self._display.setAlignment(Qt.AlignCenter)
        self._display.setFixedSize(DISPLAY_WIDTH, DISPLAY_HEIGHT)
        self._display.setStyleSheet("background: #111; color: #aaa;")
        right.addWidget(self._display)
        right.addWidget(QLabel("Ansagen und Meldungen:"))
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setAccessibleName("Ansagen und Meldungen")
        self._log.setMaximumBlockCount(2000)
        right.addWidget(self._log, 1)
        root.addLayout(right, 1)

        self.setCentralWidget(central)
        self._set_enabled(False)

    def _set_enabled(self, enabled: bool) -> None:
        for button in self._buttons.values():
            button.setEnabled(enabled)

    # ------------------------------------------------------------ Tasten
    def _mouse_press(self, key: str) -> None:
        if key not in self._latched:
            self._bridge.press(key)

    def _mouse_release(self, key: str) -> None:
        if key not in self._latched:
            self._bridge.release(key)

    def _toggle_latch(self, key: str) -> None:
        button = self._buttons[key]
        if key in self._latched:
            self._latched.discard(key)
            self._bridge.release(key)
            button.setProperty("latched", False)
        else:
            self._latched.add(key)
            self._bridge.press(key)
            button.setProperty("latched", True)
        button.style().unpolish(button)
        button.style().polish(button)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = KEYBOARD.get(event.key())
        if key is None:
            super().keyPressEvent(event)
            return
        if not event.isAutoRepeat() and self._bridge.ready:
            self._bridge.press(key)
            self._buttons[key].setDown(True)
        event.accept()

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        key = KEYBOARD.get(event.key())
        if key is None:
            super().keyReleaseEvent(event)
            return
        if not event.isAutoRepeat() and key not in self._latched:
            self._bridge.release(key)
            self._buttons[key].setDown(False)
        event.accept()

    def focusOutEvent(self, event) -> None:  # Fenster verlassen: nichts „hängt“ gedrückt
        self._release_unlatched()
        super().focusOutEvent(event)

    def changeEvent(self, event) -> None:
        if event.type() == event.Type.ActivationChange and not self.isActiveWindow():
            self._release_unlatched()
        super().changeEvent(event)

    def _release_unlatched(self) -> None:
        for key, button in self._buttons.items():
            if key not in self._latched and self._bridge.is_pressed(key):
                self._bridge.release(key)
                button.setDown(False)

    # ------------------------------------------------------- Rückmeldungen
    def _append_log(self, text: str) -> None:
        self._log.appendPlainText(f"{time.strftime('%H:%M:%S')}  {text}")

    def _show_image(self, image) -> None:
        try:
            rgba = image.convert("RGBA")
            data = rgba.tobytes("raw", "RGBA")
            qimage = QImage(data, rgba.width, rgba.height, QImage.Format_RGBA8888).copy()
            pixmap = QPixmap.fromImage(qimage).scaled(
                DISPLAY_WIDTH, DISPLAY_HEIGHT, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._display.setPixmap(pixmap)
        except Exception as error:
            self._display.setText(f"Bild nicht darstellbar: {error}")

    def _flash_vibration(self) -> None:
        self._vibration.setText("〰 Vibration 〰")
        self._vibration.setStyleSheet("background: #f0c040; font-weight: bold;")
        QTimer.singleShot(400, lambda: (self._vibration.setText(""),
                                        self._vibration.setStyleSheet("")))

    def _on_ready(self) -> None:
        self._set_enabled(True)
        self._append_log("Box läuft – Tasten aktiv.")

    def _on_power_off(self) -> None:
        self._set_enabled(False)
        self._state.setText("Box ausgeschaltet (Simulator)")

    def _on_finished(self, code: int) -> None:
        self._set_enabled(False)
        self._append_log(f"Box-Software beendet (Code {code}). Fenster kann geschlossen werden.")
        self._state.setText("Box aus")

    def _refresh_state(self) -> None:
        if self._bridge.context and not self._bridge.stop_event.is_set():
            self._state.setText(self._bridge.network_label())

    # ------------------------------------------------------------ Schließen
    def notify_finished(self, code: int) -> None:
        """Aus dem Box-Thread: Box-Software ist beendet."""
        self._signals.finished.emit(code)

    def log(self, text: str) -> None:
        """Thread-sicher ins Protokoll schreiben."""
        self._signals.log.emit(text)

    def closeEvent(self, event) -> None:
        self._timer.stop()
        logging.getLogger("carendmr.box").removeHandler(self._log_handler)
        self._closing = True
        self._bridge.release_all()
        self._bridge.stop_event.set()
        super().closeEvent(event)
