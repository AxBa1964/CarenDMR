"""Rundenansicht (0.2.1.378, Wunsch Axel 16.12.2026; Aufbau für 1024 × 600 in 0.2.1.379).

Während einer Funkrunde erscheint diese Seite **anstelle der Betriebsmaske**, sobald DigiFunk auf
der TG der Runde steht (wie der QSO-Modus). Aufbau, fest auf den DigiFunk-Bildschirm
(``style.SCREEN_WIDTH`` × ``style.SCREEN_HEIGHT``) ausgelegt – nichts darf nach unten wegrutschen:

- Kopf (Seitentitel): Runde, TG, Dauer.
- Grünes Feld: wer spricht – Rufzeichen groß, Name · Ort (hinten gekürzt); rechts fest die
  laufende Sprechzeit und darunter, wer als Nächstes dran ist.
- Leiste für eine neue Station (ans Ende / nach der Station davor / nicht aufnehmen); sie nimmt
  der Liste Platz weg, nie der Knopfreihe.
- Rundenliste (wächst von selbst, ``round_log.RoundLog``) als schiebbarer Bereich mit festen
  Spalten: Nr., ★ Rufzeichen, Name · Ort (hinten gekürzt) | Durchgänge, „zul.“, „ges.“. Der Sprecher
  leuchtet grün, der Nächste gelb; die Liste scrollt von selbst zu beiden (nach eigenem Schieben
  erst nach ``USER_SCROLL_PAUSE`` Sekunden wieder).
- Knopfreihe fest unten: PTT (halten), Leiser, Lauter, Stumm, Runde beenden, Normale Ansicht.
  Ist eine Station angetippt, stehen dort stattdessen Nach oben, Nach unten, Rundenleiter,
  Aus der Liste und Fertig.

„Normale Ansicht“ schließt die Seite, das Protokoll läuft weiter. Wechselt die TG, schließt sie sich
von selbst. Tasten am Gerät (PTT, lauter, leiser, stumm, Drehknopf) wirken wie im QSO-Modus.
"""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.dialogs import ConfirmDialog, Page, make_scroll
from carendmr.digifunk.i18n import tr

_log = logging.getLogger("carendmr.digifunk")

POLL_MS = 300
ROW_HEIGHT = 52
CONTROL_HEIGHT = 76         # Knopfhöhe aus dem Stil (TOUCH_HEIGHT + Rand)
USER_SCROLL_PAUSE = 10.0      # so lange nach eigenem Schieben nicht selbst scrollen


def elide_label(object_name: str = "") -> QLabel:
    from carendmr.digifunk.window import ElideLabel

    label = ElideLabel(10)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    if object_name:
        label.setObjectName(object_name)
    return label


def fixed_label(text: str, width: int, object_name: str = "") -> QLabel:
    label = QLabel(text)
    label.setFixedWidth(width)
    label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if object_name:
        label.setObjectName(object_name)
    return label


class RoundRow(QPushButton):
    """Eine Zeile der Rundenliste: links Rufzeichen, Name · Ort; rechts feste Spalten."""

    def __init__(self, index: int, person, language: str, state: str, checked: bool) -> None:
        from carendmr.digifunk.round_log import clock_text, short_seconds

        super().__init__()
        self.key = person.key
        self.setObjectName("roundrow")
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedHeight(ROW_HEIGHT)
        self.setProperty("rlog", state)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 12, 0)
        row.setSpacing(8)
        number = QLabel(f"{index}.")
        number.setFixedWidth(34)
        self.call_label = QLabel(("★ " if person.leader else "") + person.callsign)
        self.call_label.setObjectName("roundcall")
        self.call_label.setFixedWidth(150)
        self.about_label = elide_label("roundabout")
        self.about_label.setText(person.place_text())
        self.turns_label = fixed_label(f"{person.turns}×", 50)
        self.last_label = fixed_label(tr("rview.last", language, time=short_seconds(person.last_seconds)), 120)
        self.total_label = fixed_label(tr("rview.total", language, time=clock_text(person.total_seconds)), 120)
        for widget in (number, self.call_label, self.about_label, self.turns_label, self.last_label,
                       self.total_label):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            row.addWidget(widget, 1 if widget is self.about_label else 0)

    def texts(self) -> list[str]:
        return [self.call_label.text(), self.about_label.text(), self.turns_label.text(),
                self.last_label.text(), self.total_label.text()]


