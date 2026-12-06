"""Gemeinsame Dialoge von DigiFunk (Qt): Ziffernfeld, Rückfrage, Auswahlliste, Seite.

Alles ist mit Touch, Tastatur und später dem Drehregler bedienbar: Pfeil
hoch/runter (bzw. Drehen) wandert durch die Schaltflächen, Enter bestätigt,
Esc (bzw. lang Drücken) geht zurück.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QScroller,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.i18n import tr
from carendmr.digifunk.style import MAX_TALKGROUP_DIGITS, STYLE


class NumberPad(QDialog):
    """Ziffernfeld für die Talkgroup-Eingabe (Touch, Tastatur, später Mikrofon)."""

    def __init__(self, parent: QWidget | None, language: str, first_digit: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("enter_tg", language))
        self.setModal(True)
        self.value = first_digit[:MAX_TALKGROUP_DIGITS]
        layout = QVBoxLayout(self)
        self.display = QLabel(self.value or "–")
        self.display.setObjectName("channel")
        self.display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(QLabel(tr("enter_tg", language)))
        layout.addWidget(self.display)
        grid = QGridLayout()
        for index, digit in enumerate("123456789"):
            grid.addWidget(self._digit_button(digit), index // 3, index % 3)
        delete = QPushButton(tr("delete", language))
        delete.clicked.connect(self.delete_digit)
        grid.addWidget(delete, 3, 0)
        grid.addWidget(self._digit_button("0"), 3, 1)
        ok = QPushButton(tr("ok", language))
        ok.clicked.connect(self.accept)
        grid.addWidget(ok, 3, 2)
        layout.addLayout(grid)
        cancel = QPushButton(tr("cancel", language))
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)

    def _digit_button(self, digit: str) -> QPushButton:
        button = QPushButton(digit)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda: self.add_digit(digit))
        return button

    def add_digit(self, digit: str) -> None:
        if len(self.value) < MAX_TALKGROUP_DIGITS:
            self.value += digit
            self.display.setText(self.value)

    def delete_digit(self) -> None:
        self.value = self.value[:-1]
        self.display.setText(self.value or "–")

    def talkgroup(self) -> int | None:
        return int(self.value) if self.value.isdigit() and int(self.value) > 0 else None

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        text = event.text()
        if text.isdigit():
            self.add_digit(text)
        elif event.key() == Qt.Key.Key_Backspace:
            self.delete_digit()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.accept()
        else:
            super().keyPressEvent(event)


def make_scroll(layout_parent) -> tuple[QScrollArea, QVBoxLayout]:
    """Senkrechte Liste, die mit dem Finger geschoben werden kann."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QWidget()
    column = QVBoxLayout(inner)
    column.setContentsMargins(0, 0, 6, 0)
    area.setWidget(inner)
    try:
        QScroller.grabGesture(area.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    except Exception:  # Touch-Schieben ist Komfort, kein Muss
        pass
    layout_parent.addWidget(area, 1)
    return area, column


class FocusDialog(QDialog):
    """Pfeil hoch/runter wie Tab; die fokussierte Schaltfläche bleibt sichtbar."""

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Down:
            self.focusNextPrevChild(True)
            self._ensure_visible()
            return
        if event.key() == Qt.Key.Key_Up:
            self.focusNextPrevChild(False)
            self._ensure_visible()
            return
        super().keyPressEvent(event)

    def _ensure_visible(self) -> None:
        widget = self.focusWidget()
        if widget is None:
            return
        for area in self.findChildren(QScrollArea):
            if area.widget() is not None and area.widget().isAncestorOf(widget):
                area.ensureWidgetVisible(widget)


class ConfirmDialog(FocusDialog):
    """Rückfrage mit großen Ja/Nein-Flächen (Nein hat den Fokus)."""

    def __init__(self, parent: QWidget | None, language: str, question: str) -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        text = QLabel(question)
        text.setWordWrap(True)
        layout.addWidget(text)
        row = QHBoxLayout()
        self.yes_button = QPushButton(tr("yes", language))
        self.no_button = QPushButton(tr("no", language))
        self.yes_button.clicked.connect(self.accept)
        self.no_button.clicked.connect(self.reject)
        row.addWidget(self.yes_button)
        row.addWidget(self.no_button)
        layout.addLayout(row)
        self.no_button.setFocus()

    @classmethod
    def ask(cls, parent: QWidget | None, language: str, question: str) -> bool:
        return cls(parent, language, question).exec() == QDialog.DialogCode.Accepted


class ChoiceDialog(FocusDialog):
    """Auswahlliste aus großen Schaltflächen; ``choice`` ist der gewählte Schlüssel."""

    def __init__(self, parent: QWidget | None, language: str, title: str,
                 options: list[tuple[str, str]], current: str = "") -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(STYLE)
        self.choice = ""
        self.resize(700, 520)
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("title")
        layout.addWidget(heading)
        _area, column = make_scroll(layout)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in options:
            button = QPushButton(("✓ " if key == current else "") + label)
            button.clicked.connect(lambda _=False, k=key: self._choose(k))
            column.addWidget(button)
            self.buttons[key] = button
        column.addStretch(1)
        cancel = QPushButton(tr("cancel", language))
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)
        first = self.buttons.get(current) or next(iter(self.buttons.values()), cancel)
        first.setFocus()

    def _choose(self, key: str) -> None:
        self.choice = key
        self.accept()


class Page(FocusDialog):
    """Menüseite im Vollbild-Format: Titel, Meldung, Inhalt, „Zurück“."""

    def __init__(self, parent: QWidget | None, language: str, title: str) -> None:
        super().__init__(parent)
        self.language = language
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(STYLE)
        self.resize(1024, 600)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 8)
        head = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setObjectName("title")
        self.message_label = QLabel()
        self.message_label.setObjectName("message")
        self.message_label.setWordWrap(True)
        head.addWidget(self.title_label)
        head.addWidget(self.message_label, 1)
        outer.addLayout(head)
        self.body = QHBoxLayout()
        outer.addLayout(self.body, 1)
        self.footer = QHBoxLayout()
        self.back_button = QPushButton(tr("back", language))
        self.back_button.clicked.connect(self.reject)
        self.footer.addWidget(self.back_button, 1)
        outer.addLayout(self.footer)

    def add_footer_button(self, button: QPushButton) -> None:
        """Kleine Zusatzknöpfe unten neben „Zurück“."""
        self.footer.addWidget(button)

    def show_message(self, text: str) -> None:
        self.message_label.setText(text)

    def show_fullscreen_like(self, parent: QWidget | None) -> None:
        if parent is not None and parent.isFullScreen():
            self.setWindowState(Qt.WindowState.WindowFullScreen)
