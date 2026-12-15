"""Menüseiten von DigiFunk (Qt): Favoriten, Audio mit Pegel, Tasten belegen, System.

Die Logik steckt Qt-frei in ``menu_services`` und ``bindings``; hier nur Anzeige
und Bedienung (Touch, Tastatur, später Drehregler über dieselben Tasten).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, label as action_label
from carendmr.digifunk.bindings import BUTTONS, PRESSES, KeyBindings
from carendmr.digifunk.dialogs import (
    ChoiceDialog,
    ConfirmDialog,
    LevelSlider,
    NumberPad,
    Page,
    make_scroll,
)
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.menu_services import (
    HOTLIST_SLOTS,
    MIC_GAIN_MAX_DB,
    MIC_GAIN_MIN_DB,
    MIC_GAIN_STEP_DB,
    AudioControls,
    FavoritesEditor,
    MenuError,
    SystemPanel,
)
from carendmr.digifunk.radio import VOLUME_MAX, Channel, back_label  # noqa: F401

_log = logging.getLogger("carendmr.digifunk")

LEVEL_REFRESH_MS = 100
JOB_POLL_MS = 300


def channel_text(channel: Channel, language: str, network: str = "dmr") -> str:
    if network == "ysf":
        return ysf_channel_text(channel, language)
    return f"{channel.label()} · TS{channel.timeslot} · {tr(channel.call_type, language)}"


def ysf_room_text(room: int, name: str, language: str) -> str:
    text = tr("ysf.fav.room", language, room=room)
    return f"{text} {name}".strip() if name else text


def ysf_channel_text(channel: Channel, language: str) -> str:
    """„26200 DE-Deutschland – Raum 76 Hessen/RLP“ (0.2.1.302, ein Raum ab 0.2.1.303)."""
    base = f"{int(channel.talkgroup):05d} {channel.name}".strip()
    if channel.room is None:
        return base
    return f"{base} – {ysf_room_text(channel.room, channel.room_name, language)}"


def ysf_short_label(channel: Channel, language: str) -> str:
    """Kurz für die FAV-Zeile: „26200 R76“."""
    base = f"{int(channel.talkgroup):05d}"
    return base if channel.room is None else f"{base} R{channel.room}"


# --------------------------------------------------------------- Favoriten
class FavoritesPage(Page):
    """Favoriten wählen, anlegen, löschen, sortieren, TS/Rufart, FAV 1–4."""

    TILE = "favorites"

    def __init__(self, parent: QWidget | None, language: str, editor: FavoritesEditor,
                 on_select: Callable[[Channel], None],
                 packages_page: Callable[[QWidget], "Page"] | None = None,
                 activity_page: Callable[[QWidget], "Page"] | None = None,
                 ysf_help=None) -> None:
        super().__init__(parent, language, tr("page.favorites", language))
        self.editor = editor
        self.ysf = getattr(editor, "network", "dmr") == "ysf"
        self.ysf_help = ysf_help                    # Suche und Raumliste (0.2.1.302)
        self.on_select = on_select
        self.packages_page = packages_page
        self.activity_page = activity_page
        if activity_page is not None:               # Aktivität und Scanner (0.2.1.265)
            self.activity_button = QPushButton(tr("fav.activity", language))
            self.activity_button.clicked.connect(self.open_activity)
            self.add_footer_button(self.activity_button)
        if packages_page is not None:               # Kanalpakete und Sicherung (0.2.1.251)
            self.packages_button = QPushButton(tr("pkg.open", language))
            self.packages_button.clicked.connect(self.open_packages)
            self.add_footer_button(self.packages_button)
        self.editor.seed_defaults()
        self.selected: int | None = 0 if self.editor.favorites() else None

        left = QVBoxLayout()
        self.hotlist_label = QLabel()
        self.hotlist_label.setWordWrap(True)
        left.addWidget(self.hotlist_label)
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)

        side = QGridLayout()
        self.select_button = self._side(side, tr("fav.select", language), self.select_current, 0, 0, 2)
        self._side(side, tr("fav.new", language), self.add_new, 1, 0)
        self.remove_button = self._side(side, tr("fav.remove", language), self.remove_current, 1, 1)
        self._side(side, tr("fav.up", language), lambda: self.move_current(-1), 2, 0)
        self._side(side, tr("fav.down", language), lambda: self.move_current(1), 2, 1)
        if self.ysf:                       # YSF: kein Zeitschlitz, keine Rufart – Räume (0.2.1.302)
            self.rooms_button = self._side(side, tr("fav.room", language), self.edit_room, 3, 0, 2)
        else:
            self._side(side, tr("fav.timeslot", language), self.toggle_timeslot, 3, 0)
            self._side(side, tr("fav.call_type", language), self.toggle_call_type, 3, 1)
        self.hotlist_buttons = []
        hot_row = QHBoxLayout()            # FAV 1–4 in einer Zeile: Seite passt auf 600 px (0.2.1.251)
        for slot in range(1, HOTLIST_SLOTS + 1):
            button = QPushButton(tr("fav.hotlist", language, n=slot))
            button.clicked.connect(lambda _=False, s=slot: self.put_on_hotlist(s))
            hot_row.addWidget(button)
            self.hotlist_buttons.append(button)
        side.addLayout(hot_row, 4, 0, 1, 2)
        side.setRowStretch(5, 1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    @staticmethod
    def _side(grid: QGridLayout, text: str, slot, row: int, column: int, span: int = 1) -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(slot)
        grid.addWidget(button, row, column, 1, span)
        return button

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        favorites = self.editor.favorites()
        if self.selected is not None and favorites:
            self.selected = max(0, min(self.selected, len(favorites) - 1))
        elif not favorites:
            self.selected = None
        for index, channel in enumerate(favorites):
            button = QPushButton(channel_text(channel, self.language, self.editor.network))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        def hot_label(entry) -> str:
            if entry is None:
                return tr("free_slot", self.language)
            return ysf_short_label(entry, self.language) if self.ysf else entry.label()

        hot = [f"{slot}: {hot_label(entry)}" for slot, entry in enumerate(self.editor.hotlist(), start=1)]
        self.hotlist_label.setText(f"{tr('fav.hotlist_line', self.language)} – " + " · ".join(hot))
        if self.selected is not None:
            self.list_buttons[self.selected].setFocus()
            self.list_area.ensureWidgetVisible(self.list_buttons[self.selected])

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def _current(self) -> Channel | None:
        if self.selected is None:
            self.show_message(tr("fav.none_selected", self.language))
            return None
        return self.editor.favorites()[self.selected]

    def _run(self, work: Callable[[], object]) -> bool:
        try:
            work()
        except MenuError as error:
            self.show_message(str(error))
            return False
        return True

    def select_current(self) -> None:
        channel = self._current()
        if channel is not None:
            self.on_select(channel)
            self.accept()

    def add_new(self) -> None:
        if self.ysf:
            self.add_new_ysf()
            return
        pad = NumberPad(self, self.language)
        pad.setStyleSheet(self.styleSheet())
        if pad.exec() != NumberPad.DialogCode.Accepted or pad.talkgroup() is None:
            return
        result: list[Channel] = []
        if self._run(lambda: result.append(self.editor.add(pad.talkgroup()))):
            self.selected = len(self.editor.favorites()) - 1
            self.show_message(tr("fav.added", self.language, name=result[0].label()))
        self.rebuild()

    def remove_current(self) -> None:
        channel = self._current()
        if channel is None:
            return
        if not ConfirmDialog.ask(self, self.language,
                                 tr("fav.confirm_remove", self.language, name=channel.label())):
            return
        if self._run(lambda: self.editor.remove(self.selected)):
            self.show_message(tr("fav.removed", self.language, name=channel.label()))
        self.rebuild()

    def move_current(self, delta: int) -> None:
        if self._current() is None:
            return
        self.selected = self.editor.move(self.selected, delta)
        self.rebuild()

    # ------------------------------------------------- YSF (0.2.1.302)
    def _dialog(self, dialog):
        if isinstance(dialog, NumberPad):            # wie beim DMR-„Neu …“; Auswahllisten haben ihr STYLE
            dialog.setStyleSheet(self.styleSheet())
        return dialog

    def ask_reflector(self) -> tuple[int, str] | None:
        """Reflektor wählen: Nummer eintippen oder in der Weltliste suchen → (Nummer, Name)."""
        lang = self.language
        how = self._dialog(ChoiceDialog(self, lang, tr("ysf.new.title", lang), [
            ("search", tr("ysf.new.search", lang)), ("number", tr("ysf.new.number", lang))]))
        if how.exec() != ChoiceDialog.DialogCode.Accepted:
            return None
        if how.choice == "number":
            pad = self._dialog(NumberPad(self, lang, title=tr("ysf.enter_reflector", lang)))
            if pad.exec() != NumberPad.DialogCode.Accepted or pad.talkgroup() is None:
                return None
            return pad.talkgroup(), ""
        from carendmr.digifunk.keyboard import TextEntryDialog

        text = TextEntryDialog.ask(self, lang, tr("ysf.search.title", lang), max_length=40)
        if not text:
            return None
        help_ = self.ysf_help
        hits = help_.search(text) if help_ is not None else ()
        if not hits:
            count = help_.count() if help_ is not None else 0
            self.show_message(tr("ysf.search.none", lang, text=text, count=count))
            return None
        if len(hits) >= help_.SEARCH_LIMIT:
            self.show_message(tr("ysf.search.more", lang, count=len(hits)))
        options = [(str(h.number), f"{h.number:05d} {h.name} – {h.description}".rstrip(" –"))
                   for h in hits]
        pick = self._dialog(ChoiceDialog(self, lang, tr("ysf.search.results", lang, count=len(hits)), options))
        if pick.exec() != ChoiceDialog.DialogCode.Accepted or not pick.choice:
            return None
        host = next(h for h in hits if str(h.number) == pick.choice)
        return host.number, host.name

    def ask_room(self, number: int, name: str, current: Channel | None = None):
        """Raum wählen (zum Hören und Senden) → (Raum, Raumname) oder None (abgebrochen).

        Vorauswahl: der bisherige Raum; bei einem neuen Favoriten der Standardraum des
        Reflektors laut Dashboard (26200: 63), sonst „Ohne Raum“ (0.2.1.303)."""
        lang = self.language
        help_ = self.ysf_help
        rooms = tuple(help_.rooms(number)) if help_ is not None else ()
        title = tr("ysf.room.title", lang, name=f"{number:05d} {name}".strip())
        options = [(str(r.dgid), ysf_room_text(r.dgid, r.name, lang)) for r in rooms]
        options += [("type", tr("ysf.room.type", lang)), ("none", tr("ysf.room.none", lang))]
        if not rooms:
            self.show_message(tr("ysf.room.no_list", lang))
        if current is not None:
            now = "none" if current.room is None else str(current.room)
        else:
            default = help_.default_room(number) if help_ is not None and rooms else None
            now = str(default) if default is not None else "none"
        pick = self._dialog(ChoiceDialog(self, lang, title, options, current=now))
        if pick.exec() != ChoiceDialog.DialogCode.Accepted or not pick.choice:
            return None
        if pick.choice == "none":
            return None, ""
        if pick.choice == "type":
            pad = self._dialog(NumberPad(self, lang, title=tr("ysf.room.enter", lang)))
            if pad.exec() != NumberPad.DialogCode.Accepted or pad.number() is None:
                return None
            room = pad.number()
            if not 0 <= room <= 99:
                self.show_message(tr("ysf.room.invalid", lang))
                return None
        else:
            room = int(pick.choice)
        return room, next((r.name for r in rooms if r.dgid == room), "")

    def add_new_ysf(self) -> None:
        picked = self.ask_reflector()
        if picked is None:
            return
        number, name = picked
        if not name and self.ysf_help is not None:
            name = self.ysf_help.reflector_name(number)
        picked_room = self.ask_room(number, name)
        if picked_room is None:
            return
        room, room_name = picked_room
        result: list[Channel] = []
        if self._run(lambda: result.append(self.editor.add(number, name=name, room=room,
                                                           room_name=room_name))):
            self.selected = len(self.editor.favorites()) - 1
            self.show_message(tr("fav.added", self.language, name=ysf_channel_text(result[0], self.language)))
        self.rebuild()

    def edit_room(self) -> None:
        channel = self._current()
        if channel is None:
            return
        picked = self.ask_room(int(channel.talkgroup), channel.name, channel)
        if picked is None:
            return
        room, room_name = picked
        result: list[Channel] = []
        if self._run(lambda: result.append(self.editor.set_room(self.selected, room, room_name))):
            self.show_message(tr("ysf.rooms.saved", self.language,
                                 name=ysf_channel_text(result[0], self.language)))
        self.rebuild()

    def toggle_timeslot(self) -> None:
        if self._current() is not None:
            self._run(lambda: self.editor.toggle_timeslot(self.selected))
            self.rebuild()

    def toggle_call_type(self) -> None:
        if self._current() is not None:
            self._run(lambda: self.editor.toggle_call_type(self.selected))
            self.rebuild()

    def open_packages(self) -> None:
        page = self.packages_page(self)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Seite Favoriten
        self.selected = 0 if self.editor.favorites() else None
        self.rebuild()          # ein geladenes Paket hat die Liste geändert
        self.packages_button.setFocus()

    def open_activity(self) -> None:
        page = self.activity_page(self)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Seite Favoriten
        self.activity_button.setFocus()

    def put_on_hotlist(self, slot: int) -> None:
        channel = self._current()
        if channel is None:
            return
        if self._run(lambda: self.editor.put_on_hotlist(slot, self.selected)):
            self.show_message(tr("fav.on_hotlist", self.language, name=channel.label(), n=slot))
        self.rebuild()


# ------------------------------------------------------------------ Audio
class AudioPage(Page):
    """Lautstärke, AGC, Geräte, Mikrofon-Verstärkung und Pegel (Empfang, Mikrofon-Test)."""

    TILE = "audio"

    def __init__(self, parent: QWidget | None, language: str, radio, audio: AudioControls | None,
                 volume_step: int = 10, settings=None, *, bluetooth=None, sound_tile: bool = False) -> None:
        # 0.2.1.277: als Kachel „Klang“ (Einstellungen) mit Bluetooth-Headset; die Mitschnitte
        # stehen dann unter der Kachel „Aufnahmen“ im Hauptmenü.
        super().__init__(parent, language, tr("tile.sound" if sound_tile else "page.audio", language),
                         tile="sound" if sound_tile else None)
        self.bluetooth = bluetooth
        self.radio = radio
        self.audio = audio
        self.volume_step = volume_step
        self.settings = settings
        _area, column = make_scroll(self.body)

        row = QHBoxLayout()
        self.volume_down = QPushButton("−")
        self.volume_down.clicked.connect(lambda: self.change_volume(-self.volume_step))
        self.volume_bar = LevelSlider(0, VOLUME_MAX, self.volume_step, self.radio.set_volume,
                                      lambda v: f"{tr('volume', language)} {v} %")
        self.volume_up = QPushButton("+")
        self.volume_up.clicked.connect(lambda: self.change_volume(self.volume_step))
        self.mute_button = QPushButton(tr("mute", language))
        self.mute_button.setCheckable(True)
        self.mute_button.clicked.connect(self.toggle_mute)
        for button in (self.volume_down, self.volume_up):
            button.setMinimumWidth(80)
        for widget in (self.volume_down, self.volume_bar, self.volume_up, self.mute_button):
            row.addWidget(widget)
        column.addLayout(row)

        self.rx_bar = self._level_bar()
        rx_row = QHBoxLayout()
        rx_row.addWidget(self.rx_bar, 1)
        column.addLayout(rx_row)

        tone = QHBoxLayout()                       # Klangregler Empfang (0.2.1.258)
        self.bass_button = QPushButton()
        self.bass_button.clicked.connect(lambda: self.next_tone("rx_bass_db"))
        self.treble_button = QPushButton()
        self.treble_button.clicked.connect(lambda: self.next_tone("rx_treble_db"))
        tone.addWidget(self.bass_button, 1)
        tone.addWidget(self.treble_button, 1)
        column.addLayout(tone)
        self.clips_button = QPushButton()          # Mitschnitte (0.2.1.261)
        self.clips_button.clicked.connect(self.open_clips)
        tone.addWidget(self.clips_button, 1)
        self.noise_button = QPushButton()          # Rauschunterdrückung Senden (0.2.1.267)
        self.noise_button.setCheckable(True)
        self.noise_button.clicked.connect(self.toggle_noise)
        tone.addWidget(self.noise_button, 1)
        for button in (self.bass_button, self.treble_button, self.noise_button):
            button.setVisible(settings is not None)
        self.clips_button.setVisible(settings is not None and radio.clips() is not None and not sound_tile)
        self.bluetooth_button = QPushButton(tr("set.bluetooth", language))   # Headset (0.2.1.268)
        self.bluetooth_button.clicked.connect(self.open_bluetooth)
        self.bluetooth_button.setVisible(bluetooth is not None and settings is not None)
        column.addWidget(self.bluetooth_button)        # eigene Zeile, sonst abgeschnitten

        if audio is None:
            note = QLabel(tr("audio.unavailable", language))
            note.setWordWrap(True)
            column.addWidget(note)
            column.addStretch(1)
            self.agc_button = self.mic_button = self.speaker_button = None
            self.gain_label = self.gain_slider = self.mic_bar = self.mic_test_button = None
            self.rj45_slider = None
        else:
            self.agc_button = QPushButton()
            self.agc_button.setCheckable(True)
            self.agc_button.clicked.connect(self.toggle_agc)
            rx_row.addWidget(self.agc_button)

            devices = QHBoxLayout()
            self.mic_button = QPushButton()
            self.mic_button.clicked.connect(self.choose_microphone)
            self.speaker_button = QPushButton()
            self.speaker_button.clicked.connect(self.choose_speaker)
            devices.addWidget(self.mic_button, 1)
            devices.addWidget(self.speaker_button, 1)
            column.addLayout(devices)

            gain = QHBoxLayout()
            minus = QPushButton("−")
            minus.clicked.connect(lambda: self.change_gain(-MIC_GAIN_STEP_DB))
            plus = QPushButton("+")
            plus.clicked.connect(lambda: self.change_gain(MIC_GAIN_STEP_DB))
            self.gain_slider = LevelSlider(
                MIC_GAIN_MIN_DB, MIC_GAIN_MAX_DB, int(MIC_GAIN_STEP_DB), self.audio.set_mic_gain_db,
                lambda v: tr("audio.mic_gain", language, db=f"{v:+d}"))
            self.gain_label = self.gain_slider
            for button in (minus, plus):
                button.setMinimumWidth(80)
            self.mic_test_button = QPushButton()
            self.mic_test_button.setMinimumWidth(260)
            self.mic_test_button.clicked.connect(self.toggle_mic_test)
            gain.addWidget(minus)
            gain.addWidget(self.gain_slider, 1)
            gain.addWidget(plus)
            gain.addWidget(self.mic_test_button)
            column.addLayout(gain)

            # 0.2.1.335: eigener Pegel für das RJ45-Mikrofon (gilt nur bei angezogenem Relais)
            self.rj45_slider = None
            if settings is not None:
                rj45 = QHBoxLayout()
                rj45_minus = QPushButton("−")
                rj45_minus.clicked.connect(lambda: self.change_rj45_gain(-MIC_GAIN_STEP_DB))
                rj45_plus = QPushButton("+")
                rj45_plus.clicked.connect(lambda: self.change_rj45_gain(MIC_GAIN_STEP_DB))
                for button in (rj45_minus, rj45_plus):
                    button.setMinimumWidth(80)
                self.rj45_slider = LevelSlider(
                    MIC_GAIN_MIN_DB, MIC_GAIN_MAX_DB, int(MIC_GAIN_STEP_DB), self.set_rj45_gain,
                    lambda v: tr("audio.mic_rj45_gain", language, db=f"{v:+d}"))
                rj45.addWidget(rj45_minus)
                rj45.addWidget(self.rj45_slider, 1)
                rj45.addWidget(rj45_plus)
                column.addLayout(rj45)

            self.mic_bar = self._level_bar()
            column.addWidget(self.mic_bar)
            column.addStretch(1)

        self.refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(LEVEL_REFRESH_MS)
        self.volume_up.setFocus()

    @staticmethod
    def _level_bar() -> QProgressBar:
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setMinimumHeight(40)
        return bar

    def change_volume(self, delta: int) -> None:
        self.radio.change_volume(delta)
        self.refresh()

    def toggle_mute(self) -> None:
        self.radio.toggle_mute()
        self.refresh()

    def toggle_agc(self) -> None:
        self.audio.set_agc_enabled(not self.audio.agc_enabled())
        self.refresh()

    def toggle_noise(self) -> None:
        from carendmr.digifunk import tx_noise

        if self.settings is None:
            return
        if not self.settings.settings.tx_noise and not tx_noise.available():
            self.show_message(tr("audio.noise_missing", self.language))
            self.noise_texts()
            return
        self.settings.update(tx_noise=not self.settings.settings.tx_noise)
        self.show_message(tr("audio.noise_hint", self.language))
        self.noise_texts()

    def noise_texts(self) -> None:
        button = getattr(self, "noise_button", None)
        if button is None or self.settings is None:
            return
        on = self.settings.settings.tx_noise
        button.setChecked(on)
        button.setText(tr("audio.noise_on" if on else "audio.noise_off", self.language))

    def next_tone(self, name: str) -> None:
        """Tiefen/Höhen weiterschalten (0, +3, +6, −6, −3 dB); wirkt sofort, gespeichert."""
        from carendmr.digifunk import rx_output

        if self.settings is None:
            return
        current = getattr(self.settings.settings, name)
        choices = rx_output.TONE_CHOICES
        value = choices[(choices.index(current) + 1) % len(choices)] if current in choices else 0
        updated = self.settings.update(**{name: value})
        rx_output.set_tone(updated.rx_bass_db, updated.rx_treble_db)
        self.refresh()

    def open_bluetooth(self) -> None:
        if self.bluetooth is None or self.settings is None:
            return
        page = BluetoothPage(self, self.language, self.bluetooth, self.settings)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf Klang
        self.refresh()
        self.bluetooth_button.setFocus()

    def open_clips(self) -> None:
        clips = self.radio.clips()
        if clips is None or self.settings is None:
            return
        page = ClipsPage(self, self.language, clips, self.settings, player=self.player)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf Audio
        self.refresh()
        self.clips_button.setFocus()

    @property
    def player(self):
        from carendmr.digifunk.clips import ClipPlayer

        if getattr(self, "_player", None) is None:
            audio = self.audio
            self._player = ClipPlayer(audio.speaker_index if audio is not None else None)
        return self._player

    def tone_texts(self) -> None:
        if self.settings is None:
            return
        clips = self.radio.clips()
        if clips is not None:
            self.clips_button.setText(tr("audio.clips", self.language, count=len(clips.clips())))
        current = self.settings.settings
        self.bass_button.setText(tr("audio.bass", self.language, db=f"{current.rx_bass_db:+d}"))
        self.treble_button.setText(tr("audio.treble", self.language, db=f"{current.rx_treble_db:+d}"))
        self.noise_texts()

    def change_gain(self, delta: float) -> None:
        self.audio.change_mic_gain_db(delta)
        self.refresh()

    def set_rj45_gain(self, value: float) -> float:
        """RJ45-Pegel speichern und – falls das Relais gerade angezogen ist – sofort anwenden."""
        db = int(round(self.audio.set_rj45_gain_db(value)))
        if self.settings is not None:
            self.settings.update(mic_rj45_gain_db=db)
        return db

    def change_rj45_gain(self, delta: float) -> None:
        self.set_rj45_gain(self.settings.settings.mic_rj45_gain_db + delta)
        self.refresh()

    def _device_options(self, devices) -> list[tuple[str, str]]:
        hdmi = tr("audio.hdmi", self.language)
        return [(d.key, f"{d.name} {hdmi}" if d.unsuitable else d.name) for d in devices]

    def _choose(self, what: str, devices, current_name: str) -> str:
        if not devices:
            self.show_message(f"{what}: {tr('audio.none', self.language)}")
            return ""
        current = next((d.key for d in devices if d.name == current_name), "")
        dialog = ChoiceDialog(self, self.language, tr("audio.choose", self.language, what=what),
                              self._device_options(devices), current)
        dialog.exec()
        return dialog.choice

    def choose_microphone(self) -> None:
        what = tr("audio.microphone", self.language)
        key = self._choose(what, self.audio.microphones(), self.audio.microphone_name())
        if key:
            try:
                self.audio.select_microphone(key)
                self.show_message(tr("audio.mic_saved", self.language))
            except MenuError as error:
                self.show_message(str(error))
        self.refresh()

    def choose_speaker(self) -> None:
        what = tr("audio.speaker", self.language)
        key = self._choose(what, self.audio.speakers(), self.audio.speaker_name())
        if key:
            try:
                self.audio.select_speaker(key)
                self.show_message(tr("audio.speaker_saved", self.language))
            except MenuError as error:
                self.show_message(str(error))
        self.refresh()

    def toggle_mic_test(self) -> None:
        if self.audio.mic_test_running:
            self.audio.stop_mic_test()
        else:
            try:
                self.audio.start_mic_test()
            except MenuError as error:
                self.show_message(str(error))
        self.refresh()

    def refresh(self) -> None:
        lang = self.language
        status = self.radio.status()
        self.volume_bar.set_level(status.volume)
        self.mute_button.setChecked(status.muted)
        self.tone_texts()
        if self.audio is None:
            self.rx_bar.setFormat(tr("audio.rx_level", lang))
            return
        rx = int(self.audio.receive_level())
        self.rx_bar.setValue(rx)
        self.rx_bar.setFormat(f"{tr('audio.rx_level', lang)} {rx} %")
        self.agc_button.setChecked(self.audio.agc_enabled())
        self.agc_button.setText(tr("audio.agc_on" if self.audio.agc_enabled() else "audio.agc_off", lang))
        none = tr("audio.none", lang)
        self.mic_button.setText(f"{tr('audio.microphone', lang)}: {self.audio.microphone_name() or none}")
        self.speaker_button.setText(f"{tr('audio.speaker', lang)}: {self.audio.speaker_name() or none}")
        self.gain_slider.set_level(round(self.audio.mic_gain_db()))
        if self.rj45_slider is not None:
            self.rj45_slider.set_level(self.settings.settings.mic_rj45_gain_db)
        running = self.audio.mic_test_running
        mic = int(self.audio.mic_level)
        self.mic_bar.setValue(mic)
        self.mic_bar.setFormat(f"{tr('audio.mic_level', lang)} {mic} %")
        self.mic_test_button.setText(tr("audio.mic_stop" if running else "audio.mic_test", lang))
        done = self.audio.take_mic_result()
        if done is not None:
            _name, _result, error = done
            self.show_message(tr("sys.failed", lang, error=error) if error else
                              tr("audio.mic_peak", lang, peak=int(self.audio.mic_peak)))

    def done(self, result: int) -> None:  # noqa: D401 – Seite schließt: Test beenden
        if self.audio is not None:
            self.audio.stop_mic_test()
        self._timer.stop()
        super().done(result)


# ------------------------------------------------------------ Tasten belegen
def button_name(button: str, language: str) -> str:
    """Tastenname: L1–Lx, R1–Rx (Nutzer 06.12.); Mikrofon UP/DOWN und die
    Gehäuse-Tasten mit Aufdruck (Stumm, TG vor …) ausgeschrieben, F1–F9, DMR … wie gedruckt."""
    key = f"keys.{button}"
    text = tr(key, language)
    return button if text == key else text


class KeysPage(Page):
    """Jede Taste kurz/lang mit einer Funktion aus dem Katalog belegen.

    Eine Zeile je Taste über die volle Breite: „R1“ | „kurz: FAV 1“ | „lang: –“.
    Drehrichtung und Werkseinstellung liegen klein unten neben „Zurück“.
    """

    TILE = "keys"

    def __init__(self, parent: QWidget | None, language: str, bindings: KeyBindings,
                 knob_reverse: Callable[[], bool] | None = None,
                 set_knob_reverse: Callable[[bool], None] | None = None, *,
                 buttons: tuple[str, ...] | None = None) -> None:
        super().__init__(parent, language, tr("page.keys", language))
        self.bindings = bindings
        # Gehäuse mit Expandern: nur dessen Tasten (Tischaufbau L/R/MU/MD ausgeblendet, 0.2.1.314)
        self.buttons = tuple(buttons) if buttons else BUTTONS
        self._knob_reverse = knob_reverse
        self._set_knob_reverse = set_knob_reverse
        left = QVBoxLayout()
        hint = QLabel(tr("keys.fixed", language) + " " + tr("keys.learn", language))
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        left.addWidget(hint)
        _area, column = make_scroll(left)
        self.body.addLayout(left, 1)
        self.slot_buttons: dict[tuple[str, str], QPushButton] = {}
        self.name_labels: dict[str, QLabel] = {}
        rows = QGridLayout()
        rows.setColumnStretch(1, 1)
        rows.setColumnStretch(2, 1)
        for index, button in enumerate(self.buttons):
            name = QLabel(button_name(button, language))
            name.setObjectName("keyname")
            rows.addWidget(name, index, 0)
            self.name_labels[button] = name
            for offset, press in enumerate(PRESSES, start=1):
                widget = QPushButton()
                widget.setObjectName("slot")
                widget.clicked.connect(lambda _=False, b=button, p=press: self.choose(b, p))
                rows.addWidget(widget, index, offset)
                self.slot_buttons[(button, press)] = widget
        column.addLayout(rows)
        column.addStretch(1)
        self.reverse_button: QPushButton | None = None
        if knob_reverse is not None and set_knob_reverse is not None:
            self.reverse_button = QPushButton()
            self.reverse_button.setObjectName("small")
            self.reverse_button.clicked.connect(self.toggle_reverse)
            self.add_footer_button(self.reverse_button)
        self.reset_button = QPushButton(tr("keys.reset", language))
        self.reset_button.setObjectName("small")
        self.reset_button.clicked.connect(self.reset)
        self.add_footer_button(self.reset_button)
        self.refresh()
        self.slot_buttons[(self.buttons[0], PRESSES[0])].setFocus()

    def slot_text(self, button: str, press: str) -> str:
        return f"{button_name(button, self.language)} · {tr('keys.' + press, self.language)}"

    def action_text(self, action) -> str:
        from carendmr.digifunk.actions import Action

        return tr("keys.none", self.language) if action is Action.NONE else action_label(action, self.language)

    def refresh(self) -> None:
        for (button, press), widget in self.slot_buttons.items():
            action = self.bindings.action_for(button, press)
            widget.setText(f"{tr('keys.' + press, self.language)}: {self.action_text(action)}")
        if self.reverse_button is not None and self._knob_reverse is not None:
            state = tr("keys.reverse_on" if self._knob_reverse() else "keys.reverse_off", self.language)
            self.reverse_button.setText(tr("keys.reverse_short", self.language, state=state))

    def learn(self, button: str, press: str) -> bool:
        """Lernmodus: gedrückte Taste des Bedienfelds → ihr Platz bekommt den Fokus."""
        widget = self.slot_buttons.get((button, press))
        if widget is None:
            return False
        widget.setFocus()
        self._ensure_visible()
        self.show_message(tr("keys.found", self.language, slot=self.slot_text(button, press)))
        return True

    def toggle_reverse(self) -> None:
        if self._knob_reverse is None or self._set_knob_reverse is None:
            return
        self._set_knob_reverse(not self._knob_reverse())
        self.refresh()

    def used_slots(self, action, skip: tuple[str, str] | None = None) -> list[str]:
        """Wo eine Funktion schon liegt: „F9 kurz“ … (nur sichtbare Tasten, ohne „keine Funktion“)."""
        from carendmr.digifunk.actions import Action

        if action is Action.NONE:
            return []
        return [self.slot_text(button, press) for button in self.buttons for press in PRESSES
                if (button, press) != skip and self.bindings.action_for(button, press) is action]

    def take_from_others(self, action, keep: tuple[str, str]) -> list[str]:
        """Der Letzte gewinnt (Wunsch 12.12.): die Funktion von den anderen sichtbaren Tasten nehmen."""
        from carendmr.digifunk.actions import Action

        if action is Action.NONE:
            return []
        freed = []
        for button in self.buttons:
            for press in PRESSES:
                if (button, press) != keep and self.bindings.action_for(button, press) is action:
                    self.bindings.assign(button, press, Action.NONE)
                    freed.append(self.slot_text(button, press))
        return freed

    def option_text(self, action, skip: tuple[str, str] | None = None) -> str:
        """Eintrag in „Funktion wählen“: schon belegte Funktionen mit Taste in Klammern (0.2.1.314)."""
        text = action_label(action, self.language)
        used = self.used_slots(action, skip)
        return f"{text}   " + tr("keys.used_by", self.language, slots=", ".join(used)) if used else text

    def choose(self, button: str, press: str) -> None:
        current = self.bindings.action_for(button, press)
        options = [(a.value, self.option_text(a, skip=(button, press))) for a in ASSIGNABLE_ACTIONS]
        dialog = ChoiceDialog(self, self.language,
                              tr("keys.choose", self.language, slot=self.slot_text(button, press)),
                              options, current.value,
                              hint=tr("keys.choose_hint", self.language, action=self.action_text(current)))
        dialog.exec()
        if dialog.choice:
            from carendmr.digifunk.actions import parse_action

            action = parse_action(dialog.choice)
            if action is not None:
                freed = self.take_from_others(action, (button, press))
                self.bindings.assign(button, press, action)
                text = tr("keys.saved", self.language, slot=self.slot_text(button, press),
                          action=self.action_text(action))
                if freed:
                    text += " " + tr("keys.moved", self.language, slots=", ".join(freed))
                self.show_message(text)
        self.refresh()
        self.slot_buttons[(button, press)].setFocus()

    def reset(self) -> None:
        if ConfirmDialog.ask(self, self.language, tr("keys.confirm_reset", self.language)):
            self.bindings.reset()
            self.show_message(tr("keys.reset", self.language))
            self.refresh()


# ----------------------------------------------------------------- System
class SystemPage(Page):
    """Systeminfo, Update, DigiFunk neu starten, Neustart, Herunterfahren, Beenden."""

    TILE = "system"

    def __init__(self, parent: QWidget | None, language: str, panel: SystemPanel, *,
                 version: str, log_path: Path | None = None,
                 on_quit: Callable[[], None] | None = None,
                 on_restart: Callable[[], None] | None = None,
                 on_setup: Callable[[], None] | None = None, autostart=None,
                 settings_page: Callable[[QWidget], "Page"] | None = None,
                 device_mode=None, on_contacts: Callable[[], None] | None = None,
                 contacts_text: Callable[[], str] | None = None, section: str = "",
                 packages_page: Callable[[QWidget], "Page"] | None = None) -> None:
        # 0.2.1.277: ``section`` „updates“ (Systeminfo, Updates) oder „system“ (Pakete und
        # Sicherung, Start, Beenden) für die Kacheln unter Einstellungen; leer = alles.
        self.section = section
        super().__init__(parent, language, tr(f"tile.{section}" if section else "page.system", language),
                         tile=section or None)
        self.packages_page = packages_page
        self.on_contacts = on_contacts
        self.contacts_text = contacts_text
        self.device_mode = device_mode
        self.panel = panel
        self.settings_page = settings_page
        self.on_setup = on_setup
        self.autostart = autostart
        self.version = version
        self.on_quit = on_quit
        self.on_restart = on_restart
        self.log_path = log_path
        _area, column = make_scroll(self.body)
        grid = QGridLayout()
        self.info_button = QPushButton(tr("sys.info", language))
        self.info_button.clicked.connect(self.open_info)
        self.settings_button = QPushButton(tr("sys.settings", language))
        self.settings_button.clicked.connect(self.open_settings)
        self.settings_button.setEnabled(settings_page is not None)
        self.check_button = QPushButton(tr("sys.check", language))
        self.check_button.clicked.connect(self.check_update)
        self.install_button = QPushButton(tr("sys.install", language))
        self.install_button.clicked.connect(self.install_update)
        restart = QPushButton(tr("sys.restart_app", language))
        restart.clicked.connect(self.restart_app)
        quit_button = QPushButton(tr("quit", language))
        quit_button.clicked.connect(self.quit_app)
        reboot = QPushButton(tr("sys.reboot", language))
        reboot.clicked.connect(self.reboot)
        shutdown = QPushButton(tr("sys.shutdown", language))
        shutdown.clicked.connect(self.shutdown)
        setup = QPushButton(tr("sys.setup", language))
        setup.clicked.connect(self.start_setup)
        self.autostart_button = QPushButton()
        self.autostart_button.setCheckable(True)
        self.autostart_button.clicked.connect(self.toggle_autostart)
        # Kontakte aktualisieren (bisher Kachel „Kontakte“ im Menü, 0.2.1.276)
        self.contacts_button = QPushButton(tr("contacts_update", language))
        self.contacts_button.clicked.connect(self.update_contacts)
        self.contacts_button.setEnabled(on_contacts is not None)
        self.device_button = QPushButton()      # Gerätebetrieb ohne Desktop (E11, 0.2.1.254)
        self.device_button.setCheckable(True)
        self.device_button.clicked.connect(self.toggle_device_mode)
        # Nach Gruppen (Wunsch 06.12.): Gerät, Updates, Start – darunter fest die Leiste
        # „Beenden“ mit allen Knöpfen, die DigiFunk oder den Pi beenden (immer sichtbar).
        self.packages_button = QPushButton(tr("page.packages", language))     # bisher unter Favoriten
        self.packages_button.clicked.connect(self.open_packages)
        self.packages_button.setVisible(packages_page is not None)
        if section == "updates":
            groups = (("sys.group.info", (self.info_button,)),
                      ("sys.group.updates", (self.check_button, self.install_button)))
        elif section == "system":
            groups = (("sys.group.backup", (self.packages_button,)),
                      ("sys.group.start", (self.autostart_button, self.device_button)))
        else:
            groups = (
                ("sys.group.device", (self.info_button, self.settings_button, setup)),
                ("sys.group.updates", (self.check_button, self.install_button, self.contacts_button)),
                ("sys.group.start", (self.autostart_button, self.device_button)),
            )
        for widget in (self.settings_button, setup, self.contacts_button, self.packages_button,
                       self.info_button, self.check_button, self.install_button,
                       self.autostart_button, self.device_button):
            if not any(widget in widgets for _title, widgets in groups):
                widget.setVisible(False)
        # Je Gruppe eine Zeile (6 Spalten: 3 Knöpfe je 2, 2 Knöpfe je 3) – passt ohne Scrollen.
        for row, (title, widgets) in enumerate(groups):
            heading = QLabel(tr(title, language))
            heading.setObjectName("section")
            grid.addWidget(heading, 2 * row, 0, 1, 6)
            span = 6 // len(widgets)
            for index, widget in enumerate(widgets):
                grid.addWidget(widget, 2 * row + 1, index * span, 1, span)
        for col in range(6):
            grid.setColumnStretch(col, 1)
        column.addLayout(grid)
        column.addStretch(1)
        bar = QFrame()
        bar.setObjectName("powerbar")
        power = QHBoxLayout(bar)
        power.setContentsMargins(0, 0, 0, 0)
        for widget in (restart, quit_button, reboot, shutdown):
            power.addWidget(widget, 1)
        if section != "updates":            # „Beenden“-Leiste: System (und ganze Seite)
            self.add_bottom_bar(bar)
        else:
            bar.setParent(self)
            bar.hide()
        # Nach dem Installieren: Neustart gleich hier (Wunsch Pi 07.12.2026, 0.2.1.285)
        self.update_restart_button = QPushButton(tr("sys.restart_app", language))
        self.update_restart_button.clicked.connect(self.restart_app)
        self.update_restart_button.setVisible(False)
        self.add_footer_button(self.update_restart_button)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(JOB_POLL_MS)
        self._update_buttons()
        self._update_autostart()
        self._update_contacts_text()
        (self.packages_button if section == "system" and packages_page is not None
         else self.autostart_button if section == "system" else self.info_button).setFocus()

    def update_contacts(self) -> None:
        if self.on_contacts is not None:
            self.on_contacts()
        self._update_contacts_text()

    def open_packages(self) -> None:
        if self.packages_page is None:
            return
        page = self.packages_page(self)
        if page is None:
            self.show_message(tr("not_available", self.language))
            return
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf System
        self.packages_button.setFocus()

    def _update_contacts_text(self) -> None:
        if self.contacts_text is not None:
            text = self.contacts_text()
            if self.contacts_button.text() != text:
                self.contacts_button.setText(text)
                self.contacts_button.setToolTip(text)

    def build_info_page(self) -> "SystemInfoPage":
        from carendmr.digifunk.system_info import SystemInfo

        root = Path(getattr(self.panel, "root", ".") or ".")
        info = SystemInfo(self.version, root, self.log_path)
        return SystemInfoPage(self, self.language, info)

    def open_info(self) -> None:
        page = self.build_info_page()
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Seite System
        self.info_button.setFocus()

    def open_settings(self) -> None:
        if self.settings_page is None:
            return
        page = self.settings_page(self)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Seite System
        self.settings_button.setFocus()

    def _update_autostart(self) -> None:
        supported = self.autostart is not None and self.autostart.supported
        enabled = supported and self.autostart.enabled()
        self.autostart_button.setEnabled(supported)
        self.autostart_button.setChecked(enabled)
        key = "autostart.unsupported" if not supported else ("autostart.on" if enabled else "autostart.off")
        self.autostart_button.setText(tr(key, self.language))
        mode = self.device_mode
        device_supported = mode is not None and mode.supported
        device_on = device_supported and mode.enabled()
        self.device_button.setEnabled(device_supported)
        self.device_button.setChecked(device_on)
        key = "device.unsupported" if not device_supported else ("device.on" if device_on else "device.off")
        self.device_button.setText(tr(key, self.language))

    def toggle_autostart(self) -> None:
        from carendmr.digifunk.autostart import AutostartError

        try:
            turn_on = not self.autostart.enabled()
            self.autostart.set_enabled(turn_on)
            if turn_on and self.device_mode is not None and self.device_mode.enabled():
                self.device_mode.disable(restore_autostart=False)   # schließen sich aus
                self.show_message(tr("device.off_by_autostart", self.language))
        except (AutostartError, OSError) as error:
            self.show_message(tr("sys.failed", self.language, error=str(error)))
        self._update_autostart()

    def toggle_device_mode(self) -> None:
        """Gerätebetrieb ein/aus – gilt ab dem nächsten Einschalten (Konzept E11)."""
        from carendmr.digifunk.autostart import AutostartError
        from carendmr.digifunk.device_mode import DeviceModeError

        try:
            on = self.device_mode.set_enabled(not self.device_mode.enabled())
            self.show_message(tr("device.now_on" if on else "device.now_off", self.language))
        except (DeviceModeError, AutostartError, OSError) as error:
            self.show_message(tr("sys.failed", self.language, error=str(error)))
        self._update_autostart()

    def start_setup(self) -> None:
        if self.on_setup is not None and self._confirm("sys.confirm_setup"):
            self.accept()
            self.on_setup()

    def _update_buttons(self) -> None:
        busy = self.panel.job.running
        info = self.panel.update_info
        self.check_button.setEnabled(not busy)
        self.install_button.setEnabled(not busy and info is not None and info.update_available)

    def check_update(self) -> None:
        if self.panel.check_update():
            self.show_message(tr("sys.checking", self.language))
        self._update_buttons()

    def install_update(self) -> None:
        if self.panel.install_update():
            self.show_message(tr("sys.installing", self.language))
        self._update_buttons()

    def poll(self) -> None:
        self._update_contacts_text()
        done = self.panel.take_result()
        if done is not None:
            name, result, error = done
            lang = self.language
            if error:
                self.show_message(tr("sys.failed", lang, error=error))
            elif name == "check":
                if result.update_available:
                    text = tr("sys.available", lang, installed=result.installed, available=result.available)
                    self.show_message(f"{text} {result.note}".strip())
                else:
                    self.show_message(tr("sys.current", lang, version=result.installed))
            elif name == "install":
                self.show_message(tr("sys.installed", lang, text=str(result)))
                self.offer_restart()
        self._update_buttons()

    def _confirm(self, key: str) -> bool:
        return ConfirmDialog.ask(self, self.language, tr(key, self.language))

    def offer_restart(self) -> None:
        """Update installiert: gleich fragen; bei Nein bleibt „DigiFunk neu starten“ auf der Seite."""
        if self.on_restart is None:
            return
        self.update_restart_button.setVisible(True)
        if self._confirm("sys.confirm_update_restart"):
            self.accept()
            self.on_restart()
        else:
            self.update_restart_button.setFocus()

    def restart_app(self) -> None:
        if self.on_restart is not None and self._confirm("sys.confirm_restart"):
            self.accept()
            self.on_restart()

    def quit_app(self) -> None:
        if self.on_quit is not None and self._confirm("sys.confirm_quit"):
            self.accept()
            self.on_quit()

    def _system(self, key: str, action: Callable[[], str]) -> None:
        if not self._confirm(key):
            return
        try:
            self.show_message(action())
        except MenuError as error:
            self.show_message(tr("sys.failed", self.language, error=str(error)))

    def reboot(self) -> None:
        self._system("sys.confirm_reboot", self.panel.reboot)

    def shutdown(self) -> None:
        self._system("sys.confirm_shutdown", self.panel.shutdown)

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


# ------------------------------------------------------------- Systeminfo
INFO_REFRESH_MS = 2000


class SystemInfoPage(Page):
    """Menü → System → Systeminfo: alle Angaben untereinander, alle 2 s aufgefrischt."""

    TILE = "system"

    def __init__(self, parent: QWidget | None, language: str, info) -> None:
        super().__init__(parent, language, tr("sys.info", language))
        self.info = info
        _area, column = make_scroll(self.body)
        self.grid = QGridLayout()
        self.grid.setColumnStretch(1, 1)
        self.grid.setHorizontalSpacing(24)
        column.addLayout(self.grid)
        column.addStretch(1)
        self.value_labels: dict[str, QLabel] = {}
        self.refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(INFO_REFRESH_MS)
        self.back_button.setFocus()

    def refresh(self) -> None:
        try:
            rows = self.info.rows(self.language)
        except Exception as error:   # Systeminfo darf DigiFunk nie stören
            _log.warning("Systeminfo nicht lesbar: %s", error)
            return
        for index, (name, value) in enumerate(rows):
            label = self.value_labels.get(name)
            if label is None:
                title = QLabel(name)
                title.setObjectName("infoname")
                label = QLabel()
                label.setWordWrap(True)
                self.grid.addWidget(title, index, 0)
                self.grid.addWidget(label, index, 1)
                self.value_labels[name] = label
            label.setText(value)

    def text(self) -> str:
        return "\n".join(f"{name}: {label.text()}" for name, label in self.value_labels.items())

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


def language_label(language: str) -> str:
    """„Sprache: Deutsch → Language: English“."""
    from carendmr.digifunk.settings import LANGUAGES

    other = LANGUAGES[(LANGUAGES.index(language) + 1) % len(LANGUAGES)] if language in LANGUAGES else LANGUAGES[0]
    return f"{tr('language', language)} → {tr('language', other)}"


class SettingsPage(Page):
    """Menü → System → Einstellungen: Sprachassistent (0.2.1.235), später mehr.

    Jede Schaltfläche schaltet weiter und speichert sofort (``settings.update``);
    ``on_change`` meldet die Änderung (Assistent starten/anhalten).
    """

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, settings, *,
                 on_change: Callable[[], None] | None = None,
                 voice_state: Callable[[], str] | None = None,
                 tx_limit: Callable[[], int] | None = None, blocklist=None, backlight=None,
                 server_switch=None, callwatch=None, logbook_stations=None, position=None,
                 bluetooth=None, web=None, section: str = "",
                 on_setup: Callable[[], None] | None = None,
                 on_contacts: Callable[[], None] | None = None,
                 contacts_text: Callable[[], str] | None = None,
                 on_tg_names: Callable[[], None] | None = None,
                 tg_names_text: Callable[[], str] | None = None,
                 stations=None, on_station_switch: Callable[[object], None] | None = None,
                 wifi=None, wifi_guard: Callable[[], bool] | None = None,
                 wifi_state: Callable[[], object] | None = None) -> None:
        # 0.2.1.277: ``section`` zeigt nur die Einträge einer Einstellungs-Kachel
        # (Sprachhilfe, Anzeige, Einrichtung, Funkbetrieb); leer = alles (wie bisher).
        self.section = section
        super().__init__(parent, language, tr(f"tile.{section}" if section else "page.settings", language),
                         tile=section or None)
        self.on_setup = on_setup
        self.wifi = wifi
        self.wifi_guard = wifi_guard
        self.wifi_state = wifi_state
        self.stations = stations
        self.on_station_switch = on_station_switch
        self.on_contacts = on_contacts
        self.contacts_text = contacts_text
        self.on_tg_names = on_tg_names
        self.tg_names_text = tg_names_text
        self.settings = settings
        self.web = web
        self.bluetooth = bluetooth
        self.position = position
        self.callwatch = callwatch
        self.logbook_stations = logbook_stations
        self.server_switch = server_switch
        self.blocklist = blocklist
        self.backlight = backlight
        self.on_change = on_change
        self.voice_state = voice_state
        self.tx_limit = tx_limit
        _area, column = make_scroll(self.body)
        self.language_button = QPushButton()            # Sprache der Oberfläche (0.2.1.248)
        self.language_button.clicked.connect(self.next_language)
        column.addWidget(self.language_button)
        self.voice_button = QPushButton()
        self.voice_button.setCheckable(True)
        self.voice_button.clicked.connect(self.toggle_voice)
        self.wake_button = QPushButton()
        self.wake_button.setCheckable(True)
        self.wake_button.clicked.connect(self.toggle_wake)
        self.feedback_button = QPushButton()
        self.feedback_button.clicked.connect(self.next_feedback)
        self.echo_button = QPushButton()
        self.echo_button.setCheckable(True)
        self.echo_button.clicked.connect(self.toggle_echo)
        for widget in (self.voice_button, self.wake_button, self.echo_button, self.feedback_button):
            column.addWidget(widget)
        self.voice_hint = QLabel(tr("set.voice_hint", language))
        self.voice_hint.setObjectName("hint")
        self.voice_hint.setWordWrap(True)
        column.addWidget(self.voice_hint)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        column.addWidget(self.state_label)
        self.tx_warning_button = QPushButton()          # Vorwarnung Sendezeit (0.2.1.243)
        self.tx_warning_button.clicked.connect(self.next_tx_warning)
        column.addWidget(self.tx_warning_button)
        self.min_call_button = QPushButton()            # kurze Durchgänge (0.2.1.244)
        self.min_call_button.clicked.connect(self.next_min_call)
        self.tx_limit_label = QLabel()
        self.tx_limit_label.setObjectName("hint")
        self.tx_limit_label.setWordWrap(True)
        column.addWidget(self.tx_limit_label)
        column.addWidget(self.min_call_button)
        self.night_button = QPushButton()               # Nachtbetrieb (0.2.1.259)
        self.night_button.clicked.connect(self.open_night)
        column.addWidget(self.night_button)
        self.led_button = QPushButton()                 # LED-Helligkeit (0.2.1.316)
        self.led_button.clicked.connect(self.next_led_brightness)
        column.addWidget(self.led_button)
        self.blocklist_button = QPushButton()           # Sperrliste (0.2.1.257)
        self.blocklist_button.clicked.connect(self.open_blocklist)
        self.blocklist_button.setVisible(blocklist is not None)
        column.addWidget(self.blocklist_button)
        self.watch_button = QPushButton()               # Rufzeichen beobachten (0.2.1.263)
        self.watch_button.clicked.connect(self.open_watch)
        self.watch_button.setVisible(callwatch is not None)
        column.addWidget(self.watch_button)
        self.web_button = QPushButton()                 # Web-Verwaltung (0.2.1.269)
        self.web_button.setCheckable(True)
        self.web_button.clicked.connect(self.toggle_web)
        self.web_password_button = QPushButton(tr("set.web_password", language))
        self.web_password_button.clicked.connect(self.ask_web_password)
        self.web_label = QLabel()
        self.web_label.setObjectName("hint")
        self.web_label.setWordWrap(True)
        self.web_pair_button = QPushButton(tr("set.web_pair", language))    # Studio koppeln (0.2.1.337)
        self.web_pair_button.clicked.connect(self.open_pairing)
        for widget in (self.web_button, self.web_pair_button, self.web_password_button, self.web_label):
            widget.setVisible(web is not None)
            column.addWidget(widget)
        self.bluetooth_button = QPushButton(tr("set.bluetooth", language))   # Headset (0.2.1.268)
        self.bluetooth_button.clicked.connect(self.open_bluetooth)
        self.bluetooth_button.setVisible(bluetooth is not None)
        column.addWidget(self.bluetooth_button)
        self.position_button = QPushButton()            # Standort an BrandMeister (0.2.1.264)
        self.position_button.clicked.connect(self.edit_position)
        self.position_hint = QLabel(tr("set.position_hint", language))
        self.position_hint.setObjectName("hint")
        self.position_hint.setWordWrap(True)
        for widget in (self.position_button, self.position_hint):
            widget.setVisible(position is not None)
            column.addWidget(widget)
        self.server_button = QPushButton()              # Serverwechsel (0.2.1.262)
        self.server_button.setCheckable(True)
        self.server_button.clicked.connect(self.toggle_server)
        self.server_hint = QLabel(tr("set.server_hint", language))
        self.server_hint.setObjectName("hint")
        self.server_hint.setWordWrap(True)
        for widget in (self.server_button, self.server_hint):
            widget.setVisible(server_switch is not None)
            column.addWidget(widget)
        self.wifi_button = QPushButton()                # WLAN-Profile (0.2.1.336)
        self.wifi_button.clicked.connect(self.open_wifi)
        self.wifi_button.setVisible(wifi is not None)
        column.addWidget(self.wifi_button)
        self.stations_button = QPushButton()            # Mehrere Stationen (E7, 0.2.1.329)
        self.stations_button.clicked.connect(self.open_stations)
        self.stations_button.setVisible(stations is not None)
        column.addWidget(self.stations_button)
        # Ersteinrichtung und Kontakte (bisher System bzw. Kachel „Kontakte“) – Kachel Einrichtung
        self.setup_button = QPushButton(tr("sys.setup", language))
        self.setup_button.clicked.connect(self.start_setup)
        self.contacts_button = QPushButton(tr("contacts_update", language))
        self.contacts_button.clicked.connect(self.update_contacts)
        self.contacts_button.setEnabled(on_contacts is not None)
        self.tg_names_button = QPushButton(tr("tgnames_update", language))     # 0.2.1.279
        self.tg_names_button.clicked.connect(self.update_tg_names)
        self.tg_names_button.setEnabled(on_tg_names is not None)
        for widget in (self.setup_button, self.contacts_button, self.tg_names_button):
            widget.setVisible(bool(section))
            column.addWidget(widget)
        column.addStretch(1)
        self._hidden: set[int] = set()
        self._apply_section(column)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update_texts)
        self._timer.start(JOB_POLL_MS)
        self.update_texts()
        self.update_station_text()
        self.update_wifi_text()
        self._first_visible().setFocus()

    SECTIONS = {
        "assist": ("voice_button", "wake_button", "echo_button", "feedback_button", "voice_hint", "state_label"),
        "display": ("language_button", "night_button", "led_button"),
        "setup": ("wifi_button", "web_button", "web_pair_button", "web_password_button", "web_label",
                  "stations_button", "position_button", "position_hint", "server_button", "server_hint",
                  "contacts_button", "tg_names_button", "setup_button"),
        "operation": ("tx_warning_button", "tx_limit_label", "min_call_button", "blocklist_button"),
    }
    ALL_WIDGETS = ("language_button", "voice_button", "wake_button", "echo_button", "feedback_button",
                   "voice_hint", "state_label", "tx_warning_button", "tx_limit_label", "min_call_button",
                   "night_button", "led_button", "blocklist_button", "watch_button", "web_button", "web_password_button",
                   "web_pair_button", "web_label", "bluetooth_button", "position_button", "position_hint", "server_button",
                   "server_hint", "setup_button", "contacts_button", "stations_button", "wifi_button")

    # Gruppen mit Überschrift wie am Handy (Wunsch Axel 13.12., 0.2.1.340); Reihenfolge = SECTIONS
    GROUPS = {
        "setup": (("grp.connect", ("wifi_button", "web_button", "web_pair_button", "web_password_button",
                                   "web_label")),
                  ("grp.station", ("stations_button", "position_button", "position_hint", "server_button",
                                   "server_hint")),
                  ("grp.data", ("contacts_button", "tg_names_button")),
                  ("grp.restart", ("setup_button",))),
    }

    def _apply_section(self, column) -> None:
        """Einträge einer Kachel in deren Reihenfolge zeigen, alle anderen verbergen."""
        if not self.section:
            return
        shown = self.SECTIONS.get(self.section, ())
        for name in self.ALL_WIDGETS:
            widget = getattr(self, name)
            if name not in shown:
                widget.setVisible(False)
                self._hidden.add(id(widget))
            column.removeWidget(widget)
        groups = self.GROUPS.get(self.section)
        if not groups:
            for index, name in enumerate(shown):
                column.insertWidget(index, getattr(self, name))
            return
        self.group_frames: dict[str, QFrame] = {}
        for index, (title, names) in enumerate(groups):
            frame = QFrame()
            frame.setObjectName("group")
            box = QVBoxLayout(frame)
            box.setContentsMargins(12, 8, 12, 12)
            box.setSpacing(8)
            label = QLabel(tr(title, self.language))
            label.setObjectName("grouptitle")
            box.addWidget(label)
            for name in names:
                box.addWidget(getattr(self, name))
            column.insertWidget(index, frame)
            self.group_frames[title] = frame

    def _update_groups(self) -> None:
        """Gruppe ohne sichtbaren Eintrag ausblenden (z. B. ohne Stationen und Serverwechsel)."""
        for title, names in self.GROUPS.get(self.section, ()):
            frame = getattr(self, "group_frames", {}).get(title)
            if frame is not None:
                frame.setVisible(any(not getattr(self, name).isHidden() for name in names))

    def _first_visible(self) -> QWidget:
        names = self.SECTIONS.get(self.section, ()) if self.section else ("language_button",)
        for name in names:
            widget = getattr(self, name)
            if isinstance(widget, QPushButton) and id(widget) not in self._hidden and not widget.isHidden():
                return widget
        return self.back_button

    def start_setup(self) -> None:
        if self.on_setup is not None and ConfirmDialog.ask(self, self.language,
                                                           tr("sys.confirm_setup", self.language)):
            self.on_setup()

    def update_contacts(self) -> None:
        if self.on_contacts is not None:
            self.on_contacts()
            self.show_message(tr("contacts_running", self.language))
        self.update_texts()

    def update_tg_names(self) -> None:
        if self.on_tg_names is not None:
            self.on_tg_names()
            self.show_message(tr("tgnames_running", self.language))
        self.update_texts()

    def _changed(self, **changes) -> None:
        self.settings.update(**changes)
        if self.on_change is not None:
            try:
                self.on_change()
            except Exception as error:      # Einstellungen sind gespeichert, Start später
                self.show_message(tr("voice.error", self.language, error=str(error)))
        self.update_texts()

    def next_language(self) -> None:
        """Sprache umschalten; die Seite übernimmt die neuen Texte sofort."""
        from carendmr.digifunk.settings import LANGUAGES

        other = LANGUAGES[(LANGUAGES.index(self.language) + 1) % len(LANGUAGES)] \
            if self.language in LANGUAGES else LANGUAGES[0]
        self.settings.update(language=other)
        self.language = other
        title = tr(f"tile.{self.section}" if self.section else "page.settings", other)
        self.setWindowTitle(title)
        self.title_label.setText(title)
        self.back_button.setText(tr("back", other))
        self.voice_hint.setText(tr("set.voice_hint", other))
        self.update_station_text()
        self.update_texts()

    def toggle_voice(self) -> None:
        self._changed(voice_enabled=not self.settings.settings.voice_enabled)

    def toggle_wake(self) -> None:
        self._changed(voice_wake_word=not self.settings.settings.voice_wake_word)

    def toggle_echo(self) -> None:
        self._changed(voice_echo=not self.settings.settings.voice_echo)

    def next_feedback(self) -> None:
        from carendmr.digifunk.settings import FEEDBACK_MODES

        current = self.settings.settings.voice_feedback
        index = FEEDBACK_MODES.index(current) if current in FEEDBACK_MODES else -1
        self._changed(voice_feedback=FEEDBACK_MODES[(index + 1) % len(FEEDBACK_MODES)])

    def next_tx_warning(self) -> None:
        from carendmr.digifunk.tx_warning import WARNING_CHOICES

        current = self.settings.settings.tx_warning_seconds
        index = WARNING_CHOICES.index(current) if current in WARNING_CHOICES else 0
        self.settings.update(tx_warning_seconds=WARNING_CHOICES[(index + 1) % len(WARNING_CHOICES)])
        self.update_texts()

    def next_min_call(self) -> None:
        from carendmr.digifunk.radio import MIN_CALL_CHOICES

        current = self.settings.settings.min_call_seconds
        index = MIN_CALL_CHOICES.index(current) if current in MIN_CALL_CHOICES else 0
        self.settings.update(min_call_seconds=MIN_CALL_CHOICES[(index + 1) % len(MIN_CALL_CHOICES)])
        self.update_texts()

    def toggle_server(self) -> None:
        self.settings.update(server_auto=not self.settings.settings.server_auto)
        self.update_texts()

    def next_led_brightness(self) -> None:
        """Nächste Stufe 100 → 60 → 30 → 15 → 5 % → 100 %; wirkt sofort (0.2.1.316)."""
        from carendmr.digifunk.panel import LED_BRIGHTNESS_CHOICES

        current = self.settings.settings.led_brightness
        index = LED_BRIGHTNESS_CHOICES.index(current) if current in LED_BRIGHTNESS_CHOICES else 0
        self.settings.update(led_brightness=LED_BRIGHTNESS_CHOICES[(index + 1) % len(LED_BRIGHTNESS_CHOICES)])
        self.update_texts()

    def open_night(self) -> None:
        page = NightPage(self, self.language, self.settings, backlight=self.backlight)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Einstellungen
        self.update_texts()
        self.night_button.setFocus()

    def update_station_text(self) -> None:
        """Knopf „Station: DK7EE · … …“ (Datei nur hier lesen, nicht im Takt)."""
        if self.stations is None:
            return
        active = self.stations.active()
        self.stations_button.setText(tr("set.stations", self.language, station=active.label())
                                     if active is not None else tr("set.stations_none", self.language))

    def update_wifi_text(self) -> None:
        """Knopf „WLAN: Zuhause …“ aus dem zuletzt gemerkten Zustand (kein nmcli im Takt)."""
        state = self.wifi_state() if self.wifi_state is not None else None
        name = (getattr(state, "profile", "") or getattr(state, "ssid", "")) if state is not None else ""
        self.wifi_button.setText(tr("set.wifi", self.language, name=name) if name
                                 else tr("set.wifi_none", self.language))

    def open_wifi(self) -> None:
        if self.wifi is None:
            return
        page = WifiPage(self, self.language, self.wifi, guard=self.wifi_guard)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()
        self.update_wifi_text()
        self.wifi_button.setFocus()

    def open_stations(self) -> None:
        if self.stations is None:
            return
        page = StationsPage(self, self.language, self.stations, on_switch=self.on_station_switch)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()
        self.update_station_text()
        self.stations_button.setFocus()

    def open_blocklist(self) -> None:
        if self.blocklist is None:
            return
        page = BlocklistPage(self, self.language, self.blocklist)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Einstellungen
        self.update_texts()
        self.blocklist_button.setFocus()

    def ask_web_password(self) -> bool:
        """Kennwort der Web-Verwaltung festlegen (zweimal eingeben); True = gespeichert."""
        from carendmr.digifunk.dialogs import TextDialog

        lang = self.language
        texts = []
        for key in ("web.password_title", "web.password_again"):
            dialog = TextDialog(self, lang, tr(key, lang), secret=True, hint=tr("web.password_hint", lang))
            if dialog.exec() != TextDialog.DialogCode.Accepted:
                return False
            texts.append(dialog.text)
        if texts[0] != texts[1]:
            self.show_message(tr("web.password_mismatch", lang))
            return False
        try:
            self.web.set_password(texts[0])
        except ValueError as error:
            self.show_message(str(error))
            return False
        self.show_message(tr("web.password_saved", lang))
        self.update_texts()
        return True

    def toggle_web(self) -> None:
        if self.web is None:
            return
        on = not self.settings.settings.web_enabled
        if on and not self.web.configured() and not self.ask_web_password():
            self.update_texts()
            return
        self.settings.update(web_enabled=on)
        self.web.sync()
        if on and not self.web.running():
            self.show_message(tr("web.failed", self.language, error=self.web.error()))
        self.update_texts()

    def open_pairing(self) -> None:
        """Handy oder PC per QR-Code mit DigiFunk Studio koppeln (0.2.1.337)."""
        if self.web is None or not self.web.running():
            return
        page = PairPage(self, self.language, self.web.pair)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()
        self.web_pair_button.setFocus()

    def open_bluetooth(self) -> None:
        if self.bluetooth is None:
            return
        page = BluetoothPage(self, self.language, self.bluetooth, self.settings)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Einstellungen
        self.update_texts()
        self.bluetooth_button.setFocus()

    def edit_position(self) -> None:
        from carendmr.digifunk.dialogs import TextDialog
        from carendmr.digifunk.position import PositionError

        if self.position is None:
            return
        lang = self.language
        dialog = TextDialog(self, lang, tr("pos.title", lang), self.position.locator(),
                            hint=tr("pos.hint", lang))
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return
        try:
            result = self.position.set_locator(dialog.text)
        except (PositionError, OSError) as error:
            self.show_message(str(error))
        else:
            self.show_message(tr("pos.cleared", lang) if result is None
                              else tr("pos.saved", lang, locator=self.position.locator()))
        self.update_texts()
        self.position_button.setFocus()

    def open_watch(self) -> None:
        if self.callwatch is None:
            return
        page = WatchPage(self, self.language, self.callwatch, self.settings,
                         logbook_stations=self.logbook_stations)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Einstellungen
        self.update_texts()
        self.watch_button.setFocus()

    def update_texts(self) -> None:
        self._update_groups()
        current = self.settings.settings
        lang = self.language
        if self.contacts_text is not None:
            text = self.contacts_text()
            if self.contacts_button.text() != text:
                self.contacts_button.setText(text)
        if self.tg_names_text is not None:
            text = self.tg_names_text()
            if self.tg_names_button.text() != text:
                self.tg_names_button.setText(text)
        self.language_button.setText(language_label(lang))
        if self.web is not None:
            running = self.web.running()
            self.web_button.setChecked(running)
            self.web_button.setText(tr("set.web_on" if running else "set.web_off", lang))
            self.web_pair_button.setVisible(running and id(self.web_pair_button) not in self._hidden)
            self.web_password_button.setVisible(self.web.configured()
                                                and id(self.web_password_button) not in self._hidden)
            self.web_label.setText(tr("set.web_hint", lang, address=" · ".join(self.web.addresses()))
                                   if running else tr("set.web_hint_off", lang))
        if self.position is not None:
            available = self.position.available
            locator = self.position.locator() if available else ""
            self.position_button.setEnabled(available)
            self.position_button.setText(tr("set.position", lang, locator=locator) if locator else
                                         tr("set.position_off" if available else "set.position_missing", lang))
        if self.callwatch is not None:
            self.watch_button.setText(tr("set.watch", lang, count=len(self.callwatch.watchlist)))
        if self.blocklist is not None:
            self.blocklist_button.setText(tr("set.blocklist", lang, count=len(self.blocklist)))
        self.night_button.setText(tr("set.night", lang, start=current.night_start, end=current.night_end)
                                  if current.night_enabled else tr("set.night_off", lang))
        self.led_button.setText(tr("set.led", lang, percent=current.led_brightness))
        if self.server_switch is not None:
            supported = self.server_switch.alternative() is not None or bool(self.server_switch.on_alternate())
            self.server_button.setEnabled(supported)
            self.server_button.setChecked(supported and current.server_auto)
            self.server_button.setText(tr("set.server_unsupported", lang) if not supported else
                                       tr("set.server_on" if current.server_auto else "set.server_off", lang))
        self.min_call_button.setText(tr("set.min_call", lang, seconds=current.min_call_seconds)
                                     if current.min_call_seconds else tr("set.min_call_off", lang))
        seconds = current.tx_warning_seconds
        self.tx_warning_button.setText(tr("set.tx_warning", lang, seconds=seconds) if seconds
                                       else tr("set.tx_warning_off", lang))
        limit = 0
        if self.tx_limit is not None:
            try:
                limit = int(self.tx_limit())
            except Exception:
                limit = 0
        self.tx_limit_label.setText(tr("set.tx_limit", lang, seconds=limit) if limit > 0
                                    else tr("set.tx_unlimited", lang))
        self.voice_button.setChecked(current.voice_enabled)
        self.voice_button.setText(tr("set.voice_on" if current.voice_enabled else "set.voice_off", lang))
        self.wake_button.setChecked(current.voice_wake_word)
        self.wake_button.setText(tr("set.wake_on" if current.voice_wake_word else "set.wake_off", lang))
        self.feedback_button.setText(tr(f"set.feedback.{current.voice_feedback}", lang))
        self.echo_button.setChecked(current.voice_echo)
        self.echo_button.setText(tr("set.echo_on" if current.voice_echo else "set.echo_off", lang))
        for widget in (self.wake_button, self.echo_button, self.feedback_button):
            widget.setEnabled(current.voice_enabled)
        state = ""
        if current.voice_enabled and self.voice_state is not None:
            try:
                state = self.voice_state()
            except Exception:
                state = ""
        self.state_label.setText(state)

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


def clip_text(clip, language: str) -> str:
    """„21:30 · DL1ABC · TG 262 · 12 s“ (heute) bzw. mit Datum."""
    from datetime import date

    when = clip.started.strftime("%H:%M") if clip.started.date() == date.today() \
        else clip.started.strftime("%d.%m. %H:%M")
    return f"{when} · {clip.station} · TG {clip.talkgroup} · {clip.seconds:.0f} s"


def recording_text(item, language: str) -> str:
    """„07.12. 19:05 · Aufnahme · 12 Min.“ bzw. „… · Funkrunde Abendrunde · 45 s“."""
    seconds = item.seconds
    length = f"{seconds / 60:.0f} Min." if seconds >= 120 else f"{seconds:.0f} s"
    return f"{item.started.strftime('%d.%m. %H:%M')} · {item.title} · {length}"


class RecordingsPage(Page):
    """Menü → Aufnahmen: Aufnahmen (Knopf, Funkrunden) abspielen und löschen (0.2.1.277).

    Die einzelnen Durchgänge (Mitschnitte, „Nochmal hören“) über „Einzelne Durchgänge …“.
    """

    TILE = "recordings"
    LIST_LIMIT = 60

    def __init__(self, parent: QWidget | None, language: str, project_root: Path, *,
                 clips=None, settings=None, player=None) -> None:
        super().__init__(parent, language, tr("page.recordings", language))
        from carendmr.digifunk.clips import ClipPlayer

        self.project_root = Path(project_root)
        self.clips_store = clips
        self.settings = settings
        self.player = player or ClipPlayer()
        self.selected: int | None = None
        self.items: list = []
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.play_button = QPushButton(tr("clip.play", language))
        self.play_button.clicked.connect(self.play_current)
        self.stop_button = QPushButton(tr("clip.stop", language))
        self.stop_button.clicked.connect(self.player.stop)
        self.remove_button = QPushButton(tr("clip.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.clips_button = QPushButton(tr("rec.clips", language))
        self.clips_button.clicked.connect(self.open_clips)
        self.clips_button.setVisible(clips is not None and settings is not None)
        for widget in (self.play_button, self.stop_button, self.remove_button, self.clips_button):
            side.addWidget(widget)
        hint = QLabel(tr("rec.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def rebuild(self) -> None:
        from carendmr.digifunk.round_recorder import list_recordings

        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        self.items = list_recordings(self.project_root)[:self.LIST_LIMIT]
        if not self.items:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("rec.none", self.language)))
        elif self.selected is None or self.selected >= len(self.items):
            self.selected = 0
        for index, item in enumerate(self.items):
            button = QPushButton(recording_text(item, self.language))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        has = self._current() is not None
        self.play_button.setEnabled(has)
        self.remove_button.setEnabled(has)
        (self.list_buttons[self.selected] if self.selected is not None else self.back_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def _current(self):
        return self.items[self.selected] if self.selected is not None and self.items else None

    def play_current(self) -> None:
        from carendmr.digifunk.clips import Clip

        item = self._current()
        if item is None:
            return
        try:
            seconds = self.player.play(Clip(item.path, item.started, item.title, 0))
        except Exception as error:
            self.show_message(tr("clip.failed", self.language, error=str(error)))
            return
        self.show_message(tr("rec.playing", self.language, title=item.title, seconds=f"{seconds:.0f}"))

    def remove_current(self) -> None:
        item = self._current()
        if item is None:
            return
        if ConfirmDialog.ask(self, self.language, tr("rec.confirm_remove", self.language,
                                                     name=recording_text(item, self.language))):
            self.player.stop()
            from carendmr.digifunk.round_recorder import labels_path

            try:
                item.path.unlink()
                labels_path(item.path).unlink(missing_ok=True)      # Textmarken mit weg (0.2.1.283)
            except OSError as error:
                self.show_message(str(error))
                return
            self.show_message(tr("clip.removed", self.language))
            self.rebuild()

    def open_clips(self) -> None:
        if self.clips_store is None or self.settings is None:
            return
        page = ClipsPage(self, self.language, self.clips_store, self.settings, player=self.player)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf Aufnahmen
        self.clips_button.setFocus()

    def done(self, result: int) -> None:
        self.player.stop()
        super().done(result)


class ClipsPage(Page):
    """Aufnahmen → Einzelne Durchgänge: abspielen, löschen, Löschfrist (0.2.1.261)."""

    TILE = "recordings"
    LIST_LIMIT = 60

    def __init__(self, parent: QWidget | None, language: str, clips, settings, *, player=None) -> None:
        super().__init__(parent, language, tr("page.clips", language))
        from carendmr.digifunk.clips import ClipPlayer

        self.clips_store = clips
        self.settings = settings
        self.player = player or ClipPlayer()
        self.selected: int | None = None
        self.clips: list = []
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.play_button = QPushButton(tr("clip.play", language))
        self.play_button.clicked.connect(self.play_current)
        self.stop_button = QPushButton(tr("clip.stop", language))
        self.stop_button.clicked.connect(self.player.stop)
        self.remove_button = QPushButton(tr("clip.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.enabled_button = QPushButton()
        self.enabled_button.setCheckable(True)
        self.enabled_button.clicked.connect(self.toggle_enabled)
        self.days_button = QPushButton()
        self.days_button.clicked.connect(self.next_days)
        for widget in (self.play_button, self.stop_button, self.remove_button, self.enabled_button,
                       self.days_button):
            side.addWidget(widget)
        hint = QLabel(tr("clip.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        self.clips = self.clips_store.clips()[:self.LIST_LIMIT]
        if not self.clips:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("clip.none", self.language)))
        elif self.selected is None or self.selected >= len(self.clips):
            self.selected = 0
        for index, clip in enumerate(self.clips):
            button = QPushButton(clip_text(clip, self.language))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.update_texts()
        (self.list_buttons[self.selected] if self.selected is not None else self.enabled_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def _current(self):
        return self.clips[self.selected] if self.selected is not None and self.clips else None

    def play_current(self) -> None:
        clip = self._current()
        if clip is None:
            return
        try:
            seconds = self.player.play(clip)
        except Exception as error:     # kaputte Datei, kein Lautsprecher …
            self.show_message(tr("clip.failed", self.language, error=str(error)))
            return
        self.show_message(tr("clip.playing", self.language, station=clip.station, talkgroup=clip.talkgroup,
                             time=clip.started.strftime("%H:%M"), seconds=f"{seconds:.0f}"))

    def remove_current(self) -> None:
        clip = self._current()
        if clip is None:
            return
        if ConfirmDialog.ask(self, self.language, tr("clip.confirm_remove", self.language, station=clip.station,
                                                     time=clip.started.strftime("%H:%M"))):
            self.player.stop()
            self.clips_store.remove(clip)
            self.show_message(tr("clip.removed", self.language))
            self.rebuild()

    def toggle_enabled(self) -> None:
        self.settings.update(clips_enabled=not self.settings.settings.clips_enabled)
        self.update_texts()

    def next_days(self) -> None:
        from carendmr.digifunk.clips import RETENTION_CHOICES

        current = self.settings.settings.clips_days
        index = RETENTION_CHOICES.index(current) if current in RETENTION_CHOICES else -1
        self.settings.update(clips_days=RETENTION_CHOICES[(index + 1) % len(RETENTION_CHOICES)])
        self.clips_store.prune()
        self.rebuild()

    def update_texts(self) -> None:
        current = self.settings.settings
        lang = self.language
        self.enabled_button.setChecked(current.clips_enabled)
        self.enabled_button.setText(tr("clip.on" if current.clips_enabled else "clip.off", lang))
        self.days_button.setText(tr("clip.days_one", lang) if current.clips_days == 1
                                 else tr("clip.days", lang, days=current.clips_days))
        has = self._current() is not None
        self.play_button.setEnabled(has)
        self.remove_button.setEnabled(has)

    def done(self, result: int) -> None:
        self.player.stop()
        super().done(result)


class NightPage(Page):
    """Einstellungen → Nachtbetrieb: Zeit, Nacht-Lautstärke, Display dimmen (0.2.1.259)."""

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, settings, *, backlight=None) -> None:
        super().__init__(parent, language, tr("page.night", language))
        self.settings = settings
        self.backlight = backlight
        _area, column = make_scroll(self.body)
        self.enabled_button = QPushButton()
        self.enabled_button.setCheckable(True)
        self.enabled_button.clicked.connect(lambda: self._set(
            night_enabled=not self.settings.settings.night_enabled))
        self.start_button = QPushButton()
        self.start_button.clicked.connect(lambda: self.edit_time("night_start", "night.start_title"))
        self.end_button = QPushButton()
        self.end_button.clicked.connect(lambda: self.edit_time("night_end", "night.end_title"))
        self.volume_button = QPushButton()
        self.volume_button.clicked.connect(self.next_volume)
        self.dim_button = QPushButton()
        self.dim_button.setCheckable(True)
        self.dim_button.clicked.connect(lambda: self._set(night_dim=not self.settings.settings.night_dim))
        times = QHBoxLayout()
        times.addWidget(self.start_button, 1)
        times.addWidget(self.end_button, 1)
        column.addWidget(self.enabled_button)
        column.addLayout(times)
        for widget in (self.volume_button, self.dim_button):
            column.addWidget(widget)
        hint = QLabel(tr("night.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        column.addWidget(hint)
        self.dim_note = QLabel(tr("night.dim_missing", language))
        self.dim_note.setObjectName("hint")
        self.dim_note.setWordWrap(True)
        self.dim_note.setVisible(backlight is not None and not backlight.available)
        column.addWidget(self.dim_note)
        column.addStretch(1)
        self.update_texts()
        self.enabled_button.setFocus()

    def _set(self, **changes) -> None:
        self.settings.update(**changes)
        self.update_texts()

    def edit_time(self, name: str, title_key: str) -> None:
        from carendmr.digifunk.dialogs import TextDialog
        from carendmr.digifunk.rounds import RoundsError, parse_time

        dialog = TextDialog(self, self.language, tr(title_key, self.language),
                            getattr(self.settings.settings, name), hint=tr("rnd.time_hint", self.language),
                            clock=True)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return
        try:
            self._set(**{name: parse_time(dialog.text).strftime("%H:%M")})
        except RoundsError as error:
            self.show_message(str(error))

    def next_volume(self) -> None:
        from carendmr.digifunk.night import NIGHT_VOLUMES

        current = self.settings.settings.night_volume
        index = NIGHT_VOLUMES.index(current) if current in NIGHT_VOLUMES else -1
        self._set(night_volume=NIGHT_VOLUMES[(index + 1) % len(NIGHT_VOLUMES)])

    def update_texts(self) -> None:
        current = self.settings.settings
        lang = self.language
        self.enabled_button.setChecked(current.night_enabled)
        self.enabled_button.setText(tr("night.on" if current.night_enabled else "night.off", lang))
        self.start_button.setText(tr("night.start", lang, time=current.night_start))
        self.end_button.setText(tr("night.end", lang, time=current.night_end))
        self.volume_button.setText(tr("night.volume", lang, volume=current.night_volume))
        self.dim_button.setChecked(current.night_dim)
        self.dim_button.setText(tr("night.dim_on" if current.night_dim else "night.dim_off", lang))
        for widget in (self.start_button, self.end_button, self.volume_button, self.dim_button):
            widget.setEnabled(current.night_enabled)


class BlocklistPage(Page):
    """Einstellungen → Sperrliste: gesperrte Stationen, sperren, freigeben (0.2.1.257)."""

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, blocklist) -> None:
        super().__init__(parent, language, tr("page.blocklist", language))
        self.blocklist = blocklist
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.add_button = QPushButton(tr("blk.add", language))
        self.add_button.clicked.connect(self.add_station)
        self.remove_button = QPushButton(tr("blk.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        side.addWidget(self.add_button)
        side.addWidget(self.remove_button)
        hint = QLabel(tr("blk.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        entries = self.blocklist.entries()
        if not entries:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("blk.none", self.language)))
        elif self.selected is None or self.selected >= len(entries):
            self.selected = 0
        for index, entry in enumerate(entries):
            button = QPushButton(entry.label())
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.remove_button.setEnabled(self.selected is not None)
        (self.list_buttons[self.selected] if self.selected is not None else self.add_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def _ask_text(self) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, tr("blk.enter_title", self.language),
                            hint=tr("blk.enter_hint", self.language), callsign=True)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def add_station(self) -> None:
        from carendmr.digifunk.blocklist import BlocklistError

        text = self._ask_text()
        if not text:
            return
        try:
            entry = self.blocklist.add_text(text)
        except BlocklistError as error:
            self.show_message(str(error))
            return
        self.selected = len(self.blocklist) - 1
        self.show_message(tr("blk.added", self.language, station=entry.label()))
        self.rebuild()

    def remove_current(self) -> None:
        entries = self.blocklist.entries()
        if self.selected is None or not entries:
            return
        entry = entries[self.selected]
        if ConfirmDialog.ask(self, self.language, tr("blk.confirm_remove", self.language,
                                                     station=entry.label())):
            self.blocklist.remove(self.selected)
            self.show_message(tr("blk.removed", self.language, station=entry.label()))
            self.rebuild()


class StationsPage(Page):
    """Einstellungen → Einrichtung → Station: mehrere Stationen am Gerät (Konzept E7, 0.2.1.329).

    ``on_switch(station)`` übernimmt den Wechsel (prüft Senden, merkt vor, startet neu).
    """

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, book,
                 on_switch: Callable[[object], None] | None = None) -> None:
        super().__init__(parent, language, tr("page.stations", language))
        self.book = book
        self.on_switch = on_switch
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.use_button = QPushButton(tr("stn.use", language))
        self.use_button.clicked.connect(self.use_current)
        self.add_button = QPushButton(tr("stn.add", language))
        self.add_button.clicked.connect(self.add_station)
        self.edit_button = QPushButton(tr("stn.edit", language))
        self.edit_button.clicked.connect(self.edit_current)
        self.remove_button = QPushButton(tr("stn.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        for button in (self.use_button, self.add_button, self.edit_button, self.remove_button):
            side.addWidget(button)
        hint = QLabel(tr("stn.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        stations = self.book.stations()
        active = self.book.active_id()
        if not stations:
            self.selected = None
            label = QLabel(tr("stn.none", self.language))
            label.setWordWrap(True)
            self.list_column.addWidget(label)
        elif self.selected is None or self.selected >= len(stations):
            self.selected = next((i for i, s in enumerate(stations) if s.id == active), 0)
        for index, station in enumerate(stations):
            text = tr("stn.active", self.language, station=station.label()) if station.id == active \
                else station.label()
            button = QPushButton(text)
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self._update_buttons()
        (self.list_buttons[self.selected] if self.selected is not None else self.add_button).setFocus()

    def _current(self):
        stations = self.book.stations()
        if self.selected is None or self.selected >= len(stations):
            return None
        return stations[self.selected]

    def _update_buttons(self) -> None:
        current = self._current()
        is_active = current is not None and current.id == self.book.active_id()
        self.use_button.setEnabled(current is not None and not is_active)
        self.edit_button.setEnabled(current is not None)
        self.remove_button.setEnabled(current is not None and not is_active)
        self.add_button.setEnabled(bool(self.book.stations()))

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self._update_buttons()

    def _ask(self, key: str, value: str = "", *, hint: str = "", secret: bool = False,
             callsign: bool = False) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, tr(key, self.language), value, secret=secret,
                            hint=hint, callsign=callsign)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _ask_station(self, station=None) -> tuple[str, str, str] | None:
        callsign = self._ask("stn.callsign", station.callsign if station else "", callsign=True)
        if not callsign:
            return None
        dmr = ""
        if station is not None:
            dmr = f"{station.dmr_id}{station.hotspot_suffix:02d}" if station.hotspot_suffix else str(station.dmr_id)
        dmr_id = self._ask("stn.dmr_id", dmr, hint=tr("stn.dmr_hint", self.language))
        if not dmr_id:
            return None
        password = self._ask("stn.password", secret=True,
                             hint=tr("stn.password_keep", self.language) if station else "")
        if password is None or (station is None and not password):
            return None
        return callsign, dmr_id, password

    def add_station(self) -> None:
        from carendmr.digifunk.stations import StationError

        answer = self._ask_station()
        if answer is None:
            return
        try:
            station = self.book.add(*answer)
        except StationError as error:
            self.show_message(str(error))
            return
        self.selected = len(self.book.stations()) - 1
        self.show_message(tr("stn.added", self.language, station=station.label()))
        self.rebuild()

    def edit_current(self) -> None:
        from carendmr.digifunk.stations import StationError

        current = self._current()
        if current is None:
            return
        answer = self._ask_station(current)
        if answer is None:
            return
        try:
            station = self.book.update(current.id, *answer)
        except StationError as error:
            self.show_message(str(error))
            return
        self.show_message(tr("stn.changed", self.language, station=station.label()))
        self.rebuild()

    def remove_current(self) -> None:
        from carendmr.digifunk.stations import StationError

        current = self._current()
        if current is None:
            return
        if not ConfirmDialog.ask(self, self.language, tr("stn.confirm_remove", self.language,
                                                         station=current.label())):
            return
        try:
            self.book.remove(current.id)
        except StationError as error:
            self.show_message(str(error))
            return
        self.selected = None
        self.show_message(tr("stn.removed", self.language, station=current.label()))
        self.rebuild()

    def use_current(self) -> None:
        current = self._current()
        if current is None or self.on_switch is None:
            return
        self.on_switch(current)


GOLD_COLOR = "#f0c040"


class WaterfallView(QWidget):
    """Zeitleiste je Favoriten-TG: rechts jetzt, links vor N Minuten (Idee 12, 0.2.1.266).

    Gold = Durchgang, grün = spricht gerade. Für Screenreader steht dieselbe Angabe als
    Text in der Beschreibung („TG 262 Deutschland: 5 Durchgänge, 12 % belegt“).
    """

    LABEL_WIDTH = 190

    def __init__(self, language: str) -> None:
        super().__init__()
        self.language = language
        self.rows: list = []
        self.minutes = 30
        self.setMinimumHeight(240)

    def set_rows(self, rows, minutes: int) -> None:
        self.rows = list(rows)
        self.minutes = int(minutes)
        self.setAccessibleName(tr("wf.title", self.language, minutes=self.minutes))
        self.setAccessibleDescription(self.summary())
        self.update()

    def summary(self) -> str:
        return "\n".join(tr("wf.row", self.language, label=row.label, count=row.count,
                             percent=round(row.busy_percent)) for row in self.rows)

    def paintEvent(self, _event) -> None:  # noqa: N802
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QPainter

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        axis = 26
        left = self.LABEL_WIDTH
        span = max(1, width - left - 8)
        painter.fillRect(self.rect(), QColor("#12161b"))
        painter.setPen(QColor("#3a424c"))
        for step in range(0, self.minutes + 1, 10 if self.minutes > 10 else 2):
            x = left + span * (1.0 - step / self.minutes)
            painter.drawLine(int(x), 0, int(x), height - axis)
            painter.drawText(QRectF(x - 40, height - axis, 80, axis), Qt.AlignmentFlag.AlignCenter,
                             tr("wf.now", self.language) if step == 0 else f"-{step}")
        if not self.rows:
            painter.setPen(QColor("#aab0b8"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("act.none", self.language))
            return
        row_height = min(48.0, (height - axis) / len(self.rows))
        for index, row in enumerate(self.rows):
            top = index * row_height
            painter.setPen(QColor("#e8eaed"))
            painter.drawText(QRectF(6, top, left - 12, row_height),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, row.label)
            painter.fillRect(QRectF(left, top + row_height * 0.2, span, row_height * 0.6), QColor("#1c232b"))
            for start, end, active in row.blocks:
                x0 = left + span * start
                x1 = max(x0 + 2.0, left + span * end)
                painter.fillRect(QRectF(x0, top + row_height * 0.2, x1 - x0, row_height * 0.6),
                                 QColor("#2ecc71" if active else GOLD_COLOR))
        painter.end()


def heard_clock(seconds_ago: float, now=None) -> str:
    """Uhrzeit des Durchgangs „HH:MM“ aus dem Alter in Sekunden (Verlauf, 0.2.1.308)."""
    from datetime import datetime, timedelta

    now = now or datetime.now()
    return (now - timedelta(seconds=max(0.0, float(seconds_ago)))).strftime("%H:%M")


class HistoryPage(Page):
    """Verlauf „Zuletzt gehört“ im Vollbild (Wunsch 09.12., 0.2.1.308): Doppeltippen auf die Uhr.

    Läuft live weiter (neueste Station oben), Liste mit dem Finger schiebbar, „Zurück“ unten.
    """

    TILE = "logbook"
    REFRESH_MS = 1000

    def __init__(self, parent: QWidget | None, language: str, recent: Callable[[int], tuple],
                 describe: Callable[[object], str], *, count: int = 30) -> None:
        super().__init__(parent, language, tr("page.history", language))
        self.recent_source = recent
        self.describe = describe
        self.count = count
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.empty_label = QLabel(tr("nobody_heard", language))
        self.empty_label.setObjectName("hint")
        self.list_column.addWidget(self.empty_label)
        self.rows: list[tuple[QLabel, QLabel]] = []
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(6)
        for index in range(count):
            text, age = QLabel(), QLabel()
            age.setObjectName("historyage")
            text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            grid.addWidget(text, index, 0)
            grid.addWidget(age, index, 1)
            self.rows.append((text, age))
        grid.setColumnStretch(0, 1)
        self.list_column.addWidget(grid_widget)
        self.list_column.addStretch(1)
        self.body.addLayout(left, 1)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_rows)
        self._timer.start(self.REFRESH_MS)
        self.refresh_rows()

    def entries(self) -> tuple:
        try:
            return tuple(self.recent_source(self.count) or ())[: self.count]
        except Exception as error:
            _log.warning("Verlauf nicht lesbar: %s", error)
            return ()

    def refresh_rows(self) -> None:
        from carendmr.digifunk.radio import format_age

        entries = self.entries()
        self.empty_label.setVisible(not entries)
        for index, (text, age) in enumerate(self.rows):
            heard = entries[index] if index < len(entries) else None
            text.setVisible(heard is not None)
            age.setVisible(heard is not None)
            if heard is None:
                continue
            try:
                line = f"{heard_clock(heard.seconds)}   {self.describe(heard)}"
            except Exception:
                line = f"{heard_clock(heard.seconds)}   {getattr(heard, 'callsign', '')}"
            if text.text() != line:
                text.setText(line)
            label = format_age(heard.seconds, self.language)
            if age.text() != label:
                age.setText(label)

    def done(self, result: int) -> None:  # noqa: D401 – Timer beim Schließen anhalten
        self._timer.stop()
        super().done(result)


class SpectrumListPage(Page):
    """Aktivität → Spektrum-TGs: welche TGs das Spektrum der Hauptansicht zeigt (0.2.1.278)."""

    TILE = "activity"

    def __init__(self, parent: QWidget | None, language: str, settings,
                 channels: Callable[[], object], *,
                 channel_name: Callable[[int], str] | None = None) -> None:
        super().__init__(parent, language, tr("page.spectrum", language))
        self.settings = settings
        self.channels_source = channels
        self.channel_name = channel_name
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.source_label = QLabel()
        self.source_label.setObjectName("hint")
        left.addWidget(self.source_label)
        self.body.addLayout(left, 3)
        side_outer = QVBoxLayout()           # schiebbar: Knöpfe des TG-Wächters dazu (0.2.1.286)
        self.side_area, side = make_scroll(side_outer)
        self.add_button = QPushButton(tr("spec.add", language))
        self.add_button.clicked.connect(self.add_talkgroup)
        self.remove_button = QPushButton(tr("spec.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.reset_button = QPushButton(tr("spec.reset", language))
        self.reset_button.clicked.connect(self.reset)
        # Reihenfolge ändern (Wunsch 08.12., 0.2.1.308): gewählte TG nach oben / unten
        self.up_button = QPushButton(tr("spec.up", language))
        self.up_button.clicked.connect(lambda: self.move_current(-1))
        self.down_button = QPushButton(tr("spec.down", language))
        self.down_button.clicked.connect(lambda: self.move_current(1))
        hint = QLabel(tr("spec.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        # TG-Wächter (0.2.1.286): gewählte TG melden / als Hauskanal; Meldung sprechen
        self.alert_button = QPushButton()
        self.alert_button.setCheckable(True)
        self.alert_button.clicked.connect(self.toggle_alert)
        self.home_button = QPushButton()
        self.home_button.setCheckable(True)
        self.home_button.clicked.connect(self.toggle_home)
        self.speech_button = QPushButton()
        self.speech_button.setCheckable(True)
        self.speech_button.clicked.connect(self.toggle_speech)
        self.confirm_button = QPushButton()       # Balken antippen: Rückfrage oder sofort (0.2.1.287)
        self.confirm_button.setCheckable(True)
        self.confirm_button.clicked.connect(self.toggle_confirm)
        guard_hint = QLabel(tr("guard.hint", language))
        guard_hint.setObjectName("hint")
        guard_hint.setWordWrap(True)
        for widget in (self.up_button, self.down_button, self.alert_button, self.home_button,
                       self.speech_button, self.confirm_button,
                       self.add_button, self.remove_button, self.reset_button, guard_hint, hint):
            side.addWidget(widget)
        side.addStretch(1)
        self.body.addLayout(side_outer, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def talkgroups(self) -> tuple[int, ...]:
        from carendmr.digifunk.spectrum import spectrum_talkgroups

        try:
            channels = self.channels_source() or ()
        except Exception:
            channels = ()
        return spectrum_talkgroups(self.settings.settings.spectrum_talkgroups, channels)

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        talkgroups = self.talkgroups()
        if self.selected is not None and self.selected >= len(talkgroups):
            self.selected = len(talkgroups) - 1 if talkgroups else None
        for index, tg in enumerate(talkgroups):
            button = QPushButton(self.row_text(tg))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        own = bool(self.settings.settings.spectrum_talkgroups)
        self.source_label.setText("" if own else tr("spec.using_favorites", self.language))
        self.remove_button.setEnabled(self.selected is not None)
        self.reset_button.setEnabled(own)
        self.update_move_buttons()
        self.update_guard_buttons()

    def name_of(self, talkgroup: int) -> str:
        """Name aus Meine Gruppen, sonst aus der TG-Liste (0.2.1.279)."""
        try:
            for channel in self.channels_source() or ():
                if channel.talkgroup == talkgroup and channel.call_type == "group" and channel.name:
                    return channel.name
        except Exception:
            pass
        try:
            return self.channel_name(talkgroup) if self.channel_name is not None else ""
        except Exception:
            return ""

    def row_text(self, talkgroup: int) -> str:
        current = self.settings.settings
        marks = [tr("guard.mark_home", self.language)] if talkgroup == current.spectrum_home else []
        if talkgroup in current.spectrum_alerts:
            marks.append(tr("guard.mark_alert", self.language))
        text = f"TG {talkgroup} {self.name_of(talkgroup)}".rstrip()
        return f"{text} · {', '.join(marks)}" if marks else text

    def mark_row(self, button: QPushButton, talkgroup: int) -> None:
        """Hauskanal auf einen Blick: Haus vorn und grüner Rand; „melden“: Glocke (0.2.1.288)."""
        from carendmr.digifunk.look import BUTTON_ICON_PX, ui_icon

        current = self.settings.settings
        home = talkgroup == current.spectrum_home
        button.setText(self.row_text(talkgroup))
        icon = "home" if home else "bell" if talkgroup in current.spectrum_alerts else ""
        button.setIcon(ui_icon(icon) if icon else QIcon())
        button.setIconSize(QSize(BUTTON_ICON_PX, BUTTON_ICON_PX))
        if button.property("home") != home:
            button.setProperty("home", home)
            button.style().unpolish(button)
            button.style().polish(button)

    def selected_talkgroup(self) -> int | None:
        talkgroups = self.talkgroups()
        if self.selected is None or not 0 <= self.selected < len(talkgroups):
            return None
        return talkgroups[self.selected]

    def update_guard_buttons(self) -> None:
        current = self.settings.settings
        lang = self.language
        tg = self.selected_talkgroup()
        alert = tg is not None and tg in current.spectrum_alerts
        home = tg is not None and tg == current.spectrum_home
        self.alert_button.setText(tr("guard.alert_on" if alert else "guard.alert_off", lang))
        self.alert_button.setChecked(alert)
        self.alert_button.setEnabled(tg is not None)
        self.home_button.setText(tr("guard.home_on" if home else "guard.home_off", lang))
        self.home_button.setChecked(home)
        self.home_button.setEnabled(tg is not None)
        speech = current.spectrum_alert_speech
        self.speech_button.setText(tr("guard.speech_on" if speech else "guard.speech_off", lang))
        self.speech_button.setChecked(speech)
        confirm = current.spectrum_confirm
        self.confirm_button.setText(tr("spec.confirm_on" if confirm else "spec.confirm_off", lang))
        self.confirm_button.setChecked(confirm)
        talkgroups = self.talkgroups()
        for index, button in enumerate(self.list_buttons):
            if index < len(talkgroups):
                self.mark_row(button, talkgroups[index])

    def toggle_alert(self) -> None:
        tg = self.selected_talkgroup()
        if tg is None:
            return
        alerts = list(self.settings.settings.spectrum_alerts)
        if tg in alerts:
            alerts.remove(tg)
        else:
            alerts.append(tg)
        self.settings.update(spectrum_alerts=tuple(alerts))
        self.update_guard_buttons()

    def toggle_home(self) -> None:
        tg = self.selected_talkgroup()
        if tg is None:
            return
        home = 0 if self.settings.settings.spectrum_home == tg else tg      # nur einer
        self.settings.update(spectrum_home=home)
        self.update_guard_buttons()

    def toggle_confirm(self) -> None:
        self.settings.update(spectrum_confirm=not self.settings.settings.spectrum_confirm)
        self.update_guard_buttons()

    def toggle_speech(self) -> None:
        self.settings.update(spectrum_alert_speech=not self.settings.settings.spectrum_alert_speech)
        self.update_guard_buttons()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self.remove_button.setEnabled(True)
        self.update_move_buttons()
        self.update_guard_buttons()

    def update_move_buttons(self) -> None:
        count = len(self.talkgroups())
        index = self.selected if self.selected is not None and 0 <= self.selected < count else None
        self.up_button.setEnabled(index is not None and index > 0)
        self.down_button.setEnabled(index is not None and index < count - 1)

    def move_current(self, step: int) -> None:
        """Gewählte TG verschieben; aus „wie Meine Gruppen“ wird dabei eine eigene Liste."""
        from carendmr.digifunk.spectrum import move_talkgroup

        if self.selected is None:
            return
        talkgroups, index = move_talkgroup(self.talkgroups(), self.selected, step)
        if index == self.selected:
            return
        self.selected = index
        self._store(talkgroups)
        if 0 <= index < len(self.list_buttons):
            self.ensure_visible(self.list_buttons[index])

    def ensure_visible(self, button: QPushButton) -> None:
        """Nach dem Neuaufbau sichtbar halten (erst nach dem Layout, daher kurz verzögert)."""
        def scroll() -> None:
            try:
                self.list_area.ensureWidgetVisible(button)
            except RuntimeError:              # Knopf inzwischen ersetzt
                pass
        QTimer.singleShot(0, scroll)

    def _store(self, talkgroups) -> None:
        from carendmr.digifunk.spectrum import parse_talkgroups

        self.settings.update(spectrum_talkgroups=parse_talkgroups(list(talkgroups)))
        kept = set(self.talkgroups())             # Markierungen entfernter TGs mit weg (0.2.1.286)
        current = self.settings.settings
        self.settings.update(spectrum_alerts=tuple(tg for tg in current.spectrum_alerts if tg in kept),
                             spectrum_home=current.spectrum_home if current.spectrum_home in kept else 0)
        self.rebuild()

    def add_talkgroup(self) -> None:
        from carendmr.digifunk.dialogs import NumberPad
        from carendmr.digifunk.spectrum import MAX_TALKGROUPS

        current = list(self.talkgroups())
        if len(current) >= MAX_TALKGROUPS:
            self.show_message(tr("spec.full", self.language))
            return
        pad = NumberPad(self, self.language)
        if pad.exec() != QDialog.DialogCode.Accepted or pad.talkgroup() is None:
            return
        tg = pad.talkgroup()
        if tg not in current:
            current.append(tg)
        self.selected = current.index(tg)
        self._store(current)

    def remove_current(self) -> None:
        current = list(self.talkgroups())
        if self.selected is None or self.selected >= len(current):
            return
        del current[self.selected]
        if not current:                     # leer hieße „wie Meine Gruppen“ – das ist „Zurücksetzen“
            return
        self._store(current)

    def reset(self) -> None:
        self.selected = None
        self._store(())


class ActivityPage(Page):
    """Favoriten → Aktivität: wer spricht wo, hinspringen, Scanner ein/aus (Idee 13, 0.2.1.265)."""

    TILE = "activity"

    def __init__(self, parent: QWidget | None, language: str, board, channels: Callable[[], object], *,
                 on_select: Callable[[object], None], scanner_enabled: Callable[[], bool],
                 set_scanner: Callable[[bool], None], feed_state: Callable[[], str],
                 settings=None, on_always: Callable[[], None] | None = None,
                 channel_name: Callable[[int], str] | None = None) -> None:
        super().__init__(parent, language, tr("page.activity", language))
        self.settings = settings
        self.on_always = on_always
        self.channel_name = channel_name
        self.board = board
        self.channels_source = channels
        self.on_select = on_select
        self.scanner_enabled = scanner_enabled
        self.set_scanner = set_scanner
        self.feed_state = feed_state
        self.channels: list = []
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.waterfall = WaterfallView(language)          # Wasserfall (Idee 12, 0.2.1.266)
        self.waterfall.setVisible(False)
        self.show_waterfall = False
        left.addWidget(self.waterfall, 1)
        self.body.addLayout(left, 3)
        side_outer = QVBoxLayout()           # rechte Spalte schiebbar: passt sonst nicht in 600 px
        self.side_area, side = make_scroll(side_outer)
        self.view_button = QPushButton()
        self.view_button.clicked.connect(self.toggle_view)
        self.range_button = QPushButton()
        self.range_button.clicked.connect(self.next_range)
        self.always_button = QPushButton()
        self.always_button.setCheckable(True)
        self.always_button.clicked.connect(self.toggle_always)
        for widget in (self.view_button, self.range_button, self.always_button):
            widget.setVisible(settings is not None)
            side.addWidget(widget)
        self.go_button = QPushButton(tr("act.go", language))
        self.go_button.clicked.connect(self.go_current)
        self.scan_button = QPushButton()
        self.scan_button.setCheckable(True)
        self.scan_button.clicked.connect(self.toggle_scan)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        hint = QLabel(tr("act.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        for widget in (self.go_button, self.scan_button, self.state_label, hint):
            side.addWidget(widget)
        side.addStretch(1)
        self.body.addLayout(side_outer, 2)
        if settings is not None:                     # TGs fürs Spektrum der Hauptansicht (0.2.1.278)
            self.spectrum_button = QPushButton(tr("spec.list", language))
            self.spectrum_button.clicked.connect(self.open_spectrum_list)
            self.add_footer_button(self.spectrum_button)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update_texts)
        self._timer.start(1000)

    def open_spectrum_list(self) -> None:
        page = SpectrumListPage(self, self.language, self.settings, self.channels_source,
                                channel_name=self.channel_name)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf Aktivität
        self.spectrum_button.setFocus()

    def row_text(self, channel) -> str:
        """Zwei Zeilen: „TG 91 World“ / Zustand – passt in die Liste, auch mit langen Namen (0.2.1.281)."""
        return self._row_line(channel).replace(" – ", "\n", 1)

    def _row_line(self, channel) -> str:
        from carendmr.digifunk.radio import format_age

        lang = self.language
        state = self.board.state(channel.talkgroup)
        name = channel.name or ""
        now = self.board.now()
        if state.active is not None:
            return tr("act.active", lang, tg=channel.talkgroup, name=name, station=state.active.station,
                      seconds=int(max(0.0, now - state.active.start)))
        if state.last is None:
            return tr("act.never", lang, tg=channel.talkgroup, name=name)
        return tr("act.quiet", lang, tg=channel.talkgroup, name=name, station=state.last.station,
                  age=format_age(max(0.0, now - state.last.stop(now)), lang), count=state.count)

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        try:
            self.channels = [c for c in self.channels_source() if c.call_type == "group"]
        except Exception:
            self.channels = []
        if not self.channels:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("act.none", self.language)))
        elif self.selected is None or self.selected >= len(self.channels):
            self.selected = 0
        for index, channel in enumerate(self.channels):
            button = QPushButton(self.row_text(channel))
            # nie breiter als die Liste (sonst lief der Rahmen unter die Knöpfe rechts, Pi 07.12.)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.update_texts()
        (self.list_buttons[self.selected] if self.selected is not None else self.scan_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def update_texts(self) -> None:
        lang = self.language
        for channel, button in zip(self.channels, self.list_buttons):
            button.setText(self.row_text(channel))
        on = bool(self.scanner_enabled())
        self.scan_button.setChecked(on)
        self.scan_button.setText(tr("act.scan_on" if on else "act.scan_off", lang))
        self.go_button.setEnabled(self.selected is not None)
        if self.settings is not None:
            current = self.settings.settings
            waterfall = self.show_waterfall
            self.view_button.setText(tr("wf.view_list" if waterfall else "wf.view_waterfall", lang))
            self.range_button.setText(tr("wf.range", lang, minutes=current.waterfall_minutes))
            self.always_button.setChecked(current.activity_always)
            self.always_button.setText(tr("wf.always_on" if current.activity_always else "wf.always_off", lang))
            if waterfall:
                from carendmr.digifunk.scanner import waterfall_rows

                self.waterfall.set_rows(waterfall_rows(self.board, self.channels, current.waterfall_minutes),
                                        current.waterfall_minutes)
        state = self.feed_state()
        self.state_label.setText(tr("act.state_on", lang) if state == "on" else tr(f"watch.state.{state}", lang))

    def go_current(self) -> None:
        if self.selected is None or self.selected >= len(self.channels):
            return
        channel = self.channels[self.selected]
        self.on_select(channel)
        self.show_message(tr("act.went", self.language, channel=channel.label()))

    def toggle_scan(self) -> None:
        self.set_scanner(not self.scanner_enabled())
        self.update_texts()

    def toggle_view(self) -> None:
        """Liste ↔ Wasserfall (Zeitleiste je TG)."""
        self.show_waterfall = not self.show_waterfall
        self.list_area.setVisible(not self.show_waterfall)
        self.waterfall.setVisible(self.show_waterfall)
        self.update_texts()
        self.view_button.setFocus()

    def next_range(self) -> None:
        from carendmr.digifunk.scanner import WATERFALL_MINUTES

        current = self.settings.settings.waterfall_minutes
        index = WATERFALL_MINUTES.index(current) if current in WATERFALL_MINUTES else 0
        self.settings.update(waterfall_minutes=WATERFALL_MINUTES[(index + 1) % len(WATERFALL_MINUTES)])
        self.update_texts()

    def toggle_always(self) -> None:
        self.settings.update(activity_always=not self.settings.settings.activity_always)
        if self.on_always is not None:
            self.on_always()
        self.update_texts()

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


class BluetoothPage(Page):
    """Einstellungen → Bluetooth-Headset: suchen, verbinden, trennen, Headset-Taste (Idee 18, 0.2.1.268)."""

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, manager, settings, *,
                 job=None) -> None:
        from carendmr.digifunk.menu_services import BackgroundJob

        super().__init__(parent, language, tr("page.bluetooth", language))
        self.manager = manager
        self.settings = settings
        self.job = job or BackgroundJob()
        self.devices: list = []
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.scan_button = QPushButton(tr("bt.scan", language))
        self.scan_button.clicked.connect(self.scan)
        self.connect_button = QPushButton(tr("bt.connect", language))
        self.connect_button.clicked.connect(lambda: self._device_job("connect"))
        self.disconnect_button = QPushButton(tr("bt.disconnect", language))
        self.disconnect_button.clicked.connect(lambda: self._device_job("disconnect"))
        self.remove_button = QPushButton(tr("bt.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.ptt_button = QPushButton()
        self.ptt_button.setCheckable(True)
        self.ptt_button.clicked.connect(self.toggle_ptt)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        hint = QLabel(tr("bt.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        for widget in (self.scan_button, self.connect_button, self.disconnect_button, self.remove_button,
                       self.ptt_button, self.state_label, hint):
            side.addWidget(widget)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(JOB_POLL_MS)
        self.rebuild()
        if manager.available():
            self._start("list", manager.paired, tr("bt.loading", language))
        else:
            self.state_label.setText(tr("bt.missing", language))

    def _start(self, name: str, work, text: str) -> None:
        if self.job.start(name, work):
            self.state_label.setText(text)
            self.update_buttons()

    def scan(self) -> None:
        self._start("scan", self.manager.scan, tr("bt.scanning", self.language))

    def _current(self):
        if self.selected is None or self.selected >= len(self.devices):
            return None
        return self.devices[self.selected]

    def _device_job(self, kind: str) -> None:
        device = self._current()
        if device is None:
            return
        work = self.manager.connect if kind == "connect" else self.manager.disconnect
        self._start(kind, lambda: work(device.mac),
                    tr("bt.connecting" if kind == "connect" else "bt.disconnecting", self.language,
                       device=device.label()))

    def remove_current(self) -> None:
        device = self._current()
        if device is None:
            return
        if ConfirmDialog.ask(self, self.language, tr("bt.confirm_remove", self.language, device=device.label())):
            self._start("remove", lambda: (self.manager.remove(device.mac), self.manager.paired())[1],
                        tr("bt.removing", self.language, device=device.label()))

    def poll(self) -> None:
        done = self.job.take_result()
        if done is None:
            return
        name, result, error = done
        lang = self.language
        if error:
            self.loaded = True
            self.state_label.setText(error)
        elif name in ("list", "scan", "remove"):
            self.devices = list(result or [])
            self.selected = 0 if self.devices else None
            self.state_label.setText(tr("bt.found", lang, count=len(self.devices)) if name == "scan"
                                     else tr("bt.removed", lang) if name == "remove" else "")
            self.rebuild()
        else:
            for index, device in enumerate(self.devices):
                if device.mac == result.mac:
                    self.devices[index] = result
            self.state_label.setText(tr("bt.connected" if result.connected else "bt.disconnected", lang,
                                        device=result.label()))
            self.rebuild()
        self.update_buttons()

    def device_text(self, device) -> str:
        lang = self.language
        state = "bt.state_connected" if device.connected else "bt.state_paired" if device.paired \
            else "bt.state_new"
        return f"{device.label()} · {tr(state, lang)}"

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        if not self.devices:
            self.list_column.addWidget(QLabel(tr("bt.none", self.language)))
        for index, device in enumerate(self.devices):
            button = QPushButton(self.device_text(device))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.update_buttons()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self.update_buttons()

    def update_buttons(self) -> None:
        busy = self.job.running
        usable = self.manager.available()
        device = self._current()
        self.scan_button.setEnabled(usable and not busy)
        self.connect_button.setEnabled(device is not None and not busy and not device.connected)
        self.disconnect_button.setEnabled(device is not None and not busy and device.connected)
        self.remove_button.setEnabled(device is not None and not busy and device.paired)
        on = self.settings.settings.headset_ptt == "toggle"
        self.ptt_button.setChecked(on)
        self.ptt_button.setText(tr("bt.ptt_toggle" if on else "bt.ptt_off", self.language))

    def toggle_ptt(self) -> None:
        on = self.settings.settings.headset_ptt == "toggle"
        self.settings.update(headset_ptt="off" if on else "toggle")
        self.update_buttons()

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)



HIDDEN_CHOICE = "\x00hidden"     # Auswahl „Verstecktes Netz …“ (kein echter Netzname)


def short_text(text: str, limit: int) -> str:
    """Text auf ``limit`` Zeichen kürzen, mit „…“ (0.2.1.340)."""
    text = str(text or "")
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def wifi_profile_text(profile, index: int, language: str, signal: int | None = None) -> str:
    """„1. Zuhause · FritzBox · ✓ verbunden ▂▄▆“ für die Liste der gespeicherten Netze."""
    from carendmr.digifunk.wifi_profiles import signal_bars

    if profile.active:
        where = f"✓ {tr('wifi.state_active', language)} {signal_bars(signal)}".rstrip()
    elif profile.in_range:
        where = tr("wifi.state_in_range", language)
    else:
        where = "–"
    name = (short_text(profile.name, 30) if profile.name == profile.ssid or not profile.ssid
            else f"{short_text(profile.name, 20)} · {short_text(profile.ssid, 20)}")
    return f"{index + 1}. {name} · {where}"


def wifi_network_text(network, language: str) -> str:
    from carendmr.digifunk.wifi_profiles import signal_bars

    parts = [network.ssid, signal_bars(network.signal)]
    if network.security == "open":
        parts.append(tr("wifi.open", language))
    if network.known:
        parts.append(tr("wifi.known", language))
    return "  ".join(p for p in parts if p)


class WifiPage(Page):
    """Einstellungen → Einrichtung → WLAN: mehrere gespeicherte Netze, Rangfolge, wechseln (0.2.1.336).

    ``guard()`` fragt vor allem, was die laufende Verbindung trennt (nicht beim Senden,
    Rückfrage bei BrandMeister-/YSF-Verbindung); False = abbrechen.
    """

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, manager, *,
                 guard: Callable[[], bool] | None = None, job=None, start_new: bool = False) -> None:
        from carendmr.digifunk.menu_services import BackgroundJob

        super().__init__(parent, language, tr("page.wifi", language))
        self.manager = manager
        self.guard = guard or (lambda: True)
        self.job = job or BackgroundJob()
        self.profiles: list = []
        self.networks: list = []
        self.signal: int | None = None
        self.selected: int | None = None
        self._start_new = start_new
        left = QVBoxLayout()
        self.current_label = QLabel()          # immer einzeilig (0.2.1.340: lange Namen schoben „Zurück“ raus)
        self.current_label.setWordWrap(False)
        self.current_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        left.addWidget(self.current_label)
        self.loaded = False                    # erst nach dem ersten Ergebnis „kein WLAN“ zeigen
        self.list_area, self.list_column = make_scroll(left)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        hint = QLabel(tr("wifi.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        left.addWidget(self.state_label)
        left.addWidget(hint)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.connect_button = QPushButton(tr("wifi.connect", language))
        self.connect_button.clicked.connect(self.connect_current)
        self.up_button = QPushButton(tr("wifi.up", language))
        self.up_button.clicked.connect(lambda: self.move_current(-1))
        self.down_button = QPushButton(tr("wifi.down", language))
        self.down_button.clicked.connect(lambda: self.move_current(1))
        self.edit_button = QPushButton(tr("wifi.edit", language))       # Name oder Kennwort
        self.edit_button.clicked.connect(self.edit_current)
        self.remove_button = QPushButton(tr("wifi.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.add_button = QPushButton(tr("wifi.add", language))
        self.add_button.clicked.connect(self.add_network)
        # Paarweise nebeneinander (Wunsch Axel 13.12., 0.2.1.340): 4 statt 6 Zeilen
        side.addWidget(self.add_button)
        side.addWidget(self.connect_button)
        for pair in ((self.up_button, self.down_button), (self.edit_button, self.remove_button)):
            row = QHBoxLayout()
            for widget in pair:
                row.addWidget(widget, 1)
            side.addLayout(row)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(JOB_POLL_MS)
        self.rebuild()
        if manager.available():
            # Gespeicherte Netze sofort (ohne Neusuche), Netze in Reichweite danach (0.2.1.340)
            self._start("list", self.load, "")
        else:
            self.state_label.setText(tr("wifi.missing", language))
        self.add_button.setFocus()

    # ------------------------------------------------------------ Hintergrund
    def load(self, rescan: bool = False):
        """(Profile, Netze in Reichweite, Signal) – läuft im Hintergrund."""
        from carendmr.digifunk.wifi_profiles import WifiError

        networks = self.networks
        if rescan:
            try:
                networks = self.manager.scan()
            except WifiError:
                networks = []
        state = self.manager.state()
        return self.manager.profiles(networks), networks, state.signal

    def _start(self, name: str, work, text: str) -> bool:
        if self.job.start(name, work):
            self.state_label.setText(text)
            self.update_buttons()
            return True
        return False

    def _then_load(self, work):
        return lambda: (work(), self.load())[1]

    def poll(self) -> None:
        done = self.job.take_result()
        if done is None:
            return
        name, result, error = done
        lang = self.language
        if error:
            self.state_label.setText(error)
            self.show_message(error)
            if name != "list":
                self._start("list", self.load, tr("wifi.loading", lang))
            self.update_buttons()
            return
        if name == "scan":
            self.networks = list(result or [])
            self.state_label.setText("")
            self.update_buttons()
            self.choose_network()
            return
        self.profiles, self.networks, self.signal = result
        uuid = getattr(self, "_keep_uuid", None)
        if name == "add":                        # das neue Netz ist jetzt verbunden
            uuid = next((p.uuid for p in self.profiles if p.active), uuid)
        uuids = [p.uuid for p in self.profiles]
        if uuid in uuids:
            self.selected = uuids.index(uuid)
        elif self.selected is None or self.selected >= len(self.profiles):
            self.selected = 0 if self.profiles else None
        self._keep_uuid = None
        texts = {"list": "", "add": "wifi.added", "connect": "wifi.connected", "remove": "wifi.removed",
                 "rename": "wifi.renamed", "password": "wifi.password_saved", "order": ""}
        key = texts.get(name, "")
        self.state_label.setText(tr(key, lang) if key else "")
        if key:
            self.show_message(tr(key, lang))
        first = not self.loaded
        self.loaded = True
        self.rebuild()
        if first and self.back_button.hasFocus():
            self.add_button.setFocus()
        if name == "list" and self._start_new:
            self._start_new = False
            self.add_network()
        elif name == "list" and first:
            self._start("rescan", lambda: self.load(rescan=True), tr("wifi.loading", lang))

    # ------------------------------------------------------------ Anzeige
    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            item = self.list_column.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
        active = next((p for p in self.profiles if p.active), None)
        if not self.loaded and self.manager.available():
            text = tr("wifi.reading", self.language)
        elif active is None:
            text = tr("wifi.current_none", self.language)
        elif active.name == active.ssid or not active.ssid:
            text = tr("wifi.current_same", self.language, name=short_text(active.name, 40))
        else:
            text = tr("wifi.current", self.language, name=short_text(active.name, 24),
                      ssid=short_text(active.ssid, 24))
        self.current_label.setText(text)
        self.current_label.setAccessibleName(text)
        if not self.loaded and self.manager.available():
            pass                                # „WLAN wird gelesen …“ steht oben, Liste bleibt leer
        elif not self.profiles:
            label = QLabel(tr("wifi.none", self.language))
            label.setWordWrap(True)
            self.list_column.addWidget(label)
        for index, profile in enumerate(self.profiles):
            button = QPushButton(wifi_profile_text(profile, index, self.language,
                                                   self.signal if profile.active else None))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.update_buttons()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self.update_buttons()

    def _current(self):
        if self.selected is None or self.selected >= len(self.profiles):
            return None
        return self.profiles[self.selected]

    def update_buttons(self) -> None:
        busy = self.job.running
        usable = self.manager.available() and self.loaded
        current = self._current()
        some = current is not None and not busy
        self.add_button.setEnabled(usable and not busy)
        self.connect_button.setEnabled(some and not current.active)
        self.up_button.setEnabled(some and self.selected > 0)
        self.down_button.setEnabled(some and self.selected < len(self.profiles) - 1)
        for button in (self.edit_button, self.remove_button):
            button.setEnabled(some)

    # ------------------------------------------------------------ Aktionen
    def _ask(self, key: str, value: str = "", *, secret: bool = False, hint: str = "", **values) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, tr(key, self.language, **values), value,
                            secret=secret, hint=hint)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _choose(self, title: str, options: list[tuple[str, str]], hint: str = "") -> str:
        dialog = ChoiceDialog(self, self.language, title, options, hint=hint)
        if dialog.exec() != ChoiceDialog.DialogCode.Accepted:
            return ""
        return dialog.choice

    def connect_current(self) -> None:
        current = self._current()
        if current is None or current.active or not self.guard():
            return
        self._keep_uuid = current.uuid
        self._start("connect", self._then_load(lambda: self.manager.connect(current.uuid)),
                    tr("wifi.connecting", self.language, name=current.name))

    def move_current(self, delta: int) -> None:
        from carendmr.digifunk.wifi_profiles import move

        current = self._current()
        if current is None:
            return
        order = move([p.uuid for p in self.profiles], current.uuid, delta)
        self._keep_uuid = current.uuid
        self._start("order", self._then_load(lambda: self.manager.set_order(order)),
                    tr("wifi.saving", self.language))

    def edit_current(self) -> None:
        current = self._current()
        if current is None:
            return
        lang = self.language
        choice = self._choose(tr("wifi.edit_title", lang, name=current.name),
                              [("name", tr("wifi.rename", lang)), ("password", tr("wifi.password", lang))])
        if choice == "name":
            self.rename_current()
        elif choice == "password":
            self.change_password()

    def rename_current(self) -> None:
        current = self._current()
        if current is None:
            return
        name = self._ask("wifi.name_title", current.name, ssid=current.ssid)
        if not name or name == current.name:
            return
        self._keep_uuid = current.uuid
        self._start("rename", self._then_load(lambda: self.manager.rename(current.uuid, name)),
                    tr("wifi.saving", self.language))

    def change_password(self) -> None:
        current = self._current()
        if current is None:
            return
        password = self._ask("wifi.password_title", secret=True, ssid=current.ssid,
                             hint=tr("wifi.password_hint", self.language))
        if not password:
            return
        if current.active and not self.guard():
            return
        self._keep_uuid = current.uuid
        self._start("password", self._then_load(
            lambda: self.manager.set_password(current.uuid, password, reconnect=current.active)),
            tr("wifi.saving", self.language))

    def remove_current(self) -> None:
        current = self._current()
        if current is None:
            return
        key = "wifi.confirm_remove_active" if current.active else "wifi.confirm_remove"
        if not ConfirmDialog.ask(self, self.language, tr(key, self.language, name=current.name)):
            return
        if current.active and not self.guard():
            return
        self.selected = None
        self._start("remove", self._then_load(lambda: self.manager.remove(current.uuid)),
                    tr("wifi.removing", self.language, name=current.name))

    def add_network(self) -> None:
        """Neues Netz: suchen → wählen → Art → Name → Kennwort → Testverbindung."""
        self._start("scan", self.manager.scan, tr("wifi.scanning", self.language))

    def choose_network(self) -> None:
        lang = self.language
        options = [(n.ssid, wifi_network_text(n, lang)) for n in self.networks]
        options.append((HIDDEN_CHOICE, tr("wifi.hidden", lang)))
        choice = self._choose(tr("wifi.choose_title", lang), options,
                              hint=tr("wifi.choose_hint", lang) if not self.networks else "")
        if not choice:
            return
        if choice == HIDDEN_CHOICE:
            ssid = self._ask("wifi.ssid_title")
            if not ssid:
                return
            self.ask_details(ssid, "psk", hidden=True)
            return
        network = next(n for n in self.networks if n.ssid == choice)
        if network.known:
            self.show_message(tr("wifi.already_known", lang, ssid=network.ssid))
            return
        if network.security == "enterprise":
            self.show_message(tr("wifi.enterprise", lang))
            return
        self.ask_details(network.ssid, network.security)

    def ask_details(self, ssid: str, security: str, *, hidden: bool = False) -> None:
        from carendmr.digifunk.wifi_profiles import KIND_PRIORITY, KINDS, suggested_name

        lang = self.language
        kind = self._choose(tr("wifi.kind_title", lang, ssid=ssid),
                            [(k, tr(f"wifi.kind.{k}", lang)) for k in KINDS], hint=tr("wifi.kind_hint", lang))
        if not kind:
            return
        name = self._ask("wifi.name_title", suggested_name(kind, ssid, lang, [p.name for p in self.profiles]),
                         ssid=ssid)
        if not name:
            return
        password = ""
        if security != "open":
            password = self._ask("wifi.password_title", secret=True, ssid=ssid,
                                 hint=tr("wifi.password_hint", lang))
            if not password:
                return
        if not self.guard():
            return
        priority = KIND_PRIORITY[kind]
        self._keep_uuid = None
        self._start("add", self._then_load(
            lambda: self.manager.add(ssid, password, name, priority, security=security, hidden=hidden)),
            tr("wifi.testing", lang, ssid=ssid))

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


class QrView(QWidget):
    """Zeichnet einen QR-Code (schwarz auf weiß, gut lesbar auch bei dunklem Design)."""

    def __init__(self, matrix: list[list[bool]] | None = None) -> None:
        super().__init__()
        self.matrix = matrix or []
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_matrix(self, matrix) -> None:
        self.matrix = matrix or []
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        from PySide6.QtGui import QColor, QPainter

        if not self.matrix:
            return
        count = len(self.matrix)
        size = min(self.width(), self.height())
        cell = max(1, size // count)
        left = (self.width() - cell * count) // 2
        top = (self.height() - cell * count) // 2
        painter = QPainter(self)
        painter.fillRect(left, top, cell * count, cell * count, QColor("white"))
        black = QColor("black")
        for y, row in enumerate(self.matrix):
            for x, dark in enumerate(row):
                if dark:
                    painter.fillRect(left + x * cell, top + y * cell, cell, cell, black)
        painter.end()


class PairPage(Page):
    """Einstellungen → Einrichtung → „Handy oder PC koppeln“: QR-Code mit Einmal-Code (0.2.1.337).

    ``pair()`` liefert (Code, Adressen); der Code gilt zwei Minuten und nur einmal.
    """

    TILE = "settings"

    def __init__(self, parent: QWidget | None, language: str, pair: Callable[[], tuple[str, list[str]]],
                 *, remaining: Callable[[str], float] | None = None) -> None:
        super().__init__(parent, language, tr("page.pair", language))
        self.pair = pair
        self.remaining = remaining
        self.code = ""
        self.url = ""
        self.qr = QrView()
        self.body.addWidget(self.qr, 3)
        side = QVBoxLayout()
        self.code_label = QLabel()
        self.code_label.setObjectName("title")
        self.code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.left_label = QLabel()
        self.left_label.setObjectName("hint")
        self.new_button = QPushButton(tr("pair.new", language))
        self.new_button.clicked.connect(self.new_code)
        for widget in (self.code_label, self.info_label, self.left_label, self.new_button):
            side.addWidget(widget)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self._started = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self._timer.start(1000)
        self.new_code()

    def new_code(self) -> None:
        import time

        from carendmr.digifunk.studio import PAIR_SECONDS, pair_url, qr_matrix

        self.code, addresses = self.pair()
        base = next((a for a in addresses if a.split("//")[-1][:1].isdigit()), addresses[0] if addresses else "")
        self.url = pair_url(base, self.code) if base else ""
        matrix = qr_matrix(self.url) if self.url else None
        self.qr.set_matrix(matrix)
        self.qr.setVisible(matrix is not None)
        self.code_label.setText(f"{self.code[:3]} {self.code[3:]}")
        self.code_label.setAccessibleName(tr("pair.code_name", self.language, code=" ".join(self.code)))
        studio = " · ".join(f"{a.rstrip('/')}/studio" for a in addresses)
        key = "pair.info" if matrix is not None else "pair.info_no_qr"
        self.info_label.setText(tr(key, self.language, address=studio))
        self._started = time.monotonic()
        self._seconds = PAIR_SECONDS
        self.tick()

    def tick(self) -> None:
        import time

        left = int(self._seconds - (time.monotonic() - self._started))
        if self.remaining is not None and self.code:
            left = int(self.remaining(self.code))
        if left <= 0:
            self.left_label.setText(tr("pair.expired", self.language))
            self.qr.setVisible(False)
            self.new_button.setFocus()
        else:
            self.left_label.setText(tr("pair.left", self.language, seconds=left))

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


class WatchPage(Page):
    """Menü → Ausguck (bis 0.2.1.276 unter Einstellungen): Rufzeichen beobachten (Idee 3, 0.2.1.263)."""

    TILE = "watch"

    def __init__(self, parent: QWidget | None, language: str, callwatch, settings, *,
                 logbook_stations: Callable[[], object] | None = None,
                 project_root: Path | None = None,
                 locator: Callable[[str], str] | None = None) -> None:
        super().__init__(parent, language, tr("page.watch", language))
        self.callwatch = callwatch
        self.watchlist = callwatch.watchlist
        self.settings = settings
        self.logbook_stations = logbook_stations
        self.project_root = project_root
        self.locator = locator
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.info_label = QLabel()                  # Angaben zur markierten Station
        self.info_label.setWordWrap(True)
        left.addWidget(self.info_label)
        # 0.2.1.273: Hinweis links unter der Liste – rechts war er abgeschnitten (Pi 07.12.).
        hint = QLabel(tr("watch.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        left.addWidget(hint)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.add_button = QPushButton(tr("watch.add", language))
        self.add_button.clicked.connect(self.add_station)
        self.edit_button = QPushButton(tr("watch.edit", language))
        self.edit_button.clicked.connect(self.edit_current)
        self.remove_button = QPushButton(tr("watch.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.search_button = QPushButton(tr("watch.search", language))
        self.search_button.clicked.connect(self.search_station)
        self.enabled_button = QPushButton()
        self.enabled_button.setCheckable(True)
        self.enabled_button.clicked.connect(self.toggle_enabled)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        for widget in (self.add_button, self.edit_button, self.remove_button, self.search_button,
                       self.enabled_button, self.state_label):
            side.addWidget(widget)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update_state)
        self._timer.start(JOB_POLL_MS)

    # ------------------------------------------------------------ Anzeige
    def _stations(self):
        if self.logbook_stations is None:
            return ()
        try:
            return self.logbook_stations() or ()
        except Exception:
            return ()

    def describe(self, callsign: str = "", source_id: int = 0) -> str:
        """„DL1ABC: zuletzt 14:03 auf TG 262 … · Logbuch: gehört …“."""
        from carendmr.digifunk.callwatch import find_in_logbook

        lang = self.language
        station = callsign or str(source_id)
        seen = self.callwatch.last_seen(callsign, source_id)
        if seen is not None:
            parts = [tr("watch.seen", lang, station=station, time=seen_time(seen.at), tg=seen.talkgroup,
                        tgname=f" {seen.talkgroup_name}" if seen.talkgroup_name else "")]
        else:
            parts = [tr("watch.not_seen", lang, station=station)]
        summary = find_in_logbook(self._stations(), callsign, source_id)
        if summary is not None:
            parts.append(tr("watch.in_log", lang, time=_local_time(summary.last_heard_at),
                            tg=summary.last_talkgroup))
        else:
            parts.append(tr("watch.not_in_log", lang))
        return " · ".join(parts)

    def entry_text(self, entry) -> str:
        """„DO4ADK   Andreas, Braunschweig (JO52JG)“ – Rufzeichen zuerst (0.2.1.315)."""
        from carendmr.digifunk.station_line import station_line

        return station_line(entry.callsign, entry.dmr_id, project_root=self.project_root, locator=self.locator)

    def refresh_lines(self) -> None:
        """Zeilentexte nachziehen (der Locator kommt aus dem Hintergrund nach)."""
        entries = self.watchlist.entries()
        if len(entries) != len(self.list_buttons):
            return
        for entry, button in zip(entries, self.list_buttons):
            text = self.entry_text(entry)
            if button.text() != text:
                button.setText(text)

    def update_state(self) -> None:
        self.refresh_lines()
        enabled = self.settings.settings.watch_enabled
        self.enabled_button.setChecked(enabled)
        self.enabled_button.setText(tr("watch.on" if enabled else "watch.off", self.language))
        self.state_label.setText(tr(f"watch.state.{self.callwatch.state}", self.language))
        self.update_info()

    def update_info(self) -> None:
        entries = self.watchlist.entries()
        if self.selected is None or self.selected >= len(entries):
            self.info_label.setText("")
            return
        entry = entries[self.selected]
        self.info_label.setText(self.describe(entry.callsign, entry.dmr_id))

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        entries = self.watchlist.entries()
        if not entries:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("watch.none", self.language)))
        elif self.selected is None or self.selected >= len(entries):
            self.selected = 0
        for index, entry in enumerate(entries):
            button = QPushButton(self.entry_text(entry))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.remove_button.setEnabled(self.selected is not None)
        self.edit_button.setEnabled(self.selected is not None)
        self.update_state()
        (self.list_buttons[self.selected] if self.selected is not None else self.add_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self.update_info()

    # ------------------------------------------------------------ Bedienung
    def _ask_text(self, title_key: str, value: str = "") -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, tr(title_key, self.language), value,
                            hint=tr("blk.enter_hint", self.language), callsign=True)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _sync(self) -> None:
        try:
            self.callwatch.sync()
        except Exception as error:
            self.show_message(str(error))

    def add_station(self) -> None:
        from carendmr.digifunk.blocklist import BlocklistError

        text = self._ask_text("watch.enter_title")
        if not text:
            return
        try:
            entry = self.watchlist.add_text(text)
        except BlocklistError as error:
            self.show_message(str(error))
            return
        self.selected = len(self.watchlist) - 1
        self._sync()
        self.show_message(tr("watch.added", self.language, station=entry.label()))
        self.rebuild()

    def edit_current(self) -> None:
        """Markierten Eintrag ändern, z. B. nach einem Tippfehler (0.2.1.273)."""
        from carendmr.digifunk.blocklist import BlocklistError

        entries = self.watchlist.entries()
        if self.selected is None or not entries:
            return
        old = entries[self.selected]
        text = self._ask_text("watch.edit_title", old.callsign or str(old.dmr_id or ""))
        if not text:
            return
        try:
            entry = self.watchlist.replace_text(self.selected, text)
        except BlocklistError as error:
            self.show_message(str(error))
            return
        self._sync()
        self.show_message(tr("watch.changed", self.language, old=old.label(), station=entry.label()))
        self.rebuild()

    def remove_current(self) -> None:
        entries = self.watchlist.entries()
        if self.selected is None or not entries:
            return
        entry = entries[self.selected]
        if ConfirmDialog.ask(self, self.language, tr("watch.confirm_remove", self.language,
                                                     station=entry.label())):
            self.watchlist.remove(self.selected)
            self._sync()
            self.show_message(tr("watch.removed", self.language, station=entry.label()))
            self.rebuild()

    def search_station(self) -> None:
        from carendmr.digifunk.callwatch import parse_station

        text = self._ask_text("watch.search_title")
        if not text:
            return
        callsign, source_id = parse_station(text)
        if not callsign and not source_id:
            return
        result = self.describe(callsign, source_id)
        self.info_label.setText(result)
        self.show_message(result)

    def toggle_enabled(self) -> None:
        self.settings.update(watch_enabled=not self.settings.settings.watch_enabled)
        self._sync()
        self.update_state()

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


class FriendsPage(Page):
    """Menü → Funkfreunde: eigene Freundesliste, je Freund „melden, wenn online“ (0.2.1.276).

    Getrennt von „Rufzeichen beobachten“ (Diplome, Sonderstationen), aber dieselbe
    Meldetechnik (``callwatch.CallWatch`` mit ``friends.FriendList``).
    """

    TILE = "friends"

    def __init__(self, parent: QWidget | None, language: str, friendwatch, *,
                 project_root: Path | None = None,
                 logbook_stations: Callable[[], object] | None = None,
                 locator: Callable[[str], str] | None = None) -> None:
        super().__init__(parent, language, tr("page.friends", language))
        self.locator = locator
        self.friendwatch = friendwatch
        self.friends = friendwatch.watchlist
        self.project_root = project_root
        self.logbook_stations = logbook_stations
        self.selected: int | None = None
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        left.addWidget(self.info_label)
        hint = QLabel(tr("friends.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        left.addWidget(hint)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.add_button = QPushButton(tr("friends.add", language))
        self.add_button.clicked.connect(self.add_friend)
        self.edit_button = QPushButton(tr("friends.edit", language))
        self.edit_button.clicked.connect(self.edit_current)
        self.notify_button = QPushButton()
        self.notify_button.setCheckable(True)
        self.notify_button.clicked.connect(self.toggle_notify)
        self.remove_button = QPushButton(tr("friends.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        for widget in (self.add_button, self.edit_button, self.notify_button, self.remove_button,
                       self.state_label):
            side.addWidget(widget)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update_state)
        self._timer.start(JOB_POLL_MS)

    # ------------------------------------------------------------ Anzeige
    def _current(self):
        entries = self.friends.entries()
        if self.selected is None or self.selected >= len(entries):
            return None
        return entries[self.selected]

    def entry_text(self, friend) -> str:
        """„🔔 DO4ADK   Andreas, Braunschweig (JO52JG)“ – Rufzeichen zuerst (0.2.1.315)."""
        from carendmr.digifunk.station_line import station_line

        line = station_line(friend.callsign, friend.dmr_id, name=friend.name,
                            project_root=self.project_root, locator=self.locator)
        return f"{'🔔' if friend.notify else '🔕'} {line}"

    def refresh_lines(self) -> None:
        entries = self.friends.entries()
        if len(entries) != len(self.list_buttons):
            return
        for friend, button in zip(entries, self.list_buttons):
            text = self.entry_text(friend)
            if button.text() != text:
                button.setText(text)

    def describe(self, friend) -> str:
        from carendmr.digifunk.callwatch import find_in_logbook

        lang = self.language
        seen = self.friendwatch.last_seen(friend.callsign, friend.dmr_id)
        if seen is not None:
            parts = [tr("watch.seen", lang, station=friend.label(), time=seen_time(seen.at), tg=seen.talkgroup,
                        tgname=f" {seen.talkgroup_name}" if seen.talkgroup_name else "")]
        else:
            parts = [tr("watch.not_seen", lang, station=friend.label())]
        stations = ()
        if self.logbook_stations is not None:
            try:
                stations = self.logbook_stations() or ()
            except Exception:
                stations = ()
        summary = find_in_logbook(stations, friend.callsign, friend.dmr_id)
        if summary is not None:
            parts.append(tr("watch.in_log", lang, time=_local_time(summary.last_heard_at),
                            tg=summary.last_talkgroup))
        return " · ".join(parts)

    def update_state(self) -> None:
        self.refresh_lines()
        friend = self._current()
        self.notify_button.setEnabled(friend is not None)
        notify = bool(friend is not None and friend.notify)
        self.notify_button.setChecked(notify)
        self.notify_button.setText(tr("friends.notify_on" if notify else "friends.notify_off", self.language))
        self.state_label.setText(tr(f"watch.state.{self.friendwatch.state}", self.language))
        self.info_label.setText(self.describe(friend) if friend is not None else "")

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        entries = self.friends.entries()
        if not entries:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("friends.none", self.language)))
        elif self.selected is None or self.selected >= len(entries):
            self.selected = 0
        for index, friend in enumerate(entries):
            button = QPushButton(self.entry_text(friend))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        for button in (self.edit_button, self.remove_button):
            button.setEnabled(self.selected is not None)
        self.update_state()
        (self.list_buttons[self.selected] if self.selected is not None else self.add_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self.update_state()

    # ------------------------------------------------------------ Bedienung
    def _ask(self, title_key: str, value: str = "", *, callsign: bool = True) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, tr(title_key, self.language), value,
                            hint=tr("blk.enter_hint" if callsign else "friends.name_hint", self.language),
                            callsign=callsign)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _suggest(self, text: str) -> str:
        if self.project_root is None:
            return ""
        from carendmr.digifunk.friends import suggest_name

        return suggest_name(self.project_root, text)

    def _sync(self) -> None:
        try:
            self.friendwatch.sync()
        except Exception as error:
            self.show_message(str(error))

    def add_friend(self) -> None:
        from carendmr.digifunk.blocklist import BlocklistError
        from carendmr.digifunk.friends import parse_friend_station

        text = self._ask("friends.enter_title")
        if not text:
            return
        try:
            parse_friend_station(text)
        except BlocklistError as error:
            self.show_message(str(error))
            return
        name = self._ask("friends.name_title", self._suggest(text), callsign=False)
        if name is None:
            return
        try:
            friend = self.friends.add(text, name)
        except BlocklistError as error:
            self.show_message(str(error))
            return
        self.selected = len(self.friends) - 1
        self._sync()
        self.show_message(tr("friends.added", self.language, station=friend.label()))
        self.rebuild()

    def edit_current(self) -> None:
        from carendmr.digifunk.blocklist import BlocklistError

        friend = self._current()
        if friend is None:
            return
        text = self._ask("friends.edit_title", friend.callsign or str(friend.dmr_id or ""))
        if not text:
            return
        name = self._ask("friends.name_title", friend.name or self._suggest(text), callsign=False)
        if name is None:
            return
        try:
            changed = self.friends.update(self.selected, text, name)
        except BlocklistError as error:
            self.show_message(str(error))
            return
        self._sync()
        self.show_message(tr("watch.changed", self.language, old=friend.label(), station=changed.label()))
        self.rebuild()

    def toggle_notify(self) -> None:
        friend = self._current()
        if friend is None:
            return
        changed = self.friends.set_notify(self.selected, not friend.notify)
        self._sync()
        self.show_message(tr("friends.notify_set_on" if changed.notify else "friends.notify_set_off",
                             self.language, station=changed.label()))
        self.rebuild()

    def remove_current(self) -> None:
        friend = self._current()
        if friend is None:
            return
        if ConfirmDialog.ask(self, self.language, tr("friends.confirm_remove", self.language,
                                                     station=friend.label())):
            self.friends.remove(self.selected)
            self._sync()
            self.show_message(tr("friends.removed", self.language, station=friend.label()))
            self.rebuild()

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


def seen_time(stamp: float) -> str:
    """Unix-Zeit → „14:03“ (heute) bzw. „05.12. 14:03“."""
    from datetime import date, datetime

    try:
        when = datetime.fromtimestamp(float(stamp))
    except (OverflowError, OSError, ValueError):
        return ""
    return when.strftime("%H:%M") if when.date() == date.today() else when.strftime("%d.%m. %H:%M")


# ---------------------------------------------------------------- Logbuch
def _local_time(stamp: str) -> str:
    from datetime import datetime

    try:
        return datetime.fromisoformat(stamp).astimezone().strftime("%d.%m. %H:%M")
    except (TypeError, ValueError):
        return ""


def station_text(summary, language: str, logid: str = "") -> str:
    """Eine Zeile der Logbuchliste, z. B. „DO4ADK Anna · TG 262 · vor 3 Min. · QSO 06.12. 14:03 · QRZ“."""
    from carendmr.digifunk.radio import _age_seconds, format_age

    call = str(summary.callsign or summary.source_id)
    parts = [f"{call}   {summary.name}" if summary.name else call,     # wie Ausguck (0.2.1.319)
             f"TG {summary.last_talkgroup}",
             format_age(_age_seconds(summary.last_heard_at), language)]
    if summary.worked and summary.worked_at:
        # kurz, damit die Zeile in die Reiter-Fläche passt: nur das Datum (0.2.1.319)
        parts.append(tr("log.worked", language, time=_local_time(summary.worked_at).split(" ")[0]))
    if logid:
        parts.append("QRZ ✓")
    return " · ".join(parts)


def _locator_of(logbook) -> Callable[[str], str] | None:
    info = getattr(logbook, "station_info", None)
    return getattr(info, "grid", None)


def station_lines(logbook, language: str, callsign: str, dmr_id: int = 0, *, name: str = "",
                  country: str = "", talkgroup: int = 0, when: str = "") -> list[str]:
    """Zeilen der großen Rückfrage (0.2.1.317): „DK5AC   Name, Ort (Locator), Land“ · „TG … · Datum Uhrzeit“."""
    from datetime import datetime

    from carendmr.digifunk.station_line import station_line

    line = station_line(callsign, dmr_id, name=name, project_root=getattr(logbook, "root", None),
                        locator=_locator_of(logbook))
    if country:
        line = f"{line}, {country}" if line != callsign else f"{line}   {country}"
    when = when or datetime.now().strftime("%d.%m.%Y  %H:%M")
    ysf = getattr(logbook, "network", "dmr") == "ysf"          # YSF: Reflektor statt TG (0.2.1.331)
    key = "log.dialog_when_ysf" if ysf else "log.dialog_when"
    return [line, tr(key, language, tg=talkgroup, time=when) if talkgroup else when]


def ask_log_qso(parent, language: str, logbook, summary):
    """Große Rückfrage „QSO loggen?“ mit Haken QRZ.com/ADIF; (adif, qrz) oder None."""
    from carendmr.digifunk.dialogs import StationDialog

    has_key = bool(getattr(logbook, "qrz_has_key", lambda: False)())
    dialog = StationDialog(parent, language, tr("log.dialog_title", language),
                           station_lines(logbook, language, summary.callsign or str(summary.source_id),
                                         summary.source_id, name=summary.name or "",
                                         country=summary.country or "", talkgroup=summary.last_talkgroup),
                           qrz=bool(logbook.qrz_ready()), adif=True,
                           qrz_hint="" if has_key else tr("log.qrz_not_ready", language))
    dialog.qrz_button.setEnabled(has_key)
    if not dialog.ask():
        return None
    return dialog.use_adif, dialog.use_qrz


def log_result_text(result, language: str) -> str:
    """Rückmeldung nach „QSO loggen“ (Seite, Taste, Sprache)."""
    parts = [tr("log.logged", language, call=result.callsign)]
    if result.udp_ok:
        parts.append(tr("log.udp_sent", language, target=result.udp))
    if result.qrz_started:
        parts.append(tr("log.qrz_running", language))
    parts.extend(result.errors)
    return " ".join(parts)


def qrz_result_text(done, language: str) -> str:
    """Rückmeldung zur QRZ-Übertragung aus ``DigiLogbook.take_result``."""
    name, result, error = done
    if error:
        return tr("log.qrz_delete_failed" if name == "qrz_delete" else "log.qrz_failed", language, error=error)
    call, _sep, logid = str(result).partition(":")
    if name == "qrz_delete":
        return tr("log.qrz_deleted", language, call=call)
    return tr("log.qrz_ok", language, call=call, logid=logid)


def call_private_text(radio, channel: Channel, language: str) -> str:
    return tr("cb.calling", language, call=channel.name or channel.talkgroup,
              back=back_label(radio.return_channel))


class LogbookPage(Page):
    """Menü → Logbuch: gehörte Station wählen, „QSO loggen“ (ADIF-Datei, UDP, QRZ.com).

    Rückruf (0.2.1.245): markierte Station privat anrufen oder auf ihre TG wechseln,
    oder eine Station per Rufzeichen/DMR-ID eingeben. Danach geht es in die
    Hauptansicht; die Taste „zurück“ führt zum vorigen Kanal.
    """

    TILE = "logbook"

    def __init__(self, parent: QWidget | None, language: str, logbook, *, radio=None,
                 notify: Callable[[str], None] | None = None, blocklist=None,
                 callwatch=None) -> None:
        super().__init__(parent, language, tr("page.logbook", language))
        self.logbook = logbook
        self.radio = radio
        self.notify = notify
        self.selected: int | None = None
        self.stations: tuple = ()
        # 0.2.1.317: zwei Reiter – Empfangshistorie (gehörte Stationen) und Logbuch (geloggte QSOs)
        self.mode = "heard"
        self.qsos: tuple = ()
        self.qso_selected: int | None = None
        # 0.2.1.319: echte Reiter (Wunsch Axel 11.12.): Reiterleiste oben, darunter eine umrahmte
        # Fläche mit Liste und den Knöpfen genau dieses Reiters; was für beide gilt, steht unten.
        content = QVBoxLayout()
        content.setSpacing(0)
        tabs = QHBoxLayout()
        tabs.setSpacing(4)
        tabs.setContentsMargins(0, 0, 0, 0)
        self.heard_tab = QPushButton(tr("log.tab_heard", language))
        self.log_tab = QPushButton(tr("log.tab_log", language))
        for tab, mode in ((self.heard_tab, "heard"), (self.log_tab, "log")):
            tab.setObjectName("tab")
            tab.setProperty("center", True)
            tab.setCheckable(True)
            tab.clicked.connect(lambda _=False, m=mode: self.show_tab(m))
            tabs.addWidget(tab)
        rest = QFrame()                              # Linie rechts neben den Reitern, darin „Ziele: …“
        rest.setObjectName("tabrest")
        rest_layout = QHBoxLayout(rest)
        rest_layout.setContentsMargins(12, 0, 4, 4)
        self.targets_label = QLabel()
        self.targets_label.setObjectName("hint")
        self.targets_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        rest_layout.addWidget(self.targets_label, 1)
        tabs.addWidget(rest, 1)
        content.addLayout(tabs)
        self.tab_panel = QFrame()
        self.tab_panel.setObjectName("tabpanel")
        panel = QHBoxLayout(self.tab_panel)
        panel.setContentsMargins(10, 12, 10, 10)
        panel.setSpacing(12)
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.list_area.viewport().setObjectName("tabview")   # Hintergrund wie die Reiter-Fläche
        panel.addLayout(left, 3)
        content.addWidget(self.tab_panel, 1)
        self.body.addLayout(content, 1)
        self.log_button = QPushButton(tr("log.log", language))
        self.log_button.setProperty("role", "primary")
        self.log_button.clicked.connect(self.log_current)
        self.qrz_button = QPushButton(tr("log.send_qrz", language))
        self.qrz_button.setProperty("role", "primary")
        self.qrz_button.clicked.connect(self.send_qrz)
        self.settings_button = QPushButton(tr("log.settings", language))
        self.settings_button.clicked.connect(self.open_settings)
        self.call_button = QPushButton(tr("cb.private", language))
        self.call_button.clicked.connect(self.call_current)
        self.visit_button = QPushButton(tr("cb.talkgroup_none", language))
        self.visit_button.clicked.connect(self.visit_current)
        self.enter_button = QPushButton(tr("cb.enter", language))
        self.enter_button.clicked.connect(self.enter_station)
        self.block_button = QPushButton(tr("blk.station", language))   # Sperrliste (0.2.1.257)
        self.block_button.clicked.connect(self.block_current)
        self.block_button.setVisible(blocklist is not None)
        self.blocklist = blocklist
        self.callwatch = callwatch
        self.watch_button = QPushButton(tr("watch.station", language))  # Beobachten (0.2.1.263)
        self.watch_button.clicked.connect(self.watch_current)
        self.watch_button.setVisible(callwatch is not None)
        self.blocklist_button = QPushButton(tr("log.blocklist", language))   # 0.2.1.317
        self.blocklist_button.clicked.connect(self.open_blocklist)
        self.blocklist_button.setVisible(blocklist is not None)
        # Knöpfe des Reiters „Empfangshistorie“
        self.heard_side = QWidget()
        self.heard_side.setObjectName("tabside")
        grid = QGridLayout(self.heard_side)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(self.log_button, 0, 0, 1, 2)
        grid.addWidget(self.call_button, 1, 0)
        grid.addWidget(self.visit_button, 1, 1)
        grid.addWidget(self.watch_button, 2, 0)
        grid.addWidget(self.block_button, 2, 1)
        grid.addWidget(self.enter_button, 3, 0, 1, 2)
        grid.setRowStretch(4, 1)
        # Knöpfe des Reiters „Logbuch“
        self.log_side = QWidget()
        self.log_side.setObjectName("tabside")
        log_side = QVBoxLayout(self.log_side)
        log_side.setContentsMargins(0, 0, 0, 0)
        log_side.addWidget(self.qrz_button)
        # Wunsch 12.12.: auch aus dem echten Logbuch privat anrufen und beobachten (nicht sperren)
        self.log_call_button = QPushButton(tr("cb.private", language))
        self.log_call_button.clicked.connect(self.call_qso)
        self.log_watch_button = QPushButton(tr("watch.station", language))
        self.log_watch_button.clicked.connect(self.watch_qso)
        self.log_watch_button.setVisible(callwatch is not None)
        log_side.addWidget(self.log_call_button)
        log_side.addWidget(self.log_watch_button)
        self.delete_button = QPushButton(tr("log.delete", language))     # 0.2.1.328
        self.delete_button.clicked.connect(self.delete_qso)
        log_side.addWidget(self.delete_button)
        log_side.addStretch(1)
        side = QVBoxLayout()
        side.addWidget(self.heard_side, 1)
        side.addWidget(self.log_side, 1)
        panel.addLayout(side, 2)
        # Für beide Reiter: unten neben „Zurück“
        self.footer.insertWidget(0, self.settings_button, 1)
        self.footer.insertWidget(0, self.blocklist_button, 1)
        for button in (self.blocklist_button, self.settings_button, self.back_button):
            button.setProperty("compact", "true")    # Pi 12.12.: Fußzeile war unten abgeschnitten
            button.style().unpolish(button)
            button.style().polish(button)
        order = (self.heard_tab, self.log_tab, self.log_button, self.qrz_button, self.log_call_button,
                 self.log_watch_button, self.delete_button, self.call_button, self.visit_button,
                 self.watch_button, self.block_button, self.enter_button, self.blocklist_button,
                 self.settings_button, self.back_button)
        for first, second in zip(order, order[1:]):
            QWidget.setTabOrder(first, second)      # Drehregler: von oben nach unten
        self.list_buttons: list[QPushButton] = []
        self.rebuild()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(JOB_POLL_MS)

    def targets_text(self) -> str:
        lang = self.language
        targets = [tr("log.target_file", lang)]
        udp = self.logbook.udp_config()
        if udp.enabled:
            targets.append(f"UDP {udp.host}:{udp.port}")
        if self.logbook.qrz_ready():
            targets.append("QRZ.com")
        return tr("log.targets", lang, targets=" · ".join(targets))

    HEARD_ONLY = ("log_button", "call_button", "visit_button", "enter_button", "block_button", "watch_button")

    def show_tab(self, mode: str) -> None:
        self.mode = "log" if mode == "log" else "heard"
        self.rebuild()

    def _clear_list(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            item = self.list_column.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None and widget not in self.list_buttons:
                widget.setParent(None)

    def _apply_tab(self) -> None:
        heard = self.mode == "heard"
        # 0.2.1.327 (Pi 12.12.): erst die Knöpfe des anderen Reiters ausblenden, dann die eigenen
        # zeigen. Waren kurz beide Gruppen sichtbar, wuchs die Seite über 600 px und blieb so –
        # „Zurück“ lag unter dem Bildrand.
        (self.log_side if heard else self.heard_side).setVisible(False)
        self.heard_tab.setChecked(heard)
        self.log_tab.setChecked(not heard)
        for name in self.HEARD_ONLY:
            widget = getattr(self, name)
            if name == "watch_button":
                widget.setVisible(heard and self.callwatch is not None)
            elif name == "block_button":
                widget.setVisible(heard and self.blocklist is not None)
            else:
                widget.setVisible(heard)
        self.qrz_button.setVisible(not heard)
        self.heard_side.setVisible(heard)
        self.log_side.setVisible(not heard)

    def rebuild(self) -> None:
        self._clear_list()
        self._apply_tab()
        if self.mode == "log":
            self._rebuild_log()
            return
        self.stations = self.logbook.stations()
        if not self.stations:
            self.selected = None
            empty = QLabel(tr("nobody_heard", self.language))
            self.list_column.addWidget(empty)
        elif self.selected is None or self.selected >= len(self.stations):
            self.selected = 0
        for index, summary in enumerate(self.stations):
            button = QPushButton(station_text(summary, self.language, self.logbook.qrz_logid(summary)))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.targets_label.setText(self.targets_text())
        self._update_buttons()
        if self.selected is not None and self.list_buttons:
            self.list_buttons[self.selected].setFocus()
            self.list_area.ensureWidgetVisible(self.list_buttons[self.selected])
        else:
            self.settings_button.setFocus()

    def _rebuild_log(self) -> None:
        """Reiter „Logbuch“: alle geloggten QSOs, neueste zuerst."""
        try:
            self.qsos = self.logbook.logged_qsos()
        except Exception as error:
            _log.warning("Logbuch nicht lesbar: %s", error)
            self.qsos = ()
        if not self.qsos:
            self.qso_selected = None
            self.list_column.addWidget(QLabel(tr("log.no_qsos", self.language)))
        elif self.qso_selected is None or self.qso_selected >= len(self.qsos):
            self.qso_selected = 0
        for index, entry in enumerate(self.qsos):
            button = QPushButton(self.qso_text(entry))
            button.setCheckable(True)
            button.setChecked(index == self.qso_selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        self.targets_label.setText(self.targets_text())
        self._update_buttons()
        if self.qso_selected is not None and self.list_buttons:
            self.list_buttons[self.qso_selected].setFocus()
            self.list_area.ensureWidgetVisible(self.list_buttons[self.qso_selected])
        else:
            self.log_tab.setFocus()

    def qso_text(self, entry) -> str:
        """„DK5AC   Name · TG 262 · 11.12. 18:42 · QRZ ✓“."""
        head = f"{entry.callsign}   {entry.name}" if entry.name else entry.callsign
        parts = [head]
        if entry.talkgroup:
            parts.append(f"TG {entry.talkgroup}")
        parts.append(_local_time(entry.worked_at))
        if self.logbook.entry_qrz_logid(entry):
            parts.append(tr("log.entry_qrz", self.language))
        return " · ".join(parts)

    def _current_qso(self):
        if self.qso_selected is None or not self.qsos:
            self.show_message(tr("log.none_selected", self.language))
            return None
        return self.qsos[self.qso_selected]

    def mark(self, index: int) -> None:
        if self.mode == "log":
            self.qso_selected = index
        else:
            self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)
        self._update_buttons()

    def open_blocklist(self) -> None:
        """Sperrliste direkt aus dem Logbuch (0.2.1.317); danach Liste neu (Freigegebene wieder da)."""
        if self.blocklist is None:
            return
        page = BlocklistPage(self, self.language, self.blocklist)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()
        self.rebuild()
        self.blocklist_button.setFocus()

    def _current(self):
        if self.selected is None or not self.stations:
            self.show_message(tr("log.none_selected", self.language))
            return None
        return self.stations[self.selected]

    def _update_buttons(self) -> None:
        busy = self.logbook.job.running
        if self.mode == "log":
            entry = self.qsos[self.qso_selected] if self.qso_selected is not None and self.qsos else None
            self.qrz_button.setEnabled(entry is not None and not busy and self.logbook.qrz_ready()
                                       and not self.logbook.entry_qrz_logid(entry))
            self.log_call_button.setEnabled(entry is not None and self.radio is not None)
            self.log_watch_button.setEnabled(entry is not None)
            self.delete_button.setEnabled(entry is not None and not busy)
            return
        summary = self.stations[self.selected] if self.selected is not None and self.stations else None
        self.log_button.setEnabled(summary is not None)
        can_switch = self.radio is not None and summary is not None
        self.call_button.setEnabled(can_switch and summary.source_id > 0)
        here = self.radio.channel if self.radio is not None else None
        tg = summary.last_talkgroup if summary is not None else 0
        if getattr(summary, "network", "dmr") == "ysf":      # Reflektor, keine DMR-TG (0.2.1.331)
            tg = 0
        self.visit_button.setText(tr("cb.talkgroup", self.language, talkgroup=tg) if tg
                                  else tr("cb.talkgroup_none", self.language))
        self.visit_button.setEnabled(can_switch and tg > 0 and not (
            here is not None and here.call_type == "group" and here.talkgroup == tg))
        self.enter_button.setEnabled(self.radio is not None)
        self.block_button.setEnabled(summary is not None)
        self.watch_button.setEnabled(summary is not None)

    def watch_current(self) -> None:
        """Markierte Station auf die Beobachtungsliste (0.2.1.263)."""
        summary = self._current()
        if summary is None or self.callwatch is None:
            return
        self._watch(summary.callsign, summary.source_id)

    def watch_qso(self) -> None:
        """Reiter „Logbuch“: Station des markierten QSOs beobachten (Wunsch 12.12.)."""
        entry = self._current_qso()
        if entry is None or self.callwatch is None:
            return
        self._watch(entry.callsign, entry.source_id)

    def call_qso(self) -> None:
        """Reiter „Logbuch“: Station des markierten QSOs privat anrufen (Wunsch 12.12.).

        QSOs von vor 0.2.1.317 kennen keine DMR-ID: dann über die Kontaktdaten suchen.
        """
        from carendmr.digifunk.callback import CallbackError, contact_text, find_stations

        entry = self._current_qso()
        if entry is None or self.radio is None:
            return
        if entry.source_id > 0:
            station = f"{entry.callsign} {entry.name}".strip() + f" · ID {entry.source_id}"
            self._call(entry.source_id, entry.callsign, entry.timeslot or 2, station)
            return
        try:
            contacts = find_stations(self.logbook.root, entry.callsign)
        except CallbackError as error:
            self.show_message(str(error))
            return
        contact = self._choose_contact(contacts)
        if contact is not None:
            self._call(contact.dmr_id, contact.callsign, entry.timeslot or 2, contact_text(contact))

    def _watch(self, callsign: str, source_id: int) -> None:
        callsign = callsign if callsign and not callsign.isdigit() else ""
        entry = self.callwatch.watchlist.add(callsign, source_id)
        try:
            self.callwatch.sync()
        except Exception as error:
            self.show_message(str(error))
            return
        self.show_message(tr("watch.added", self.language, station=entry.label()))

    def block_current(self) -> None:
        """Markierte Station auf die Sperrliste (0.2.1.257); sie verschwindet aus der Liste."""
        summary = self._current()
        if summary is None or self.blocklist is None:
            return
        name = summary.callsign or str(summary.source_id)
        if not ConfirmDialog.ask(self, self.language, tr("blk.confirm", self.language, station=name)):
            return
        callsign = summary.callsign if summary.callsign and not summary.callsign.isdigit() else ""
        entry = self.blocklist.add(callsign, summary.source_id)
        self.show_message(tr("blk.added", self.language, station=entry.label()))
        self.rebuild()

    def log_current(self) -> None:
        from carendmr.digifunk.logbook import LogbookError

        summary = self._current()
        if summary is None:
            return
        choice = ask_log_qso(self, self.language, self.logbook, summary)     # große Rückfrage (0.2.1.317)
        if choice is None:
            return
        adif, qrz = choice
        try:
            result = self.logbook.log_qso(summary, adif=adif, qrz=qrz)
        except LogbookError as error:
            self.show_message(str(error))
            return
        self.show_message(log_result_text(result, self.language))
        self.rebuild()

    # ----------------------------------------------------------- Rückruf
    def _switched(self, text: str) -> None:
        if self.notify is not None:
            self.notify(text)
        self.accept()               # in die Hauptansicht: dort wird gerufen

    def _call(self, dmr_id: int, callsign: str, timeslot: int, station: str) -> None:
        if not ConfirmDialog.ask(self, self.language, tr("cb.confirm", self.language, station=station)):
            return
        channel = self.radio.call_private(dmr_id, callsign, timeslot)
        self._switched(call_private_text(self.radio, channel, self.language))

    def call_current(self) -> None:
        summary = self._current()
        if summary is None or self.radio is None:
            return
        if summary.source_id <= 0:
            self.show_message(tr("cb.no_id", self.language))
            return
        name = summary.callsign or str(summary.source_id)
        station = f"{name} {summary.name}".strip() + f" · ID {summary.source_id}"
        self._call(summary.source_id, summary.callsign, summary.last_timeslot, station)

    def visit_current(self) -> None:
        summary = self._current()
        if summary is None or self.radio is None or summary.last_talkgroup <= 0:
            return
        self.radio.visit_talkgroup(summary.last_talkgroup, summary.last_timeslot)
        self._switched(tr("cb.visiting", self.language, talkgroup=summary.last_talkgroup,
                          back=back_label(self.radio.return_channel)))

    def _ask_station(self) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, tr("cb.enter_title", self.language),
                            hint=tr("cb.enter_hint", self.language), callsign=True)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _choose_contact(self, contacts):
        from carendmr.digifunk.callback import contact_text

        if len(contacts) == 1:
            return contacts[0]
        dialog = ChoiceDialog(self, self.language,
                              tr("cb.choose", self.language, call=contacts[0].callsign),
                              [(str(c.dmr_id), contact_text(c)) for c in contacts])
        if dialog.exec() != ChoiceDialog.DialogCode.Accepted or not dialog.choice:
            return None
        return next(c for c in contacts if str(c.dmr_id) == dialog.choice)

    def enter_station(self) -> None:
        """Station per Rufzeichen oder DMR-ID eingeben und privat anrufen."""
        from carendmr.digifunk.callback import CallbackError, contact_text, find_stations

        if self.radio is None:
            return
        text = self._ask_station()
        if not text:
            return
        try:
            contacts = find_stations(self.logbook.root, text)
        except CallbackError as error:
            self.show_message(str(error))
            return
        contact = self._choose_contact(contacts)
        if contact is not None:
            self._call(contact.dmr_id, contact.callsign, 2, contact_text(contact))

    def delete_qso(self) -> None:
        """Reiter „Logbuch“: markiertes QSO löschen, auf Wunsch auch bei QRZ.com (0.2.1.328)."""
        from carendmr.digifunk.dialogs import StationDialog
        from carendmr.digifunk.logbook import LogbookError

        entry = self._current_qso()
        if entry is None:
            return
        lang = self.language
        at_qrz = bool(self.logbook.entry_qrz_logid(entry))
        hints = []
        if self.logbook.udp_enabled():
            hints.append(tr("log.delete_udp", lang))
        lines = [self.qso_text(entry)]
        dialog = StationDialog(self, lang, tr("log.delete_title", lang), lines,
                               qrz=True if at_qrz else None, qrz_hint=" ".join(hints),
                               qrz_text=tr("log.delete_qrz", lang))
        dialog.qrz_button.setEnabled(at_qrz and self.logbook.qrz_has_key())
        if not dialog.ask():
            return
        try:
            started = self.logbook.delete_qso(entry, qrz=dialog.use_qrz)
        except LogbookError as error:
            self.show_message(str(error))
            return
        text = tr("log.deleted", lang, call=entry.callsign)
        if started:
            text += " " + tr("log.qrz_deleting", lang)
        self.show_message(text)
        self.rebuild()

    def send_qrz(self) -> None:
        """Reiter „Logbuch“: markiertes QSO nachträglich an QRZ.com (0.2.1.317)."""
        from carendmr.digifunk.logbook import LogbookError

        entry = self._current_qso()
        if entry is None:
            return
        try:
            started = self.logbook.send_qrz_entry(entry)
        except LogbookError as error:
            self.show_message(str(error))
            return
        self.show_message(tr("log.qrz_running" if started else "log.qrz_busy", self.language))
        self._update_buttons()

    def poll(self) -> None:
        done = self.logbook.take_result()
        if done is not None:
            self.show_message(qrz_result_text(done, self.language))
            self.rebuild()
        else:
            self._update_buttons()

    def open_settings(self) -> None:
        page = LogbookSettingsPage(self, self.language, self.logbook)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()             # Zurück führt wieder auf die Seite Logbuch
        self.rebuild()
        self.settings_button.setFocus()

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)


class LogbookSettingsPage(Page):
    """Logbuch → Einstellungen: ADIF-UDP und QRZ.com (dieselben Dateien wie der Desktop)."""

    TILE = "logbook"

    def __init__(self, parent: QWidget | None, language: str, logbook) -> None:
        super().__init__(parent, language, tr("log.settings", language))
        self.logbook = logbook
        _area, column = make_scroll(self.body)
        self.udp_button = QPushButton()
        self.udp_button.setCheckable(True)
        self.udp_button.clicked.connect(self.toggle_udp)
        self.udp_target_button = QPushButton()
        self.udp_target_button.clicked.connect(self.edit_udp_target)
        self.qrz_button = QPushButton()
        self.qrz_button.setCheckable(True)
        self.qrz_button.clicked.connect(self.toggle_qrz)
        self.qrz_key_button = QPushButton()
        self.qrz_key_button.clicked.connect(self.edit_qrz_key)
        # Mehr zur Station (0.2.1.249): QRZ-Abfrage und eigener Locator für Entfernung/Richtung
        self.lookup_button = QPushButton()
        self.lookup_button.clicked.connect(self.edit_qrz_lookup)
        self.locator_button = QPushButton()
        self.locator_button.clicked.connect(self.edit_locator)
        grid = QGridLayout()
        for index, widget in enumerate((self.udp_button, self.udp_target_button, self.qrz_button,
                                        self.qrz_key_button, self.lookup_button, self.locator_button)):
            grid.addWidget(widget, index // 2, index % 2)
        column.addLayout(grid)
        self.hint = QLabel(tr("log.settings_hint", language, path=str(logbook.adif_path)))
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        column.addWidget(self.hint)
        column.addStretch(1)
        self.update_texts()
        self.udp_button.setFocus()

    def _run(self, work: Callable[[], object]) -> bool:
        from carendmr.digifunk.logbook import LogbookError

        try:
            work()
        except (LogbookError, OSError) as error:
            self.show_message(str(error))
            return False
        finally:
            self.update_texts()
        return True

    def toggle_udp(self) -> None:
        self._run(lambda: self.logbook.set_udp_enabled(not self.logbook.udp_enabled()))

    def toggle_qrz(self) -> None:
        self._run(lambda: self.logbook.set_qrz_enabled(not self.logbook.qrz_ready()))

    def _ask_text(self, title: str, value: str = "", *, secret: bool = False, hint: str = "",
                  callsign: bool = False) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, title, value, secret=secret, hint=hint,
                            callsign=callsign)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def edit_udp_target(self) -> None:
        cfg = self.logbook.udp_config()
        text = self._ask_text(tr("log.udp_target_title", self.language), f"{cfg.host}:{cfg.port}",
                              hint=tr("log.udp_target_hint", self.language))
        if text is not None and self._run(lambda: self.logbook.set_udp_target(text)):
            self.show_message(tr("log.saved", self.language))

    def edit_qrz_key(self) -> None:
        text = self._ask_text(tr("log.qrz_key_title", self.language), secret=True,
                              hint=tr("log.qrz_key_hint", self.language))
        if text is not None and self._run(lambda: self.logbook.set_qrz_key(text)):
            self.show_message(tr("log.saved", self.language))

    def edit_qrz_lookup(self) -> None:
        from carendmr.digifunk.station_info import StationInfoError

        info = self.logbook.station_info
        lang = self.language
        user = self._ask_text(tr("sta.qrz_user_title", lang), info.qrz_user(), hint=tr("sta.qrz_hint", lang),
                              callsign=True)
        if user is None:
            return
        password = self._ask_text(tr("sta.qrz_password_title", lang), secret=True, hint=tr("sta.qrz_hint", lang))
        if password is None:
            return
        try:
            info.set_qrz_login(user, password)
        except (StationInfoError, OSError) as error:
            self.show_message(str(error))
        else:
            self.show_message(tr("log.saved", lang))
        self.update_texts()

    def edit_locator(self) -> None:
        from carendmr.digifunk.station_info import StationInfoError

        info = self.logbook.station_info
        text = self._ask_text(tr("sta.locator_title", self.language), info.locator())
        if text is None:
            return
        try:
            info.set_locator(text)
        except (StationInfoError, OSError) as error:
            self.show_message(str(error))
        else:
            self.show_message(tr("log.saved", self.language))
        self.update_texts()

    def _refresh_subscription(self) -> None:
        try:
            if self.isVisible():
                self.update_texts()
        except RuntimeError:    # Seite schon geschlossen
            pass

    def update_texts(self) -> None:
        lang = self.language
        info = self.logbook.station_info
        user = info.qrz_user()
        text = tr("sta.qrz_set", lang, user=user) if user else tr("sta.qrz_missing", lang)
        if user and hasattr(info, "qrz_subscription"):
            from carendmr.digifunk.station_info import subscription_text
            state = info.qrz_subscription()
            extra = subscription_text(state, lang)
            if extra:
                text += "\n" + extra
            if state is None:   # Abfrage läuft – gleich noch einmal nachsehen
                QTimer.singleShot(1000, self._refresh_subscription)
        self.lookup_button.setText(text)
        locator = info.locator()
        if locator:
            self.locator_button.setText(tr("sta.locator", lang, locator=locator))
        else:
            self.locator_button.setText(tr("sta.locator_station" if info.own_position() is not None
                                           else "sta.locator_missing", lang))
        udp = self.logbook.udp_config()
        self.udp_button.setChecked(udp.enabled)
        self.udp_button.setText(tr("log.udp_on" if udp.enabled else "log.udp_off", lang))
        self.udp_target_button.setText(tr("log.udp_target", lang, target=f"{udp.host}:{udp.port}"))
        ready = self.logbook.qrz_ready()
        self.qrz_button.setChecked(ready)
        self.qrz_button.setText(tr("log.qrz_on" if ready else "log.qrz_off", lang))
        self.qrz_key_button.setText(tr("log.qrz_key_set" if self.logbook.qrz_has_key() else "log.qrz_key_missing", lang))


# ------------------------------------------------------------- Funkrunden
def round_text(item, language: str) -> str:
    """„Mo, Mi 19:30 · Rundspruch NI“ / „TG 2623 · 5 Min. vorher · umschalten“ (zwei Zeilen)."""
    from carendmr.digifunk.rounds import days_text

    head = f"{days_text(item.days, language)} {item.start} · {item.label()}"
    parts = [f"TG {item.talkgroup}"] if item.name else []
    parts.append(tr("rnd.remind_short", language, minutes=item.remind_minutes) if item.remind_minutes
                 else tr("rnd.no_remind", language))
    parts.append(tr("rnd.switch_short" if item.switch else "rnd.no_switch_short", language))
    if item.record_minutes:
        parts.append(tr("rnd.record_short", language, minutes=item.record_minutes))
    if not getattr(item, "protocol", True):
        parts.append(tr("rlog.short_off", language))
    if not item.enabled:
        parts.append(tr("rnd.disabled_short", language))
    return head + "\n" + " · ".join(parts)


class RoundsPage(Page):
    """Favoriten → Funkrunden: Liste, neu, ändern, löschen (0.2.1.247)."""

    TILE = "rounds"

    def __init__(self, parent: QWidget | None, language: str, store, scheduler=None,
                 open_protocol: Callable[[QWidget], None] | None = None) -> None:
        super().__init__(parent, language, tr("page.rounds", language))
        self.store = store
        self.scheduler = scheduler
        self.open_protocol = open_protocol      # Rundenprotokoll (0.2.1.377)
        self.selected: int | None = None
        self.rounds: tuple = ()
        left = QVBoxLayout()
        self.next_label = QLabel()
        self.next_label.setWordWrap(True)
        left.addWidget(self.next_label)
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.new_button = QPushButton(tr("rnd.new", language))
        self.new_button.clicked.connect(self.add_new)
        self.edit_button = QPushButton(tr("rnd.edit", language))
        self.edit_button.clicked.connect(self.edit_current)
        self.remove_button = QPushButton(tr("rnd.remove", language))
        self.remove_button.clicked.connect(self.remove_current)
        for widget in (self.new_button, self.edit_button, self.remove_button):
            side.addWidget(widget)
        self.protocol_button = QPushButton(tr("rlog.open", language))
        self.protocol_button.clicked.connect(lambda: self.open_protocol(self))
        self.protocol_button.setVisible(open_protocol is not None)
        side.addWidget(self.protocol_button)
        hint = QLabel(tr("rnd.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def rebuild(self) -> None:
        from datetime import datetime

        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            self.list_column.takeAt(0)
        self.rounds = self.store.load()
        if not self.rounds:
            self.selected = None
            self.list_column.addWidget(QLabel(tr("rnd.none", self.language)))
        elif self.selected is None or self.selected >= len(self.rounds):
            self.selected = 0
        for index, item in enumerate(self.rounds):
            button = QPushButton(round_text(item, self.language))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        upcoming = self.scheduler.next_start(datetime.now()) if self.scheduler is not None else None
        self.next_label.setText(
            tr("rnd.next", self.language, name=upcoming.round.label(),
               when=upcoming.at.strftime("%d.%m. %H:%M")) if upcoming else tr("rnd.next_none", self.language))
        self.edit_button.setEnabled(self.selected is not None)
        self.remove_button.setEnabled(self.selected is not None)
        (self.list_buttons[self.selected] if self.selected is not None else self.new_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def _edit(self, item) -> None:
        page = RoundEditPage(self, self.language, self.store, item)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        if page.exec() == RoundEditPage.DialogCode.Accepted and page.saved is not None:
            ids = [r.id for r in self.store.load()]
            self.selected = ids.index(page.saved.id) if page.saved.id in ids else None
            self.show_message(tr("rnd.saved", self.language, name=page.saved.label()))
        self.rebuild()

    def add_new(self) -> None:
        from carendmr.digifunk.rounds import Round

        self._edit(Round())

    def edit_current(self) -> None:
        if self.selected is not None and self.rounds:
            self._edit(self.rounds[self.selected])

    def remove_current(self) -> None:
        if self.selected is None or not self.rounds:
            return
        item = self.rounds[self.selected]
        if ConfirmDialog.ask(self, self.language, tr("rnd.confirm_remove", self.language, name=item.label())):
            self.store.remove(item.id)
            self.show_message(tr("rnd.removed", self.language, name=item.label()))
            self.rebuild()


class RoundEditPage(Page):
    """Eine Funkrunde bearbeiten; „Speichern“ übernimmt, „Zurück“ verwirft."""

    TILE = "rounds"

    def __init__(self, parent: QWidget | None, language: str, store, item) -> None:
        super().__init__(parent, language, tr("page.round_edit", language))
        from carendmr.digifunk.rounds import WEEKDAYS

        self.store = store
        self.draft = item
        self.saved = None
        _area, column = make_scroll(self.body)
        grid = QGridLayout()
        self.name_button = QPushButton()
        self.name_button.clicked.connect(self.edit_name)
        self.tg_button = QPushButton()
        self.tg_button.clicked.connect(self.edit_talkgroup)
        self.ts_button = QPushButton()
        self.ts_button.clicked.connect(self.toggle_timeslot)
        self.time_button = QPushButton()
        self.time_button.clicked.connect(self.edit_time)
        self.remind_button = QPushButton()
        self.remind_button.clicked.connect(self.next_remind)
        self.switch_button = QPushButton()
        self.switch_button.setCheckable(True)
        self.switch_button.clicked.connect(self.toggle_switch)
        self.enabled_button = QPushButton()
        self.enabled_button.setCheckable(True)
        self.enabled_button.clicked.connect(self.toggle_enabled)
        self.record_button = QPushButton()                  # Aufzeichnen (0.2.1.248)
        self.record_button.setCheckable(True)
        self.record_button.clicked.connect(self.next_record)
        self.protocol_button = QPushButton()                # Rundenprotokoll (0.2.1.377)
        self.protocol_button.setCheckable(True)
        self.protocol_button.clicked.connect(self.toggle_protocol)
        grid.addWidget(self.name_button, 0, 0)
        grid.addWidget(self.tg_button, 0, 1)
        grid.addWidget(self.time_button, 1, 0)
        grid.addWidget(self.ts_button, 1, 1)
        days = QHBoxLayout()
        self.day_buttons: list[QPushButton] = []
        for index, name in enumerate(WEEKDAYS.get(language, WEEKDAYS["de"])):
            button = QPushButton(name)
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, d=index: self.toggle_day(d))
            days.addWidget(button)
            self.day_buttons.append(button)
        grid.addLayout(days, 2, 0, 1, 2)
        grid.addWidget(self.remind_button, 3, 0)
        grid.addWidget(self.switch_button, 3, 1)
        grid.addWidget(self.record_button, 4, 0)
        grid.addWidget(self.enabled_button, 4, 1)
        grid.addWidget(self.protocol_button, 5, 0)
        self.save_button = QPushButton(tr("rnd.save", language))
        self.save_button.clicked.connect(self.save)
        self.footer.insertWidget(0, self.save_button, 1)
        column.addLayout(grid)
        column.addStretch(1)
        self.update_texts()
        self.name_button.setFocus()

    def _set(self, **changes) -> None:
        from dataclasses import replace

        self.draft = replace(self.draft, **changes)
        self.update_texts()

    def _ask_text(self, title: str, value: str = "", hint: str = "", *, clock: bool = False) -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, title, value, hint=hint, clock=clock)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _ask_talkgroup(self) -> int | None:
        pad = NumberPad(self, self.language)
        pad.setStyleSheet(self.styleSheet())
        if pad.exec() != NumberPad.DialogCode.Accepted:
            return None
        return pad.talkgroup()

    def edit_name(self) -> None:
        text = self._ask_text(tr("rnd.name_title", self.language), self.draft.name)
        if text is not None:
            self._set(name=text[:40])

    def edit_talkgroup(self) -> None:
        talkgroup = self._ask_talkgroup()
        if talkgroup:
            self._set(talkgroup=talkgroup)

    def edit_time(self) -> None:
        from carendmr.digifunk.rounds import RoundsError, parse_time

        text = self._ask_text(tr("rnd.time_title", self.language), self.draft.start,
                              hint=tr("rnd.time_hint", self.language), clock=True)
        if text is None:
            return
        try:
            self._set(start=parse_time(text).strftime("%H:%M"))
        except RoundsError as error:
            self.show_message(str(error))

    def toggle_timeslot(self) -> None:
        self._set(timeslot=1 if self.draft.timeslot == 2 else 2)

    def toggle_day(self, day: int) -> None:
        days = set(self.draft.days) ^ {day}
        self._set(days=tuple(sorted(days)))

    def next_remind(self) -> None:
        from carendmr.digifunk.rounds import REMIND_CHOICES

        current = self.draft.remind_minutes
        index = REMIND_CHOICES.index(current) if current in REMIND_CHOICES else 0
        self._set(remind_minutes=REMIND_CHOICES[(index + 1) % len(REMIND_CHOICES)])

    def toggle_switch(self) -> None:
        self._set(switch=not self.draft.switch)

    def toggle_enabled(self) -> None:
        self._set(enabled=not self.draft.enabled)

    def toggle_protocol(self) -> None:
        self._set(protocol=not self.draft.protocol)

    def next_record(self) -> None:
        from carendmr.digifunk.rounds import RECORD_CHOICES

        current = self.draft.record_minutes
        index = RECORD_CHOICES.index(current) if current in RECORD_CHOICES else 0
        self._set(record_minutes=RECORD_CHOICES[(index + 1) % len(RECORD_CHOICES)])

    def save(self) -> None:
        from carendmr.digifunk.rounds import RoundsError

        try:
            self.saved = self.store.put(self.draft)
        except RoundsError as error:
            self.show_message(str(error))
            return
        self.accept()

    def update_texts(self) -> None:
        lang, item = self.language, self.draft
        self.name_button.setText(tr("rnd.name", lang, name=item.name or "–"))
        self.tg_button.setText(tr("rnd.talkgroup", lang, talkgroup=item.talkgroup or "–"))
        self.ts_button.setText(f"TS{item.timeslot}")
        self.time_button.setText(tr("rnd.time", lang, time=item.start))
        for index, button in enumerate(self.day_buttons):
            button.setChecked(index in item.days)
        self.remind_button.setText(tr("rnd.remind", lang, minutes=item.remind_minutes)
                                   if item.remind_minutes else tr("rnd.no_remind", lang))
        self.switch_button.setChecked(item.switch)
        self.switch_button.setText(tr("rnd.switch_on" if item.switch else "rnd.switch_off", lang))
        self.enabled_button.setChecked(item.enabled)
        self.enabled_button.setText(tr("rnd.enabled_on" if item.enabled else "rnd.enabled_off", lang))
        self.record_button.setChecked(bool(item.record_minutes))
        self.record_button.setText(tr("rnd.record", lang, minutes=item.record_minutes)
                                   if item.record_minutes else tr("rnd.record_off", lang))
        self.protocol_button.setChecked(item.protocol)
        self.protocol_button.setText(tr("rlog.on" if item.protocol else "rlog.off", lang))


class RoundLogPage(Page):
    """Rundenprotokoll (0.2.1.377): wer spricht, wer ist dran, Sprechzeiten, Rundendauer.

    Läuft ein Protokoll, zeigt die Seite es laufend an; „Runde beenden“ speichert es.
    Sonst: „Protokoll jetzt starten“ (auf der eingestellten TG) und die gespeicherten Runden.
    """

    TILE = "rounds"
    POLL_MS = 500

    def __init__(self, parent: QWidget | None, language: str, log, *, project_root: Path,
                 start_now: Callable[[], str | None], finish: Callable[[], str]) -> None:
        super().__init__(parent, language, tr("page.round_log", language))
        self.log = log
        self.project_root = Path(project_root)
        self._start_now = start_now
        self._finish = finish
        left = QVBoxLayout()
        self.head_label = QLabel()
        self.head_label.setObjectName("question")
        self.head_label.setWordWrap(True)
        self.speaking_label = QLabel()
        self.speaking_label.setWordWrap(True)
        self.next_label = QLabel()
        self.next_label.setWordWrap(True)
        for label in (self.head_label, self.speaking_label, self.next_label):
            left.addWidget(label)
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QVBoxLayout()
        self.end_button = QPushButton(tr("rlog.end", language))
        self.end_button.clicked.connect(self.end_round)
        self.start_button = QPushButton(tr("rlog.start", language))
        self.start_button.clicked.connect(self.start_round)
        side.addWidget(self.end_button)
        side.addWidget(self.start_button)
        hint = QLabel(tr("rlog.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.body.addLayout(side, 2)
        self.rows: list[QWidget] = []
        self._shape = None
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(self.POLL_MS)

    def _clear_rows(self) -> None:
        for row in self.rows:
            row.setParent(None)
            row.deleteLater()
        self.rows = []
        while self.list_column.count():
            self.list_column.takeAt(0)

    def _add_row(self, widget: QWidget) -> None:
        self.list_column.addWidget(widget)
        self.rows.append(widget)

    def refresh(self) -> None:
        from carendmr.digifunk.round_log import clock_text

        lang, log = self.language, self.log
        self.end_button.setVisible(log.active)
        self.start_button.setVisible(not log.active)
        if not log.active:
            if self._shape != "saved":
                self.show_saved()
            return
        self.head_label.setText(tr("rlog.head", lang, name=log.label, talkgroup=log.talkgroup,
                                   duration=clock_text(log.duration())))
        speaking = log.speaking()
        self.speaking_label.setText(tr("rlog.speaking", lang, callsign=speaking[0], time=clock_text(speaking[1]))
                                    if speaking else tr("rlog.quiet", lang))
        upcoming = log.next_up()
        self.next_label.setText(tr("rlog.next", lang, callsign=upcoming.callsign) if upcoming else "")
        self.next_label.setVisible(upcoming is not None)
        people = log.participants()
        shape = ("live", tuple((p.callsign, p.turns, round(p.total_seconds)) for p in people),
                 upcoming.callsign if upcoming else "")
        if shape == self._shape:
            return
        self._shape = shape
        self._clear_rows()
        if not people:
            self._add_row(QLabel(tr("rlog.none_yet", lang)))
        for index, person in enumerate(people, 1):
            marker = "➜ " if upcoming is not None and person is upcoming else ""
            label = QLabel(f"{marker}{index}. {person.callsign}  ·  "
                           + tr("rlog.row", lang, turns=person.turns, last=clock_text(person.last_seconds),
                                total=clock_text(person.total_seconds)))
            label.setWordWrap(True)
            self._add_row(label)
        self.list_column.addStretch(1)

    def show_saved(self) -> None:
        from carendmr.digifunk.round_log import clock_text, list_saved

        lang = self.language
        self._shape = "saved"
        self.head_label.setText(tr("rlog.idle", lang))
        self.speaking_label.setText(tr("rlog.saved_title", lang))
        self.next_label.setVisible(False)
        self._clear_rows()
        saved = list_saved(self.project_root)
        if not saved:
            self._add_row(QLabel(tr("rlog.saved_none", lang)))
        for item in saved[:30]:
            button = QPushButton(f"{item.begin.strftime('%d.%m.%Y %H:%M')} · {item.name}\n"
                                 + tr("rlog.saved_row", lang, talkgroup=item.talkgroup,
                                      participants=item.participants, turns=item.turns,
                                      duration=clock_text(item.duration_seconds)))
            button.clicked.connect(lambda _=False, path=item.path: self.show_summary(path))
            self._add_row(button)
        self.list_column.addStretch(1)
        self.start_button.setFocus()

    def show_summary(self, path: Path) -> None:
        try:
            text = Path(path).with_suffix(".txt").read_text(encoding="utf-8")
        except OSError as error:
            self.show_message(str(error))
            return
        self._shape = "summary"
        self._clear_rows()
        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._add_row(label)
        back = QPushButton(tr("rlog.saved_back", self.language))
        back.clicked.connect(self.show_saved)
        self._add_row(back)
        self.list_column.addStretch(1)
        back.setFocus()

    def start_round(self) -> None:
        error = self._start_now()
        if error:
            self.show_message(error)
            return
        self._shape = None
        self.refresh()
        self.end_button.setFocus()

    def end_round(self) -> None:
        if not ConfirmDialog.ask(self, self.language, tr("rlog.confirm_end", self.language, name=self.log.label)):
            return
        self.show_message(self._finish())
        self._shape = None
        self.refresh()


# -------------------------------------------------- Pakete und Sicherung
def package_text(info, language: str) -> str:
    """Zwei Zeilen: „Niedersachsen“ / „Paket · 12 Favoriten · 2 Funkrunden · 06.12.2026“."""
    from datetime import datetime

    try:
        when = datetime.fromisoformat(info.created).strftime("%d.%m.%Y")
    except ValueError:
        when = ""
    parts = [tr("pkg.kind_backup" if info.is_backup else "pkg.kind_package", language),
             tr("pkg.count", language, favorites=info.favorites, rounds=info.rounds)]
    if when:
        parts.append(when)
    return f"{info.name}\n" + " · ".join(parts)


class PackagesPage(Page):
    """Favoriten → Pakete: Kanalpakete und Gerätesicherung archivieren, laden, weitergeben."""

    TILE = "packages"

    def __init__(self, parent: QWidget | None, language: str, service, *,
                 on_restart: Callable[[], None] | None = None) -> None:
        super().__init__(parent, language, tr("page.packages", language))
        self.service = service
        self.on_restart = on_restart
        self.selected: int | None = None
        self.items: tuple = ()
        left = QVBoxLayout()
        self.list_area, self.list_column = make_scroll(left)
        self.body.addLayout(left, 3)
        side = QGridLayout()
        self.save_button = self._button(side, "pkg.save", self.save_package, 0, 0)
        self.backup_button = self._button(side, "pkg.backup", self.save_backup, 0, 1)
        self.load_button = self._button(side, "pkg.load", self.load_current, 1, 0)
        self.remove_button = self._button(side, "pkg.remove", self.remove_current, 1, 1)
        self.export_button = self._button(side, "pkg.export", self.export_current, 2, 0)
        self.import_button = self._button(side, "pkg.import", self.import_from, 2, 1)
        self.folder_button = self._button(side, "pkg.folder_missing", self.edit_folder, 3, 0, 2)
        hint = QLabel(tr("pkg.hint", language))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        side.addWidget(hint, 4, 0, 1, 2)
        side.setRowStretch(5, 1)
        self.body.addLayout(side, 2)
        self.list_buttons: list[QPushButton] = []
        self.rebuild()

    def _button(self, grid: QGridLayout, key: str, slot, row: int, column: int, span: int = 1) -> QPushButton:
        button = QPushButton(tr(key, self.language))
        button.clicked.connect(slot)
        grid.addWidget(button, row, column, 1, span)
        return button

    def rebuild(self) -> None:
        for button in self.list_buttons:
            button.setParent(None)
            button.deleteLater()
        self.list_buttons = []
        while self.list_column.count():
            item = self.list_column.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
        self.items = self.service.list()
        if not self.items:
            self.selected = None
            empty = QLabel(tr("pkg.none", self.language))
            empty.setWordWrap(True)
            self.list_column.addWidget(empty)
        elif self.selected is None or self.selected >= len(self.items):
            self.selected = 0
        for index, info in enumerate(self.items):
            button = QPushButton(package_text(info, self.language))
            button.setCheckable(True)
            button.setChecked(index == self.selected)
            button.clicked.connect(lambda _=False, i=index: self.mark(i))
            self.list_column.addWidget(button)
            self.list_buttons.append(button)
        self.list_column.addStretch(1)
        has = self.selected is not None
        for button in (self.load_button, self.remove_button, self.export_button):
            button.setEnabled(has)
        folder = self.service.network_folder()
        self.folder_button.setText(tr("pkg.folder", self.language, folder=folder) if folder
                                   else tr("pkg.folder_missing", self.language))
        (self.list_buttons[self.selected] if has else self.save_button).setFocus()

    def mark(self, index: int) -> None:
        self.selected = index
        for i, button in enumerate(self.list_buttons):
            button.setChecked(i == index)

    def _current(self):
        return self.items[self.selected] if self.selected is not None and self.items else None

    def _run(self, work):
        from carendmr.digifunk.packages import PackageError

        try:
            return work()
        except (PackageError, OSError, ValueError) as error:
            self.show_message(str(error))
            return None

    def _ask_text(self, title: str, value: str = "", hint: str = "") -> str | None:
        from carendmr.digifunk.dialogs import TextDialog

        dialog = TextDialog(self, self.language, title, value, hint=hint)
        if dialog.exec() != TextDialog.DialogCode.Accepted:
            return None
        return dialog.text

    def _choose(self, title: str, options: list[tuple[str, str]]) -> str | None:
        dialog = ChoiceDialog(self, self.language, title, options)
        if dialog.exec() != ChoiceDialog.DialogCode.Accepted or not dialog.choice:
            return None
        return dialog.choice

    def _select_path(self, path) -> None:
        paths = [i.path for i in self.service.list()]
        self.selected = paths.index(path) if path in paths else None

    # ------------------------------------------------------------ Aktionen
    def save_package(self) -> None:
        name = self._ask_text(tr("pkg.name_title", self.language), hint=tr("pkg.name_hint", self.language))
        if name is None:
            return
        info = self._run(lambda: self.service.save_package(name))
        if info is not None:
            self._select_path(info.path)
            self.show_message(tr("pkg.saved", self.language, name=info.name))
        self.rebuild()

    def save_backup(self) -> None:
        info = self._run(self.service.save_backup)
        if info is not None:
            self._select_path(info.path)
            self.show_message(tr("pkg.backup_saved", self.language, name=info.name))
        self.rebuild()

    def load_current(self) -> None:
        info = self._current()
        if info is None:
            return
        lang = self.language
        question = tr("pkg.confirm_backup" if info.is_backup else "pkg.confirm_load", lang, name=info.name)
        if not ConfirmDialog.ask(self, lang, question):
            return
        done = self._run(lambda: self.service.apply(info))
        if done is None:
            return
        self.selected = None
        self.rebuild()
        self.show_message(tr("pkg.loaded", lang, name=info.name, parts=", ".join(done)))
        if info.is_backup and self.on_restart is not None \
                and ConfirmDialog.ask(self, lang, tr("pkg.restart", lang)):
            self.on_restart()

    def remove_current(self) -> None:
        info = self._current()
        if info is None or not ConfirmDialog.ask(self, self.language,
                                                 tr("pkg.confirm_remove", self.language, name=info.name)):
            return
        if self._run(lambda: self.service.remove(info) or True) is None:
            return
        self.show_message(tr("pkg.removed", self.language, name=info.name))
        self.rebuild()

    def _target(self, title_key: str):
        targets = self.service.targets()
        if not targets:
            self.show_message(tr("pkg.no_target", self.language))
            return None
        choice = self._choose(tr(title_key, self.language), [(str(p), label) for label, p in targets])
        return None if choice is None else Path(choice)

    def export_current(self) -> None:
        info = self._current()
        if info is None:
            return
        folder = self._target("pkg.export_title")
        if folder is None:
            return
        target = self._run(lambda: self.service.export(info, folder))
        if target is not None:
            self.show_message(tr("pkg.exported", self.language, name=info.name, target=str(target)))

    def import_from(self) -> None:
        folder = self._target("pkg.import_title")
        if folder is None:
            return
        found = self.service.importable(folder)
        if not found:
            self.show_message(tr("pkg.nothing_found", self.language, folder=str(folder)))
            return
        choice = self._choose(tr("pkg.import_choose", self.language),
                              [(str(i.path), package_text(i, self.language).replace("\n", " – "))
                               for i in found])
        if choice is None:
            return
        info = next(i for i in found if str(i.path) == choice)
        imported = self._run(lambda: self.service.import_package(info))
        if imported is not None:
            self._select_path(imported.path)
            self.show_message(tr("pkg.imported", self.language, name=imported.name))
        self.rebuild()

    def edit_folder(self) -> None:
        text = self._ask_text(tr("pkg.folder_title", self.language), self.service.network_folder(),
                              hint=tr("pkg.folder_hint", self.language))
        if text is None:
            return
        if self._run(lambda: self.service.set_network_folder(text)) is not None or not text.strip():
            self.show_message(tr("log.saved", self.language))
        self.rebuild()
