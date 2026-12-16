"""Ersteinrichtung von DigiFunk am Touchscreen (Qt).

Sprache → Station mit Verbindungstest → Sprach-Codec → Audio → fertig
(mit Autostart-Schalter). Läuft beim ersten Start **vor** dem Funkkern, damit
Verbindungstest und Mikrofon-Test nicht mit einer laufenden Verbindung kollidieren.
Logik in ``setup_flow`` (Qt-frei); Texteingabe über die eigene Bildschirmtastatur.
"""
from __future__ import annotations

import logging
from dataclasses import replace

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.autostart import Autostart, AutostartError
from carendmr.digifunk.dialogs import ChoiceDialog, ConfirmDialog, FocusDialog
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.keyboard import TextEntryDialog
from carendmr.digifunk.menu_services import BackgroundJob
from carendmr.digifunk.settings import LANGUAGES, SettingsStore
from carendmr.digifunk.setup_flow import STEPS, MicLevelMeter, StationDraft, initial_audio_keys, masked
from carendmr.digifunk.style import SCREEN_HEIGHT, SCREEN_WIDTH, STYLE

_log = logging.getLogger("carendmr.digifunk")

POLL_MS = 150
LANGUAGE_NAMES = {"de": "Deutsch", "en": "English"}


class FirstRunWizard(FocusDialog):
    def __init__(self, parent: QWidget | None, settings: SettingsStore, services,
                 autostart: Autostart | None = None, *, run_async=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.station = services.station_settings
        self.codec = services.codec_setup
        self.audio = services.audio_setup
        self.autostart = autostart or Autostart()
        self.autostart_wanted = self.autostart.supported
        self.draft = StationDraft.from_service(self.station)
        self.job = BackgroundJob(run_async)
        self.meter = MicLevelMeter(self.audio, run_async=run_async)
        self.codec_progress: list[str] = []
        self.audio_choices: tuple[list, list] | None = None
        self.input_key: str | None = None
        self.output_key: str | None = None
        self.step = 0
        self.setModal(True)
        self.setStyleSheet(STYLE)
        self.resize(SCREEN_WIDTH, SCREEN_HEIGHT)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 8)
        head = QHBoxLayout()
        self.title_label = QLabel()
        self.title_label.setObjectName("title")
        self.step_label = QLabel()
        head.addWidget(self.title_label, 1)
        head.addWidget(self.step_label)
        outer.addLayout(head)
        self.content = QWidget()
        outer.addWidget(self.content, 1)
        self.message_label = QLabel()
        self.message_label.setObjectName("message")
        self.message_label.setWordWrap(True)
        outer.addWidget(self.message_label)
        nav = QHBoxLayout()
        self.back_button = QPushButton()
        self.back_button.clicked.connect(self.go_back)
        self.later_button = QPushButton()
        self.later_button.clicked.connect(self.reject)
        self.next_button = QPushButton()
        self.next_button.clicked.connect(self.go_next)
        for button in (self.back_button, self.later_button, self.next_button):
            nav.addWidget(button)
        outer.addLayout(nav)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(POLL_MS)
        self.show_step(0)

    @property
    def language(self) -> str:
        return self.settings.settings.language

    def t(self, key: str, **values) -> str:
        return tr(key, self.language, **values)

    # ------------------------------------------------------------- Aufbau
    def _new_content(self) -> QVBoxLayout:
        old = self.content
        self.content = QWidget()
        self.layout().replaceWidget(old, self.content)
        old.hide()
        old.setParent(None)
        old.deleteLater()
        return QVBoxLayout(self.content)

    def show_step(self, index: int) -> None:
        self.meter.stop()
        self.step = max(0, min(index, len(STEPS) - 1))
        name = STEPS[self.step]
        self.message_label.clear()
        self.setWindowTitle(self.t("setup.title"))
        self.title_label.setText(f"{self.t('setup.title')} – {self._step_title(name)}")
        self.step_label.setText(self.t("setup.step", n=self.step + 1, total=len(STEPS)))
        self.back_button.setText(self.t("setup.back"))
        self.back_button.setEnabled(self.step > 0)
        self.later_button.setText(self.t("setup.later"))
        self.next_button.setText(self.t("setup.finish" if name == "done" else "setup.next"))
        column = self._new_content()
        getattr(self, f"_build_{name}")(column)
        self.refresh()
        self.next_button.setFocus()

    def _step_title(self, name: str) -> str:
        return {"language": self.t("setup.language"), "station": self.t("setup.station"),
                "codec": self.t("setup.codec"), "audio": self.t("setup.audio"),
                "done": self.t("setup.done")}[name]

    def _build_language(self, column: QVBoxLayout) -> None:
        self.language_buttons = {}
        for code in LANGUAGES:
            button = QPushButton(LANGUAGE_NAMES.get(code, code))
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, c=code: self.choose_language(c))
            column.addWidget(button)
            self.language_buttons[code] = button
        hint = QLabel(self.t("setup.wifi_hint"))
        hint.setWordWrap(True)
        column.addWidget(hint)
        # WLAN gleich hier wählen (0.2.1.336) – für den Verbindungstest der Station nötig
        from carendmr.digifunk.wifi_profiles import WifiProfiles

        self.wifi = WifiProfiles()
        self.wifi_button = QPushButton(self.t("setup.wifi_button"))
        self.wifi_button.clicked.connect(self.open_wifi)
        self.wifi_button.setVisible(self.wifi.available())
        column.addWidget(self.wifi_button)
        column.addStretch(1)

    def open_wifi(self) -> None:
        from carendmr.digifunk.pages import WifiPage

        page = WifiPage(self, self.language, self.wifi)
        page.show_fullscreen_like(self)
        page.exec()

    def _build_station(self, column: QVBoxLayout) -> None:
        hint = QLabel(self.t("setup.station_hint"))
        hint.setWordWrap(True)
        column.addWidget(hint)
        self.callsign_button = QPushButton()
        self.callsign_button.clicked.connect(self.edit_callsign)
        self.dmr_button = QPushButton()
        self.dmr_button.clicked.connect(self.edit_dmr_id)
        self.password_button = QPushButton()
        self.password_button.clicked.connect(self.edit_password)
        self.server_button = QPushButton()
        self.server_button.clicked.connect(self.choose_server)
        self.test_button = QPushButton(self.t("setup.test"))
        self.test_button.clicked.connect(self.test_station)
        for widget in (self.callsign_button, self.dmr_button, self.password_button,
                       self.server_button, self.test_button):
            column.addWidget(widget)
        column.addStretch(1)

    def _build_codec(self, column: QVBoxLayout) -> None:
        self.codec_label = QLabel()
        self.codec_label.setWordWrap(True)
        column.addWidget(self.codec_label)
        self.codec_button = QPushButton(self.t("setup.codec_download"))
        self.codec_button.clicked.connect(self.download_codec)
        column.addWidget(self.codec_button)
        column.addStretch(1)

    def _build_audio(self, column: QVBoxLayout) -> None:
        if self.audio_choices is None:
            try:
                self.audio_choices = self.audio.scan()
                self.input_key, self.output_key = initial_audio_keys(self.audio)
            except Exception as error:
                _log.warning("Audiogeräte nicht lesbar: %s", error)
                self.audio_choices = ([], [])
                self.show_message(self.t("sys.failed", error=error))
        hint = QLabel(self.t("setup.audio_hint"))
        hint.setWordWrap(True)
        column.addWidget(hint)
        self.mic_button = QPushButton()
        self.mic_button.clicked.connect(self.choose_microphone)
        self.speaker_button = QPushButton()
        self.speaker_button.clicked.connect(self.choose_speaker)
        column.addWidget(self.mic_button)
        column.addWidget(self.speaker_button)
        row = QHBoxLayout()
        self.tone_button = QPushButton(self.t("setup.tone"))
        self.tone_button.clicked.connect(self.play_tone)
        self.mic_test_button = QPushButton()
        self.mic_test_button.clicked.connect(self.toggle_mic_test)
        row.addWidget(self.tone_button)
        row.addWidget(self.mic_test_button)
        column.addLayout(row)
        self.mic_bar = QProgressBar()
        self.mic_bar.setRange(0, 100)
        self.mic_bar.setMinimumHeight(40)
        column.addWidget(self.mic_bar)
        column.addStretch(1)

    def _build_done(self, column: QVBoxLayout) -> None:
        text = QLabel(self.t("setup.done_text"))
        text.setWordWrap(True)
        column.addWidget(text)
        self.autostart_button = QPushButton()
        self.autostart_button.setCheckable(True)
        self.autostart_button.clicked.connect(self.toggle_autostart)
        self.autostart_button.setEnabled(self.autostart.supported)
        column.addWidget(self.autostart_button)
        column.addStretch(1)

    # ------------------------------------------------------------ Anzeige
    def show_message(self, text: str) -> None:
        self.message_label.setText(text)

    def refresh(self) -> None:
        name = STEPS[self.step]
        busy = self.job.running
        if name == "language":
            for code, button in self.language_buttons.items():
                button.setChecked(code == self.language)
        elif name == "station":
            empty = self.t("setup.empty")
            draft = self.draft
            self.callsign_button.setText(f"{self.t('setup.callsign')}: {draft.callsign or empty}")
            self.dmr_button.setText(f"{self.t('setup.dmr_id')}: {draft.dmr_id or empty}")
            self.password_button.setText(
                f"{self.t('setup.password')}: {masked(draft.password) or empty}")
            self.server_button.setText(f"{self.t('setup.server')}: {self._server_label()}")
            self.test_button.setText(("✓ " if draft.tested else "") + self.t("setup.test"))
            self.test_button.setEnabled(not busy)
        elif name == "codec":
            report = self._codec_report()
            text = report.message if report is not None else ""
            if busy and self.codec_progress:
                text = self.codec_progress[-1]
            self.codec_label.setText(text)
            self.codec_button.setVisible(report is None or not report.ready)
            self.codec_button.setEnabled(not busy)
        elif name == "audio":
            inputs, outputs = self.audio_choices or ([], [])
            none = self.t("audio.none")
            self.mic_button.setText(f"{self.t('audio.microphone')}: {self._label(inputs, self.input_key) or none}")
            self.speaker_button.setText(
                f"{self.t('audio.speaker')}: {self._label(outputs, self.output_key) or none}")
            self.mic_test_button.setText(self.t("audio.mic_stop" if self.meter.running else "audio.mic_test"))
            level = int(self.meter.level)
            self.mic_bar.setValue(level)
            self.mic_bar.setFormat(f"{self.t('audio.mic_level')} {level} %")
            self.tone_button.setEnabled(not busy and self.output_key is not None)
            self.mic_test_button.setEnabled(self.input_key is not None)
        elif name == "done":
            self.autostart_button.setChecked(self.autostart_wanted)
            key = "autostart.on" if self.autostart_wanted else "autostart.off"
            if not self.autostart.supported:
                key = "autostart.unsupported"
            self.autostart_button.setText(self.t(key))
        self.next_button.setEnabled(not busy)
        self.back_button.setEnabled(self.step > 0 and not busy)

    def _server_label(self) -> str:
        master = self.station.find_master(self.draft.host, int(self.draft.port))
        if master is not None:
            return master.label
        return f"{self.draft.host}:{self.draft.port}" if self.draft.host else self.t("setup.empty")

    @staticmethod
    def _label(choices, key) -> str:
        return next((c.label for c in choices if c.key == key), "")

    def _codec_report(self):
        try:
            return self.codec.status()
        except Exception as error:
            _log.warning("Codec-Status nicht lesbar: %s", error)
            return None

    # ------------------------------------------------------------ Aktionen
    def choose_language(self, code: str) -> None:
        self.settings.update(language=code)
        self.show_step(self.step)

    def edit_callsign(self) -> None:
        value = TextEntryDialog.ask(self, self.language, self.t("setup.callsign"),
                                    self.draft.callsign, uppercase=True, max_length=8)
        if value is not None:
            self.draft = self.draft.changed(callsign=value.upper())
        self.refresh()

    def edit_dmr_id(self) -> None:
        value = TextEntryDialog.ask(self, self.language, self.t("setup.dmr_id"),
                                    self.draft.dmr_id, digits_only=True, max_length=9)
        if value is not None:
            self.draft = self.draft.changed(dmr_id=value)
        self.refresh()

    def edit_password(self) -> None:
        value = TextEntryDialog.ask(self, self.language, self.t("setup.password"),
                                    self.draft.password, password=True)
        if value is not None:
            self.draft = self.draft.changed(password=value)
        self.refresh()

    def choose_server(self) -> None:
        masters = {f"{m.host}:{m.port}": m for m in self.station.known_masters()}
        current = f"{self.draft.host}:{self.draft.port}"
        dialog = ChoiceDialog(self, self.language, self.t("setup.server"),
                              [(key, m.label) for key, m in masters.items()], current)
        dialog.exec()
        if dialog.choice:
            master = masters[dialog.choice]
            self.draft = self.draft.changed(host=master.host, port=int(master.port))
        self.refresh()

    def test_station(self) -> None:
        try:
            config = self.station.build_config(**self.draft.values())
        except ValueError as error:
            self.show_message(str(error))
            return
        draft = self.draft
        if self.job.start("station", lambda: self.station.test_login(config)):
            self._tested_draft = draft
            self.show_message(self.t("setup.testing"))
        self.refresh()

    def download_codec(self) -> None:
        self.codec_progress = []
        if self.job.start("codec", lambda: self.codec.download_and_install(self.codec_progress.append)):
            self.show_message(self.t("setup.codec_running"))
        self.refresh()

    def _choose_device(self, what: str, choices, current) -> str | None:
        if not choices:
            self.show_message(f"{what}: {self.t('audio.none')}")
            return None
        hdmi = self.t("audio.hdmi")
        options = [(c.key, f"{c.label} {hdmi}" if "hdmi" in c.label.casefold() else c.label)
                   for c in choices]
        dialog = ChoiceDialog(self, self.language, self.t("audio.choose", what=what), options,
                              current or "")
        dialog.exec()
        return dialog.choice or None

    def choose_microphone(self) -> None:
        self.meter.stop()
        key = self._choose_device(self.t("audio.microphone"), self.audio_choices[0], self.input_key)
        if key:
            self.input_key = key
        self.refresh()

    def choose_speaker(self) -> None:
        key = self._choose_device(self.t("audio.speaker"), self.audio_choices[1], self.output_key)
        if key:
            self.output_key = key
        self.refresh()

    def play_tone(self) -> None:
        key = self.output_key
        if key is not None:
            self.job.start("tone", lambda: self.audio.play_test_tone(key))
        self.refresh()

    def toggle_mic_test(self) -> None:
        if self.meter.running:
            self.meter.stop()
        elif self.input_key is not None:
            try:
                self.meter.start(self.input_key)
            except ValueError as error:
                self.show_message(str(error))
        self.refresh()

    def toggle_autostart(self) -> None:
        self.autostart_wanted = not self.autostart_wanted and self.autostart.supported
        self.refresh()

    def poll(self) -> None:
        done = self.job.take_result()
        if done is not None:
            name, result, error = done
            if name == "station":
                if error:
                    self.show_message(self.t("setup.test_failed", error=error))
                else:
                    if getattr(self, "_tested_draft", None) == self.draft:
                        self.draft = replace(self.draft, tested=True)
                    self.show_message(str(result))
            elif name == "codec":
                self.show_message(self.t("sys.failed", error=error) if error else result.message)
            elif name == "tone" and error:
                self.show_message(self.t("sys.failed", error=error))
        mic = self.meter.job.take_result()
        if mic is not None:
            _name, _result, error = mic
            self.show_message(self.t("sys.failed", error=error) if error else
                              self.t("audio.mic_peak", peak=int(self.meter.peak)))
        if STEPS[self.step] in ("station", "codec", "audio") or done is not None:
            self.refresh()

    # ---------------------------------------------------------- Navigation
    def go_back(self) -> None:
        self.show_step(self.step - 1)

    def go_next(self) -> None:
        name = STEPS[self.step]
        if self.job.running:
            return
        if name == "station" and not self._save_station():
            return
        if name == "codec":
            report = self._codec_report()
            if (report is None or not report.ready) and not ConfirmDialog.ask(
                    self, self.language, self.t("setup.codec_skip")):
                return
        if name == "audio" and not self._save_audio():
            return
        if name == "done":
            self.finish()
            return
        self.show_step(self.step + 1)

    def _save_station(self) -> bool:
        try:
            values = self.draft.values()
        except ValueError as error:
            self.show_message(str(error))
            return False
        if not self.draft.tested and not ConfirmDialog.ask(self, self.language, self.t("setup.not_tested")):
            return False
        try:
            self.station.save_station(**values)
        except ValueError as error:
            self.show_message(str(error))
            return False
        return True

    def _save_audio(self) -> bool:
        self.meter.stop()
        if self.input_key is None or self.output_key is None:
            return ConfirmDialog.ask(self, self.language, self.t("setup.audio_missing"))
        try:
            self.audio.save(self.input_key, self.output_key)
        except ValueError as error:
            self.show_message(str(error))
            return False
        return True

    def finish(self) -> None:
        if self.autostart.supported:
            try:
                self.autostart.set_enabled(self.autostart_wanted)
            except (AutostartError, OSError) as error:
                self.show_message(self.t("sys.failed", error=error))
                return
        self.accept()

    def done(self, result: int) -> None:
        self.meter.stop()
        self._timer.stop()
        if self.settings.settings.setup_requested:
            self.settings.update(setup_requested=False)
        super().done(result)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.focusWidget() is self.next_button:
            self.go_next()
            return
        super().keyPressEvent(event)


def run_first_run_if_needed(root, settings: SettingsStore, *, fullscreen: bool,
                            services=None, autostart: Autostart | None = None) -> bool:
    """Vor dem Funkkern: Einrichtung zeigen, wenn nötig. True = Assistent lief."""
    from carendmr.digifunk.setup_flow import needs_first_run

    if services is None:
        from carendmr.bootstrap import build_first_run_services

        services = build_first_run_services(root)
    if not needs_first_run(services.station_settings, services.codec_setup, settings.settings):
        return False
    _log.info("Ersteinrichtung startet")
    wizard = FirstRunWizard(None, settings, services, autostart)
    if fullscreen:
        wizard.setWindowState(Qt.WindowState.WindowFullScreen)
    result = wizard.exec()
    _log.info("Ersteinrichtung beendet (%s)", "fertig" if result else "später")
    return True
