"""Qt-Hauptansicht von DigiFunk (1024×600, Touch und Tastatur).

Alle Eingaben werden in Aktionen (``actions.Action``) übersetzt; Funk-Aktionen
führt ``DigiFunkRadio`` aus, Menü und Eingaben macht das Fenster selbst. Das
Bedienfeld (GPIO) kommt im Tischaufbau dazu und nutzt dieselben Aktionen.
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.actions import HOTLIST_ACTIONS, Action
from carendmr.digifunk.contacts import ContactsState, ContactUpdater, format_updated
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.radio import VOLUME_MAX, Channel, DigiFunkRadio, RadioStatus, format_age
from carendmr.digifunk.settings import LANGUAGES, LastChannel, SettingsStore

from carendmr.version import get_version

_log = logging.getLogger("carendmr.digifunk")

REFRESH_MS = 200
CONTACTS_CHECK_MS = 60 * 60 * 1000   # stündlich prüfen, ob die Kontakte älter als 7 Tage sind
TOUCH_HEIGHT = 64          # ca. 10 mm auf dem 7-Zoll-Display
MAX_TALKGROUP_DIGITS = 8

STYLE = """
QWidget { background: #111418; color: #e8eaed; font-size: 20px; }
QPushButton { background: #2a2f36; border: 2px solid #3c434c; border-radius: 10px;
              min-height: %dpx; padding: 4px 12px; }
QPushButton:pressed, QPushButton:checked { background: #3d6db5; }
QPushButton:focus { border-color: #f0c040; }
QPushButton#ptt { background: #6b1f1f; font-size: 28px; font-weight: bold; min-width: 180px; }
QPushButton#ptt:pressed { background: #d03030; }
QLabel#channel { font-size: 30px; font-weight: bold; }
QLabel#call { font-size: 28px; padding: 10px; border-radius: 10px; background: #1b1f24; }
QLabel#call[active="rx"] { background: #1e6b35; }
QLabel#call[active="tx"] { background: #a02828; }
QLabel#message { color: #f0c040; }
QProgressBar { border: 1px solid #3c434c; border-radius: 6px; min-height: 26px; text-align: center; }
QProgressBar::chunk { background: #3d6db5; }
""" % TOUCH_HEIGHT

STATE_DOT = {"connected": "#2ecc71", "transmitting": "#e74c3c", "connecting": "#f0c040",
             "disconnecting": "#f0c040", "error": "#e74c3c"}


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


def format_count(count: int, language: str) -> str:
    text = f"{count:,}"
    return text.replace(",", ".") if language == "de" else text


def contacts_label(state: ContactsState, language: str) -> str:
    """Menüeintrag, z. B. „Kontakte aktualisieren (270.123 · 04.12.2026)“."""
    if state.running:
        detail = tr("contacts_running", language).rstrip(" …")
    elif state.loaded:
        detail = " · ".join(p for p in (format_count(state.count, language),
                                        format_updated(state.updated_at)) if p)
    else:
        detail = tr("contacts_none", language)
    return f"{tr('contacts_update', language)} ({detail})"


class MenuDialog(QDialog):
    """Erstes, kleines Menü; Einstellungsseiten folgen in späteren Schritten."""

    def __init__(self, parent: QWidget | None, language: str,
                 contacts: ContactsState | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("menu", language))
        self.choice = ""
        layout = QVBoxLayout(self)
        entries = [("language", self._language_label(language))]
        if contacts is not None:
            entries.append(("contacts", contacts_label(contacts, language)))
        for key, label in (*entries,
                           ("quit", tr("quit", language)),
                           ("close", tr("close", language))):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, k=key: self._choose(k))
            layout.addWidget(button)

    @staticmethod
    def _language_label(language: str) -> str:
        other = LANGUAGES[(LANGUAGES.index(language) + 1) % len(LANGUAGES)]
        return f"{tr('language', language)} → {tr('language', other)}"

    def _choose(self, key: str) -> None:
        self.choice = key
        self.accept()


class DigiFunkWindow(QMainWindow):
    def __init__(self, radio: DigiFunkRadio, settings: SettingsStore,
                 contacts: ContactUpdater | None = None) -> None:
        super().__init__()
        self.radio = radio
        self.settings = settings
        self.contacts = contacts
        self._ptt_keys_down = 0
        self._message_until = 0.0
        self.setWindowTitle("DigiFunk")
        self.setStyleSheet(STYLE)
        self.resize(1024, 600)
        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(REFRESH_MS)
        if contacts is not None:
            self._contacts_timer = QTimer(self)
            self._contacts_timer.timeout.connect(self.update_contacts_if_due)
            self._contacts_timer.start(CONTACTS_CHECK_MS)
            self.update_contacts_if_due()
        self.refresh()

    @property
    def language(self) -> str:
        return self.settings.settings.language

    # ------------------------------------------------------------- Aufbau
    def _build(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(10, 8, 10, 8)

        top = QHBoxLayout()
        self.state_label = QLabel()
        self.clock_label = QLabel()
        self.menu_button = QPushButton()
        self.menu_button.clicked.connect(lambda: self.trigger(Action.MENU))
        top.addWidget(self.state_label, 1)
        top.addWidget(self.clock_label)
        top.addWidget(self.menu_button)
        layout.addLayout(top)

        channel_row = QHBoxLayout()
        self.channel_label = QLabel()
        self.channel_label.setObjectName("channel")
        self.mode_label = QLabel()
        channel_row.addWidget(self.channel_label, 1)
        channel_row.addWidget(self.mode_label)
        layout.addLayout(channel_row)

        hot_row = QHBoxLayout()
        self.hot_buttons: list[QPushButton] = []
        for index, action in enumerate(HOTLIST_ACTIONS):
            button = QPushButton()
            button.clicked.connect(lambda _=False, a=action: self.trigger(a))
            self.hot_buttons.append(button)
            hot_row.addWidget(button)
        layout.addLayout(hot_row)

        self.call_label = QLabel()
        self.call_label.setObjectName("call")
        self.call_label.setMinimumHeight(90)
        layout.addWidget(self.call_label)

        self.recent_label = QLabel()
        self.recent_label.setWordWrap(True)
        self.recent_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.recent_label, 1)

        self.message_label = QLabel()
        self.message_label.setObjectName("message")
        layout.addWidget(self.message_label)

        bottom = QHBoxLayout()
        self.volume_down = QPushButton("−")
        self.volume_down.clicked.connect(lambda: self.trigger(Action.VOLUME_DOWN))
        self.volume_bar = QProgressBar()
        self.volume_bar.setRange(0, VOLUME_MAX)
        self.volume_up = QPushButton("+")
        self.volume_up.clicked.connect(lambda: self.trigger(Action.VOLUME_UP))
        self.mute_button = QPushButton()
        self.mute_button.setCheckable(True)
        self.mute_button.clicked.connect(lambda: self.trigger(Action.MUTE))
        self.ptt_button = QPushButton()
        self.ptt_button.setObjectName("ptt")
        self.ptt_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ptt_button.pressed.connect(self.ptt_down)
        self.ptt_button.released.connect(self.ptt_up)
        self.volume_bar.setMinimumWidth(300)
        for button in (self.volume_down, self.volume_up):
            button.setMinimumWidth(80)
        for widget in (self.volume_down, self.volume_bar, self.volume_up, self.mute_button):
            bottom.addWidget(widget)
        bottom.addStretch(1)
        bottom.addWidget(self.ptt_button)
        layout.addLayout(bottom)

        self.setCentralWidget(root)

    # ------------------------------------------------------------ Aktionen
    def trigger(self, action: Action) -> None:
        _log.info("Aktion: %s", action.value)
        if action is Action.PTT:
            return  # PTT nur über drücken/loslassen
        if action is Action.MENU:
            self.open_menu()
        elif action is Action.ENTER_TALKGROUP:
            self.enter_talkgroup()
        elif action is Action.NETWORK:
            if len(self.radio.networks) < 2:
                self.show_message(tr("network_only_dmr", self.language))
            else:
                self.radio.switch_network()
        elif action in (Action.WHO_WAS_THAT, Action.INFO, Action.RECORD):
            self.show_message(tr("not_available", self.language))
        elif action is Action.BACK:
            pass  # Hauptansicht ist die oberste Ebene
        else:
            self.radio.perform(action, volume_step=self.settings.settings.volume_step)
        self.refresh()

    def ptt_down(self) -> None:
        if not self.radio.ptt_pressed():
            self.show_message(tr("not_ready", self.language))
        self.refresh()

    def ptt_up(self) -> None:
        self.radio.ptt_released()
        self.refresh()

    def enter_talkgroup(self, first_digit: str = "") -> None:
        pad = NumberPad(self, self.language, first_digit)
        pad.setStyleSheet(STYLE)
        if pad.exec() == QDialog.DialogCode.Accepted and pad.talkgroup() is not None:
            self.radio.select_talkgroup(pad.talkgroup())

    def update_contacts_if_due(self) -> None:
        """Beim Start und stündlich: fehlende oder >7 Tage alte Kontakte laden."""
        if self.contacts is not None and self.contacts.start_if_due():
            self.show_message(tr("contacts_running", self.language), seconds=8.0)

    def update_contacts(self) -> None:
        if self.contacts is None:
            return
        key = "contacts_running" if self.contacts.start() else "contacts_busy"
        self.show_message(tr(key, self.language), seconds=8.0)

    def open_menu(self) -> None:
        state = self.contacts.state() if self.contacts is not None else None
        menu = MenuDialog(self, self.language, state)
        menu.setStyleSheet(STYLE)
        menu.exec()
        if menu.choice == "language":
            other = LANGUAGES[(LANGUAGES.index(self.language) + 1) % len(LANGUAGES)]
            self.settings.update(language=other)
        elif menu.choice == "contacts":
            self.update_contacts()
        elif menu.choice == "quit":
            self.close()
        self.refresh()

    def show_message(self, text: str, seconds: float = 4.0) -> None:
        import time

        self.message_label.setText(text)
        self._message_until = time.monotonic() + seconds

    # ------------------------------------------------------------ Tastatur
    KEY_ACTIONS = {
        Qt.Key.Key_Up: Action.PREVIOUS_FAVORITE,
        Qt.Key.Key_Down: Action.NEXT_FAVORITE,
        Qt.Key.Key_F1: Action.HOTLIST_1,
        Qt.Key.Key_F2: Action.HOTLIST_2,
        Qt.Key.Key_F3: Action.HOTLIST_3,
        Qt.Key.Key_F4: Action.HOTLIST_4,
        Qt.Key.Key_Plus: Action.VOLUME_UP,
        Qt.Key.Key_Minus: Action.VOLUME_DOWN,
        Qt.Key.Key_N: Action.NETWORK,
        Qt.Key.Key_M: Action.MENU,
        Qt.Key.Key_Escape: Action.BACK,
    }

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Q and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.close()  # Strg+Q beendet (0.2.1.216)
            return
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self.ptt_down()
            return
        if event.isAutoRepeat() and event.key() not in (Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            return
        action = self.KEY_ACTIONS.get(Qt.Key(event.key()))
        if action is not None:
            self.trigger(action)
            return
        if event.text().isdigit():
            self.enter_talkgroup(event.text())
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.ptt_up()
            return
        super().keyReleaseEvent(event)

    # ------------------------------------------------------------- Anzeige
    def refresh(self) -> None:
        import time

        status = self.radio.status()
        lang = self.language
        self.render(status, lang)
        finished = self.contacts.take_finished() if self.contacts is not None else None
        if finished is not None:
            if finished.error:
                self.show_message(tr("contacts_failed", lang, error=finished.error), seconds=10.0)
            else:
                self.show_message(tr("contacts_done", lang, count=format_count(finished.count, lang)),
                                  seconds=8.0)
        if self._message_until and time.monotonic() > self._message_until:
            self.message_label.clear()
            self._message_until = 0.0

    def render(self, status: RadioStatus, lang: str) -> None:
        dot = STATE_DOT.get(status.state, "#888888")
        state_text = tr(f"state.{status.state}", lang) if status.state in (
            "disconnected", "connecting", "connected", "transmitting", "error") else status.state
        self.state_label.setText(
            f"<span style='color:{dot}'>●</span> {status.network.upper()} · {state_text}")
        self.clock_label.setText(datetime.now().strftime("%H:%M"))
        self.menu_button.setText(tr("menu", lang))

        channel = status.channel
        if channel is None:
            self.channel_label.setText("–")
            self.mode_label.setText("")
        else:
            self.channel_label.setText(f"TG {channel.talkgroup}  {status.channel_name}".rstrip())
            self.mode_label.setText(f"TS{channel.timeslot} · {tr(channel.call_type, lang)}")

        for index, (button, slot) in enumerate(zip(self.hot_buttons, self.radio.hotlist()), start=1):
            text = f"{index}: {slot.label()}" if slot else f"{index}: {tr('free_slot', lang)}"
            button.setText(text)
            button.setEnabled(slot is not None)

        if status.transmitting:
            self.call_label.setProperty("active", "tx")
            self.call_label.setText(f"▲ {tr('state.transmitting', lang)}")
        elif status.current is not None:
            heard = status.current
            details = " · ".join(part for part in (heard.name, heard.city, heard.country) if part)
            self.call_label.setProperty("active", "rx")
            self.call_label.setText(f"▶ {heard.callsign}  {details}   {int(heard.seconds) // 60}:"
                                    f"{int(heard.seconds) % 60:02d}")
        else:
            self.call_label.setProperty("active", "")
            self.call_label.setText("")
        self.call_label.style().unpolish(self.call_label)
        self.call_label.style().polish(self.call_label)

        if status.recent:
            lines = "\n".join(
                "   " + " ".join(part for part in (h.callsign, h.name, h.city) if part)
                + f" – {format_age(h.seconds, lang)}"
                for h in status.recent)
            self.recent_label.setText(f"{tr('last_heard', lang)}:\n{lines}")
        else:
            self.recent_label.setText(f"{tr('last_heard', lang)}: {tr('nobody_heard', lang)}")

        self.volume_bar.setValue(max(0, min(VOLUME_MAX, status.volume)))
        self.volume_bar.setFormat(f"{tr('volume', lang)} {status.volume} %")
        self.mute_button.setText(tr("mute", lang))
        self.mute_button.setChecked(status.muted)
        self.ptt_button.setText(tr("ptt", lang))

    def closeEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        self.radio.close()
        super().closeEvent(event)


def remember_channel(settings: SettingsStore):
    def save(network: str, channel: Channel) -> None:
        settings.update(last_channel=LastChannel(network, channel.talkgroup, channel.timeslot,
                                                 channel.call_type))
    return save


def run_digifunk(project_root: Path, *, windowed: bool = False) -> int:
    """Startet DigiFunk (``python main.py --digifunk``)."""
    from PySide6.QtWidgets import QApplication

    from carendmr.box.favorites import BoxFavoritesService
    from carendmr.digifunk.radio import DmrBackend
    from carendmr.digifunk.logs import configure_digifunk_logging

    root = Path(project_root)
    log_path = configure_digifunk_logging(root / "logs")
    _log.info("DigiFunk %s startet (Datenordner %s)", get_version(), root)
    print(f"DigiFunk startet – Protokoll: {log_path}. Beenden: Strg+C oder Strg+Q.", flush=True)
    note = attach_to_local_desktop()
    if note:
        _log.info("%s", note)
        print(note, flush=True)
    app = QApplication.instance() or QApplication([])
    install_quit_on_signals(app)
    warning = headless_warning(app.platformName())
    if warning:
        _log.warning("%s", warning)
        print(warning, flush=True)
    settings = SettingsStore(root)
    radio = DigiFunkRadio({"dmr": DmrBackend(root)}, favorites=BoxFavoritesService(root),
                          on_channel_changed=remember_channel(settings))
    window = DigiFunkWindow(radio, settings, ContactUpdater(root))
    last = settings.settings.last_channel
    if last.talkgroup > 0:
        radio.select(Channel(last.talkgroup, "", last.timeslot, last.call_type))
    else:
        first = next((slot for slot in radio.hotlist() if slot is not None), None)
        if first is not None:
            radio.select(first)
    if settings.settings.fullscreen and not windowed:
        window.showFullScreen()
    else:
        window.show()
    log_display(app, window)
    try:
        return app.exec()
    finally:
        _log.info("DigiFunk beendet")


HEADLESS_PLATFORMS = ("offscreen", "minimal", "vnc")


def find_wayland_socket(runtime_dir: Path) -> str:
    """Name der Wayland-Verbindung des Pi-Desktops (z. B. „wayland-0“) oder ""."""
    try:
        sockets = sorted(p.name for p in Path(runtime_dir).glob("wayland-*")
                         if not p.name.endswith(".lock"))
    except OSError:
        return ""
    return sockets[0] if sockets else ""


def attach_to_local_desktop(environ=None, uid: int | None = None) -> str:
    """Per SSH gestartet: Fenster trotzdem auf dem Pi-Display öffnen (0.2.1.217).

    Ohne ``WAYLAND_DISPLAY``/``DISPLAY`` (typisch bei SSH) wird die laufende
    Desktop-Sitzung desselben Benutzers gesucht. Gibt einen Hinweistext zurück,
    wenn umgestellt wurde, sonst "".
    """
    import os

    env = os.environ if environ is None else environ
    if env.get("WAYLAND_DISPLAY") or env.get("DISPLAY"):
        return ""
    if env.get("QT_QPA_PLATFORM", "offscreen") not in ("", "offscreen"):
        return ""  # bewusst gewählte Plattform (z. B. eglfs) nicht überschreiben
    if uid is None:
        uid = os.getuid() if hasattr(os, "getuid") else -1
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    socket = find_wayland_socket(Path(runtime))
    if not socket:
        return ""
    env["XDG_RUNTIME_DIR"] = runtime
    env["WAYLAND_DISPLAY"] = socket
    env["QT_QPA_PLATFORM"] = "wayland"
    return f"Kein Bildschirm in dieser Sitzung (SSH?) – öffne DigiFunk auf dem Pi-Display ({socket})."


def headless_warning(platform: str) -> str:
    if platform not in HEADLESS_PLATFORMS:
        return ""
    return ("Achtung: Kein Bildschirm erreichbar (Qt-Plattform „%s“) – DigiFunk läuft "
            "unsichtbar. Am Pi-Desktop anmelden oder im Terminal auf dem Pi starten." % platform)


def install_quit_on_signals(app) -> None:
    """Strg+C (SIGINT) und SIGTERM beenden Qt sauber (0.2.1.216).

    Qt läuft in C++; Python sieht Signale nur, wenn es regelmäßig drankommt –
    dafür sorgt ein leerer Zeitgeber.
    """
    import signal

    def quit_app(*_args) -> None:
        _log.info("Beenden per Signal")
        app.quit()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, quit_app)
        except (ValueError, OSError):  # nicht im Hauptfaden
            pass
    timer = QTimer(app)
    timer.timeout.connect(lambda: None)
    timer.start(250)
    app._digifunk_signal_timer = timer  # am Leben halten


def log_display(app, window) -> None:
    """Bildschirm-Angaben ins Protokoll – hilft, wenn nichts zu sehen ist."""
    try:
        from PySide6.QtGui import QGuiApplication

        import os

        _log.info("Qt-Plattform %s, WAYLAND_DISPLAY=%s, DISPLAY=%s",
                  QGuiApplication.platformName(), os.environ.get("WAYLAND_DISPLAY", ""),
                  os.environ.get("DISPLAY", ""))
        for screen in QGuiApplication.screens():
            _log.info("Bildschirm %s: %s", screen.name(), screen.geometry())
        _log.info("Fenster: sichtbar=%s, Vollbild=%s, Lage=%s",
                  window.isVisible(), window.isFullScreen(), window.geometry())
    except Exception as error:
        _log.warning("Bildschirm-Angaben nicht lesbar: %s", error)
