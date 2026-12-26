"""Gemeinsame Dialoge von DigiFunk (Qt): Ziffernfeld, Rückfrage, Auswahlliste, Seite.

Alles ist mit Touch, Tastatur und später dem Drehregler bedienbar: Pfeil
hoch/runter (bzw. Drehen) wandert durch die Schaltflächen, Enter bestätigt,
Esc (bzw. lang Drücken) geht zurück.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QProgressBar,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.i18n import tr
from carendmr.digifunk.look import apply_look, page_header, ui_icon
from carendmr.digifunk.style import MAX_TALKGROUP_DIGITS, SCREEN_HEIGHT, SCREEN_WIDTH, STYLE


class NumberPad(QDialog):
    """Ziffernfeld für die Talkgroup-Eingabe (Touch, Tastatur, später Mikrofon)."""

    def __init__(self, parent: QWidget | None, language: str, first_digit: str = "",
                 title: str | None = None) -> None:
        super().__init__(parent)
        title = title or tr("enter_tg", language)      # YSF: „Reflektor“/„Raum“ (0.2.1.302)
        self.setWindowTitle(title)
        self.setModal(True)
        self.language = language
        self.value = first_digit[:MAX_TALKGROUP_DIGITS]
        layout = QVBoxLayout(self)
        self.display = QLabel(self.value or "–")
        self.display.setObjectName("display")
        self.display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading = QLabel(title)
        heading.setObjectName("title")
        layout.addWidget(page_header("favorites", heading, icon="keyboard"))
        layout.addWidget(self.display)
        grid = QGridLayout()
        for index, digit in enumerate("123456789"):
            grid.addWidget(self._digit_button(digit), index // 3, index % 3)
        delete = QPushButton(tr("delete", language))
        delete.setIcon(ui_icon("backspace"))          # löscht eine Ziffer – kein Warnrot
        delete.setIconSize(QSize(28, 28))
        delete.setProperty("looked", True)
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

    def showEvent(self, event) -> None:  # noqa: N802
        apply_look(self, self.language)
        super().showEvent(event)

    def _digit_button(self, digit: str) -> QPushButton:
        button = QPushButton(digit)
        button.setObjectName("digit")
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

    def number(self) -> int | None:
        """Eingegebene Zahl, auch 0 (YSF-Raum 0); None ohne Eingabe."""
        return int(self.value) if self.value.isdigit() else None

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


def fit_text(text: str, width: int, measure: Callable[[str], int]) -> str:
    """Vorne Wörter weglassen, bis der Text passt: „Lautstärke 100 %“ → „100 %“.

    So bleibt im schmalen Regler der Hauptansicht immer der Wert sichtbar
    (vorher abgeschnitten zu „tärke 100 %“).
    """
    words = text.split(" ")
    while len(words) > 1 and measure(" ".join(words)) > width:
        words = words[1:]
    return " ".join(words)


class LevelSlider(QProgressBar):
    """Pegel als Schieberegler auf dem blauen Balken (Wunsch 06.12.2026).

    Touch: antippen oder ziehen setzt den Wert. Tastatur: Pfeil links/rechts.
    Drehregler: Balken markiert → Drücken = Wert ändern (Drehen stellt), Drücken = fertig.
    Im Ändern-Modus wirken auch Pfeil hoch/runter (so schickt der Drehregler das Drehen).
    ``on_change(wert)`` stellt den Wert ein und gibt den tatsächlich gesetzten zurück.
    """

    def __init__(self, minimum: int, maximum: int, step: int,
                 on_change: Callable[[int], object], text: Callable[[int], str] | None = None) -> None:
        super().__init__()
        self.setRange(minimum, maximum)
        self.step = max(1, int(step))
        self.on_change = on_change
        self._text = text
        self.editing = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setObjectName("slider")
        self.setMinimumHeight(48)
        self.setTextVisible(False)   # Text zeichnet paintEvent neben den Griff

    def set_level(self, value: int) -> None:
        """Anzeige nachführen (ohne ``on_change``)."""
        value = max(self.minimum(), min(self.maximum(), int(value)))
        self.setValue(value)
        if self._text is not None:
            self.setFormat(self._text(value) + ("  ◀ ▶" if self.editing else ""))

    def change_to(self, value: int) -> None:
        value = max(self.minimum(), min(self.maximum(), int(value)))
        result = self.on_change(value)
        self.set_level(int(result) if isinstance(result, (int, float)) else value)

    def step_by(self, steps: int) -> None:
        self.change_to(self.value() + steps * self.step)

    def set_editing(self, editing: bool) -> None:
        self.editing = editing
        self.setProperty("editing", editing)
        self.style().unpolish(self)
        self.style().polish(self)
        self.set_level(self.value())

    def knob_press(self) -> None:
        self.set_editing(not self.editing)

    def value_at(self, x: float) -> int:
        width = max(1, self.width())
        share = max(0.0, min(1.0, x / width))
        raw = self.minimum() + share * (self.maximum() - self.minimum())
        return int(round(raw / self.step) * self.step) if self.step > 1 else int(round(raw))

    def handle_x(self) -> int:
        span = max(1, self.maximum() - self.minimum())
        return round((self.value() - self.minimum()) / span * self.width())

    def paintEvent(self, event) -> None:  # noqa: N802
        """Balken wie bisher, dazu ein Griff an der Wertstelle (zeigt: hier lässt sich ziehen)."""
        super().paintEvent(event)
        from PySide6.QtGui import QColor, QPainter

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = 14
        x = max(0, min(self.width() - width, self.handle_x() - width // 2))
        color = "#2ecc71" if self.editing else "#e8eaed"
        painter.setPen(QColor("#111418"))
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(x, 2, width, self.height() - 4, 5, 5)
        # Text auf die Seite, auf der der Griff nicht steht.
        painter.setPen(QColor("#e8eaed"))
        painter.setFont(self.font())
        margin = 16
        if self.handle_x() > self.width() / 2:
            area = self.rect().adjusted(margin, 0, -(self.width() - x) - margin, 0)
            align = Qt.AlignmentFlag.AlignLeft
        else:
            area = self.rect().adjusted(x + width + margin, 0, -margin, 0)
            align = Qt.AlignmentFlag.AlignRight
        text = fit_text(self.format(), area.width(), painter.fontMetrics().horizontalAdvance)
        painter.drawText(area, int(align | Qt.AlignmentFlag.AlignVCenter), text)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.setFocus()
        self.change_to(self.value_at(event.position().x()))

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.change_to(self.value_at(event.position().x()))

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        if key == Qt.Key.Key_Right or (self.editing and key == Qt.Key.Key_Down):
            self.step_by(1)
        elif key == Qt.Key.Key_Left or (self.editing and key == Qt.Key.Key_Up):
            self.step_by(-1)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.knob_press()
        elif key == Qt.Key.Key_Escape and self.editing:
            self.set_editing(False)
        else:
            event.ignore()
            return
        event.accept()

    def focusOutEvent(self, event) -> None:  # noqa: N802
        if self.editing:
            self.set_editing(False)
        super().focusOutEvent(event)


class _FitWidth(QObject):
    """Hält den Inhalt einer Liste genau so breit wie den sichtbaren Bereich (0.2.1.313).

    Sonst ist eine lange Zeile breiter als die Spalte: Die Liste lässt sich mit dem
    Finger seitlich schieben, und beim Drehen rutscht der Ausschnitt nach rechts –
    links fehlt dann das Rufzeichen (Pi-Test 11.12.2026). Zu lange Zeilen werden
    jetzt rechts abgeschnitten; Listenknöpfe sind linksbündig, der Anfang bleibt sichtbar.
    """

    def __init__(self, area: QScrollArea, inner: QWidget) -> None:
        super().__init__(area)
        self._area = area
        self._inner = inner

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            self.fit()
        return False

    def fit(self) -> None:
        width = self._area.viewport().width()
        if width > 0 and self._inner.maximumWidth() != width:
            self._inner.setMinimumWidth(0)
            self._inner.setMaximumWidth(width)


class _DragScroll(QObject):
    """Liste mit dem Finger (oder der Maus) senkrecht schieben – auch auf Knöpfen (0.2.1.321).

    Pi-Test 12.12.2026: Mit ``QScroller`` ließ sich „Funktion wählen“ und „Tasten belegen“ am
    Touch-Display nicht schieben. Der Filter sitzt auf dem sichtbaren Bereich und allen Knöpfen
    der Liste: Wandert der Finger mehr als ``THRESHOLD`` Pixel, schiebt er die Liste und der
    Knopf löst beim Loslassen nicht aus; ein kurzes Antippen bleibt ein normaler Klick.
    """

    THRESHOLD = 14

    def __init__(self, area: QScrollArea) -> None:
        super().__init__(area)
        self._area = area
        self._start_y: float | None = None
        self._start_value = 0
        self.dragging = False

    def watch(self, widget: QWidget) -> None:
        widget.installEventFilter(self)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.ChildAdded:
            child = event.child()
            if isinstance(child, QWidget):
                self.watch(child)
            return False
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._start_y = event.globalPosition().y()
            self._start_value = self._area.verticalScrollBar().value()
            self.dragging = False
            return False
        if kind == QEvent.Type.MouseMove and self._start_y is not None:
            delta = event.globalPosition().y() - self._start_y
            if not self.dragging and abs(delta) >= self.THRESHOLD:
                self.dragging = True
                if hasattr(watched, "setDown"):
                    watched.setDown(False)         # angefangener Druck wird kein Klick
            if self.dragging:
                self._area.verticalScrollBar().setValue(int(self._start_value - delta))
                return True
            return False
        if kind == QEvent.Type.MouseButtonRelease and self._start_y is not None:
            self._start_y = None
            if self.dragging:
                self.dragging = False
                if hasattr(watched, "setDown"):
                    watched.setDown(False)
                return True                         # kein Klick nach dem Schieben
        return False


def make_scroll(layout_parent) -> tuple[QScrollArea, QVBoxLayout]:
    """Senkrechte Liste, die mit dem Finger geschoben werden kann – nur senkrecht."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QWidget()
    inner.setObjectName("scrolllist")
    column = QVBoxLayout(inner)
    column.setContentsMargins(0, 0, 6, 0)
    area.setWidget(inner)
    fitter = _FitWidth(area, inner)
    area.viewport().installEventFilter(fitter)
    # 0.2.1.321: eigener Schiebe-Filter statt QScroller (der am Pi-Touch nicht griff)
    dragger = _DragScroll(area)
    dragger.watch(area.viewport())
    area.dragger = dragger
    layout_parent.addWidget(area, 1)
    return area, column


