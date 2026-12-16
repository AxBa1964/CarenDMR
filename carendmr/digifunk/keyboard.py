"""Eigene Bildschirmtastatur von DigiFunk (Entscheidung 04.12.2026).

Für Rufzeichen, DMR-ID und Hotspot-Kennwort am Touchscreen. Läuft in der
eigenen Oberfläche, unabhängig von einer Tastatur des Desktops. Eine
angesteckte USB-Tastatur funktioniert im Eingabefeld gleichzeitig.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.i18n import tr
from carendmr.digifunk.style import SCREEN_HEIGHT, SCREEN_WIDTH, STYLE

KEY_HEIGHT = 46        # Pi 12.12.: bei 58 rutschten OK/Abbrechen unter den Rand (636 > 600 px)
LETTER_ROWS = {
    "de": ("1234567890", "qwertzuiopü", "asdfghjklöä", "yxcvbnm-."),
    "en": ("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm-."),
}
SYMBOL_ROWS = ("1234567890", "!@#$%&*()?", "-_=+/\\:;'\"", ",.<>[]{}|~")
DIGIT_ROWS = ("123", "456", "789")
SHIFT = "⇧"
BACKSPACE = "⌫"


class TouchLineEdit(QLineEdit):
    """Eingabefeld für die DigiFunk-Tastatur – ohne Bildschirmtastatur des Desktops (0.2.1.297).

    Ein normales Feld meldet dem Desktop „hier wird Text eingegeben“ (Eingabemethode);
    der Pi-Desktop blendet dann seine eigene Tastatur über die von DigiFunk. Ohne
    ``WA_InputMethodEnabled`` bleibt sie weg; eine USB-Tastatur geht weiter (normale
    Tastenereignisse). Qt schaltet das Merkmal bei ``setEchoMode`` wieder ein – darum
    hier nach jedem Umschalten und bei jedem Fokus erneut aus.

    0.2.1.301: Das Merkmal allein reicht unter Wayland nicht – Qt fragt das Feld
    „Texteingabe?“ (``ImEnabled``) und ``QWidget`` antwortet trotzdem „ja“. Darum
    beantwortet ``inputMethodQuery`` diese Frage hier immer mit „nein“.
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._no_desktop_keyboard()

    def _no_desktop_keyboard(self) -> None:
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, False)

    def setEchoMode(self, mode) -> None:  # noqa: N802
        super().setEchoMode(mode)
        self._no_desktop_keyboard()

    def focusInEvent(self, event) -> None:  # noqa: N802
        self._no_desktop_keyboard()
        super().focusInEvent(event)

    def inputMethodQuery(self, query):  # noqa: N802
        if query == Qt.InputMethodQuery.ImEnabled:
            return False                 # Desktop-Tastatur nicht einblenden (0.2.1.301)
        return super().inputMethodQuery(query)