class RoundView(Page):
    """Vollbild-Rundenansicht; ``window`` ist das DigiFunk-Hauptfenster."""

    TILE = "rounds"

    def __init__(self, window) -> None:
        language = window.language
        log = window.round_log
        super().__init__(window, language, tr("rview.title", language, name=log.label))
        self.window_ref = window
        self.log = log
        self.selected = ""
        content = QVBoxLayout()
        content.setSpacing(6)

        # Wer spricht – fest hoch, rechts feste Spalte für Zeit und „dran“
        self.speaking_frame = QFrame()
        self.speaking_frame.setObjectName("roundspeaking")
        self.speaking_frame.setFixedHeight(74)
        speaking = QHBoxLayout(self.speaking_frame)
        speaking.setContentsMargins(14, 4, 14, 4)
        self.speaking_call = QLabel()
        self.speaking_call.setObjectName("roundbigcall")
        self.speaking_about = elide_label("roundbigabout")
        right = QVBoxLayout()
        right.setSpacing(0)
        self.speaking_time = fixed_label("", 210, "roundbigtime")
        self.next_label = elide_label("roundnext")
        self.next_label.setFixedWidth(210)
        self.next_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right.addWidget(self.speaking_time)
        right.addWidget(self.next_label)
        speaking.addWidget(self.speaking_call)
        speaking.addWidget(self.speaking_about, 1)
        speaking.addLayout(right)
        content.addWidget(self.speaking_frame)

        # Leiste für eine neue Station
        self.new_bar = QFrame()
        self.new_bar.setObjectName("roundnew")
        self.new_bar.setFixedHeight(60)
        bar = QHBoxLayout(self.new_bar)
        bar.setContentsMargins(10, 2, 10, 2)
        self.new_label = elide_label()
        bar.addWidget(self.new_label, 1)
        self.new_end = QPushButton(tr("rview.new_end", language))
        self.new_end.clicked.connect(lambda: self.place("end"))
        self.new_after = QPushButton()
        self.new_after.clicked.connect(lambda: self.place("after"))
        self.new_drop = QPushButton(tr("rview.new_drop", language))
        self.new_drop.clicked.connect(lambda: self.place("drop"))
        for button in (self.new_end, self.new_after, self.new_drop):
            bar.addWidget(button)
        self.new_bar.hide()
        content.addWidget(self.new_bar)

        # Rundenliste: bekommt den Rest der Höhe und lässt sich schieben
        self.list_area, self.list_column = make_scroll(content)
        self.list_area.setMinimumHeight(ROW_HEIGHT + 10)
        self.list_column.setSpacing(4)
        self._auto_scrolling = False
        self._user_scrolled = 0.0
        self.list_area.verticalScrollBar().valueChanged.connect(self._scrolled)

        # Knopfreihe fest unten: Funken – oder Bearbeiten, wenn eine Station gewählt ist
        self.controls = QStackedWidget()
        self.controls.setObjectName("roundcontrols")
        self.controls.setFixedHeight(CONTROL_HEIGHT)
        radio_row = QWidget()
        radio = QHBoxLayout(radio_row)
        radio.setContentsMargins(0, 0, 0, 0)
        self.ptt_button = QPushButton(tr("ptt", language))
        self.ptt_button.setObjectName("ptt")
        self.ptt_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ptt_button.pressed.connect(window.ptt_down)
        self.ptt_button.released.connect(window.ptt_up)
        self.quieter_button = QPushButton(tr("rview.quieter", language))
        self.quieter_button.clicked.connect(lambda: self._panel("volume_down"))
        self.louder_button = QPushButton(tr("rview.louder", language))
        self.louder_button.clicked.connect(lambda: self._panel("volume_up"))
        self.mute_button = QPushButton(tr("rview.mute", language))
        self.mute_button.clicked.connect(lambda: self._panel("mute"))
        self.end_button = QPushButton(tr("rlog.end", language))
        self.end_button.clicked.connect(self.end_round)
        self.back_button.setText(tr("rview.normal", language))
        radio.addWidget(self.ptt_button, 2)
        for button in (self.quieter_button, self.louder_button, self.mute_button, self.end_button, self.back_button):
            radio.addWidget(button, 1)
        edit_row = QWidget()
        edit = QHBoxLayout(edit_row)
        edit.setContentsMargins(0, 0, 0, 0)
        self.up_button = QPushButton(tr("rview.up", language))
        self.up_button.clicked.connect(lambda: self.move(-1))
        self.down_button = QPushButton(tr("rview.down", language))
        self.down_button.clicked.connect(lambda: self.move(1))
        self.leader_button = QPushButton(tr("rview.leader", language))
        self.leader_button.clicked.connect(self.make_leader)
        self.remove_button = QPushButton(tr("rview.remove", language))
        self.remove_button.clicked.connect(self.remove_selected)
        self.done_button = QPushButton(tr("rview.done", language))
        self.done_button.clicked.connect(lambda: self.select(""))
        for button in (self.up_button, self.down_button, self.leader_button, self.remove_button, self.done_button):
            edit.addWidget(button, 1)
        self.controls.addWidget(radio_row)
        self.controls.addWidget(edit_row)
        content.addWidget(self.controls)
        self.body.addLayout(content)

        self.rows: list[QWidget] = []
        self._shape = None
        self._rebuilt = False
        self.refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(POLL_MS)
        self.end_button.setFocus()

    # ------------------------------------------------------------ Anzeige
    def refresh(self) -> None:
        from carendmr.digifunk.round_log import clock_text

        lang, log = self.language, self.log
        if not log.active or not self.window_ref.on_round_channel():
            if hasattr(self, "_timer"):
                self._timer.stop()
            self.accept()                      # Runde vorbei oder andere TG: zurück zur Betriebsmaske
            return
        if log.label == f"TG {log.talkgroup}":      # von Hand gestartet, ohne Namen: TG nicht doppelt
            self.title_label.setText(f"{log.label} · {clock_text(log.duration())}")
        else:
            self.title_label.setText(tr("rview.head", lang, name=log.label, talkgroup=log.talkgroup,
                                        duration=clock_text(log.duration())))
        speaking = log.speaking()
        if speaking is not None:
            callsign, seconds, own = speaking
            name, city = log.speaking_details()
            self.speaking_call.setText(f"▶ {callsign}")
            self.speaking_about.setText(" · ".join(part for part in (name, city) if part))
            self.speaking_time.setText(clock_text(seconds))
            state = "tx" if own else "rx"
        else:
            self.speaking_call.setText(tr("rlog.quiet", lang))
            self.speaking_about.setText("")
            self.speaking_time.setText("")
            state = ""
        self.speaking_frame.setProperty("active", state)
        self.speaking_frame.style().unpolish(self.speaking_frame)
        self.speaking_frame.style().polish(self.speaking_frame)
        upcoming = log.next_up()
        self.next_label.setText(tr("rview.next_short", lang, callsign=upcoming.callsign) if upcoming else "")
        self.render_new(log.pending())
        self.render_list(upcoming)
        self.controls.setCurrentIndex(1 if self.selected else 0)
        self.follow()
        if self._rebuilt:                  # neue Zeilen haben ihre Lage erst nach dem Layout-Durchlauf
            self._rebuilt = False
            QTimer.singleShot(0, self, self.follow)

    def render_new(self, person) -> None:
        self.new_bar.setVisible(person is not None)
        if person is None:
            return
        self.new_label.setText(tr("rview.new", self.language, callsign=person.callsign))
        before = self.log.person(person.after) if person.after else None
        self.new_after.setVisible(before is not None)
        if before is not None:
            self.new_after.setText(tr("rview.new_after", self.language, callsign=before.callsign))

    def render_list(self, upcoming) -> None:
        log, lang = self.log, self.language
        people = log.participants()
        talking = log.speaking_key()
        if self.selected not in {p.key for p in people}:
            self.selected = ""
        shape = (tuple((p.key, p.callsign, p.place_text(), p.turns, round(p.total_seconds), round(p.last_seconds),
                        p.leader) for p in people), talking, upcoming.key if upcoming else "", self.selected)
        if shape == self._shape:
            return
        self._shape = shape
        self._rebuilt = True
        for row in self.rows:
            row.setParent(None)
            row.deleteLater()
        self.rows = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        if not people:
            hint = QLabel(tr("rview.empty", lang))
            hint.setWordWrap(True)
            self.list_column.addWidget(hint)
            self.rows.append(hint)
        for index, person in enumerate(people, 1):
            state = "speaking" if person.key == talking else ("next" if upcoming is not None
                                                             and person.key == upcoming.key else "")
            row = RoundRow(index, person, lang, state, person.key == self.selected)
            row.clicked.connect(lambda _=False, key=person.key: self.select(key))
            self.list_column.addWidget(row)
            self.rows.append(row)
        self.list_column.addStretch(1)

    # ------------------------------------------------------------ Mitscrollen
    def _scrolled(self, _value: int) -> None:
        """Nur echtes Schieben (Finger, Maus am Balken) pausiert das Mitscrollen."""
        dragger = getattr(self.list_area, "dragger", None)
        by_hand = bool(getattr(dragger, "dragging", False)) or self.list_area.verticalScrollBar().isSliderDown()
        if by_hand and not self._auto_scrolling:
            self._user_scrolled = time.monotonic()

    def row_for(self, key: str):
        return next((row for row in self.rows if key and getattr(row, "key", None) == key), None)

    def follow(self, force: bool = False) -> None:
        """Gewählte Station, sonst Nächsten und Sprecher in den sichtbaren Bereich holen."""
        if not force and time.monotonic() - self._user_scrolled < USER_SCROLL_PAUSE:
            return
        if self.selected:
            targets = [self.row_for(self.selected)]
        else:
            upcoming = self.log.next_up()
            targets = [self.row_for(upcoming.key) if upcoming else None,
                       self.row_for(self.log.speaking_key() or self.log.last_key())]
        targets = [row for row in targets if row is not None]
        if not targets:
            return
        self.list_column.activate()
        self._auto_scrolling = True
        try:
            for row in targets:                    # der Sprecher zuletzt: er hat Vorrang
                self.list_area.ensureWidgetVisible(row, 0, 6)
        finally:
            self._auto_scrolling = False

    # ------------------------------------------------------------ Knöpfe
    def _panel(self, name: str) -> None:
        from carendmr.digifunk.actions import Action

        self.window_ref.trigger(Action(name))

    def select(self, key: str) -> None:
        self.selected = "" if key == self.selected else key
        self.refresh()
        self.follow(force=True)

    def move(self, delta: int) -> None:
        if self.selected:
            self.log.move(self.selected, delta)
            self.refresh()
            self.follow(force=True)

    def make_leader(self) -> None:
        if self.selected:
            self.log.set_leader(self.selected)
            self.refresh()

    def remove_selected(self) -> None:
        if self.selected:
            self.log.remove(self.selected)
            self.selected = ""
            self.refresh()

    def place(self, where: str) -> None:
        person = self.log.pending()
        if person is not None:
            self.log.place(person.key, where)
        self.refresh()

    def end_round(self) -> None:
        if not ConfirmDialog.ask(self, self.language, tr("rlog.confirm_end", self.language, name=self.log.label)):
            return
        self._timer.stop()
        text = self.window_ref.finish_round_log()
        self.window_ref.round_notice(text)
        self.accept()

    def done(self, result: int) -> None:  # noqa: D401 - Qt
        if hasattr(self, "_timer"):
            self._timer.stop()
        super().done(result)