class FocusDialog(QDialog):
    """Pfeil hoch/runter wie Tab; die fokussierte Schaltfläche bleibt sichtbar.

    Beim Zeigen bekommen alle Knöpfe Symbol und Rolle (``look.apply_look``).
    """

    def showEvent(self, event) -> None:  # noqa: N802
        apply_look(self, getattr(self, "language", "de"))
        super().showEvent(event)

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
        self.language = language
        self.setModal(True)
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        sign = QLabel()
        sign.setPixmap(ui_icon("question").pixmap(56, 56))
        sign.setFixedSize(56, 56)
        text = QLabel(question)
        text.setObjectName("question")
        text.setWordWrap(True)
        top.addWidget(sign, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(text, 1)
        layout.addLayout(top)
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
    def ask(cls, parent: QWidget | None, language: str, question: str,
            timeout_seconds: float | None = None) -> bool:
        """Ja/Nein; mit ``timeout_seconds`` gilt Schweigen nach der Zeit als Nein (0.2.1.443)."""
        dialog = cls(parent, language, question)
        if timeout_seconds:
            QTimer.singleShot(int(float(timeout_seconds) * 1000), dialog.reject)
        return dialog.exec() == QDialog.DialogCode.Accepted


class StationDialog(FocusDialog):
    """Große Rückfrage zu einer Station (0.2.1.317): QSO loggen, Funkfreund.

    Zeigt Rufzeichen, Name, Ort, Locator, Land, TG und Uhrzeit. Mit ``qrz``/``adif``
    (True/False = Haken gesetzt/nicht gesetzt, None = Haken nicht zeigen) lassen sich
    die Logbuch-Ziele je QSO abwählen. Nach „Ja“ stehen sie in ``use_qrz``/``use_adif``.
    """

    def __init__(self, parent: QWidget | None, language: str, title: str, lines: list[str], *,
                 qrz: bool | None = None, adif: bool | None = None, qrz_hint: str = "",
                 qrz_text: str = "") -> None:
        super().__init__(parent)
        self.language = language
        self.setModal(True)
        self.setStyleSheet(STYLE)
        self.resize(900, 460)
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        sign = QLabel()
        sign.setPixmap(ui_icon("question").pixmap(56, 56))
        sign.setFixedSize(56, 56)
        heading = QLabel(title)
        heading.setObjectName("question")
        heading.setWordWrap(True)
        top.addWidget(sign, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(heading, 1)
        layout.addLayout(top)
        self.details = QLabel("\n".join(line for line in lines if line))
        self.details.setObjectName("question")
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        boxes = QHBoxLayout()
        self._qrz_shown = qrz is not None
        self.qrz_button = QPushButton()
        self.adif_button = QPushButton()
        for button, value, text in ((self.qrz_button, qrz, qrz_text or tr("log.box_qrz", language)),
                                    (self.adif_button, adif, tr("log.box_adif", language))):
            button.setCheckable(True)
            button.setChecked(bool(value))
            button.setVisible(value is not None)
            button.toggled.connect(lambda on, b=button, t=text: b.setText(("☑ " if on else "☐ ") + t))
            button.setText(("☑ " if value else "☐ ") + text)
            boxes.addWidget(button)
        layout.addLayout(boxes)
        if qrz_hint:
            hint = QLabel(qrz_hint)
            hint.setObjectName("hint")
            hint.setWordWrap(True)
            layout.addWidget(hint)
        layout.addStretch(1)
        row = QHBoxLayout()
        self.yes_button = QPushButton(tr("yes", language))
        self.no_button = QPushButton(tr("no", language))
        self.yes_button.clicked.connect(self.accept)
        self.no_button.clicked.connect(self.reject)
        row.addWidget(self.yes_button)
        row.addWidget(self.no_button)
        layout.addLayout(row)
        self.no_button.setFocus()

    @property
    def use_qrz(self) -> bool:
        return self._qrz_shown and self.qrz_button.isChecked()

    @property
    def use_adif(self) -> bool:
        return self.adif_button.isChecked()

    def ask(self) -> bool:
        return self.exec() == QDialog.DialogCode.Accepted


TIME_MASK = "99:99;_"


def to_upper_keep_cursor(edit: QLineEdit, text: str) -> None:
    """Schreibt Kleinbuchstaben sofort groß; der Cursor bleibt stehen."""
    if text != text.upper():
        position = edit.cursorPosition()
        edit.setText(text.upper())
        edit.setCursorPosition(position)


class TextDialog(QDialog):
    """Texteingabe (Adresse, Schlüssel) mit Bildschirmtastatur; USB-Tastatur geht auch.

    ``secret`` zeigt nur Punkte; der eingegebene Text steht danach in ``text``.
    ``callsign`` (0.2.1.271): nur Großbuchstaben, ohne Umschalttaste.
    ``clock`` (0.2.1.271): Uhrzeit mit Maske „__:__“, Tastatur nur mit Ziffern.
    """

    def __init__(self, parent: QWidget | None, language: str, title: str,
                 value: str = "", *, secret: bool = False, hint: str = "",
                 callsign: bool = False, clock: bool = False) -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(STYLE)
        self.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.language = language
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("title")
        layout.addWidget(page_header("dialog", heading, icon="keyboard"))
        self.clock = clock
        from carendmr.digifunk.keyboard import TouchLineEdit

        self.edit = TouchLineEdit()          # ohne Desktop-Tastatur (0.2.1.297)
        self.edit.setAccessibleName(title)
        if clock:
            self.edit.setInputMask(TIME_MASK)
            self.edit.setText(value.replace(":", "") if value else "")
            self.edit.setCursorPosition(0)
        else:
            self.edit.setText(value.upper() if callsign else value)
        if callsign:
            self.edit.textChanged.connect(lambda text: to_upper_keep_cursor(self.edit, text))
        self.show_button: QPushButton | None = None
        if secret:
            self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.returnPressed.connect(self.accept)
        if secret:
            # Klartext ein/aus (Wunsch 09.12., 0.2.1.309) – wie in der Ersteinrichtung; startet verborgen
            edit_row = QHBoxLayout()
            edit_row.addWidget(self.edit, 1)
            self.show_button = QPushButton(tr("kbd.show", language))
            self.show_button.setCheckable(True)
            self.show_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.show_button.toggled.connect(self._toggle_visible)
            edit_row.addWidget(self.show_button)
            layout.addLayout(edit_row)
        else:
            layout.addWidget(self.edit)
        if hint:
            note = QLabel(hint)
            note.setObjectName("hint")
            note.setWordWrap(True)
            layout.addWidget(note)
        from carendmr.digifunk.keyboard import ScreenKeyboard

        self.keyboard = ScreenKeyboard(self.edit, language, digits_only=clock, caps=callsign,
                                       parent=self)
        layout.addWidget(self.keyboard, 1)
        row = QHBoxLayout()
        ok = QPushButton(tr("ok", language))
        ok.clicked.connect(self.accept)
        cancel = QPushButton(tr("cancel", language))
        cancel.clicked.connect(self.reject)
        row.addWidget(ok)
        row.addWidget(cancel)
        layout.addLayout(row)
        self.edit.setFocus()
        if clock:
            self.edit.selectAll()   # „1900“ tippen ersetzt die alte Uhrzeit
        # 0.2.1.325 (Pi 12.12.): im Vollbild wie die Seiten – sonst kostet die Titelleiste des
        # Fensters Platz und „OK“ wird unten angeschnitten.
        owner = parent.window() if parent is not None else None
        if owner is not None and owner.isFullScreen():
            self.setWindowState(Qt.WindowState.WindowFullScreen)

    def showEvent(self, event) -> None:  # noqa: N802
        apply_look(self, self.language)
        super().showEvent(event)

    def _toggle_visible(self, visible: bool) -> None:
        self.edit.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)

    @property
    def text(self) -> str:
        text = self.edit.text().strip()
        if self.clock:
            return text if len(text) == 5 else text.replace(":", "")
        return text


class ChoiceDialog(FocusDialog):
    """Auswahlliste aus großen Schaltflächen; ``choice`` ist der gewählte Schlüssel."""

    def __init__(self, parent: QWidget | None, language: str, title: str,
                 options: list[tuple[str, str]], current: str = "", hint: str = "") -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(STYLE)
        self.language = language
        self.choice = ""
        self.resize(1000, 580)          # fast Vollbild: mehr Fläche zum Schieben (0.2.1.313)
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("title")
        # 0.2.1.321: zweite Zeile (z. B. „jetzt: Lauter“) – im Vollbild sieht man die Seite
        # dahinter nicht mehr, also muss die Kopfzeile sagen, worum es geht (Pi 12.12.).
        self.hint_label = QLabel(hint)
        self.hint_label.setObjectName("message")
        self.hint_label.setWordWrap(True)
        self.hint_label.setVisible(bool(hint))
        layout.addWidget(page_header("dialog", heading, self.hint_label, icon="select"))
        self.area, column = make_scroll(layout)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in options:
            button = QPushButton(("✓ " if key == current else "") + label)
            button.setProperty("looked", True)          # Auswahl, keine Aktion: ohne Symbol
            if key == current:
                button.setCheckable(True)
                button.setChecked(True)
            button.clicked.connect(lambda _=False, k=key: self._choose(k))
            column.addWidget(button)
            self.buttons[key] = button
        column.addStretch(1)
        cancel = QPushButton(tr("cancel", language))
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)
        first = self.buttons.get(current) or next(iter(self.buttons.values()), cancel)
        first.setFocus()
        self.current_button = self.buttons.get(current)
        # 0.2.1.318: wie die Seiten im Vollbild öffnen. Pi 11.12.: In den Seiten (Logbuch) geht
        # das Schieben mit dem Finger, in diesem kleineren Fenster darüber nicht.
        owner = parent.window() if parent is not None else None
        if owner is not None and owner.isFullScreen():
            self.setWindowState(Qt.WindowState.WindowFullScreen)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        QTimer.singleShot(0, self.center_current)

    def center_current(self) -> None:
        """Aktuelle Belegung mittig zeigen, nicht oben suchen müssen (Wunsch Pi 12.12.)."""
        button = self.current_button
        if button is None:
            return
        self.area.widget().adjustSize()
        bar = self.area.verticalScrollBar()
        middle = button.mapTo(self.area.widget(), button.rect().center()).y()
        bar.setValue(max(0, min(bar.maximum(), middle - self.area.viewport().height() // 2)))

    def _choose(self, key: str) -> None:
        self.choice = key
        self.accept()


MESSAGE_SECONDS = 6.0          # Mindestdauer einer Seitenmeldung (0.2.1.332)
MESSAGE_SECONDS_MAX = 15.0


def message_seconds(text: str) -> float:
    """Anzeigedauer: mindestens 6 s, je 12 Zeichen eine Sekunde, höchstens 15 s."""
    return max(MESSAGE_SECONDS, min(MESSAGE_SECONDS_MAX, len(str(text or "")) / 12.0))


class Page(FocusDialog):
    """Menüseite im Vollbild-Format: Kopfzeile (Kachelfarbe + Symbol), Meldung, Inhalt, „Zurück“.

    ``TILE`` nennt die Kachel, deren Farbe und Symbol die Kopfzeile trägt.
    """

    TILE = ""

    def __init__(self, parent: QWidget | None, language: str, title: str, *, tile: str | None = None) -> None:
        super().__init__(parent)
        self.language = language
        if tile:                    # Unterseite einer Einstellungs-Kachel (0.2.1.277): deren Farbe/Symbol
            self.TILE = tile
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(STYLE)
        self.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("title")
        self.message_label = QLabel()
        self.message_label.setObjectName("message")
        self.message_label.setWordWrap(True)
        # Höchstens zwei Zeilen: eine lange Meldung darf die Seite nie über den Bildschirm schieben (0.2.1.340)
        self.message_label.setMaximumHeight(2 * self.message_label.fontMetrics().lineSpacing() + 4)
        self.header = page_header(self.TILE, self.title_label, self.message_label)
        outer.addWidget(self.header)
        # Inhalt in eigenem Bereich: Knöpfe darin stehen linksbündig (Symbol, dann Text;
        # Wunsch 06.12.), einzelne Knöpfe mit ``center_button`` mittig. Fußzeile bleibt mittig.
        self.body_widget = QWidget()
        self.body_widget.setObjectName("body")
        self.body = QHBoxLayout(self.body_widget)
        self.body.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.body_widget, 1)
        self.outer = outer
        self.footer = QHBoxLayout()
        self.back_button = QPushButton(tr("back", language))
        self.back_button.clicked.connect(self.reject)
        self.footer.addWidget(self.back_button, 1)
        outer.addLayout(self.footer)

    def add_bottom_bar(self, widget: QWidget) -> None:
        """Feste Leiste über der Fußzeile (z. B. „Beenden“ bei System), immer sichtbar."""
        self.outer.insertWidget(self.outer.count() - 1, widget)

    def add_footer_button(self, button: QPushButton) -> None:
        """Kleine Zusatzknöpfe unten neben „Zurück“."""
        self.footer.addWidget(button)

    def show_message(self, text: str, seconds: float | None = None) -> None:
        """Meldung oben auf der Seite; verschwindet nach einigen Sekunden (Wunsch Axel 12.12., 0.2.1.332).

        Vorher blieb die letzte Meldung stehen („wird an QRZ.com gesendet …“), obwohl alles
        längst erledigt war. Lange Texte bleiben etwas länger (Lesezeit).
        """
        self.message_label.ensurePolished()        # Schrift aus dem Stil, dann zwei Zeilen messen
        self.message_label.setMaximumHeight(2 * self.message_label.fontMetrics().lineSpacing() + 4)
        self.message_label.setText(text)
        if not text:
            return
        timer = getattr(self, "_message_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self.message_label.setText(""))
            self._message_timer = timer
        timer.start(int(1000 * (seconds if seconds is not None else message_seconds(text))))

    def show_fullscreen_like(self, parent: QWidget | None) -> None:
        if parent is not None and parent.isFullScreen():
            self.setWindowState(Qt.WindowState.WindowFullScreen)