class ScreenKeyboard(QWidget):
    """Tasten schreiben in ein ``QLineEdit``; die Tasten selbst nehmen keinen Fokus."""

    def __init__(self, target: QLineEdit, language: str = "de", *, digits_only: bool = False,
                 caps: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.target = target
        self.language = language if language in LETTER_ROWS else "de"
        self.digits_only = digits_only
        # 0.2.1.271: Rufzeichen – Buchstaben immer groß, Umschalttaste entfällt.
        self.caps = caps
        self.shift = False
        self.symbols = False
        self.grid = QGridLayout(self)
        self.grid.setSpacing(4)
        self.keys: dict[str, QPushButton] = {}
        self.rebuild()

    def _button(self, text: str, slot) -> QPushButton:
        button = QPushButton(text)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setMinimumHeight(KEY_HEIGHT)
        button.setStyleSheet(f"min-height: {KEY_HEIGHT}px; padding: 2px 4px;")
        button.clicked.connect(slot)
        return button

    def rebuild(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.keys = {}
        if self.digits_only:
            rows = DIGIT_ROWS
        elif self.symbols:
            rows = SYMBOL_ROWS
        else:
            rows = LETTER_ROWS[self.language]
        width = max(len(row) for row in rows)
        for r, row in enumerate(rows):
            for c, char in enumerate(row):
                text = char.upper() if (self.shift or self.caps) and not self.symbols else char
                button = self._button(text, lambda _=False, t=text: self.type_text(t))
                self.grid.addWidget(button, r, c)
                self.keys[text] = button
        bottom = len(rows)
        if self.digits_only:
            self.grid.addWidget(self._button("0", lambda: self.type_text("0")), bottom, 1)
            self.keys["0"] = self.grid.itemAtPosition(bottom, 1).widget()
            back = self._button(BACKSPACE, self.backspace)
            self.grid.addWidget(back, bottom, 2)
            self.keys[BACKSPACE] = back
            return
        shift = self._button(SHIFT, self.toggle_shift)
        shift.setCheckable(True)
        shift.setChecked(self.shift or self.caps)
        shift.setEnabled(not self.caps)
        mode = self._button("abc" if self.symbols else "?123", self.toggle_symbols)
        space = self._button(tr("kbd.space", self.language), lambda: self.type_text(" "))
        back = self._button(BACKSPACE, self.backspace)
        self.grid.addWidget(shift, bottom, 0, 1, 2)
        self.grid.addWidget(mode, bottom, 2, 1, 2)
        self.grid.addWidget(space, bottom, 4, 1, max(1, width - 6))
        self.grid.addWidget(back, bottom, max(5, width - 2), 1, 2)
        self.keys.update({SHIFT: shift, "?123": mode, " ": space, BACKSPACE: back})

    def type_text(self, text: str) -> None:
        self.target.insert(text)
        if self.shift:
            self.shift = False   # Umschalten gilt für einen Buchstaben
            self.rebuild()

    def backspace(self) -> None:
        self.target.backspace()

    def toggle_shift(self) -> None:
        self.shift = not self.shift
        self.rebuild()

    def toggle_symbols(self) -> None:
        self.symbols = not self.symbols
        self.shift = False
        self.rebuild()


class TextEntryDialog(QDialog):
    """Eingabefeld mit Bildschirmtastatur, OK und Abbrechen."""

    def __init__(self, parent: QWidget | None, language: str, title: str, text: str = "", *,
                 password: bool = False, digits_only: bool = False, max_length: int = 64,
                 uppercase: bool = False) -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(STYLE)
        self.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
        self._uppercase = uppercase
        self._password = password
        self.language = language
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("title")
        from carendmr.digifunk.look import page_header

        layout.addWidget(page_header("dialog", heading, icon="keyboard"))
        row = QHBoxLayout()
        self.edit = TouchLineEdit(text)
        self.edit.setMaxLength(max_length)
        self.edit.setMinimumHeight(56)
        self.edit.setStyleSheet("font-size: 26px; padding: 4px;")
        if password:
            self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        if uppercase:
            self.edit.textChanged.connect(self._to_upper)
        row.addWidget(self.edit, 1)
        if password:
            self.show_button = QPushButton(tr("kbd.show", language))
            self.show_button.setCheckable(True)
            self.show_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.show_button.toggled.connect(self._toggle_visible)
            row.addWidget(self.show_button)
        layout.addLayout(row)
        self.keyboard = ScreenKeyboard(self.edit, language, digits_only=digits_only)
        layout.addWidget(self.keyboard, 1)
        buttons = QHBoxLayout()
        cancel = QPushButton(tr("cancel", language))
        cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        cancel.clicked.connect(self.reject)
        ok = QPushButton(tr("ok", language))
        ok.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        layout.addLayout(buttons)
        if digits_only:
            self.edit.textChanged.connect(self._digits)
        self.edit.returnPressed.connect(self.accept)
        self.edit.setFocus()

    def showEvent(self, event) -> None:  # noqa: N802
        from carendmr.digifunk.look import apply_look

        apply_look(self, self.language)
        super().showEvent(event)

    def _to_upper(self, text: str) -> None:
        if text != text.upper():
            position = self.edit.cursorPosition()
            self.edit.setText(text.upper())
            self.edit.setCursorPosition(position)

    def _digits(self, text: str) -> None:
        cleaned = "".join(ch for ch in text if ch.isdigit())
        if cleaned != text:
            self.edit.setText(cleaned)

    def _toggle_visible(self, visible: bool) -> None:
        self.edit.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)

    def value(self) -> str:
        text = self.edit.text()
        if self._uppercase:
            text = text.upper()
        return text if self._password else text.strip()

    @classmethod
    def ask(cls, parent: QWidget | None, language: str, title: str, text: str = "",
            **options) -> str | None:
        dialog = cls(parent, language, title, text, **options)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.value()
        return None
