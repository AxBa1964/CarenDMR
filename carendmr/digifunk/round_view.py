"""Rundenansicht (0.2.1.378, Wunsch Axel 16.12.2026).

Während einer Funkrunde erscheint diese Seite **anstelle der Betriebsmaske**, sobald DigiFunk auf
der TG der Runde steht (wie der QSO-Modus): oben Runde, Dauer und wer gerade spricht, darunter
die Rundenliste, die von selbst wächst (``round_log.RoundLog``). Der Sprecher leuchtet grün, wer
als Nächstes dran ist gelb, der Rundenleiter trägt ★. Neue Stationen erscheinen in einer Leiste
zum Einordnen (ans Ende / nach der Station davor / nicht aufnehmen); ohne Antippen bleiben sie
am Ende. Eine Station antippen wählt sie aus: hoch, runter, Rundenleiter, entfernen.

Unten wie beim Funken: PTT (halten), leiser, lauter, stumm, „Runde beenden“; „Normale Ansicht“
schließt die Seite, das Protokoll läuft weiter. Wechselt die TG, schließt sie sich von selbst.
Tasten am Gerät (PTT, lauter, leiser, stumm, Drehknopf) wirken wie im QSO-Modus.
"""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from carendmr.digifunk.dialogs import ConfirmDialog, Page, make_scroll
from carendmr.digifunk.i18n import tr

_log = logging.getLogger("carendmr.digifunk")

POLL_MS = 300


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
        self.back_button.setText(tr("rview.normal", language))
        content = QVBoxLayout()

        self.speaking_label = QLabel()
        self.speaking_label.setObjectName("call")
        self.speaking_label.setMinimumHeight(64)
        content.addWidget(self.speaking_label)
        self.next_label = QLabel()
        self.next_label.setObjectName("station")
        content.addWidget(self.next_label)

        # Leiste für eine neue Station
        self.new_bar = QFrame()
        self.new_bar.setObjectName("history")
        bar = QHBoxLayout(self.new_bar)
        bar.setContentsMargins(10, 4, 10, 4)
        self.new_label = QLabel()
        self.new_label.setWordWrap(True)
        bar.addWidget(self.new_label, 1)
        self.new_end = QPushButton(tr("rview.new_end", language))
        self.new_end.clicked.connect(lambda: self.place("end"))
        self.new_after = QPushButton()
        self.new_after.clicked.connect(lambda: self.place("after"))
        self.new_drop = QPushButton(tr("rview.new_drop", language))
        self.new_drop.clicked.connect(lambda: self.place("drop"))
        for button in (self.new_end, self.new_after, self.new_drop):
            bar.addWidget(button)
        content.addWidget(self.new_bar)

        middle = QHBoxLayout()
        self.list_area, self.list_column = make_scroll(middle)
        side = QVBoxLayout()
        self.up_button = QPushButton(tr("rview.up", language))
        self.up_button.clicked.connect(lambda: self.move(-1))
        self.down_button = QPushButton(tr("rview.down", language))
        self.down_button.clicked.connect(lambda: self.move(1))
        self.leader_button = QPushButton(tr("rview.leader", language))
        self.leader_button.clicked.connect(self.make_leader)
        self.remove_button = QPushButton(tr("rview.remove", language))
        self.remove_button.clicked.connect(self.remove_selected)
        for button in (self.up_button, self.down_button, self.leader_button, self.remove_button):
            side.addWidget(button)
        side.addStretch(1)
        middle.addLayout(side)
        content.addLayout(middle, 1)

        controls = QGridLayout()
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
        controls.addWidget(self.ptt_button, 0, 0, 1, 2)
        controls.addWidget(self.quieter_button, 0, 2)
        controls.addWidget(self.louder_button, 0, 3)
        controls.addWidget(self.mute_button, 0, 4)
        controls.addWidget(self.end_button, 0, 5)
        content.addLayout(controls)
        self.body.addLayout(content)

        self.rows: list[QPushButton] = []
        self._shape = None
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
            self.speaking_label.setText(f"▶ {callsign}   {clock_text(seconds)}")
            self.speaking_label.setProperty("active", "tx" if own else "rx")
        else:
            self.speaking_label.setText(tr("rlog.quiet", lang))
            self.speaking_label.setProperty("active", "")
        self.speaking_label.style().unpolish(self.speaking_label)
        self.speaking_label.style().polish(self.speaking_label)
        upcoming = log.next_up()
        self.next_label.setText(tr("rlog.next", lang, callsign=upcoming.callsign) if upcoming else "")
        self.render_new(log.pending())
        self.render_list(upcoming)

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
        from carendmr.digifunk.round_log import clock_text

        log, lang = self.log, self.language
        people = log.participants()
        talking = log.speaking_key()
        shape = (tuple((p.key, p.callsign, p.turns, round(p.total_seconds), p.leader) for p in people),
                 talking, upcoming.key if upcoming else "", self.selected)
        if shape == self._shape:
            return
        self._shape = shape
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
            mark = "★ " if person.leader else ""
            text = (f"{index}. {mark}{person.callsign}   "
                    + tr("rlog.row", lang, turns=person.turns, last=clock_text(person.last_seconds),
                         total=clock_text(person.total_seconds)))
            button = QPushButton(text)
            button.setCheckable(True)
            button.setChecked(person.key == self.selected)
            state = "speaking" if person.key == talking else ("next" if upcoming is not None
                                                             and person.key == upcoming.key else "")
            button.setProperty("rlog", state)
            button.clicked.connect(lambda _=False, key=person.key: self.select(key))
            self.list_column.addWidget(button)
            self.rows.append(button)
        self.list_column.addStretch(1)
        chosen = self.selected in {p.key for p in people}
        if not chosen:
            self.selected = ""
        for button in (self.up_button, self.down_button, self.leader_button, self.remove_button):
            button.setEnabled(chosen)

    # ------------------------------------------------------------ Knöpfe
    def _panel(self, name: str) -> None:
        from carendmr.digifunk.actions import Action

        self.window_ref.trigger(Action(name))

    def select(self, key: str) -> None:
        self.selected = "" if key == self.selected else key
        self.refresh()

    def move(self, delta: int) -> None:
        if self.selected:
            self.log.move(self.selected, delta)
            self.refresh()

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
        self._timer.stop()
        super().done(result)

