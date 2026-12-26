"""Qt-Hauptansicht von DigiFunk (1024×600, Touch und Tastatur).

Alle Eingaben werden in Aktionen (``actions.Action``) übersetzt; Funk-Aktionen
führt ``DigiFunkRadio`` aus, Menü und Eingaben macht das Fenster selbst. Das
Bedienfeld (GPIO, ``panel``) nutzt dieselben Aktionen (0.2.1.225).
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QFrame,
    QScrollArea,
    QScroller,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from carendmr.digifunk.actions import HOTLIST_ACTIONS, Action
from carendmr.digifunk.actions import PAGE_ACTIONS
from carendmr.digifunk.bindings import CASE_BUTTONS, KeyBindings
from carendmr.digifunk.contacts import ContactsState, ContactUpdater, format_updated
from carendmr.digifunk.dialogs import ConfirmDialog, FocusDialog, LevelSlider, NumberPad
from carendmr.digifunk.i18n import tr
from carendmr.digifunk.look import apply_look, ui_icon
from carendmr.digifunk.panel import Panel, PanelEvent
from carendmr.digifunk.radio import VOLUME_MAX, Channel, DigiFunkRadio, RadioStatus, format_age
from carendmr.digifunk.settings import LastChannel, SettingsStore
from carendmr.digifunk.tx_warning import format_tx_time
from carendmr.digifunk.style import MAX_TALKGROUP_DIGITS, SCREEN_HEIGHT, SCREEN_WIDTH, STYLE, TOUCH_HEIGHT  # noqa: F401

from carendmr.version import get_version

_log = logging.getLogger("carendmr.digifunk")

REFRESH_MS = 200
MAIN_TAB_WIDTH = 44         # Reiter links am unteren Block der Hauptansicht (0.2.1.278)
REC_BUTTON_SIZE = 40        # Aufnahme-Knopf in der Statusleiste (0.2.1.275)
REC_BLINK_SECONDS = 0.6
RECENT_ROWS = 3             # „Zuletzt gehört“ in der Hauptansicht (Wunsch 06.12.: passt in 600 px)
HISTORY_ROWS = 30           # Verlauf: so viele Zeilen per Wischen erreichbar (Wunsch 09.12., 0.2.1.308)
ROUNDS_CHECK_SECONDS = 15.0  # Funkrunden: so oft auf fällige Erinnerung/Start prüfen
NIGHT_CHECK_SECONDS = 20.0   # Nachtbetrieb: so oft auf Beginn/Ende prüfen
PANEL_MS = 40               # Bedienfeld abholen und LEDs blinken lassen
BROWSE_SECONDS = 5.0        # Drehregler: markierter Favorit wartet so lange auf Drücken
COMMAND_MESSAGE_SECONDS = 6.0  # „Ich höre …“ so lange zeigen (Befehl dauert höchstens 5 s)
CONTACTS_CHECK_MS = 60 * 60 * 1000   # stündlich prüfen, ob die Kontakte älter als 7 Tage sind
STATE_DOT = {"connected": "#2ecc71", "transmitting": "#e74c3c", "connecting": "#f0c040",
             "disconnecting": "#f0c040", "error": "#e74c3c"}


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


def tg_names_label(state, language: str) -> str:
    """Knopf unter Einrichtung, z. B. „TG-Liste aktualisieren (1.832 · 07.12.2026)“ (0.2.1.279)."""
    from datetime import datetime

    if state.running:
        detail = tr("tgnames_running", language).rstrip(" …")
    elif state.loaded:
        stamp = datetime.fromtimestamp(state.updated_at).strftime("%d.%m.%Y")
        detail = f"{format_count(state.count, language)} · {stamp}"
    elif state.count:
        detail = f"{format_count(state.count, language)} · {tr('tgnames_builtin', language)}"
    else:
        detail = tr("contacts_none", language)
    return f"{tr('tgnames_update', language)} ({detail})"


WIFI_TICK_MS = 1000             # WLAN-Zustand: Ergebnis abholen (0.2.1.336)
WIFI_REFRESH_SECONDS = 10.0    # … und so oft nmcli fragen
MDNS_START_SECONDS = 20.0      # Name im Heimnetz (avahi) prüfen: nach dem Start …
MDNS_AFTER_SWITCH_SECONDS = 8.0  # … nach einem WLAN-Wechsel …
MDNS_EVERY_SECONDS = 600.0     # … und sonst alle 10 Minuten (0.2.1.340)
WIFI_START_WAIT_MS = 45000     # nach dem Start so lange auf ein bekanntes WLAN warten (wie die Box)
STATE_MAX_WIDTH = 440          # Statusleiste: Zustandstext höchstens so breit (0.2.1.282)
LINK_MAX_WIDTH = 230           # Verbindungsampel


# Menü in zwei Ebenen wie beim Handy (Wunsch 07.12.2026, 0.2.1.277), je 4×2 Kacheln:
# Hauptmenü; „Einstellungen“ öffnet die zweite Kachelseite, darunter Listen nach Themen.
MENU_TILES = ("favorites", "logbook", "rounds", "friends", "watch", "recordings", "activity", "settings")
SETTINGS_TILES = ("sound", "assist", "display", "updates", "setup", "operation", "keys", "system")
MENU_PAGES = tuple(k for k in MENU_TILES if k != "settings") + SETTINGS_TILES
TILE_COLUMNS = 4
TILE_ICON_PX = 88
ICON_DIR = Path(__file__).resolve().parent / "icons"
BROWSE_MENU = "menu"        # Eintrag „Menü“ in der Drehliste der Hauptansicht


def _browse_key(entry) -> tuple | str:
    if entry is BROWSE_MENU:
        return BROWSE_MENU
    return (entry.talkgroup, entry.timeslot, entry.call_type)


def tile_icon(key: str, icon_dir: Path | None = None) -> QIcon:
    """Symbol einer Kachel: ``icons/<key>.png`` (eigenes Bild) vor ``icons/<key>.svg``.

    Fehlt beides oder kann Qt es nicht lesen, bleibt die Kachel nur mit Text.
    """
    folder = Path(icon_dir) if icon_dir is not None else ICON_DIR
    for suffix in (".png", ".svg"):
        path = folder / f"{key}{suffix}"
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return QIcon()


def channel_prefix(network: str, number: int) -> str:
    """„TG 262“ bei DMR, „YSF 26200“ bei YSF (Reflektornummer fünfstellig, 0.2.1.290)."""
    return f"YSF {int(number):05d}" if network == "ysf" else f"TG {number}"


def menu_status_text(status: RadioStatus | None, language: str) -> str:
    """Kopfzeile des Menüs, z. B. „● verbunden · TG 262 · VOL 80“."""
    if status is None:
        return ""
    parts = [f"● {tr(f'state.{status.state}', language)}"]
    if status.channel is not None:
        parts.append(channel_prefix(status.network, status.channel.talkgroup))
    parts.append(tr("mute", language) if status.muted else f"VOL {status.volume}")
    return " · ".join(parts)


class TabButton(QToolButton):
    """Reiter-Knopf; Doppeltippen ruft ``on_double`` (Uhr → Verlauf im Vollbild, 0.2.1.308).

    Einfaches Tippen wählt den Reiter sofort wie bisher – das zweite Tippen des
    Doppeltippens wählt denselben Reiter noch einmal und ändert daher nichts.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.on_double: Callable[[], None] | None = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        super().mouseDoubleClickEvent(event)
        if self.on_double is not None:
            self.on_double()


class MenuTile(QToolButton):
    """Große Kachel mit Symbol und Text darunter; meldet den Fokus (Hinweiszeile)."""

    def __init__(self, key: str, text: str, detail: str, on_focus: Callable[[str], None]) -> None:
        super().__init__()
        self.key = key
        self.detail = detail
        self._on_focus = on_focus
        self.setObjectName("tile")
        self.setProperty("tile", key)
        self.setText(text)
        self.setAccessibleName(detail or text)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIcon(tile_icon(key))
        self.setIconSize(QSize(TILE_ICON_PX, TILE_ICON_PX))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        self._on_focus(self.detail or self.text())

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()                    # Enter wählt wie Drücken des Drehreglers
            return
        super().keyPressEvent(event)


class MenuDialog(FocusDialog):
    """Menü als Kacheln (Wunsch 06.12.2026, Vorbild Marinefunkgerät), seit 0.2.1.277 zwei Ebenen.

    Kopfzeile „MENÜ“ (bzw. „EINSTELLUNGEN“) mit Status, 4×2 Kacheln, die Auswahl
    leuchtet. Drehen bzw. Pfeiltasten wandern durch die Kacheln, Drücken/Enter öffnet.
    Unten die ausführliche Beschreibung der markierten Kachel und „Zurück“ – kein
    „Programm beenden“ mehr (steht unter Einstellungen → System; R1 + R6 lang).
    """

    def __init__(self, parent: QWidget | None, language: str,
                 contacts: ContactsState | None = None, focus: str = "",
                 status: RadioStatus | None = None, tiles: tuple[str, ...] = MENU_TILES,
                 title_key: str = "menu") -> None:
        super().__init__(parent)
        self.language = language
        self.tiles = tuple(tiles)
        self.setWindowTitle(tr(title_key, language))
        self.setStyleSheet(STYLE)
        self.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.choice = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        head = QHBoxLayout()
        title = QLabel(tr(title_key, language).upper())
        title.setObjectName("menutitle")
        self.status_label = QLabel(menu_status_text(status, language))
        self.status_label.setObjectName("menustatus")
        if status is not None:
            self.status_label.setStyleSheet(f"color: {STATE_DOT.get(status.state, '#aab0b8')};")
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.status_label)
        layout.addLayout(head)
        grid = QGridLayout()
        grid.setSpacing(14)
        self.buttons: dict[str, QAbstractButton] = {}
        for index, key in enumerate(self.tiles):
            tile = MenuTile(key, tr(f"tile.{key}", language), tr(f"tile_detail.{key}", language),
                            self._show_detail)
            tile.clicked.connect(lambda _=False, k=key: self._choose(k))
            grid.addWidget(tile, index // TILE_COLUMNS, index % TILE_COLUMNS)
            self.buttons[key] = tile
        layout.addLayout(grid, 1)
        self.detail_label = QLabel()
        self.detail_label.setObjectName("hint")
        layout.addWidget(self.detail_label)
        row = QHBoxLayout()
        back = QPushButton(tr("back", language))          # wie auf allen Seiten (Wunsch 07.12.)
        back.clicked.connect(lambda: self._choose("close"))
        row.addWidget(back, 1)
        self.buttons["close"] = back
        layout.addLayout(row)
        start = self.buttons.get(focus)
        if start is None or not start.isEnabled():
            start = self.buttons[self.tiles[0]]
        start.setFocus()
        self._show_detail(getattr(start, "detail", ""))

    def _show_detail(self, text: str) -> None:
        self.detail_label.setText(text)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        """Links/rechts wandern wie Drehen; hoch/runter springt eine Kachelzeile."""
        key = event.key()
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.focusNextPrevChild(key == Qt.Key.Key_Right)
            return
        focus = self.focusWidget()
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down) and isinstance(focus, MenuTile) \
                and event.spontaneous():
            index = self.tiles.index(focus.key) + (TILE_COLUMNS if key == Qt.Key.Key_Down else -TILE_COLUMNS)
            if 0 <= index < len(self.tiles) and self.buttons[self.tiles[index]].isEnabled():
                self.buttons[self.tiles[index]].setFocus()
                return
        super().keyPressEvent(event)

    def _choose(self, key: str) -> None:
        self.choice = key
        self.accept()


PRIVATE_ASK_SECONDS = 30.0     # Ruf-Hinweis: so lange steht die Frage, dann gilt Nein (0.2.1.443)
GO_BUTTON_HEIGHT = 40          # Knopf „Hinwechseln“ (0.2.1.273)


def restart_process() -> None:
    """DigiFunk mit denselben Startangaben neu starten (nach einem Update)."""
    import os
    import sys

    os.execv(sys.executable, [sys.executable, *sys.argv])



_DOT_PREFIX = re.compile(r"^<span style='color:([^']+)'>●</span>\s*(.*)$", re.S)
_TAG = re.compile(r"<[^>]+>")


class ElideLabel(QLabel):
    """Einzeiliger Text, der mit „…“ gekürzt wird statt das Fenster zu verbreitern (0.2.1.342).

    Ohne Platzmangel so breit wie der Text (Statusleiste: Ampel steht direkt dahinter), sonst bis
    ``min_width`` schmaler – der Text endet dann auf „…“.

    0.2.1.381 (Pi-Foto 16.12.2026): Statusleiste und Ampel tragen einen farbigen Punkt
    (``<span style='color:…'>●</span> Text``). Gemessen und gekürzt wird nur der **sichtbare** Text;
    der Punkt wird in seiner Farbe davor gezeichnet. Vorher wurde der Rohtext samt Formatbefehl
    gemessen, galt als zu breit und erschien gekürzt als „<span style='color:#2e…“.
    """

    def __init__(self, min_width: int = 40) -> None:
        super().__init__()
        self._min_width = min_width
        self.setMinimumWidth(min_width)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        hint = super().minimumSizeHint()
        return QSize(min(hint.width(), self._min_width), hint.height())

    def parts(self) -> tuple[str, str]:
        """(Farbe des Punkts oder „“, sichtbarer Text ohne Formatbefehle)."""
        import html

        text = self.text()
        match = _DOT_PREFIX.match(text)
        if match:
            return match.group(1), html.unescape(_TAG.sub("", match.group(2)))
        if "<" in text and ">" in text:
            return "", html.unescape(_TAG.sub("", text))
        return "", text

    def visible_text(self) -> str:
        color, rest = self.parts()
        return f"● {rest}" if color else rest

    def elided_text(self) -> str:
        return self.fontMetrics().elidedText(self.visible_text(), Qt.TextElideMode.ElideRight,
                                             max(0, self.contentsRect().width()))

    def paintEvent(self, event) -> None:  # noqa: N802
        metrics = self.fontMetrics()
        rect = self.contentsRect()
        if metrics.horizontalAdvance(self.visible_text()) <= rect.width():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        color, rest = self.parts()
        flags = int(self.alignment())
        if color:                                  # farbiger Punkt, dann der gekürzte Text
            dot = "● "
            painter.setPen(QColor(color))
            painter.drawText(rect, flags, dot)
            rect = rect.adjusted(metrics.horizontalAdvance(dot), 0, 0, 0)
        text = metrics.elidedText(rest, Qt.TextElideMode.ElideRight, max(0, rect.width()))
        self.style().drawItemText(painter, rect, flags, self.palette(), self.isEnabled(), text,
                                  self.foregroundRole())


class DigiFunkWindow(QMainWindow):
    def __init__(self, radio: DigiFunkRadio, settings: SettingsStore,
                 contacts: ContactUpdater | None = None, *,
                 bindings: KeyBindings | None = None, system=None,
                 log_path: Path | None = None,
                 restart: Callable[[], None] | None = None, autostart=None,
                 panel: Panel | None = None) -> None:
        super().__init__()
        self.radio = radio
        self.settings = settings
        self.contacts = contacts
        self.bindings = bindings
        self.system = system
        self.log_path = log_path
        self._restart = restart or restart_process
        self.autostart = autostart
        self._restart_requested = False
        self._closed = False
        self._desktop_asking = False            # Rückfrage „zum Desktop“ offen
        self._go_home = False                   # Drehregler lang: zurück in die Hauptansicht
        self._ptt_keys_down = 0
        self._message_until = 0.0
        self.panel = panel
        self._last_status: RadioStatus | None = None
        self._browse: Channel | str | None = None   # mit dem Drehregler markiert (Favorit oder Menü)
        self._browse_until = 0.0
        from carendmr.digifunk.tx_warning import TxWarning

        self._tx_remaining: float | None = None
        self.tx_warning = TxWarning(self.radio.tx_limit_seconds,
                                    lambda: self.settings.settings.tx_warning_seconds,
                                    tone=self.play_tx_warning)     # Vorwarnung (0.2.1.243)
        from carendmr.digifunk.rounds import RoundScheduler, RoundsStore

        self.rounds = RoundScheduler(RoundsStore(self.settings.path.parent.parent))   # 0.2.1.247
        self._rounds_checked = 0.0
        from carendmr.digifunk.round_log import RoundLog

        self.round_log = RoundLog(self.settings.path.parent.parent)                   # 0.2.1.377
        self._round_log_callsign = ""
        self.round_view = None                 # Rundenansicht (0.2.1.378)
        self._held_reported = 0                # Ruhe in der Runde: schon genannte Meldungen (0.2.1.380)
        self._round_view_dismissed = False     # „Normale Ansicht“: bis zum nächsten Wechsel auf die TG
        self._round_view_due = False
        from carendmr.digifunk.connection import ConnectionWatch

        # Verbindungsüberwachung: Abriss melden und selbst neu verbinden (0.2.1.250)
        from carendmr.digifunk.server_switch import ServerSwitch

        # Automatischer Serverwechsel (0.2.1.262), nur wenn eingeschaltet
        self.server_switch = ServerSwitch(self.settings.path.parent.parent, lambda: self.settings.settings,
                                          self.settings.update)
        self.connection = ConnectionWatch(self.radio, language=lambda: self.language,
                                          switcher=self.server_switch)
        self._connection_checked = 0.0
        self._alternate_host: str | None = None     # Ausweichserver für die Statuszeile
        from carendmr.digifunk.link_quality import LinkQuality

        self.link = LinkQuality(self.radio.link_client, statistics=self.radio.receive_statistics)
        self.link_report = None
        from carendmr.digifunk.night import NightMode

        # Nachtbetrieb (0.2.1.259); Lautstärke direkt am Netz – hebt STUMM nicht auf
        self.night = NightMode(lambda: self.settings.settings, self.settings.update,
                               lambda: self.radio.backend.volume(),
                               lambda value: self.radio.backend.set_volume(value))
        self._night_checked = 0.0
        from carendmr.digifunk.callwatch import CallWatch, Watchlist
        from carendmr.digifunk.lastheard import FeedHub

        # Ein Last-Heard-Feed für Beobachten, Scanner und Wasserfall (0.2.1.265)
        self.feed_hub = FeedHub()
        self._feed_down_reported = False       # Ausfall des Feeds schon gemeldet (0.2.1.382)
        from carendmr.digifunk.scanner import ActivityBoard, Scanner

        # Aktivität auf den Favoriten und Scanner (0.2.1.265)
        self.board = ActivityBoard()
        self.feed_hub.add_listener(self.board.on_activity)
        self.scanner = Scanner(self.board, self.radio)
        self._board_checked = 0.0
        self.sync_activity_feed()
        self.feed_hub.need("spectrum", self.settings.settings.main_tab == "spectrum")   # 0.2.1.278
        from carendmr.digifunk.bluetooth import BluetoothManager, HeadsetPtt

        # Bluetooth-Headset (0.2.1.268): Taste schaltet Senden um
        self.bluetooth = BluetoothManager()
        self.headset_ptt = HeadsetPtt(lambda: self.settings.settings.headset_ptt,
                                      lambda: bool(getattr(self._last_status, "transmitting", False)),
                                      self.ptt_down, self.ptt_up)
        from carendmr.digifunk.menu_services import BackgroundJob
        from carendmr.digifunk.wifi_profiles import WifiProfiles, WifiState

        # WLAN-Profile (0.2.1.336): Zustand im Hintergrund, nie nmcli im Anzeigetakt
        self.wifi = WifiProfiles()
        self._wifi_state = WifiState()
        self._wifi_job = BackgroundJob()
        self._wifi_checked = 0.0
        from carendmr.digifunk.mdns import MdnsGuard

        # Name im Heimnetz (0.2.1.340): nach WLAN-Wechsel „digifunk-2.local“ → avahi neu starten
        self.mdns = MdnsGuard()
        self._mdns_job = BackgroundJob()
        self._mdns_due = time.monotonic() + MDNS_START_SECONDS
        self._mdns_ssid: str | None = None
        self._mdns_warned = False
        self._studio_feed_on = False          # Aktivität im Studio braucht den Feed (0.2.1.341)
        self._studio_feed_until = 0.0
        from carendmr.digifunk.tx_noise import TxNoiseFilter

        # Rauschunterdrückung beim Senden (0.2.1.267): nur am Mikrofon des eigenen Backends
        self.tx_noise = TxNoiseFilter(lambda: self.settings.settings.tx_noise)
        service_getter = getattr(self.radio.backend, "audio_send_service", None)
        try:
            service = service_getter() if callable(service_getter) else None
            if service is not None:
                self.tx_noise.install(service)
        except Exception as error:
            _log.warning("Rauschunterdrückung nicht eingehängt: %s", error)
        # Rufzeichen beobachten (0.2.1.263): Feed nur, wenn die Liste Einträge hat
        self.callwatch = CallWatch(Watchlist(self.settings.path.parent.parent),
                                   enabled=lambda: self.settings.settings.watch_enabled, hub=self.feed_hub,
                                   listening=self.listening_talkgroup)
        try:
            self.callwatch.sync()
        except Exception as error:
            _log.warning("Beobachten nicht gestartet: %s", error)
        from carendmr.digifunk.friends import FRIEND_REPEAT_SECONDS, FriendList

        # Funkfreunde (0.2.1.276): gleiche Technik, eigene Liste, Meldung je Freund alle 30 Min.
        self.friendwatch = CallWatch(FriendList(self.settings.path.parent.parent), hub=self.feed_hub,
                                     need="friends", repeat_seconds=FRIEND_REPEAT_SECONDS,
                                     per_talkgroup=False, listening=self.listening_talkgroup)
        try:
            self.friendwatch.sync()
        except Exception as error:
            _log.warning("Funkfreunde nicht gestartet: %s", error)
        self.setup_web()                        # Web-Verwaltung (0.2.1.269), Vorgabe aus
        self.clip_player = None                 # „Nochmal hören“ (0.2.1.261)
        clips = self.radio.clips()
        if clips is not None:
            clips.configure(enabled=lambda: self.settings.settings.clips_enabled,
                            retention_days=lambda: self.settings.settings.clips_days)
            try:
                clips.prune()                   # Löschfrist auch nach längerer Pause
            except Exception as error:
                _log.warning("Mitschnitte nicht aufgeräumt: %s", error)
        self.voice = None                       # Sprachassistent (attach_voice, 0.2.1.235)
        self.speech = None
        self._announced_channel = None          # TG-Wechsel ansagen (0.2.1.274)
        from carendmr.digifunk import rx_output

        rx_output.set_tone(self.settings.settings.rx_bass_db, self.settings.settings.rx_treble_db)
        self.setWindowTitle("DigiFunk")
        self.setStyleSheet(STYLE)
        self.resize(SCREEN_WIDTH, SCREEN_HEIGHT)
        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(REFRESH_MS)
        self._panel_timer: QTimer | None = None
        if panel is not None:
            panel.on_mic_relay = self.apply_mic_source     # RJ45-Pegel (0.2.1.335)
            self._panel_timer = QTimer(self)
            self._panel_timer.timeout.connect(self.panel_tick)
            self._panel_timer.start(PANEL_MS)
        self._wifi_timer: QTimer | None = None
        if self.wifi.available():
            self._wifi_timer = QTimer(self)
            self._wifi_timer.timeout.connect(self.wifi_tick)
            self._wifi_timer.start(WIFI_TICK_MS)
            self.wifi_tick()
            QTimer.singleShot(WIFI_START_WAIT_MS, self.check_wifi_at_start)
        self._tg_names_manual = False
        if self.tg_names is not None:
            try:
                self.tg_names.start_if_due()      # BM-TG-Liste im Hintergrund (0.2.1.279)
            except Exception as error:
                _log.warning("TG-Liste: %s", error)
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

        top_bar = QFrame()                       # Statusleiste wie die Kopfzeile der Seiten
        top_bar.setObjectName("topbar")
        top = QHBoxLayout(top_bar)
        top.setContentsMargins(12, 4, 4, 4)
        # 0.2.1.342 (Pi 13.12.): beide Texte kürzen sich mit „…“ – zusammen mit Knöpfen, Uhr und Menü
        # wurde die Leiste sonst bis ~1130 px breit und schob die Hauptansicht rechts aus dem Bild.
        self.state_label = ElideLabel(120)
        self.link_label = ElideLabel(60)         # Verbindungsampel (0.2.1.260)
        self.link_label.setObjectName("link")
        self.clock_label = QLabel()
        self.menu_button = QPushButton()
        self.menu_button.setProperty("role", "menu")
        self.menu_button.setMinimumWidth(150)
        self.menu_button.clicked.connect(lambda: self.trigger(Action.MENU))
        # 0.2.1.272: Wechselnde Texte dürfen das Fenster nie verbreitern (sonst rutscht die
        # Hauptansicht rechts aus dem Bildschirm und bleibt so) – sie werden abgeschnitten.
        # 0.2.1.282: Lämpchen (● 18 ms) direkt hinter „verbunden“, Platz rechts davon frei (Pi 07.12.).
        # Beide Texte haben eine Höchstbreite – so wachsen sie nie über den Bildschirm hinaus.
        self.state_label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        self.state_label.setMaximumWidth(STATE_MAX_WIDTH)
        self.link_label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        self.link_label.setMaximumWidth(LINK_MAX_WIDTH)
        # Statuszeile antippen = Netz wechseln (0.2.1.298)
        self.state_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.state_label.setToolTip(tr("network_tap_hint", self.language))
        self.state_label.mousePressEvent = lambda event: self.status_tapped()   # noqa: E731
        top.addWidget(self.state_label)
        top.addSpacing(14)
        top.addWidget(self.link_label)
        top.addStretch(1)
        top.addSpacing(8)
        self.record_button = QPushButton("●")     # Aufnahme-Knopf, nur Symbol (0.2.1.275)
        self.record_button.setObjectName("recbutton")
        self.record_button.setFixedSize(REC_BUTTON_SIZE, REC_BUTTON_SIZE)
        self.record_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.record_button.clicked.connect(lambda: self.trigger(Action.RECORD))
        top.addWidget(self.record_button)
        top.addSpacing(8)
        # QSO loggen (Wunsch 08.12., 0.2.1.308): Diskette neben der Aufnahme, gleiche Größe
        self.log_button = QPushButton()
        self.log_button.setObjectName("logbutton")
        self.log_button.setIcon(ui_icon("save"))
        self.log_button.setIconSize(QSize(24, 24))
        self.log_button.setFixedSize(REC_BUTTON_SIZE, REC_BUTTON_SIZE)
        self.log_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.log_button.setAccessibleName(tr("log.button", self.language))
        self.log_button.setToolTip(tr("log.button", self.language))
        self.log_button.clicked.connect(lambda: self.trigger(Action.LOG_QSO))
        top.addWidget(self.log_button)
        top.addSpacing(8)
        # WLAN-Balken vor der Uhr; antippen = Seite WLAN (0.2.1.336)
        self.clock_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clock_label.setToolTip(tr("wifi.tap_hint", self.language))
        self.clock_label.mousePressEvent = lambda event: self.open_wifi()   # noqa: E731
        top.addWidget(self.clock_label)
        top.addWidget(self.menu_button)
        layout.addWidget(top_bar)

        channel_row = QHBoxLayout()
        self.channel_label = QLabel()
        self.channel_label.setObjectName("channel")
        self.mode_label = QLabel()
        self.mode_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        for label in (self.channel_label, self.mode_label):
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        channel_row.addWidget(self.channel_label, 1)
        channel_row.addWidget(self.mode_label)
        layout.addLayout(channel_row)

        hot_row = QHBoxLayout()
        self.hot_buttons: list[QPushButton] = []
        for index, action in enumerate(HOTLIST_ACTIONS):
            button = QPushButton()
            button.setObjectName("hot")
            button.setIcon(ui_icon("star"))
            button.setIconSize(QSize(24, 24))
            button.clicked.connect(lambda _=False, a=action: self.trigger(a))
            # gleich breit, lange Namen werden gekürzt statt das Fenster zu verbreitern
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.hot_buttons.append(button)
            hot_row.addWidget(button, 1)
        layout.addLayout(hot_row)

        self.call_label = QLabel()
        self.call_label.setObjectName("call")
        self.call_label.setMinimumHeight(80)
        # Lange Empfangszeilen (Straße, Ort, Land) dürfen das Fenster nicht verbreitern.
        self.call_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.call_label)
        # Knopf „QSO“ rechts im grünen Feld (0.2.1.322): QSO-Modus für die sprechende Station
        call_row = QHBoxLayout(self.call_label)
        call_row.setContentsMargins(0, 0, 10, 0)
        call_row.addStretch(1)
        self.qso_button = QPushButton(tr("qso.button", self.language))
        self.qso_button.setObjectName("qsobutton")
        self.qso_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.qso_button.clicked.connect(lambda: self.trigger(Action.QSO_MODE))
        self.qso_button.setVisible(False)
        call_row.addWidget(self.qso_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.round_button = QPushButton(tr("rview.button", self.language))   # Rundenansicht (0.2.1.378)
        self.round_button.setObjectName("qsobutton")
        self.round_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.round_button.clicked.connect(lambda: self.open_round_view())
        self.round_button.setVisible(False)
        call_row.addWidget(self.round_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.station_label = QLabel()           # mehr zur Station (0.2.1.249)
        self.station_label.setObjectName("station")
        self.station_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.station_label)

        # Verlauf als eigener Block (Wunsch 06.12.): Kopf mit Uhr, je Station eine Zeile.
        # 0.2.1.308 (Wunsch 09.12.): sichtbar bleiben etwa RECENT_ROWS Zeilen (600 px), der Bereich
        # lässt sich mit dem Finger schieben – bis HISTORY_ROWS Stationen zurück.
        history = QFrame()
        history.setObjectName("history")
        history_outer = QVBoxLayout(history)
        history_outer.setContentsMargins(12, 6, 12, 6)
        history_outer.setSpacing(2)
        head = QHBoxLayout()
        clock = QLabel()
        clock.setPixmap(ui_icon("clock").pixmap(22, 22))
        clock.setFixedSize(22, 22)
        self.recent_label = QLabel()
        self.recent_label.setObjectName("historyhead")
        head.addWidget(clock)
        head.addWidget(self.recent_label, 1)
        history_outer.addLayout(head)
        self.recent_area = QScrollArea()
        self.recent_area.setObjectName("historyarea")
        self.recent_area.setFrameShape(QFrame.Shape.NoFrame)
        self.recent_area.setWidgetResizable(True)
        self.recent_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.recent_area.setMinimumHeight(0)
        rows_widget = QWidget()
        rows_widget.setObjectName("historyrows")
        history_layout = QGridLayout(rows_widget)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setVerticalSpacing(2)
        self.recent_rows: list[tuple[QLabel, QLabel]] = []
        for row in range(HISTORY_ROWS):
            name, age = QLabel(), QLabel()
            age.setObjectName("historyage")
            age.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            history_layout.addWidget(name, row, 0)
            history_layout.addWidget(age, row, 1)
            self.recent_rows.append((name, age))
        history_layout.setColumnStretch(0, 1)
        history_layout.setRowStretch(HISTORY_ROWS, 1)
        self.recent_area.setWidget(rows_widget)
        self.recent_area.viewport().setAutoFillBackground(False)
        try:
            QScroller.grabGesture(self.recent_area.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
        except Exception:  # Touch-Schieben ist Komfort, kein Muss
            pass
        history_outer.addWidget(self.recent_area, 1)
        # 0.2.1.278: Reiter links am unteren Block – 1 „Zuletzt gehört“, 2 „Spektrum“ (Wunsch 07.12.)
        from carendmr.digifunk.spectrum_view import SpectrumView

        spectrum_frame = QFrame()
        spectrum_frame.setObjectName("history")
        spectrum_layout = QVBoxLayout(spectrum_frame)
        spectrum_layout.setContentsMargins(6, 4, 6, 4)
        self.spectrum_view = SpectrumView(self.ask_spectrum_switch, self.language)
        spectrum_layout.addWidget(self.spectrum_view)
        self.lower_stack = QStackedWidget()
        self.lower_stack.addWidget(history)
        self.lower_stack.addWidget(spectrum_frame)
        tabs = QVBoxLayout()
        tabs.setSpacing(6)
        self.tab_buttons: dict[str, QToolButton] = {}
        for key, icon in (("recent", ui_icon("clock")), ("spectrum", tile_icon("activity"))):
            button = TabButton()
            button.setObjectName("maintab")
            button.setIcon(icon)
            button.setIconSize(QSize(26, 26))
            button.setCheckable(True)
            button.setFixedWidth(MAIN_TAB_WIDTH)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, k=key: self.set_main_tab(k))
            tabs.addWidget(button, 1)
            self.tab_buttons[key] = button
        self.tab_buttons["recent"].on_double = self.open_history   # Doppeltippen: Verlauf (Wunsch 09.12.)
        lower = QHBoxLayout()
        lower.setSpacing(6)
        lower.addLayout(tabs)
        lower.addWidget(self.lower_stack, 1)
        layout.addLayout(lower, 1)

        self.message_label = QLabel()
        self.message_label.setObjectName("message")
        self.message_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        # 0.2.1.273: Beobachtete Station spricht → Knopf „Hinwechseln: TG …“ neben der Meldung.
        self.go_button = QPushButton()
        self.go_button.setIcon(ui_icon("group_go"))
        self.go_button.setIconSize(QSize(24, 24))
        self.go_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.go_button.setStyleSheet("min-height: 0px; padding: 2px 12px;")   # flach: Höhe bleibt 600
        self.go_button.setFixedHeight(GO_BUTTON_HEIGHT)
        self.go_button.clicked.connect(self.go_to_offer)
        self.go_button.hide()
        self._offer_talkgroup: int | None = None
        message_row = QHBoxLayout()
        message_row.addWidget(self.message_label, 1)
        message_row.addWidget(self.go_button)
        layout.addLayout(message_row)

        bottom = QHBoxLayout()
        self.volume_down = QPushButton()
        self.volume_down.setIcon(ui_icon("minus"))
        self.volume_down.setIconSize(QSize(26, 26))
        self.volume_down.setAccessibleName(f"{tr('volume', self.language)} −")
        self.volume_down.clicked.connect(lambda: self.trigger(Action.VOLUME_DOWN))
        self.volume_bar = LevelSlider(0, VOLUME_MAX, self.settings.settings.volume_step,
                                      self._slide_volume,
                                      lambda v: f"{tr('volume', self.language)} {v} %")
        self.volume_bar.setFocusPolicy(Qt.FocusPolicy.NoFocus)   # Hauptansicht: Touch und +/−
        self.volume_up = QPushButton()
        self.volume_up.setIcon(ui_icon("plus"))
        self.volume_up.setIconSize(QSize(26, 26))
        self.volume_up.setAccessibleName(f"{tr('volume', self.language)} +")
        self.volume_up.clicked.connect(lambda: self.trigger(Action.VOLUME_UP))
        self.mute_button = QPushButton()
        self.mute_button.setCheckable(True)
        self.mute_button.clicked.connect(lambda: self.trigger(Action.MUTE))
        self.tg_button = QPushButton()           # 0.2.1.272: TG-Nummer eingeben und wechseln
        self.tg_button.setIcon(ui_icon("keyboard"))
        self.tg_button.setIconSize(QSize(26, 26))
        self.tg_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tg_button.clicked.connect(lambda: self.trigger(Action.ENTER_TALKGROUP))
        self.ptt_button = QPushButton()
        self.ptt_button.setObjectName("ptt")
        self.ptt_button.setIcon(ui_icon("ptt"))
        self.ptt_button.setIconSize(QSize(34, 34))
        self.ptt_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ptt_button.pressed.connect(self.ptt_down)
        self.ptt_button.released.connect(self.ptt_up)
        self.volume_bar.setMinimumWidth(240)   # 0.2.1.272: Platz für „TG …“, Text kürzt fit_text
        for button in (self.volume_down, self.volume_up):
            button.setMinimumWidth(80)
        for widget in (self.volume_down, self.volume_bar, self.volume_up, self.mute_button,
                       self.tg_button):
            bottom.addWidget(widget)
        bottom.addStretch(1)
        bottom.addWidget(self.ptt_button)
        layout.addLayout(bottom)

        # 0.2.1.342: Die Hauptansicht gibt nie eine Mindestgröße über den Bildschirm hinaus vor – zu viel
        # Inhalt wird gekürzt, das Fenster bleibt so groß wie der Bildschirm (nach oben, unten, links, rechts).
        root.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setCentralWidget(root)

    def showEvent(self, event) -> None:  # noqa: N802
        apply_look(self, self.language)       # Symbole/Rollen der Knöpfe (look.py)
        super().showEvent(event)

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
                self.change_network()
        elif action is Action.VOICE:
            self.voice_command()
        elif action is Action.LOG_QSO:
            self.log_last_qso()
        elif action is Action.MAIN_TAB:      # Reiter unten umschalten (0.2.1.278)
            self.set_main_tab("recent" if self.settings.settings.main_tab == "spectrum" else "spectrum")
        elif action is Action.RECORD:
            self.toggle_recording()          # Knopf/Taste: Aufnahme an, laufende (auch Runde) beenden
        elif action in (Action.WHO_WAS_THAT, Action.INFO):
            self.show_message(tr("not_available", self.language))
        elif action is Action.BACK:
            self.return_from_callback()   # Hauptansicht: nur der Rückweg nach einem Rückruf
        elif action is Action.CALL_BACK:
            self.call_back_last()
        elif action is Action.REPLAY:
            self.replay_last()
        elif action is Action.SCAN:
            self.set_scanner(not self.scanner.enabled)
        elif action is Action.AGC:
            self.toggle_agc()
        elif action is Action.BUDDY:
            self.add_buddy()
        elif action is Action.QSO_MODE:
            self.open_qso_mode()
        elif action is Action.STATION:
            self.open_stations()
        elif action in (Action.NETWORK_DMR, Action.NETWORK_YSF):
            self.go_network("dmr" if action is Action.NETWORK_DMR else "ysf")
        elif action in PAGE_ACTIONS:
            self.open_page_from_key(PAGE_ACTIONS[action])
        else:
            self.radio.perform(action, volume_step=self.settings.settings.volume_step)
        self.refresh()

    def check_rounds(self, now: datetime | None = None) -> None:
        """Funkrunden: erinnern und zur Uhrzeit auf die TG umschalten – nie senden (0.2.1.247).

        Beim Senden wird nicht umgeschaltet; das geschieht beim nächsten Prüfen nach dem
        Durchgang (bis 10 Minuten nach Beginn). Der Rückweg („zurück“) gilt wie beim Rückruf.
        """
        lang = self.language
        try:
            events = self.rounds.due(now or datetime.now())
        except Exception as error:
            _log.warning("Funkrunden nicht prüfbar: %s", error)
            return
        for event in events:
            item = event.round
            if event.kind == "remind":
                self.round_notice(tr("rnd.reminder", lang, minutes=item.remind_minutes,
                                     name=item.label(), talkgroup=item.talkgroup))
                self.rounds.done(event)
                continue
            if self.quiet_round() and item.talkgroup != self.round_log.talkgroup:
                # Ruhe in der Runde (0.2.1.380): eine andere Runde schaltet nicht weg, nur gesammelt
                self.hold_notice(tr("rnd.starts", lang, name=item.label(), talkgroup=item.talkgroup))
                self.rounds.done(event)
                continue
            here = self.radio.channel
            on_it = here is not None and here.call_type == "group" and here.talkgroup == item.talkgroup
            other_net = self.radio.network != "dmr"
            if item.switch and not on_it and other_net:
                # Automatik wechselt nie selbst das Netz (0.2.1.299): melden und anbieten, keine Aufnahme
                self.round_notice(tr("rnd.starts_other_net", lang, name=item.label(), talkgroup=item.talkgroup,
                                     network=self.radio.network.upper()))
                self.offer_talkgroup(item.talkgroup)
                _log.info("Funkrunde %s: anderes Netz (%s), nur angeboten", item.label(), self.radio.network)
                self.rounds.done(event)
                continue
            if item.switch and not on_it:
                status = self._last_status
                if status is not None and status.transmitting:
                    continue                    # nicht mitten im Senden umschalten
                self._auto_switch = True          # Funkrunde: automatisch (0.2.1.288)
                self.radio.select(Channel(item.talkgroup, "", item.timeslot, "group"), temporary=True,
                                  network="dmr")
                text = tr("rnd.started", lang, name=item.label(), talkgroup=item.talkgroup)
            else:
                text = tr("rnd.starts", lang, name=item.label(), talkgroup=item.talkgroup)
            if item.record_minutes:
                text += " " + self.start_round_recording(item, event.at)
            if getattr(item, "protocol", False):
                self.start_round_log(item.label(), item.talkgroup, event.at)
            _log.info("Funkrunde %s: %s", item.label(), text)
            self.round_notice(text, urgent=True)          # Beginn dieser Runde: immer
            self.rounds.done(event)

    # ------------------------------------------------- Rundenprotokoll (0.2.1.377)
    def start_round_log(self, label: str, talkgroup: int, begin: datetime | None = None, *,
                        manual: bool = False) -> None:
        """Protokoll beginnen; ein laufendes wird vorher gespeichert."""
        if self.round_log.active:
            self.finish_round_log(stop_recording=False)   # die neue Runde hat ihre Aufnahme schon gestartet
        try:
            from carendmr.application.station_settings_service import StationSettingsService

            self._round_log_callsign = StationSettingsService(self.settings.path.parent.parent).station_callsign()
        except Exception as error:
            _log.info("Rundenprotokoll: eigenes Rufzeichen nicht lesbar: %s", error)
            self._round_log_callsign = ""
        self.round_log.start(label, talkgroup, now=begin, manual=manual)

    def start_round_log_now(self) -> str | None:
        """Knopf „Protokoll jetzt starten“: auf der eingestellten TG; Fehlertext oder None."""
        here = self.radio.channel
        if self.radio.network != "dmr" or here is None or here.call_type != "group" or not here.talkgroup:
            return tr("rlog.no_channel", self.language)
        try:
            label = self.radio.backend.channel_name(here.talkgroup)
        except Exception:
            label = ""
        self.start_round_log(str(label or f"TG {here.talkgroup}"), here.talkgroup, datetime.now(), manual=True)
        return None

    def on_round_channel(self) -> bool:
        """DigiFunk steht auf der TG des laufenden Rundenprotokolls (DMR, Gruppenruf)."""
        here = self.radio.channel
        return (self.round_log.active and self.radio.network == "dmr" and here is not None
                and here.call_type == "group" and here.talkgroup == self.round_log.talkgroup)

    def update_round_log(self, status) -> None:
        """Aus der Anzeige-Schleife: Durchgänge mitzählen, nach langer Stille beenden,
        auf der TG der Runde die Rundenansicht zeigen (0.2.1.378)."""
        log = self.round_log
        self.round_button.setVisible(log.active and self.round_view is None)
        if not log.active:
            return
        on_it = self.on_round_channel()
        if not on_it:
            self._round_view_dismissed = False        # zurück auf die TG: Ansicht kommt wieder
            self.report_held_notices()                # TG verlassen: gesammelte Meldungen nennen
        try:
            log.update(status.current if self.radio.network == "dmr" else None, bool(status.transmitting),
                       own_callsign=self._round_log_callsign, on_round_channel=on_it)
            if log.idle_expired():
                self.round_notice(tr("rlog.idle_end", self.language) + " " + self.finish_round_log(), urgent=True)
                return
        except Exception as error:
            _log.warning("Rundenprotokoll: %s", error)
            return
        if on_it and self.round_view is None and not self._round_view_dismissed and not self._round_view_due \
                and QApplication.activeModalWidget() is None:
            self._round_view_due = True               # nicht aus der Anzeige-Schleife heraus öffnen
            QTimer.singleShot(0, self._open_round_view_due)

    def _open_round_view_due(self) -> None:
        self._round_view_due = False
        if self.on_round_channel() and self.round_view is None and QApplication.activeModalWidget() is None:
            self.open_round_view()

    def open_round_view(self):
        """Rundenansicht anstelle der Betriebsmaske (0.2.1.378); kehrt zurück, wenn sie schließt."""
        from carendmr.digifunk.round_view import RoundView

        if not self.round_log.active:
            self.show_message(tr("rlog.idle", self.language))
            return None
        page = RoundView(self)
        self.round_view = page
        self.round_button.setVisible(False)
        page.show_fullscreen_like(self)
        try:
            result = page.exec()
        finally:
            self.round_view = None
        if result != RoundView.DialogCode.Accepted and self.round_log.active:
            self._round_view_dismissed = True         # „Normale Ansicht“ gewählt
        self.refresh()
        return page

    def finish_round_log(self, *, stop_recording: bool = True) -> str:
        """Beenden und speichern; Text der Meldung (auch für die Seite).

        0.2.1.381 (Wunsch Axel 16.12.): Eine laufende Aufnahme **dieser Runde** (gleiche TG, keine freie
        Aufnahme) endet mit – per „Runde beenden“ wie nach 20 Minuten Stille.
        """
        from carendmr.digifunk.round_log import clock_text

        recorded = ""
        recorder = self.radio.recorder()
        if stop_recording and self.round_log.active and recorder is not None and recorder.active \
                and not getattr(recorder, "free", False) and recorder.talkgroup == self.round_log.talkgroup:
            recorded = " " + self.stop_round_recording(announce=False)
        label = self.round_log.label
        held = len(self.round_log.notices()) - self._held_reported
        result = self.round_log.stop()
        self._held_reported = 0
        lang = self.language
        extra = recorded + ((" " + tr("quiet.after_end", lang, count=held)) if held > 0 else "")
        if result is None or not result.turns or not result.paths:
            return tr("rlog.empty", lang, name=label) + extra
        txt = result.paths[-1]
        return tr("rlog.saved", lang, name=label, participants=len(result.participants), turns=len(result.turns),
                  duration=clock_text(result.seconds), file=f"{txt.parent.name}/{txt.name}") + extra

    # ------------------------------------------------- Ruhe in der Runde (0.2.1.380)
    def quiet_round(self) -> bool:
        """Auf der TG einer laufenden Runde: keine Hinweise (Funkfreunde, Beobachten, andere Runden …)."""
        try:
            return self.on_round_channel()
        except Exception:
            return False

    def hold_notice(self, text: str) -> bool:
        """In der Runde: Meldung sammeln statt zeigen; True, wenn gesammelt."""
        if not self.quiet_round():
            return False
        self.round_log.add_notice(text)
        _log.info("Runde: Meldung zurückgehalten: %s", text)
        return True

    def report_held_notices(self) -> None:
        """TG der Runde verlassen: einmal sagen, wie viele Meldungen zurückgehalten wurden."""
        count = len(self.round_log.notices()) - self._held_reported
        if count <= 0:
            return
        self._held_reported += count
        self.round_notice(tr("quiet.after_leave", self.language, count=count), urgent=True)

    def open_round_view_from_menu(self) -> None:
        """Aus dem Menü: offene Seiten schließen, dann die Rundenansicht zeigen."""
        modal = QApplication.activeModalWidget()
        while modal is not None and modal is not self:
            modal.reject()
            modal = QApplication.activeModalWidget()
        self._round_view_dismissed = False
        QTimer.singleShot(150, self._open_round_view_later)    # erst, wenn die Menü-Schleifen beendet sind

    def _open_round_view_later(self) -> None:
        if self.round_view is None and QApplication.activeModalWidget() is None:
            self.open_round_view()

    def open_round_log(self, parent=None) -> None:
        page = self.build_page("round_log", parent)
        if parent is not None and parent.isFullScreen():
            page.show_fullscreen_like(parent)
        page.exec()

    # ------------------------------------------------- Aufzeichnung (0.2.1.248)
    def _recording(self):
        """Laufende Aufzeichnung einer Funkrunde oder None."""
        recorder = self.radio.recorder()
        return recorder if recorder is not None and recorder.active else None

    def start_round_recording(self, item, begin: datetime) -> str:
        """Aufzeichnung ab Beginn der Runde; Text für die Meldung."""
        lang = self.language
        recorder = self.radio.recorder()
        if recorder is None:
            return tr("rnd.rec_unavailable", lang)
        try:
            recorder.start(item.label(), item.talkgroup, item.record_minutes, now=begin)
        except OSError as error:
            _log.warning("Funkrunde %s: Aufzeichnung nicht möglich: %s", item.label(), error)
            return tr("rnd.rec_failed", lang, error=str(error))
        self.update_recording()
        return tr("rnd.rec_started", lang, minutes=item.record_minutes)

    def toggle_recording(self) -> None:
        """Aufnahme-Knopf (Wunsch 07.12., 0.2.1.275): roter Punkt startet, Stopp speichert."""
        if self._recording() is not None:
            self.stop_round_recording()
            return
        recorder = self.radio.recorder()
        if recorder is None:
            self.show_message(tr("rnd.rec_unavailable", self.language))
            return
        try:
            recorder.start_free()
        except OSError as error:
            _log.warning("Aufnahme nicht möglich: %s", error)
            self.show_message(tr("rnd.rec_failed", self.language, error=str(error)), seconds=8.0)
            return
        self.update_recording()
        self.show_message(tr("rec.started", self.language), seconds=3.0)
        self.render_record_button()

    def update_recording(self) -> None:
        """Eigene Durchgänge nur auf der TG der Runde; nach Ablauf der Zeit abschließen."""
        recorder = self.radio.recorder()
        if recorder is None or not recorder.active:
            return
        here = self.radio.channel
        recorder.on_round_channel = bool(getattr(recorder, "free", False) or (
            here is not None and here.call_type == "group" and here.talkgroup == recorder.talkgroup))
        if recorder.expired():
            self.stop_round_recording()

    def stop_round_recording(self, *, announce: bool = True) -> str:
        """Aufnahme abschließen; Text der Meldung (bei ``announce=False`` nur zurückgegeben)."""
        recorder = self.radio.recorder()
        if recorder is None or not recorder.active:
            return ""
        label = recorder.label
        free = getattr(recorder, "free", False)
        try:
            path = recorder.stop()
        except OSError as error:
            _log.warning("Aufzeichnung nicht abgeschlossen: %s", error)
            path = None
        lang = self.language
        self.render_record_button()
        if free:                             # Knopf: kurz „gespeichert“, ohne Ansage
            text = tr("rec.saved", lang, file=path.name) if path is not None else tr("rec.empty", lang)
            if announce:
                self.show_message(text, seconds=4.0)
            return text
        text = (tr("rnd.rec_saved", lang, name=label, file=f"{path.parent.name}/{path.name}")
                if path is not None else tr("rnd.rec_empty", lang, name=label))
        if announce:
            self.round_notice(text, urgent=True)
        return text

    def check_night(self, now: datetime | None = None) -> None:
        """Nachtbetrieb: zur Uhrzeit leiser (und dunkler), morgens zurück (0.2.1.259)."""
        try:
            change = self.night.tick(now)
        except Exception as error:
            _log.warning("Nachtbetrieb: %s", error)
            return
        if change is None:
            return
        lang = self.language
        text = tr("night.begins", lang, end=self.settings.settings.night_end) if change.night \
            else tr("night.ends", lang)
        if change.dim_error:
            text += " " + tr("night.dim_failed", lang, error=change.dim_error)
        if self.hold_notice(text):
            return
        self.show_message(text, seconds=10.0)

    def watch_connection(self, force: bool = False) -> None:
        """Verbindung prüfen (alle ``WATCH_SECONDS``) und Meldungen des Wächters zeigen."""
        import time

        from carendmr.digifunk.connection import WATCH_SECONDS

        if force or time.monotonic() - self._connection_checked >= WATCH_SECONDS:
            self._connection_checked = time.monotonic()
            try:
                self.connection.tick()
            except Exception as error:
                _log.warning("Verbindungsüberwachung: %s", error)
        notices = self.connection.take_notices()
        for text in notices:
            self.round_notice(text, urgent=True)   # Verbindung: auch in der Runde (0.2.1.380)
        if notices:
            self.feed_hub.retry_now()              # Netz wieder da: Last-Heard-Feed gleich mitversuchen (0.2.1.382)
        if notices or force or self._alternate_host is None:
            try:
                self._alternate_host = self.server_switch.on_alternate()
            except Exception:
                self._alternate_host = ""

    def watch_feed(self) -> None:
        """Last-Heard-Feed (Spektrum, Funkfreunde, Ausguck) nach Ausfall neu versuchen (0.2.1.382).

        Fehlt er länger als ``NOTICE_AFTER_SECONDS``, wird das einmal gemeldet; kommt er danach
        zurück, ebenfalls einmal.
        """
        from carendmr.digifunk.lastheard import NOTICE_AFTER_SECONDS

        hub = self.feed_hub
        try:
            hub.tick()
        except Exception as error:
            _log.warning("Last Heard: Neuversuch fehlgeschlagen: %s", error)
        if hub.down_seconds() >= NOTICE_AFTER_SECONDS and not self._feed_down_reported:
            self._feed_down_reported = True
            self.round_notice(tr("feed.down", self.language), urgent=True)
        elif self._feed_down_reported and hub.state == "on":
            self._feed_down_reported = False
            self.show_message(tr("feed.back", self.language), seconds=6.0)
        elif self._feed_down_reported and not hub.running:
            self._feed_down_reported = False    # nicht mehr gebraucht

    def round_notice(self, text: str, *, urgent: bool = False) -> None:
        """Funkrunde: immer anzeigen (länger), gesprochen, wenn die Quittung Sprache nutzt.

        Ruhe in der Runde (0.2.1.380): auf der TG einer laufenden Runde wird nur ``urgent``
        (Verbindung, Beginn/Ende der Runde) gezeigt; alles andere wird gesammelt.
        """
        if not urgent and self.hold_notice(text):
            return
        self.show_message(text, seconds=20.0)
        if self.speech is not None and self.settings.settings.voice_feedback in ("speech", "both"):
            self.speech.say(text, self.language)

    def return_from_callback(self) -> None:
        """Taste „zurück“ in der Hauptansicht: nach Rückruf zum vorigen Kanal (0.2.1.245)."""
        from carendmr.digifunk.pages import back_label

        channel = self.radio.return_to_previous()
        if channel is not None:
            self.show_message(tr("cb.returned", self.language, channel=back_label(channel)))

    def replay_last(self) -> None:
        """Taste „Nochmal hören“: letzten Durchgang abspielen; nochmal drücken stoppt (0.2.1.261)."""
        from carendmr.digifunk.clips import ClipPlayer

        lang = self.language
        clips = self.radio.clips()
        if clips is None:
            self.show_message(tr("clip.unavailable", lang))
            return
        if self.clip_player is None:
            audio = self.radio.audio_controls()
            self.clip_player = ClipPlayer(audio.speaker_index if audio is not None else None)
        if self.clip_player.playing:
            self.clip_player.stop()
            self.message_label.clear()
            self._message_until = 0.0
            return
        clip = clips.last()
        if clip is None:
            self.show_message(tr("clip.none", lang))
            return
        try:
            seconds = self.clip_player.play(clip)
        except Exception as error:
            self.show_message(tr("clip.failed", lang, error=str(error)), seconds=6.0)
            return
        self.show_message(tr("clip.playing", lang, station=clip.station, talkgroup=clip.talkgroup,
                             time=clip.started.strftime("%H:%M"), seconds=f"{seconds:.0f}"),
                          seconds=max(4.0, seconds))

    def call_back_last(self) -> None:
        """Taste „Rückruf (privat)“: zuletzt gehörte Station nach Rückfrage privat anrufen."""
        from carendmr.digifunk.pages import call_private_text

        lang = self.language
        logbook = self.radio.logbook()
        if logbook is None:
            self.show_message(tr("log.not_available", lang))
            return
        summary = logbook.last_station()
        if summary is None:
            self.show_message(tr("nobody_heard", lang))
            return
        name = summary.callsign or str(summary.source_id)
        if not ConfirmDialog.ask(self, lang, tr("cb.confirm_last", lang, station=name)):
            return
        channel = self.radio.call_private(summary.source_id, summary.callsign, summary.last_timeslot)
        self.show_message(call_private_text(self.radio, channel, lang), seconds=10.0)

    def apply_call_filter(self) -> None:
        """Einstellung „Kurze Durchgänge ausblenden“ an Funk und Logbuch geben (0.2.1.244)."""
        seconds = self.settings.settings.min_call_seconds
        self.radio.min_call_seconds = seconds
        books = getattr(self.radio, "all_logbooks", None)
        for logbook in (books() if callable(books) else (self.radio.logbook(),)):
            if logbook is not None:
                logbook.min_call_seconds = seconds

    def log_last_qso(self) -> None:
        """Taste „QSO loggen“: zuletzt gehörte Station nach Rückfrage loggen (0.2.1.242)."""
        from carendmr.digifunk.logbook import LogbookError
        from carendmr.digifunk.pages import log_result_text

        lang = self.language
        logbook = self.radio.logbook()
        if logbook is None:
            self.show_message(tr("log.not_available", lang))
            return
        summary = logbook.last_station()
        if summary is None:
            self.show_message(tr("nobody_heard", lang))
            return
        from carendmr.digifunk.pages import ask_log_qso

        choice = ask_log_qso(self, lang, logbook, summary)      # große Rückfrage (0.2.1.317)
        if choice is None:
            return
        adif, qrz = choice
        try:
            result = logbook.log_last(adif=adif, qrz=qrz)
        except LogbookError as error:
            self.show_message(str(error), seconds=6.0)
            return
        self.show_message(log_result_text(result, lang), seconds=6.0)

    def poll_logbook(self) -> None:
        """QRZ-Ergebnis in der Hauptansicht melden (in der Logbuch-Seite meldet die Seite)."""
        if QApplication.activeModalWidget() is not None:
            return
        logbook = self.radio.logbook()
        if logbook is None:
            return
        done = logbook.take_result()
        if done is not None:
            from carendmr.digifunk.pages import qrz_result_text

            self.show_message(qrz_result_text(done, self.language), seconds=6.0)

    def _slide_volume(self, value: int) -> int:
        result = self.radio.set_volume(value)
        self.refresh()
        return result

    def change_network(self) -> str:
        """Taste „Netz“ (0.2.1.290): nächstes Netz, gleich den ersten Hotlist-Kanal dort wählen."""
        if len(self.radio.networks) < 2:             # nur DMR: sagen, was fehlt (0.2.1.298)
            self.show_message(tr("network_only_dmr", self.language), seconds=8.0)
            return self.radio.network
        network = self.radio.switch_network()
        first = next((slot for slot in self.radio.hotlist() if slot is not None), None)
        if first is not None:
            self.radio.select(first)
        self.show_message(tr("network_switched", self.language, network=network.upper()))
        self.refresh()
        return network

    def go_network(self, name: str) -> str:
        """Tasten DMR/YSF (0.2.1.314): direkt in dieses Netz, kein Umschalten hin und her."""
        lang = self.language
        if name not in self.radio.networks:
            self.show_message(tr("network_only_dmr" if name == "ysf" else "network_missing", lang,
                                 network=name.upper()), seconds=8.0)
            return self.radio.network
        if self.radio.network == name:
            self.voice_feedback(tr("network_already", lang, network=name.upper()))
            return name
        self.radio.use_network(name, disconnect=True)
        first = next((slot for slot in self.radio.hotlist() if slot is not None), None)
        if first is not None:
            self.radio.select(first)
        self.voice_feedback(tr("network_switched", lang, network=name.upper()))
        self.refresh()
        return name

    def toggle_agc(self) -> bool | None:
        """Taste AGC (0.2.1.314): ein/aus, Meldung je nach Quittung (Anzeige/Sprache)."""
        audio = self.radio.audio_controls()
        if audio is None:
            self.show_message(tr("agc.unavailable", self.language))
            return None
        enabled = not audio.agc_enabled()
        audio.set_agc_enabled(enabled)
        self.voice_feedback(tr("audio.agc_on" if enabled else "audio.agc_off", self.language))
        self.refresh()
        return enabled

    def buddy_station(self):
        """Station für die Herz-Taste: die gerade sprechende, sonst die zuletzt gehörte."""
        status = self._last_status
        if status is None:
            try:
                status = self.radio.status()
            except Exception:
                return None
        if status.current is not None:
            return status.current
        return status.recent[0] if status.recent else None

    def open_qso_mode(self, heard=None):
        """QSO-Modus (0.2.1.322): Vollbild fest auf die sprechende Station, bis „QSO beenden“."""
        from carendmr.digifunk.qso_mode import QsoPage, QsoPartner

        heard = heard or getattr(self, "_qso_heard", None) or self.buddy_station()
        partner = QsoPartner.from_heard(heard) if heard is not None else None
        if partner is None or not partner.label:
            self.show_message(tr("qso.nobody", self.language))
            return None
        page = QsoPage(self, partner)
        self.qso_page = page
        page.show_fullscreen_like(self)
        try:
            page.exec()
        finally:
            self.qso_page = None
        self.refresh()
        return partner

    def add_buddy(self, heard=None):
        """Taste Herz (0.2.1.314): Station in die Funkfreunde, „melden, wenn online“ aus."""
        from carendmr.digifunk.blocklist import BlocklistError
        from carendmr.digifunk.friends import suggest_name

        lang = self.language
        heard = heard or self.buddy_station()
        station = (heard.callsign or (str(heard.source_id) if heard.source_id else "")) if heard else ""
        if not station:
            self.show_message(tr("nobody_heard", lang))
            return None
        friends = self.friendwatch.watchlist
        name = (heard.name or "").strip() or suggest_name(self.settings.path.parent.parent, station)
        if not self.confirm_buddy(heard, station, name):        # Rückfrage wie beim QSO (0.2.1.317)
            return None
        try:
            friend = friends.add(station, name)
            friends.set_notify(len(friends) - 1, False)
        except BlocklistError as error:
            self.show_message(str(error))
            return None
        try:
            self.friendwatch.sync()
        except Exception as error:
            _log.warning("Funkfreunde nicht abgeglichen: %s", error)
        self.voice_feedback(tr("buddy.added", lang, station=friend.label()))
        return friend

    def confirm_buddy(self, heard, station: str, name: str) -> bool:
        from carendmr.digifunk.dialogs import StationDialog
        from carendmr.digifunk.pages import station_lines

        logbook = self.radio.logbook()
        root = logbook if logbook is not None else type("Root", (), {"root": self.settings.path.parent.parent})()
        lines = station_lines(root, self.language, station, int(getattr(heard, "source_id", 0) or 0), name=name,
                              country=str(getattr(heard, "country", "") or ""),
                              talkgroup=int(getattr(heard, "talkgroup", 0) or 0))
        dialog = StationDialog(self, self.language, tr("buddy.dialog_title", self.language), lines,
                               qrz_hint=tr("buddy.dialog_hint", self.language))
        return dialog.ask()

    def open_page_from_key(self, tile: str) -> None:
        """Kachel per Taste (0.2.1.314): wie im Menü, „Zurück“ führt in die Hauptansicht."""
        self._go_home = False
        if tile == "settings":
            self.open_settings_menu()
        else:
            self.open_page(tile)
        self.refresh()

    def panel_has_expanders(self) -> bool:
        """Gehäuse mit Portexpandern angeschlossen (dann nur dessen Tasten zeigen)."""
        hardware = getattr(self.panel, "hardware", None)
        return getattr(hardware, "expander", None) is not None

    def next_network_name(self) -> str:
        names = self.radio.networks
        if len(names) < 2:
            return self.radio.network
        return names[(names.index(self.radio.network) + 1) % len(names)]

    def status_tapped(self) -> None:
        """Statuszeile „DMR · verbunden“ angetippt: nach Rückfrage Netz wechseln (0.2.1.298).

        Rückfrage, weil ein versehentliches Antippen sonst die Verbindung trennt; die
        Tasten (N, „Netz wechseln“) wechseln weiter ohne Frage.
        """
        if len(self.radio.networks) < 2:
            self.change_network()
            return
        target = self.next_network_name().upper()
        if not ConfirmDialog.ask(self, self.language, tr("network_confirm", self.language, network=target)):
            return
        self.change_network()

    def apply_mic_source(self, rj45: bool) -> None:
        """Relais angezogen → Pegel „Mikrofon RJ45“, sonst der gespeicherte der Kapsel (0.2.1.335)."""
        audio = self.radio.audio_controls()
        if audio is not None and hasattr(audio, "use_rj45"):
            audio.use_rj45(rj45, self.settings.settings.mic_rj45_gain_db)

    def ptt_down(self) -> None:
        if self.voice is not None:
            self.voice.pause()                  # beim Senden nie zuhören
        if self.radio.ptt_pressed():
            self.tx_warning.start()
        else:
            self.show_message(tr("not_ready", self.language))
            if self.panel is not None:
                self.panel.alert()   # rot blinkt schnell
        self.refresh()

    def play_tx_warning(self) -> None:
        """Vorwarnton vor dem Sendezeitende (im Hintergrund)."""
        from carendmr.digifunk.tx_warning import play_warning_tone

        audio = self.radio.audio_controls()
        play_warning_tone(audio.speaker_index if audio is not None else None)

    def ptt_up(self) -> None:
        self.tx_warning.stop()
        self.radio.ptt_released()
        if self.voice is not None:
            self.voice.resume()
        self.refresh()

    # ------------------------------------------------------ Sprachassistent
    def attach_voice(self, voice, speech=None) -> None:
        """Sprachassistent anschließen (``voice_listener.VoiceAssistant``)."""
        self.voice = voice
        self.speech = speech
        if voice is not None:
            voice.apply_settings()

    def voice_busy(self) -> bool:
        """Nicht zuhören beim Senden, während der Quittung per Sprache oder beim Mikrofon-Test.

        Empfang sperrt nicht mehr (0.2.1.239): Mit Echo-Unterdrückung hört das Weckwort
        weiter zu, die Sprechtaste senkt den Empfang ab (``voice_receiving``).
        """
        status = self._last_status
        if status is not None and status.transmitting:
            return True
        if self.speech is not None and self.speech.speaking:
            return True
        audio = self.radio.audio_controls()
        return bool(audio is not None and getattr(audio, "mic_test_running", False))

    def voice_receiving(self) -> bool:
        status = self._last_status
        return bool(status is not None and status.current is not None)

    def voice_state(self) -> str:
        voice = self.voice
        if voice is None:
            return tr("not_available", self.language)
        if voice.error:
            return tr("voice.error", self.language, error=voice.error)
        state = tr("set.voice_ready" if voice.ready else "set.voice_loading", self.language)
        echo = "set.echo_ready" if getattr(voice, "echo_available", False) else "set.echo_missing"
        return f"{state} {tr(echo, self.language)}"

    def voice_command(self) -> None:
        """Sprechtaste: einen Befehl aufnehmen (Ergebnis kommt über ``handle_voice_events``)."""
        if self.voice is None:
            self.show_message(tr("not_available", self.language))
        elif not self.settings.settings.voice_enabled:
            self.show_message(tr("voice.disabled", self.language))
        else:
            self.voice.push_to_talk()

    def handle_voice_events(self) -> None:
        from carendmr.digifunk.voice import execute

        if self.voice is None:
            return
        for event in self.voice.take_events():
            if event.kind == "listening":
                self.show_message(tr("voice.listening", self.language), seconds=COMMAND_MESSAGE_SECONDS)
                continue
            if event.kind == "error":
                self.show_message(tr("voice.error", self.language, error=event.text), seconds=8.0)
                continue
            if event.kind == "quiet":               # nach „Hey Digi“ nichts verstanden: still
                if self.message_label.text() == tr("voice.listening", self.language):
                    self.message_label.clear()
                    self._message_until = 0.0
                continue
            try:
                outcome = execute(event.command, self.radio, self.language)
            except Exception as error:
                _log.exception("Sprachbefehl %s", event.command)
                outcome = None
                self.show_message(tr("voice.error", self.language, error=str(error)), seconds=8.0)
            if outcome is not None:
                self.voice_feedback(outcome.text)
            self._announced_channel = channel_key(self.radio.channel)   # Quittung sagt es schon

    def voice_feedback(self, text: str) -> None:
        """Quittung je nach Einstellung: Anzeige, Sprache oder beides."""
        mode = self.settings.settings.voice_feedback
        if mode in ("display", "both") or self.speech is None:
            self.show_message(text, seconds=6.0)
        if mode in ("speech", "both") and self.speech is not None:
            self.speech.say(text, self.language)   # beim Empfang: Empfang wird abgesenkt

    def announce_channel_change(self) -> None:
        """Jeden Kanalwechsel ansagen, wenn die Quittung Sprache nutzt (Wunsch 07.12., 0.2.1.274).

        Gilt für alle Wege (Tasten, Ziffernfeld, Hinwechseln, Scanner, Funkrunde); nicht beim
        Programmstart und nicht nach einem Sprachbefehl, dessen Quittung die TG schon nennt.
        """
        channel = self.radio.channel
        key = channel_key(channel)
        previous, self._announced_channel = self._announced_channel, key
        if previous is None or key is None or key == previous:
            return
        if self.speech is None or self.settings.settings.voice_feedback not in ("speech", "both"):
            return
        self.speech.say(announce_text(channel, self.language), self.language)

    def unmute_on_channel_change(self) -> None:
        """TG-Wechsel und Stumm (Wunsch 07.12.2026, 0.2.1.288).

        Ein bewusster Wechsel (FAV, Ziffernfeld, Spektrum, Hinwechseln, „zurück“, Seiten, Sprache,
        Web) hebt Stumm auf – wer wechselt, will hören. Ein automatischer Wechsel (Hauskanal,
        Scanner, Funkrunde) lässt Stumm, piept aber kurz, damit man aufmerksam wird.
        """
        key = channel_key(self.radio.channel)
        previous = getattr(self, "_mute_channel", None)
        self._mute_channel = key
        automatic, self._auto_switch = getattr(self, "_auto_switch", False), False
        if previous is None or key is None or key == previous:
            return
        try:
            muted = self.radio.backend.muted()
        except Exception:
            return
        if not muted:
            return
        if automatic:
            self.beep()
        else:
            self.radio.backend.set_muted(False)
            self.show_message(tr("mute.lifted", self.language))

    def beep(self) -> None:
        """Kurzer Hinweiston im Hintergrund (blockiert die Anzeige nicht)."""
        speech = self.speech
        beep = getattr(speech, "beep", None) if speech is not None else None
        if beep is None:
            return
        import threading

        threading.Thread(target=beep, name="digifunk-beep", daemon=True).start()

    def voice_settings_changed(self) -> None:
        if self.voice is not None:
            self.voice.apply_settings()

    def enter_talkgroup(self, first_digit: str = "") -> None:
        pad = NumberPad(self, self.language, first_digit)
        pad.setStyleSheet(STYLE)
        if pad.exec() == QDialog.DialogCode.Accepted and pad.talkgroup() is not None:
            self.radio.select_talkgroup(pad.talkgroup())

    def update_contacts_if_due(self) -> None:
        """Beim Start und stündlich: fehlende oder >7 Tage alte Kontakte laden."""
        if self.contacts is not None and self.contacts.start_if_due():
            self.show_message(tr("contacts_running", self.language), seconds=8.0)

    def contacts_text(self) -> str:
        """„Kontakte aktualisieren (270.123 · 04.12.2026)“ – Knopf unter System (0.2.1.276)."""
        if self.contacts is None:
            return tr("contacts_update", self.language)
        try:
            return contacts_label(self.contacts.state(), self.language)
        except Exception:
            return tr("contacts_update", self.language)

    @property
    def tg_names(self):
        """Namensliste des Netzes (``TalkgroupBook``) oder None (Test-Netze)."""
        names = getattr(self.radio.backend, "names", None)
        return names if hasattr(names, "start_if_due") else None

    def tg_names_text(self) -> str:
        names = self.tg_names
        if names is None:
            return tr("tgnames_update", self.language)
        try:
            return tg_names_label(names.state(), self.language)
        except Exception:
            return tr("tgnames_update", self.language)

    def update_tg_names(self) -> None:
        names = self.tg_names
        if names is None:
            return
        self._tg_names_manual = True
        key = "tgnames_running" if names.start() else "tgnames_busy"
        self.show_message(tr(key, self.language), seconds=8.0)

    def update_contacts(self) -> None:
        if self.contacts is None:
            return
        key = "contacts_running" if self.contacts.start() else "contacts_busy"
        from carendmr.digifunk.station_line import forget_contacts

        forget_contacts()                       # Ausguck/Funkfreunde lesen Namen neu (0.2.1.315)
        self.show_message(tr(key, self.language), seconds=8.0)

    def open_menu(self) -> None:
        """Menü zeigen. Aus einer Seite führt „Zurück“ wieder hierher (immer genau eine Ebene).

        Zurück aus einer Seite (Knopf, Esc, Drehregler doppelt, Taste „zurück“)
        öffnet das Menü erneut, mit dem Fokus auf dem Eintrag der Seite. Was eine Seite
        selbst abschließt (z. B. Favorit wählen), und Drehregler lang führen in die
        Hauptansicht. „Einstellungen“ öffnet die zweite Kachelseite (0.2.1.277); Zurück
        von dort führt ins Hauptmenü.
        """
        focus = MENU_TILES[0]
        self._go_home = False
        while not self._closed and not self._go_home:
            choice = self._show_tiles(MENU_TILES, "menu", focus)
            if choice == "settings":
                if self.open_settings_menu():
                    focus = choice
                    continue
            elif choice in MENU_PAGES:
                if self.open_page(choice) and not self._closed and not self._go_home:
                    focus = choice
                    continue
            break
        self.refresh()

    def open_settings_menu(self) -> bool:
        """Zweite Kachelseite „Einstellungen“; True = mit „Zurück“ verlassen (→ Hauptmenü)."""
        focus = SETTINGS_TILES[0]
        while not self._closed and not self._go_home:
            choice = self._show_tiles(SETTINGS_TILES, "tile.settings", focus)
            if choice not in SETTINGS_TILES:
                return choice == "close"
            if not (self.open_page(choice) and not self._closed and not self._go_home):
                return False
            focus = choice
        return False

    def _show_tiles(self, tiles: tuple[str, ...], title_key: str, focus: str) -> str:
        menu = MenuDialog(self, self.language, focus=focus, status=self._menu_status(),
                          tiles=tiles, title_key=title_key)
        menu.setStyleSheet(STYLE)
        if self.isFullScreen():
            menu.setWindowState(Qt.WindowState.WindowFullScreen)
        menu.exec()
        return menu.choice

    def _menu_status(self) -> RadioStatus | None:
        if self._last_status is not None:
            return self._last_status
        try:
            return self.radio.status()
        except Exception:
            return None

    def package_service(self):
        """Kanalpakete und Sicherung (0.2.1.251); braucht die gemeinsamen Favoriten."""
        favorites = self.radio.favorites_service
        if favorites is None:
            return None
        from carendmr.digifunk.packages import PackageService

        return PackageService(self.settings.path.parent.parent, favorites, self.rounds.store)

    def build_page(self, key: str, parent=None):
        """Menüseite bauen (getrennt von ``open_page`` für Tests)."""
        from carendmr.digifunk import pages
        from carendmr.digifunk.menu_services import FavoritesEditor, SystemPanel

        lang = self.language
        if key == "packages":
            service = self.package_service()
            if service is None:
                return None
            return pages.PackagesPage(parent or self, lang, service, on_restart=self.restart_program)
        if key == "rounds":
            return pages.RoundsPage(parent or self, lang, self.rounds.store, self.rounds,
                                    open_protocol=self.open_round_log)
        if key == "round_log":
            return pages.RoundLogPage(parent or self, lang, self.round_log,
                                      project_root=self.settings.path.parent.parent,
                                      start_now=self.start_round_log_now, finish=self.finish_round_log,
                                      open_view=self.open_round_view_from_menu)
        if key == "friends":
            return pages.FriendsPage(parent or self, lang, self.friendwatch,
                                     project_root=self.settings.path.parent.parent,
                                     logbook_stations=self.logbook_stations, locator=self.station_locator)
        if key == "favorites":
            service = self.radio.favorites_service
            if service is None:
                return None
            editor = FavoritesEditor(service, self.radio.network, self.radio.backend.channel_name,
                                     defaults=self.radio.default_channels())
            # 0.2.1.277: Aktivität ist eine eigene Kachel, Pakete stehen unter Einstellungen → System
            return pages.FavoritesPage(self, lang, editor, self.radio.select,
                                       ysf_help=self.ysf_favorite_help() if self.radio.network == "ysf" else None)
        if key in ("audio", "sound"):
            return pages.AudioPage(self, lang, self.radio, self.radio.audio_controls(),
                                   self.settings.settings.volume_step, settings=self.settings,
                                   bluetooth=self.bluetooth if key == "sound" else None,
                                   sound_tile=key == "sound")
        if key == "watch":
            return pages.WatchPage(self, lang, self.callwatch, self.settings,
                                   logbook_stations=self.logbook_stations,
                                   project_root=self.settings.path.parent.parent, locator=self.station_locator)
        if key == "recordings":
            return pages.RecordingsPage(self, lang, self.settings.path.parent.parent, clips=self.radio.clips(),
                                        settings=self.settings, player=self._recordings_player())
        if key == "activity":
            return self.activity_page(self)
        if key in ("assist", "display", "setup", "operation"):
            return self.settings_page(self, section=key)
        if key == "logbook":
            logbook = self.radio.logbook()
            if logbook is None:
                return None
            return pages.LogbookPage(self, lang, logbook, radio=self.radio,
                                     notify=lambda text: self.show_message(text, seconds=10.0),
                                     blocklist=self.radio.blocklist, callwatch=self.callwatch)
        if key == "keys":
            if self.bindings is None:
                self.bindings = KeyBindings(self.settings.path.parent.parent)
            return pages.KeysPage(
                self, lang, self.bindings,
                buttons=CASE_BUTTONS if self.panel_has_expanders() else None,
                knob_reverse=lambda: self.settings.settings.knob_reverse,
                set_knob_reverse=lambda value: self.settings.update(knob_reverse=value))
        if key == "settings":
            return self.settings_page(self)
        if key in ("system", "updates"):
            if self.system is None:
                self.system = SystemPanel(self.settings.path.parent.parent)
            if self.autostart is None:
                from carendmr.digifunk.autostart import Autostart

                self.autostart = Autostart()
            return pages.SystemPage(
                self, lang, self.system, version=get_version(), log_path=self.log_path,
                on_quit=self.close, on_restart=self.restart_program,
                on_setup=self.request_setup, autostart=self.autostart,
                device_mode=self.device_mode_switch(),
                settings_page=self.settings_page,
                on_contacts=self.update_contacts if self.contacts is not None else None,
                contacts_text=self.contacts_text, section=key,
                packages_page=lambda page: self.build_page("packages", page))
        return None

    def _recordings_player(self):
        from carendmr.digifunk.clips import ClipPlayer

        audio = self.radio.audio_controls()
        return ClipPlayer(audio.speaker_index if audio is not None else None)

    def settings_page(self, parent, section: str = ""):
        """Seite Einstellungen; ``section`` = eine Kachel unter Einstellungen (0.2.1.277)."""
        from carendmr.digifunk import pages
        from carendmr.digifunk.position import StationPosition

        return pages.SettingsPage(parent, self.language, self.settings, on_change=self.voice_settings_changed,
                                  voice_state=self.voice_state, tx_limit=self.radio.tx_limit_seconds,
                                  blocklist=self.radio.blocklist, backlight=self.night.backlight,
                                  server_switch=self.server_switch, callwatch=self.callwatch,
                                  logbook_stations=self.logbook_stations,
                                  position=StationPosition(self.settings.path.parent.parent),
                                  bluetooth=self.bluetooth, web=self.web_control(), section=section,
                                  on_setup=self.request_setup,
                                  on_contacts=self.update_contacts if self.contacts is not None else None,
                                  contacts_text=self.contacts_text,
                                  on_tg_names=self.update_tg_names if self.tg_names is not None else None,
                                  tg_names_text=self.tg_names_text,
                                  stations=self.station_book(), on_station_switch=self.switch_station,
                                  wifi=self.wifi if self.wifi.available() else None,
                                  wifi_guard=self.wifi_guard, wifi_state=self.wifi_state)

    def station_book(self):
        """Mehrere Stationen am Gerät (Konzept E7, 0.2.1.329)."""
        from carendmr.digifunk.stations import StationBook

        return StationBook(self.settings.path.parent.parent)

    def switch_station(self, station) -> bool:
        """Station wechseln: nicht beim Senden, Rückfrage, beim Neustart tauschen."""
        from carendmr.digifunk.dialogs import ConfirmDialog
        from carendmr.digifunk.stations import StationError

        book = self.station_book()
        if station.id == book.active_id():
            self.show_message(tr("stn.already", self.language, station=station.label()))
            return False
        status = self._last_status
        if status is not None and getattr(status, "transmitting", False):
            self.show_message(tr("stn.busy", self.language))
            return False
        if not ConfirmDialog.ask(self, self.language, tr("stn.confirm_switch", self.language,
                                                         station=station.label())):
            return False
        try:
            book.request_switch(station.id)
        except StationError as error:
            self.show_message(tr("stn.switch_failed", self.language, error=str(error)))
            return False
        _log.info("Stationswechsel auf %s angefordert – Neustart", station.label())
        self.restart_program()
        return True

    def open_stations(self) -> None:
        """Taste „Station wechseln“: Seite Stationen (bei nur einer Station ein Hinweis)."""
        from carendmr.digifunk import pages

        book = self.station_book()
        if len(book.stations()) < 2:
            self.show_message(tr("stn.only_one", self.language))
            return
        page = pages.StationsPage(self, self.language, book, on_switch=self.switch_station)
        if self.isFullScreen():
            page.show_fullscreen_like(self)
        page.exec()

    def station_locator(self, callsign: str) -> str:
        """Locator einer Station aus der QRZ-Abfrage (0.2.1.315), sonst ""."""
        logbook = self.radio.logbook()
        info = getattr(logbook, "station_info", None) if logbook is not None else None
        return info.grid(callsign) if info is not None else ""

    def logbook_stations(self):
        """Gehörte Stationen aus dem Logbuch (für „Suchen“ beim Beobachten)."""
        logbook = self.radio.logbook()
        return logbook.stations(limit=2000) if logbook is not None else ()

    def update_board_talkgroups(self, force: bool = False) -> None:
        """Favoriten-TGs für Aktivität/Scanner (alle 5 s, Favoriten können sich ändern)."""
        import time

        if not force and time.monotonic() - self._board_checked < 5.0:
            return
        self._board_checked = time.monotonic()
        try:
            channels = self.radio.favorites()
        except Exception:
            channels = ()
        talkgroups = {c.talkgroup for c in channels if c.call_type == "group"}
        talkgroups.update(self.spectrum_talkgroups(channels))          # Spektrum (0.2.1.278)
        current = self.settings.settings
        talkgroups.update(self.tg_guard.watched(current.spectrum_alerts, current.spectrum_home))   # 0.2.1.286
        self.board.set_talkgroups(talkgroups)

    # ------------------------------------------------------ TG-Wächter (0.2.1.286)
    @property
    def tg_guard(self):
        guard = getattr(self, "_tg_guard", None)
        if guard is None:
            from carendmr.digifunk.tg_guard import TalkgroupGuard

            guard = self._tg_guard = TalkgroupGuard()
        return guard

    def run_guard(self, status) -> None:
        """Markierte TGs melden, auf den Hauskanal springen; Feed nur, solange etwas markiert ist."""
        current = self.settings.settings
        want = bool(self.tg_guard.watched(current.spectrum_alerts, current.spectrum_home))
        if want != getattr(self, "_guard_wanted", False):
            self._guard_wanted = want
            self.update_board_talkgroups(force=True)
            self.feed_hub.need("guard", want)
        if not want:
            return
        channel = status.channel
        own = channel.talkgroup if channel is not None and channel.call_type == "group" else None
        if self.radio.network != "dmr":
            own = None                       # YSF-Reflektornummer ist keine DMR-TG (0.2.1.299)
        busy = bool(status.transmitting or status.current is not None)
        try:
            events = self.tg_guard.check(self.board, current.spectrum_alerts, current.spectrum_home, own, busy)
        except Exception as error:
            _log.warning("TG-Wächter: %s", error)
            return
        for event in events:
            self.guard_notice(event)

    def guard_notice(self, event) -> None:
        lang = self.language
        try:
            name = self.radio.backend.channel_name(event.talkgroup)
        except Exception:
            name = ""
        tgname = f" {name}" if name else ""
        offer = event.kind == "alert"
        if event.kind == "jump" and self.radio.network != "dmr":
            # Automatik wechselt nie selbst das Netz (0.2.1.299): melden und anbieten
            text = tr("guard.jump_other_net", lang, tg=event.talkgroup, tgname=tgname, station=event.station,
                      network=self.radio.network.upper())
            offer = True
        elif event.kind == "jump":
            self._auto_switch = True                             # automatisch (0.2.1.288)
            self.radio.visit_talkgroup(event.talkgroup)          # bleibt dort, „zurück“ von Hand
            text = tr("guard.jump", lang, tg=event.talkgroup, tgname=tgname, station=event.station)
        else:
            text = tr("guard.alert", lang, tg=event.talkgroup, tgname=tgname, station=event.station)
        self.show_message(text, seconds=20.0)                    # löscht ein altes Angebot …
        if offer:
            self.offer_talkgroup(event.talkgroup)                # … darum erst danach anbieten
        if self.speech is not None and self.settings.settings.spectrum_alert_speech:
            try:
                self.speech.say(text, lang)
            except Exception as error:
                _log.warning("Ansage TG-Wächter: %s", error)

    # ------------------------------------------------------ Spektrum (0.2.1.278)
    def spectrum_talkgroups(self, channels=None) -> tuple[int, ...]:
        from carendmr.digifunk.spectrum import spectrum_talkgroups

        if channels is None:
            try:
                channels = self.radio.favorites()
            except Exception:
                channels = ()
        return spectrum_talkgroups(self.settings.settings.spectrum_talkgroups, channels)

    def open_history(self) -> None:
        """Verlauf „Zuletzt gehört“ im Vollbild; „Zurück“ führt auf den Reiter Zuletzt gehört."""
        from carendmr.digifunk import pages

        lang = self.language
        self.set_main_tab("recent")

        def describe(heard) -> str:
            return " ".join(part for part in (heard.callsign, self.room_text(heard, lang, short=True),
                                              heard.name, heard.city, heard.country) if part)

        page = pages.HistoryPage(self, lang, self.radio.recent, describe, count=HISTORY_ROWS)
        page.show_fullscreen_like(self)
        page.exec()
        self.set_main_tab("recent")
        self.refresh()

    def set_main_tab(self, tab: str) -> None:
        """Reiter des unteren Blocks wählen; das Spektrum braucht den Feed, solange es sichtbar ist."""
        tab = "spectrum" if tab == "spectrum" else "recent"
        if self.settings.settings.main_tab != tab:
            self.settings.update(main_tab=tab)
        if tab == "spectrum":
            self.update_board_talkgroups(force=True)
        self.feed_hub.need("spectrum", tab == "spectrum")
        self.render_lower(self.language)

    def render_lower(self, lang: str) -> None:
        from carendmr.digifunk.spectrum import spectrum_bars

        tab = self.settings.settings.main_tab
        index = 1 if tab == "spectrum" else 0
        if self.lower_stack.currentIndex() != index:
            self.lower_stack.setCurrentIndex(index)
        for key, button in self.tab_buttons.items():
            button.setChecked(key == tab)
            name = tr(f"tab.{key}", lang)
            button.setToolTip(name)
            button.setAccessibleName(name)
        self.tab_buttons["recent"].setAccessibleDescription(tr("tab.history_hint", lang))
        if index == 1:
            if self.radio.network == "ysf":
                self.spectrum_view.set_bars(self.ysf_spectrum_bars(), lang)
                return
            self.update_board_talkgroups()
            self.spectrum_view.set_bars(spectrum_bars(self.board, self.spectrum_talkgroups()), lang)

    # ------------------------------------------------------ YSF-Favoriten (0.2.1.302)
    @property
    def ysf_room_book(self):
        book = getattr(self, "_ysf_room_book", None)
        if book is None:
            from carendmr.ysf.rooms import YsfRoomBook

            book = self._ysf_room_book = YsfRoomBook(self.settings.path.parent.parent)
        return book

    def ysf_favorite_help(self):
        """Weltliste und Raumliste für „Neu …“/„Räume …“ auf der Favoritenseite."""
        from carendmr.digifunk.net_favorites import YsfFavoriteHelp

        backend = self.radio.backend
        return YsfFavoriteHelp(getattr(backend, "hosts", None), self.ysf_room_book)

    # ------------------------------------------------------ YSF-Spektrum (0.2.1.294)
    @property
    def ysf_dashboard(self):
        watcher = getattr(self, "_ysf_dashboard", None)
        if watcher is None:
            from carendmr.ysf.dashboard import DashboardWatcher

            watcher = self._ysf_dashboard = DashboardWatcher()
        return watcher

    def ysf_spectrum_bars(self) -> list:
        """Räume des verbundenen Reflektors; Dashboard nur abfragen, solange das Spektrum sichtbar ist."""
        from carendmr.digifunk.ysf_spectrum import ysf_spectrum_bars
        from carendmr.ysf.dashboard import dashboard_for

        backend = self.radio.backend
        link = getattr(backend, "connected_reflector", None)
        channel = self.radio.channel
        if link is None:
            number = int(channel.talkgroup) if channel is not None else 0
            return [] if not number else ysf_spectrum_bars(None, reflector=number)
        number, options = link
        try:
            current = backend.current()
        except Exception:
            current = None
        talker = current.callsign if current is not None else None
        talker_room = getattr(current, "room", None) if current is not None else None
        base = dashboard_for(number)
        snapshot = elapsed = None
        if base is not None:
            watcher = self.ysf_dashboard
            watcher.poll(base)
            snapshot = watcher.snapshot(base)
            elapsed = watcher.age()
            if snapshot is not None and elapsed is not None and elapsed > 180:
                snapshot = None                      # zu alt: lieber ehrlich „ohne Räume“
            if snapshot is not None:                 # Raumliste für die Favoriten mitnehmen (0.2.1.302)
                try:
                    if not self.ysf_room_book.cached(number):
                        self.ysf_room_book.remember(number, snapshot)
                except Exception as error:
                    _log.warning("YSF-Raumliste nicht übernommen: %s", error)
        return ysf_spectrum_bars(snapshot, reflector=number, options=options, talker=talker,
                                 elapsed=elapsed or 0.0, talker_room=talker_room,
                                 own_room=getattr(channel, "room", None) if channel is not None else None)

    def ask_spectrum_switch(self, talkgroup: int) -> None:
        """Balken angetippt: nachfragen, dann hinwechseln wie bei „Hinwechseln“ (Rückweg „zurück“)."""
        from carendmr.digifunk.pages import back_label

        if self.radio.network == "ysf":              # Raum antippen = hinwechseln (0.2.1.303)
            self.ask_room_switch(talkgroup)
            return
        current = self.radio.channel
        lang = self.language
        if current is not None and current.call_type == "group" and current.talkgroup == talkgroup:
            self.show_message(tr("spec.here", lang, tg=talkgroup))
            return
        if self.settings.settings.spectrum_confirm and \
                not ConfirmDialog.ask(self, lang, tr("spec.confirm", lang, tg=talkgroup)):
            return                                   # Rückfrage abschaltbar (0.2.1.287)
        self.radio.visit_talkgroup(talkgroup)
        back = self.radio.return_channel
        self.show_message(tr("cb.visiting", lang, talkgroup=talkgroup, back=back_label(back))
                          if back is not None else f"TG {talkgroup}")

    def ask_room_switch(self, room: int) -> None:
        """YSF: Raum im Wasserfall angetippt → nachfragen → vorübergehend hinwechseln (Rückweg „zurück“).

        Reflektor ohne Raumdaten (ein Balken): nur den Stand ansagen."""
        from carendmr.digifunk.pages import ysf_room_text

        lang = self.language
        bar = next((b for b in self.spectrum_view.bars if b.talkgroup == room), None)
        if bar is None:
            return
        if bar.kind != "room":
            self.show_message(bar.describe(lang))
            return
        current = self.radio.channel
        text = ysf_room_text(room, bar.name, lang)
        if current is not None and current.room == room:
            self.show_message(tr("ysf.room.here", lang, room=text))
            return
        if self.settings.settings.spectrum_confirm and \
                not ConfirmDialog.ask(self, lang, tr("ysf.room.confirm", lang, room=text)):
            return                                   # Rückfrage abschaltbar wie bei DMR
        self.radio.visit_room(room, bar.name)
        self.show_message(tr("ysf.room.switched", lang, room=text))

    def set_scanner(self, enabled: bool) -> None:
        """Scanner ein/aus (Taste „Scanner“, Seite Aktivität); braucht den Feed (0.2.1.265)."""
        self.update_board_talkgroups(force=True)
        self.feed_hub.need("scan", enabled)
        event = self.scanner.set_enabled(enabled)
        self.show_message(tr("scan.on" if enabled else "scan.off", self.language))
        if event is not None:
            self.scan_notice(event)

    def scan_notice(self, event) -> None:
        from carendmr.digifunk.pages import back_label

        lang = self.language
        if event.kind == "jump":
            state = self.board.state(event.channel.talkgroup)
            station = state.active.station if state.active is not None else ""
            self.show_message(tr("scan.jump", lang, channel=event.channel.label(), station=station))
        else:
            self.show_message(tr("scan.back", lang, channel=back_label(event.channel)))

    def run_scanner(self, status) -> None:
        if self.feed_hub.running:
            self.update_board_talkgroups()      # Favoriten können sich ändern
        if not self.scanner.enabled:
            return
        if self.quiet_round():
            return                              # Scanner pausiert auf der TG der Runde (0.2.1.380)
        try:
            event = self.scanner.tick(status)
        except Exception as error:
            _log.warning("Scanner: %s", error)
            return
        if event is not None:
            self._auto_switch = True              # Scanner: automatisch (0.2.1.288)
            self.scan_notice(event)

    # ------------------------------------------------------ Web-Verwaltung (0.2.1.269)
    def setup_web(self) -> None:
        from carendmr.digifunk.web import DigiFunkWebApp, WebBridge, WebServer

        root = self.settings.path.parent.parent

        def adif_path():
            logbook = self.radio.logbook()
            return logbook.adif_path if logbook is not None else None

        def on_settings() -> None:
            self.callwatch.sync()
            self.sync_activity_feed()

        self.web_bridge = WebBridge(status=self.web_status, favorites=self.favorites_editor,
                                    select_talkgroup=self.radio.select_talkgroup,
                                    blocklist=self.radio.blocklist, watchlist=self.callwatch.watchlist,
                                    settings=self.settings, on_settings=on_settings, adif_path=adif_path)
        self.web_app = DigiFunkWebApp(root, self.web_bridge)
        self.web_server = WebServer(self.web_app)
        self.setup_studio()
        self.sync_web()

    # ------------------------------------------------------ DigiFunk Studio (0.2.1.337)
    def setup_studio(self) -> None:
        from carendmr.digifunk.studio import StudioBridge
        from carendmr.digifunk.menu_services import FavoritesEditor

        self._studio_published = 0.0
        try:
            active = self.station_book().active()
            self._studio_station = active.callsign if active is not None else ""
        except Exception:
            self._studio_station = ""

        def favorites(network: str):
            service = self.radio.favorites_service
            if service is None:
                raise RuntimeError("Favoriten sind nicht verfügbar.")
            lookup = self.radio.backend.channel_name if network == self.radio.network else None
            defaults = self.radio.default_channels() if network == self.radio.network else None
            return FavoritesEditor(service, network, lookup, defaults=defaults)

        def select(network: str, index: int) -> None:
            channels = favorites(network).favorites()
            if not 0 <= index < len(channels):
                raise ValueError("Diesen Favoriten gibt es nicht mehr.")
            self.radio.select(channels[index], network=network)

        def set_muted(muted: bool) -> None:
            if self.radio.backend.muted() != muted:
                self.radio.toggle_mute()

        def tg_search(text: str) -> list:
            names = self.tg_names
            return names.search(text) if names is not None and hasattr(names, "search") else []

        self.web_app.studio.bridge = StudioBridge(
            call=self.web_bridge.call, settings=self.settings, apply_settings=self.apply_studio_settings,
            favorites=favorites, networks=lambda: tuple(self.radio.networks), select=select,
            tune=self.radio.select_talkgroup, use_network=self.go_network,
            set_volume=self.radio.set_volume, set_muted=set_muted, tg_search=tg_search,
            version=get_version(), care=self.studio_care_bridge(), desk=self.studio_desk_bridge(),
            more=self.studio_more_bridge())

    # ------------------------------------------------------ DigiFunk Studio Stufe 3 (0.2.1.339)
    def studio_desk_bridge(self):
        """PC und Logbuch im Browser: Logbuch, Statistik, Karte, Aufnahmen, Abgleich mit dem Desktop."""
        from carendmr.digifunk.studio_desk import DeskBridge

        def station_info():
            logbook = self.radio.logbook()
            return getattr(logbook, "station_info", None) if logbook is not None else None

        def logbooks():
            books = getattr(self.radio, "all_logbooks", None)
            return books() if books is not None else ()

        def recorder():
            get = getattr(self.radio, "recorder", None)
            return get() if get is not None else None

        return DeskBridge(root=self.settings.path.parent.parent, logbooks=logbooks, station_info=station_info,
                          recorder=recorder)

    # ------------------------------------------------------ Studio: Runden, Aktivität, QSO (0.2.1.341)
    def studio_more_bridge(self):
        """Wie die Kacheln am Gerät: Runden, Aktivität mit Spektrum, QSO-Ansicht im Cockpit."""
        from carendmr.digifunk.studio_more import FEED_LEASE_SECONDS, MoreBridge

        def need_feed() -> None:          # Feed, solange der Browser „Aktivität“ abfragt
            self._studio_feed_until = time.monotonic() + FEED_LEASE_SECONDS
            if not self._studio_feed_on:
                self._studio_feed_on = True
                self.update_board_talkgroups(force=True)
                self.feed_hub.need("studio", True)

        def network() -> str:
            status = self._last_status
            return str(getattr(status, "network", "") or "")

        def current():
            status = self._last_status
            if status is None:
                return None
            if status.current is not None and not status.transmitting:
                return status.current
            return status.recent[0] if status.recent else None

        def station_info():
            logbook = self.radio.logbook()
            return getattr(logbook, "station_info", None) if logbook is not None else None

        return MoreBridge(rounds_store=self.rounds.store, rounds_next=self.rounds.next_start, board=self.board,
                          channels=self.radio.favorites, network=network,
                          scanner_enabled=lambda: self.scanner.enabled, set_scanner=self.set_scanner,
                          select=self.radio.select, feed_state=lambda: self.feed_hub.state, need_feed=need_feed,
                          spectrum=lambda: tuple(self.spectrum_talkgroups(self.radio.favorites())),
                          channel_name=self.radio.backend.channel_name, logbook=self.radio.logbook,
                          station_info=station_info, current=current, visit=self.studio_visit)

    def studio_visit(self, talkgroup: int) -> str:
        """Spektrum-Balken im Browser angeklickt (0.2.1.342): wie am Gerät vorübergehend hinwechseln.

        Der Klick im Browser ist die Rückfrage (dort per Nachfrage, wenn „erst fragen“ an ist)."""
        from carendmr.digifunk.pages import back_label

        lang = self.language
        current = self.radio.channel
        if current is not None and current.call_type == "group" and current.talkgroup == talkgroup:
            return tr("spec.here", lang, tg=talkgroup)
        self.radio.visit_talkgroup(talkgroup)
        back = self.radio.return_channel
        text = (tr("cb.visiting", lang, talkgroup=talkgroup, back=back_label(back))
                if back is not None else f"TG {talkgroup}")
        self.show_message(text)
        return text

    def studio_feed_tick(self) -> None:
        """Feed für die Aktivität im Browser wieder abschalten, wenn niemand mehr fragt."""
        if self._studio_feed_on and time.monotonic() > self._studio_feed_until:
            self._studio_feed_on = False
            self.feed_hub.need("studio", False)

    # ------------------------------------------------------ DigiFunk Studio Stufe 2 (0.2.1.338)
    def studio_care_bridge(self):
        """Pflege im Browser: Leute, Stationen, WLAN, Tasten, Sicherung, Verlauf."""
        from carendmr.digifunk.bindings import BUTTONS, CASE_BUTTONS
        from carendmr.digifunk.friends import suggest_name
        from carendmr.digifunk.studio_care import CareBridge
        from carendmr.digifunk.studio_journal import ChangeJournal

        root = self.settings.path.parent.parent
        self.studio_journal = ChangeJournal(root)
        self._auto_backup_day = ""

        def last_seen(callsign: str, dmr_id: int):
            for watch in (self.friendwatch, self.callwatch):
                seen = watch.last_seen(callsign, dmr_id)
                if seen is not None:
                    return seen
            return None

        def sync_people() -> None:
            self.friendwatch.sync()
            self.callwatch.sync()

        def bindings():
            if self.bindings is None:
                self.bindings = KeyBindings(root)
            return self.bindings

        def radio_busy() -> str:
            status = self._last_status
            if status is not None and getattr(status, "transmitting", False):
                return "transmitting"
            if status is not None and status.state in ("connected", "connecting"):
                return "connected"
            return ""

        def wifi_changed() -> None:
            self._wifi_checked = 0.0

        def switch_station(station_id: str) -> None:
            self.station_book().request_switch(station_id)
            _log.info("Studio: Stationswechsel angefordert – Neustart")
            QTimer.singleShot(1500, self.restart_program)      # Antwort geht vorher an den Browser

        return CareBridge(
            journal=self.studio_journal, reload=self.studio_reload, language=lambda: self.language,
            friends=self.friendwatch.watchlist, watch=self.callwatch.watchlist, block=self.radio.blocklist,
            sync_people=sync_people, last_seen=last_seen, suggest_name=lambda text: suggest_name(root, text),
            stations=self.station_book, switch_station=switch_station,
            wifi=self.wifi, radio_busy=radio_busy, wifi_changed=wifi_changed, bindings=bindings,
            buttons=lambda: CASE_BUTTONS if self.panel_has_expanders() else BUTTONS,
            knob_reverse=lambda: self.settings.settings.knob_reverse,
            set_knob_reverse=lambda value: self.settings.update(knob_reverse=value),
            packages=self.package_service,
            restart=lambda: QTimer.singleShot(1500, self.restart_program))   # Antwort geht vorher raus

    def studio_reload(self, areas) -> bool:
        """Nach Rückgängig/Paket aus dem Studio die Dienste neu lesen (Qt-Thread); True = Neustart nötig."""
        from dataclasses import fields

        areas = set(areas)
        if "settings" in areas:
            old = self.settings.settings
            self.settings.settings = self.settings._load()
            new = self.settings.settings
            changed = {f.name: getattr(new, f.name) for f in fields(new)
                       if getattr(old, f.name) != getattr(new, f.name)}
            if changed:
                self.apply_studio_settings(changed)
        if areas & {"dmr", "ysf"} and hasattr(self.radio.favorites_service, "reload"):
            self.radio.favorites_service.reload()
        if "friends" in areas:
            self.friendwatch.watchlist.reload()
            self.friendwatch.sync()
        if "watch" in areas:
            self.callwatch.watchlist.reload()
            self.callwatch.sync()
        if "block" in areas and self.radio.blocklist is not None:
            self.radio.blocklist.reload()
        if "keys" in areas and self.bindings is not None:
            self.bindings.load()
        self.refresh()
        return "station" in areas

    def auto_backup_tick(self, now: datetime | None = None) -> bool:
        """Einmal am Tag ab 3 Uhr eine Gerätesicherung (letzte 7 bleiben, 0.2.1.338)."""
        now = now or datetime.now()
        today = now.strftime("%Y-%m-%d")
        if now.hour < 3 or getattr(self, "_auto_backup_day", today) == today:
            return False
        status = self._last_status
        if status is not None and getattr(status, "transmitting", False):
            return False
        service = self.package_service()
        if service is None:
            return False
        self._auto_backup_day = today
        if service.last_auto_day() == today:
            return False
        try:
            info = service.auto_backup()
        except Exception as error:
            _log.warning("Automatische Sicherung fehlgeschlagen: %s", error)
            return False
        _log.info("Automatische Sicherung: %s", info.path.name)
        return True

    def apply_studio_settings(self, changes: dict) -> None:
        """Nach einer Änderung im Studio nachziehen, was am Gerät die Seite täte (Qt-Thread)."""
        keys = set(changes)
        if keys & {"voice_enabled", "voice_wake_word", "voice_echo", "voice_feedback"}:
            try:
                self.voice_settings_changed()
            except Exception as error:      # gespeichert ist es trotzdem
                _log.warning("Sprachassistent: %s", error)
        if keys & {"rx_bass_db", "rx_treble_db"}:
            from carendmr.digifunk import rx_output

            rx_output.set_tone(self.settings.settings.rx_bass_db, self.settings.settings.rx_treble_db)
        if "watch_enabled" in keys:
            self.callwatch.sync()
        if "activity_always" in keys:
            self.sync_activity_feed()
        if "main_tab" in keys:
            self.set_main_tab(self.settings.settings.main_tab)
        _log.info("Studio: Einstellungen geändert: %s", ", ".join(sorted(keys)))

    def studio_snapshot(self) -> dict:
        """Live-Zustand für den Browser (Qt-Thread, höchstens einmal je Sekunde)."""
        from carendmr.digifunk.studio import channel_dict, heard_dict

        lang = self.language
        status = self._last_status
        root = self.settings.path.parent
        revisions = {}
        for key, name in (("settings", self.settings.path.name), ("dmr", "box_favorites.local.json"),
                          ("ysf", "digifunk_ysf_favorites.local.json")):
            try:
                revisions[key] = (root / name).stat().st_mtime_ns
            except OSError:
                revisions[key] = 0
        snapshot = {"version": get_version(), "station": self._studio_station,
                    "networks": list(self.radio.networks), "rev": revisions}
        if status is not None:
            state_text = tr(f"state.{status.state}", lang) if status.state in (
                "disconnected", "connecting", "connected", "transmitting", "error") else status.state
            snapshot.update({
                "network": status.network, "state": status.state, "state_text": state_text,
                "message": status.message, "channel": channel_dict(status.channel),
                "transmitting": bool(status.transmitting), "current": heard_dict(status.current),
                "recent": [heard_dict(h) for h in status.recent], "volume": int(status.volume),
                "muted": bool(status.muted), "blocked": bool(status.blocked)})
        report = self.link_report
        if report is not None:
            snapshot["link"] = {"color": report.color, "text": self.link_text(report, lang)}
        wifi = self._wifi_state
        snapshot["wifi"] = {"ssid": wifi.ssid, "profile": wifi.profile, "signal": wifi.signal}
        journal = getattr(self, "studio_journal", None)
        if journal is not None:
            last = journal.last()
            revisions["history"] = last["id"] if last else 0
            snapshot["last_change"] = last
        return snapshot

    def publish_studio(self) -> None:
        import time

        if not self.web_server.running or time.monotonic() - self._studio_published < 1.0:
            return
        self._studio_published = time.monotonic()
        try:
            journal = getattr(self, "studio_journal", None)
            if journal is not None:
                journal.scan(self.language)           # Änderungen am Gerät in den Verlauf
            self.web_app.studio.hub.publish(self.studio_snapshot())
        except Exception as error:     # Anzeige im Browser darf den Funk nie stören
            _log.warning("Studio-Zustand: %s", error)

    def web_control(self):
        """Für die Einstellungsseite: Zustand, Adressen, Kennwort, ein/aus."""
        from types import SimpleNamespace

        from carendmr.digifunk.web import addresses

        def set_password(text: str) -> None:
            self.web_app.auth.set_password(text)
            clear = getattr(self.web_app.sessions, "clear", None)
            if callable(clear):                  # neues Kennwort beendet alle Anmeldungen (0.2.1.444)
                clear()

        return SimpleNamespace(running=lambda: self.web_server.running,
                               configured=self.web_app.auth.is_configured,
                               addresses=lambda: addresses(self.web_server.port, self.mdns.name),
                               error=lambda: self.web_server.error,
                               set_password=set_password, sync=self.sync_web,
                               pair=lambda: (self.web_app.studio.pairing.create(),
                                             addresses(self.web_server.port, self.mdns.name)))

    def sync_web(self) -> bool:
        """Web-Verwaltung nach Einstellung starten/stoppen; True = läuft."""
        wanted = bool(self.settings.settings.web_enabled) and self.web_app.auth.is_configured()
        if wanted and not self.web_server.running:
            self.web_server.start()
        elif not wanted and self.web_server.running:
            self.web_server.stop()
        return self.web_server.running

    def favorites_editor(self):
        from carendmr.digifunk.menu_services import FavoritesEditor

        service = self.radio.favorites_service
        if service is None:
            raise RuntimeError("Favoriten sind nicht verfügbar.")
        return FavoritesEditor(service, self.radio.network, self.radio.backend.channel_name,
                               defaults=self.radio.default_channels())

    def web_status(self) -> dict:
        """Zustand für die Übersicht im Browser (Qt-Thread)."""
        from carendmr.version import get_version

        lang = self.language
        status = self._last_status
        result = {"Version": get_version()}
        if status is None:
            return result
        result["Verbindung"] = tr(f"state.{status.state}", lang) if status.state in (
            "disconnected", "connecting", "connected", "transmitting", "error") else status.state
        if status.channel is not None:
            result["Kanal"] = f"{status.channel.label()} · TS{status.channel.timeslot}"
        if status.current is not None:
            result["Spricht gerade"] = f"{status.current.callsign} {status.current.name}".strip()
        if status.recent:
            result["Zuletzt gehört"] = ", ".join(h.callsign for h in status.recent)
        if self.scanner.enabled:
            result["Scanner"] = "ein"
        return result

    def sync_activity_feed(self) -> None:
        """„Immer mitschreiben“: Feed dauerhaft für den Wasserfall (0.2.1.266, Vorgabe aus)."""
        on = bool(self.settings.settings.activity_always)
        if on:
            self.update_board_talkgroups(force=True)
        self.feed_hub.need("always", on)

    def activity_page(self, parent):
        """Favoriten → Aktivität / Scanner; der Feed läuft, solange die Seite offen ist."""
        from carendmr.digifunk import pages

        self.update_board_talkgroups(force=True)
        self.feed_hub.need("activity", True)
        page = pages.ActivityPage(parent, self.language, self.board, self.radio.favorites,
                                  on_select=self.radio.select, scanner_enabled=lambda: self.scanner.enabled,
                                  set_scanner=self.set_scanner, feed_state=lambda: self.feed_hub.state,
                                  settings=self.settings, on_always=self.sync_activity_feed,
                                  channel_name=self.radio.backend.channel_name)
        page.finished.connect(lambda _result: self.feed_hub.need("activity", False))
        return page

    def report_watch(self) -> None:
        """Meldungen „Station spricht gerade“ der Beobachtungsliste zeigen/sprechen (0.2.1.263)."""
        for seen in self.callwatch.take_hits():
            name = f"{seen.station()} {seen.name}".strip()
            text = tr("watch.hit", self.language, station=name, tg=seen.talkgroup,
                      tgname=f" {seen.talkgroup_name}" if seen.talkgroup_name else "")
            if self.hold_notice(text):
                continue                        # in der Runde: kein Hinweis, kein „Hinwechseln“
            self.round_notice(text)
            self.offer_talkgroup(seen.talkgroup)
        friendwatch = getattr(self, "friendwatch", None)
        for seen in friendwatch.take_hits() if friendwatch is not None else ():
            friend = friendwatch.watchlist.find(seen.source_id, seen.callsign)
            name = friend.label() if friend is not None else seen.station()
            text = tr("friends.hit", self.language, station=name, tg=seen.talkgroup,
                      tgname=f" {seen.talkgroup_name}" if seen.talkgroup_name else "")
            if self.hold_notice(text):
                continue
            self.round_notice(text)
            self.offer_talkgroup(seen.talkgroup)

    def report_private_calls(self) -> None:
        """Ruf-Hinweis (Wunsch Axel 26.12.2026, 0.2.1.443): Privatruf an die eigene ID, während eine
        TG läuft → ansagen und fragen „DL1ABC ruft dich privat. Antworten?“ (Ja/Nein, nach
        ``PRIVATE_ASK_SECONDS`` gilt Nein). Ja = Privatruf zurück, „zurück“ führt zur TG.
        Beim Senden keine Rückfrage, nur Meldung mit Knopf „Antworten“."""
        if getattr(self, "_private_asking", False):
            return
        take = getattr(self.radio, "take_private_calls", None)
        calls = take() if callable(take) else ()
        if not calls:
            return
        call, lang = calls[-1], self.language
        text = tr("private.hit", lang, station=call.station())
        _log.info("Ruf-Hinweis: %s", text)
        if self.speech is not None and self.settings.settings.voice_feedback != "display":
            self.speech.say(text, lang)
        if self.radio.status().transmitting:
            self.show_message(text, seconds=PRIVATE_ASK_SECONDS)
            self.offer_private(call)
            return
        self._private_asking = True
        try:
            yes = ConfirmDialog.ask(self, lang, text, timeout_seconds=PRIVATE_ASK_SECONDS)
        finally:
            self._private_asking = False
        if yes:
            self.answer_private(call)

    def answer_private(self, call) -> None:
        from carendmr.digifunk.pages import call_private_text

        channel = self.radio.call_private(call.source_id, call.callsign)
        self.show_message(call_private_text(self.radio, channel, self.language), seconds=10.0)

    def offer_private(self, call) -> None:
        """Knopf „Antworten: DL1ABC“ neben der Meldung (wie „Hinwechseln“)."""
        self._offer_talkgroup = None
        self._offer_private = call
        label = tr("private.go", self.language, station=call.station())
        self.go_button.setText(label)
        self.go_button.setAccessibleName(label)
        self.go_button.show()

    def listening_talkgroup(self) -> int:
        """TG, auf der man gerade zuhört (0 = keine Gruppe, YSF). Auch aus dem Feed-Thread gelesen:
        nur ein Blick auf den eingestellten Kanal, nichts wird verändert (0.2.1.344)."""
        radio = getattr(self, "radio", None)
        channel = getattr(radio, "channel", None) if radio is not None else None
        if channel is None or getattr(channel, "call_type", "") != "group":
            return 0
        if getattr(radio, "network", "dmr") != "dmr":
            return 0
        return int(getattr(channel, "talkgroup", 0) or 0)

    def offer_talkgroup(self, talkgroup: int) -> None:
        """Knopf „Hinwechseln: TG …“ zeigen, solange die Meldung steht (nicht, wenn schon dort)."""
        current = self.radio.channel
        if talkgroup <= 0 or (current is not None and current.call_type == "group"
                              and current.talkgroup == talkgroup):
            self.clear_offer()
            return
        self._offer_talkgroup = int(talkgroup)
        self._offer_private = None
        self.go_button.setText(tr("watch.go", self.language, tg=talkgroup))
        self.go_button.setAccessibleName(tr("watch.go", self.language, tg=talkgroup))
        self.go_button.show()

    def clear_offer(self) -> None:
        self._offer_talkgroup = None
        self._offer_private = None
        button = getattr(self, "go_button", None)     # vor dem Aufbau der Ansicht noch nicht da
        if button is not None:
            button.hide()

    def go_to_offer(self) -> None:
        """Auf die angebotene TG wechseln – mit Rückweg (Taste „zurück“) wie beim Rückruf."""
        from carendmr.digifunk.pages import back_label

        talkgroup = self._offer_talkgroup
        private = getattr(self, "_offer_private", None)
        self.clear_offer()
        if private is not None:                 # Ruf-Hinweis: privat zurückrufen (0.2.1.443)
            self.answer_private(private)
            return
        if talkgroup is None:
            return
        self.radio.visit_talkgroup(talkgroup)
        back = self.radio.return_channel
        self.show_message(tr("cb.visiting", self.language, talkgroup=talkgroup,
                             back=back_label(back)) if back is not None else f"TG {talkgroup}")

    def open_page(self, key: str) -> bool:
        """Seite zeigen; True, wenn sie mit „Zurück“ verlassen wurde (→ Menü)."""
        page = self.build_page(key)
        if page is None:
            self.show_message(tr("not_available", self.language))
            return False
        page.show_fullscreen_like(self)
        result = page.exec()
        self.refresh()
        return result == QDialog.DialogCode.Rejected

    # ------------------------------------------------------------- WLAN (0.2.1.336)
    def wifi_tick(self) -> None:
        """Ergebnis der WLAN-Abfrage abholen, alle ``WIFI_REFRESH_SECONDS`` neu fragen."""
        import time

        done = self._wifi_job.take_result()
        if done is not None and not done[2] and done[1] is not None:
            self._wifi_state = done[1]
        now = time.monotonic()
        if now - self._wifi_checked >= WIFI_REFRESH_SECONDS and self._wifi_job.start("wifi", self.wifi.state):
            self._wifi_checked = now
        self.mdns_tick(now)

    def mdns_tick(self, now: float) -> None:
        """Name im Heimnetz prüfen: nach Start, nach WLAN-Wechsel, sonst selten (0.2.1.340)."""
        ssid = self._wifi_state.ssid or ""
        if self._mdns_ssid is not None and ssid != self._mdns_ssid and ssid:
            self._mdns_due = min(self._mdns_due, now + MDNS_AFTER_SWITCH_SECONDS)
        self._mdns_ssid = ssid
        done = self._mdns_job.take_result()
        if done is not None and not done[2]:
            result = done[1]
            if result == "fixed":
                _log.info("Name im Heimnetz wiederhergestellt: %s", self.mdns.name)
                self._mdns_warned = False
            elif result == "conflict" and not self._mdns_warned:
                self._mdns_warned = True
                _log.warning("Name im Heimnetz ist %s statt %s", self.mdns.name, self.mdns.expected())
                self.show_message(tr("mdns.conflict", self.language, name=self.mdns.name))
            elif result == "ok":
                self._mdns_warned = False
        if ssid and now >= self._mdns_due and self._mdns_job.start("mdns", self.mdns.check):
            self._mdns_due = now + MDNS_EVERY_SECONDS

    def wifi_state(self):
        return self._wifi_state

    def wifi_text(self, lang: str) -> tuple[str, str]:
        """(Balken für die Statuszeile, Name für den Screenreader)."""
        from carendmr.digifunk.wifi_profiles import signal_bars

        state = self._wifi_state
        if not self.wifi.available():
            return "", ""
        if not state.ssid:
            return "✕", tr("wifi.status_none", lang)
        name = state.profile or state.ssid
        signal = f"{state.signal} %" if state.signal is not None else "?"
        return signal_bars(state.signal), tr("wifi.status", lang, name=name, signal=signal)

    def render_clock(self, lang: str) -> None:
        bars, name = self.wifi_text(lang)
        clock = datetime.now().strftime("%H:%M")
        self.clock_label.setText(f"{bars}  {clock}" if bars else clock)
        self.clock_label.setAccessibleName(f"{name}, {clock}" if name else clock)

    def wifi_guard(self) -> bool:
        """Vor einem WLAN-Wechsel: nicht beim Senden; bei Funkverbindung nachfragen."""
        status = self._last_status
        if status is not None and getattr(status, "transmitting", False):
            self.show_message(tr("wifi.busy", self.language))
            modal = QApplication.activeModalWidget()
            if modal is not None and hasattr(modal, "show_message"):
                modal.show_message(tr("wifi.busy", self.language))
            return False
        if status is not None and status.state in ("connected", "connecting"):
            parent = QApplication.activeModalWidget() or self
            return ConfirmDialog.ask(parent, self.language,
                                     tr("wifi.confirm_switch", self.language, network=status.network.upper()))
        return True

    def open_wifi(self, start_new: bool = False) -> None:
        from carendmr.digifunk import pages

        if not self.wifi.available():
            self.show_message(tr("wifi.missing", self.language))
            return
        if QApplication.activeModalWidget() is not None:
            return
        page = pages.WifiPage(self, self.language, self.wifi, guard=self.wifi_guard, start_new=start_new)
        page.show_fullscreen_like(self)
        page.exec()
        self._wifi_checked = 0.0              # gleich neu fragen
        self.refresh()

    def check_wifi_at_start(self) -> None:
        """45 s nach dem Start ohne Netz: „Kein bekanntes WLAN – Netz wählen?“ (wie die Box)."""
        state = self._wifi_state
        if state.connected or state.ssid or QApplication.activeModalWidget() is not None:
            return
        _log.info("Kein bekanntes WLAN nach dem Start – frage nach einem Netz")
        if ConfirmDialog.ask(self, self.language, tr("wifi.ask_at_start", self.language)):
            self.open_wifi(start_new=True)

    def device_mode_switch(self):
        """Schalter Gerätebetrieb (E11); teilt sich den Autostart mit der Seite System."""
        from carendmr.digifunk.device_mode import DeviceMode

        return DeviceMode(autostart=self.autostart)

    def request_setup(self) -> None:
        """Ersteinrichtung beim Neustart zeigen (vor dem Funkkern, 0.2.1.223)."""
        self.settings.update(setup_requested=True)
        self.restart_program()

    def restart_program(self) -> None:
        self._restart_requested = True
        self.close()

    def press_button(self, button: str, press: str = "short") -> None:
        """Taste des Bedienfelds → belegte Funktion."""
        if self.bindings is None:
            self.bindings = KeyBindings(self.settings.path.parent.parent)
        self.trigger(self.bindings.action_for(button, press))

    # ---------------------------------------------------------- Bedienfeld
    PANEL_ACTIONS_IN_DIALOG = (Action.VOLUME_UP, Action.VOLUME_DOWN, Action.MUTE)

    def panel_tick(self) -> None:
        if self.panel is None:
            return
        self.panel.logic.reverse = self.settings.settings.knob_reverse
        for event in self.panel.poll():
            # Nicht hier ausführen: Öffnet ein Ereignis das Menü (exec), liefe dieser
            # Zeitgeber erst nach dem Schließen weiter – das Menü bliebe für den
            # Drehregler taub (Pi-Test 06.12.2026). Über die Ereignisschleife läuft
            # der Zeitgeber auch während eines offenen Menüs weiter.
            QTimer.singleShot(0, lambda e=event: self._dispatch_panel_event(e))
        brightness = self.settings.settings.led_brightness
        if brightness != getattr(self, "_led_brightness", None):   # 0.2.1.316
            self._led_brightness = brightness
            self.panel.set_brightness(brightness)
        status = self._last_status
        if status is not None:
            self.panel.update_leds(status.state, status.transmitting, status.current is not None)

    def _dispatch_panel_event(self, event: PanelEvent) -> None:
        try:
            self.handle_panel_event(event)
        except Exception:
            _log.exception("Bedienfeld-Ereignis %s", event)

    def browse_entries(self) -> list:
        """Drehliste der Hauptansicht: „Menü“ und alle Favoriten, im Kreis (Wunsch 06.12.)."""
        return [BROWSE_MENU, *self.radio.favorites()]

    def browse(self, steps: int):
        """Drehregler in der Hauptansicht: Eintrag nur markieren, Drücken führt ihn aus.

        Die Liste läuft im Kreis: Menü → 91 → 9990 → 262 → 2623 → Menü …
        Ohne Markierung beginnt das Drehen beim verbundenen Favoriten.
        """
        import time

        entries = self.browse_entries()
        keys = [_browse_key(entry) for entry in entries]
        now = time.monotonic()
        base = self._browse if self._browse is not None and now < self._browse_until else self.radio.channel
        key = _browse_key(base) if base is not None else None
        index = keys.index(key) if key in keys else 0
        self._browse = entries[(index + steps) % len(entries)]
        self._browse_until = now + BROWSE_SECONDS
        if self._browse is BROWSE_MENU:
            text = tr("browse_menu", self.language)
        else:
            text = tr("browse", self.language, channel=self._browse.label())
        self.show_message(text, seconds=BROWSE_SECONDS)
        self._mark_menu_button(self._browse is BROWSE_MENU)
        return self._browse

    def _mark_menu_button(self, marked: bool) -> None:
        if self.menu_button.property("marked") != marked:
            self.menu_button.setProperty("marked", marked)
            self.menu_button.style().unpolish(self.menu_button)
            self.menu_button.style().polish(self.menu_button)

    def confirm_browse(self) -> bool:
        """Markierten Eintrag ausführen (Menü öffnen oder Favorit verbinden).

        False, wenn nichts (mehr) markiert ist.
        """
        import time

        entry, self._browse = self._browse, None
        self._mark_menu_button(False)
        if entry is None or time.monotonic() >= self._browse_until:
            return False
        self.message_label.clear()
        self._message_until = 0.0
        if entry is BROWSE_MENU:
            self.trigger(Action.MENU)
            return True
        self.radio.select(entry)
        self.refresh()
        return True

    def go_home(self) -> None:
        """Alle offenen Fenster (Menü, Seiten, Auswahl, Rückfrage) schließen → Hauptansicht.

        Die Fenster laufen ineinander geschachtelt (``exec``); ``_go_home`` sorgt dafür,
        dass ``open_menu`` das Menü danach nicht wieder öffnet. Einstellungen sind schon
        beim Ändern gespeichert, auch ein gerade bewegter Schieberegler.
        """
        self._go_home = True
        for _ in range(20):                     # Schutz gegen Endlosschleife
            modal = QApplication.activeModalWidget()
            if modal is None or modal is self:
                break
            if isinstance(modal, QDialog):
                modal.reject()
            else:
                modal.close()
        self.refresh()

    def handle_panel_event(self, event: PanelEvent) -> None:
        """Bedienfeld → dieselben Wege wie Touch und Tastatur.

        Hauptansicht: Drehen markiert „Menü“ oder einen Favoriten, kurz Drücken
        öffnet bzw. verbindet ihn (ohne Markierung: Menü), lang oder doppelt
        Drücken öffnet das Menü.
        In Menü und Seiten: Drehen wandert wie Pfeil hoch/runter, kurz drückt die
        markierte Schaltfläche, doppelt geht eine Ebene zurück, lang schließt alles
        und führt in die Hauptansicht (Wunsch 06.12.2026). PTT gilt immer.
        """
        _log.info("Bedienfeld: %s %s %s", event.kind, event.name, event.press or event.steps)
        if event.kind == "ptt":
            if event.press == "down":
                self.ptt_down()
            else:
                self.ptt_up()
            return
        if event.kind == "chord":
            self.request_desktop()               # R1 + R6 bzw. F1 + F9 gehalten (E11), überall
            return
        modal = QApplication.activeModalWidget()
        if modal is None:
            if event.kind == "rotate":
                self.browse(event.steps)
            elif event.kind == "knob":
                if event.press == "short" and self.confirm_browse():
                    return
                self._browse = None
                self._mark_menu_button(False)
                self.trigger(Action.MENU)
            elif event.kind == "button":
                self.press_button(event.name, event.press)
            return
        focus = modal.focusWidget()
        if event.kind == "rotate":
            if isinstance(focus, LevelSlider) and focus.editing:
                focus.step_by(event.steps)      # Schieberegler im Ändern-Modus: Drehen stellt
                return
            key = Qt.Key.Key_Down if event.steps > 0 else Qt.Key.Key_Up
            QApplication.sendEvent(modal, QKeyEvent(QEvent.Type.KeyPress, key,
                                                    Qt.KeyboardModifier.NoModifier))
        elif event.kind == "knob":
            if event.press == "long":
                self.go_home()                  # lang = ganz zurück in die Hauptansicht
                return
            if isinstance(focus, LevelSlider) and focus.editing and event.press == "double":
                focus.set_editing(False)        # erst den Schieberegler verlassen
                return
            if event.press == "double":
                modal.reject() if isinstance(modal, QDialog) else modal.close()
                return
            if isinstance(focus, LevelSlider):
                focus.knob_press()              # Wert ändern ein/aus
            elif isinstance(focus, QAbstractButton):
                focus.click()
            else:
                QApplication.sendEvent(modal, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return,
                                                        Qt.KeyboardModifier.NoModifier))
        elif event.kind == "button":
            learn = getattr(modal, "learn", None)
            if callable(learn) and learn(event.name, event.press):
                return   # „Tasten belegen“: Lernmodus
            if self.bindings is None:
                self.bindings = KeyBindings(self.settings.path.parent.parent)
            action = self.bindings.action_for(event.name, event.press)
            qso = getattr(self, "qso_page", None)
            if qso is not None and modal is qso and action in (Action.LOG_QSO, Action.BUDDY):
                (qso.log_qso if action is Action.LOG_QSO else qso.add_buddy)()   # Diskette/Herz: diese Station
            elif action is Action.BACK and isinstance(modal, QDialog):
                modal.reject()
            elif action in self.PANEL_ACTIONS_IN_DIALOG:
                self.trigger(action)

    def request_desktop(self) -> None:
        """Tastengriff „zum Desktop“ (Konzept E11, 0.2.1.252).

        Schließt offene Fenster, fragt nach und beendet DigiFunk; ein laufendes
        Senden wird vorher beendet. Dahinter liegt der Pi-Desktop für die Wartung.
        """
        if self._desktop_asking or self._closed:
            return
        _log.info("Tastengriff: zum Desktop")
        self.go_home()
        QTimer.singleShot(0, self._ask_desktop)

    def _ask_desktop(self) -> None:
        if self._desktop_asking or self._closed:
            return
        self._desktop_asking = True
        try:
            if not ConfirmDialog.ask(self, self.language, tr("sys.confirm_desktop", self.language)):
                return
        finally:
            self._desktop_asking = False
        if self.radio.status().transmitting:
            self.ptt_up()
        _log.info("DigiFunk beendet für den Desktop")
        self.close()

    def show_message(self, text: str, seconds: float = 4.0) -> None:
        import time

        self.clear_offer()                  # ein Angebot gilt nur zu seiner eigenen Meldung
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
        Qt.Key.Key_V: Action.VOICE,
        Qt.Key.Key_Escape: Action.BACK,
    }

    HEADSET_KEYS = (Qt.Key.Key_MediaTogglePlayPause, Qt.Key.Key_MediaPlay, Qt.Key.Key_MediaPause)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Q and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.close()  # Strg+Q beendet (0.2.1.216)
            return
        modifiers = event.modifiers()
        if (event.key() == Qt.Key.Key_D and modifiers & Qt.KeyboardModifier.ControlModifier
                and modifiers & Qt.KeyboardModifier.AltModifier):
            self.request_desktop()  # Strg+Alt+D wie der Tastengriff R1 + R6 (E11)
            return
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self.ptt_down()
            return
        if event.key() in self.HEADSET_KEYS and not event.isAutoRepeat() and self.headset_ptt.press():
            return                  # Headset-Taste (Medientaste) schaltet Senden um (0.2.1.268)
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

        self.apply_call_filter()
        self.studio_feed_tick()
        status = self.radio.status(recent_count=HISTORY_ROWS)
        self._last_status = status
        self._tx_remaining = self.tx_warning.update(status.transmitting)
        lang = self.language
        self.render(status, lang)
        self.handle_voice_events()
        self.announce_channel_change()
        self.unmute_on_channel_change()
        self.poll_logbook()
        self.watch_connection()
        self.watch_feed()
        self.report_watch()
        self.report_private_calls()
        self.run_guard(status)
        self.web_bridge.run_pending()
        self.publish_studio()
        if time.monotonic() - getattr(self, "_auto_backup_checked", 0.0) >= 60.0:
            self._auto_backup_checked = time.monotonic()
            self.auto_backup_tick()
        self.run_scanner(status)
        self.update_recording()
        self.update_round_log(status)
        if time.monotonic() - self._rounds_checked >= ROUNDS_CHECK_SECONDS:
            self._rounds_checked = time.monotonic()
            self.check_rounds()
        if time.monotonic() - self._night_checked >= NIGHT_CHECK_SECONDS:
            self._night_checked = time.monotonic()
            self.check_night()
        names = self.tg_names
        done = names.take_finished() if names is not None else None
        if done is not None:                  # beim Start still, „aktualisieren“ meldet sich
            manual, self._tg_names_manual = self._tg_names_manual, False
            self.radio.refresh_channel_name()
            if manual:
                self.show_message(tr("tgnames_failed", lang, error=done.error) if done.error
                                  else tr("tgnames_done", lang, count=format_count(done.count, lang)),
                                  seconds=10.0 if done.error else 6.0)
        finished = self.contacts.take_finished() if self.contacts is not None else None
        if finished is not None:
            if finished.error:
                self.show_message(tr("contacts_failed", lang, error=finished.error), seconds=10.0)
            else:
                self.show_message(tr("contacts_done", lang, count=format_count(finished.count, lang)),
                                  seconds=8.0)
        if self.menu_button.property("marked") and time.monotonic() >= self._browse_until:
            self._mark_menu_button(False)      # Markierung „Menü“ abgelaufen
        if self._message_until and time.monotonic() > self._message_until:
            self.message_label.clear()
            self._message_until = 0.0
            self.clear_offer()

    def room_text(self, heard, lang: str, *, short: bool = False) -> str:
        """YSF: „Raum 76 Hessen/RLP“ (Name aus dem Dashboard, wenn bekannt), sonst leer (0.2.1.300)."""
        room = getattr(heard, "room", None)
        if room is None:                     # Reflektor mit Räumen, Raum nicht in den Funkdaten (0.2.1.303)
            channel = self.radio.channel
            if self.radio.network == "ysf" and getattr(channel, "room", None) is not None:
                text = tr("ysf.room.unknown", lang)
                return f"({text})" if short else text
            return ""
        text = tr("ysf_room", lang, room=room)
        if short:
            return f"({text})"
        name = self.ysf_room_name(room)
        return f"{text} {name}" if name else text

    def ysf_room_name(self, room: int) -> str:
        from carendmr.ysf.dashboard import dashboard_for

        link = getattr(self.radio.backend, "connected_reflector", None)
        base = dashboard_for(link[0]) if link else None
        watcher = getattr(self, "_ysf_dashboard", None)          # nur, wenn schon abgerufen
        snapshot = watcher.snapshot(base) if watcher is not None and base else None
        name = snapshot.room_name(room) if snapshot is not None else ""
        if name:
            return name
        channel = self.radio.channel                              # Name aus dem Favoriten (0.2.1.302)
        if channel is not None and getattr(channel, "room", None) == room and channel.room_name:
            return channel.room_name
        book = getattr(self, "_ysf_room_book", None)
        if book is not None and link:
            return next((r.name for r in book.cached(link[0]) if r.dgid == room), "")
        return ""

    def station_text(self, heard, lang: str) -> str:
        """Zeile unter dem Empfang: gearbeitet, Entfernung/Richtung oder Hinweis (0.2.1.249)."""
        logbook = self.radio.logbook()
        info = getattr(logbook, "station_info", None) if logbook is not None else None
        if info is None:
            return ""
        from carendmr.digifunk.station_info import facts_text

        try:
            return facts_text(info.facts(heard.callsign, heard.source_id), lang)
        except Exception as error:
            _log.warning("Stationsinfo nicht möglich: %s", error)
            return ""

    def link_text(self, report, lang: str) -> str:
        """Ampel-Text: „42 ms“, bei Problemen mit Grund („180 ms · Verlust 8 %“)."""
        from carendmr.digifunk.link_quality import short_text

        if report.reason in ("offline", "silent"):
            return tr(f"link.reason.{report.reason}", lang)
        parts = [short_text(report) or tr("link.waiting", lang)]
        if report.loss_percent:
            parts.append(tr("link.loss", lang, percent=f"{report.loss_percent:.0f}"))
        if report.reason == "gaps" and report.gaps_percent is not None:
            parts.append(tr("link.gaps", lang, percent=f"{report.gaps_percent:.0f}"))
        return " · ".join(parts)

    def render_link(self, status: RadioStatus, lang: str) -> None:
        try:
            report = self.link.report(status.state)
        except Exception as error:   # Anzeige darf den Funk nie stören
            _log.warning("Verbindungsampel: %s", error)
            return
        self.link_report = report
        text = self.link_text(report, lang)
        self.link_label.setText(f"<span style='color:{report.color}'>●</span> {text}")
        self.link_label.setAccessibleName(f"{tr('link.label', lang)}: {text}")

    def render_record_button(self) -> None:
        """Ruhig: roter Punkt. Aufnahme läuft: Stopp-Symbol blinkt (Takt ``REC_BLINK_SECONDS``)."""
        import time

        recording = self._recording() is not None
        lang = self.language
        if recording:
            bright = int(time.monotonic() / REC_BLINK_SECONDS) % 2 == 0
            text, state = "■", ("on" if bright else "dim")
            name = tr("rec.stop", lang)
        else:
            text, state, name = "●", "idle", tr("rec.start", lang)
        if self.record_button.text() != text:
            self.record_button.setText(text)
        if self.record_button.property("rec") != state:
            self.record_button.setProperty("rec", state)
            self.record_button.style().unpolish(self.record_button)
            self.record_button.style().polish(self.record_button)
        self.record_button.setAccessibleName(name)
        self.record_button.setToolTip(name)

    def render(self, status: RadioStatus, lang: str) -> None:
        dot = STATE_DOT.get(status.state, "#888888")
        state_text = tr(f"state.{status.state}", lang) if status.state in (
            "disconnected", "connecting", "connected", "transmitting", "error") else status.state
        extra = self.connection.status_text()
        if not extra and self._alternate_host:
            extra = tr("conn.on_alternate", lang, host=self._alternate_host.split(".")[0])
        if self.scanner.enabled:
            extra = " · ".join(p for p in (tr("scan.flag", lang), extra) if p)
        audio = self.radio.audio_controls()
        try:
            agc = audio is not None and audio.agc_enabled()
        except Exception:
            agc = False
        if agc:                                  # AGC sichtbar im Status (0.2.1.314)
            extra = " · ".join(p for p in ("AGC", extra) if p)
        self.state_label.setText(
            f"<span style='color:{dot}'>●</span> {status.network.upper()} · {state_text}"
            + (f" · {extra}" if extra else ""))
        hint = tr("network_tap_hint", lang)
        if self.state_label.toolTip() != hint:          # Sprache gewechselt
            self.state_label.setToolTip(hint)
            self.state_label.setAccessibleDescription(hint)
        self.render_link(status, lang)
        self.render_record_button()
        self.render_clock(lang)
        self.menu_button.setText(tr("menu", lang))

        channel = status.channel
        if channel is None:
            self.channel_label.setText("–")
            self.mode_label.setText("")
        elif status.network == "ysf":            # Reflektor: kein Zeitschlitz, keine Rufart
            if getattr(channel, "room", None) is not None:     # „YSF 26200 · Raum 76 Hessen/RLP“ (0.2.1.302)
                from carendmr.digifunk.pages import ysf_room_text

                room_name = channel.room_name or self.ysf_room_name(channel.room)
                self.channel_label.setText(f"{channel_prefix('ysf', channel.talkgroup)} · "
                                           f"{ysf_room_text(channel.room, room_name, lang)}")
                self.mode_label.setText(" · ".join(p for p in (status.channel_name, "C4FM · DN") if p))
            else:
                self.channel_label.setText(
                    f"{channel_prefix('ysf', channel.talkgroup)}  {status.channel_name}".rstrip())
                self.mode_label.setText("C4FM · DN")
        else:
            mode = f"TS{channel.timeslot} · {tr(channel.call_type, lang)}"
            if channel.call_type == "private" and channel.name and channel.name != str(channel.talkgroup) \
                    and channel.talkgroup != 9990:
                self.channel_label.setText(f"☎ {channel.name}")      # Privatruf (Rückruf)
                mode = f"ID {channel.talkgroup} · {mode}"
            else:
                self.channel_label.setText(f"TG {channel.talkgroup}  {status.channel_name}".rstrip())
            if self.radio.return_channel is not None:
                from carendmr.digifunk.pages import back_label

                mode += " · " + tr("cb.back_to", lang, channel=back_label(self.radio.return_channel))
            recorder = self._recording()
            if recorder is not None and not getattr(recorder, "free", False):
                mode += " · " + tr("rnd.rec_running", lang, minutes=max(1, -(-int(recorder.remaining_seconds()) // 60)))
            self.mode_label.setText(mode)

        for index, (button, slot) in enumerate(zip(self.hot_buttons, self.radio.hotlist()), start=1):
            # 0.2.1.272: ohne „1:“ – die Lage des Knopfs zeigt die Nummer; Ansage behält sie.
            text = slot.label() if slot else tr("free_slot", lang)
            button.setText(text)
            button.setAccessibleName(f"FAV {index}: {text}")
            button.setEnabled(slot is not None)

        if status.transmitting:
            self.call_label.setProperty("active", "tx")
            text = f"▲ {tr('state.transmitting', lang)}"
            elapsed = self.tx_warning.elapsed()     # laufende Sendezeit (Wunsch 09.12., kein Limit)
            if elapsed is not None:
                text += f"   {format_tx_time(elapsed)}"
            if self._tx_remaining is not None:      # Vorwarnung: Restzeit anzeigen
                text += " · " + tr("tx.remaining", lang, seconds=int(self._tx_remaining + 0.999))
            self.call_label.setText(text)
            self.station_label.setText("")
        elif status.blocked:
            self.call_label.setProperty("active", "")
            self.call_label.setText(tr("blk.active", lang))
            self.station_label.setText("")
        elif status.current is not None:
            heard = status.current
            details = " · ".join(part for part in (self.room_text(heard, lang), heard.name, heard.city,
                                                   heard.country) if part)
            self.call_label.setProperty("active", "rx")
            self.call_label.setText(f"▶ {heard.callsign}  {details}   {int(heard.seconds) // 60}:"
                                    f"{int(heard.seconds) % 60:02d}")
            self.station_label.setText(self.station_text(heard, lang))
            self._qso_heard = heard
        else:
            self.call_label.setProperty("active", "")
            self.call_label.setText("")
            self.station_label.setText("")
        self.call_label.style().unpolish(self.call_label)
        self.call_label.style().polish(self.call_label)
        speaking = status.current is not None and not status.transmitting and not status.blocked
        if not speaking:
            self._qso_heard = None
        self.qso_button.setText(tr("qso.button", lang))
        self.qso_button.setVisible(speaking)

        recent = tuple(status.recent)[:HISTORY_ROWS]
        self.recent_label.setText(tr("last_heard", lang) if recent
                                  else f"{tr('last_heard', lang)}: {tr('nobody_heard', lang)}")
        for index, (name, age) in enumerate(self.recent_rows):
            heard = recent[index] if index < len(recent) else None
            name.setText(" ".join(part for part in (heard.callsign, self.room_text(heard, lang, short=True),
                                                    heard.name, heard.city) if part)
                         if heard else "")
            age.setText(format_age(heard.seconds, lang) if heard else "")
            name.setVisible(heard is not None or index < RECENT_ROWS)   # leere Zeilen nicht schiebbar
            age.setVisible(heard is not None or index < RECENT_ROWS)

        self.render_lower(lang)

        self.volume_bar.set_level(status.volume)
        self.mute_button.setText(tr("mute", lang))
        self.tg_button.setText(tr("tg_button", lang))
        self.tg_button.setAccessibleName(tr("enter_tg", lang))
        self.mute_button.setChecked(status.muted)
        self.ptt_button.setText(tr("ptt", lang))

    def closeEvent(self, event) -> None:  # noqa: N802
        self._closed = True
        try:
            recorder = self.radio.recorder()
            if recorder is not None:
                recorder.stop()            # Datei abschließen
        except Exception as error:
            _log.warning("Aufzeichnung nicht abgeschlossen: %s", error)
        if self.voice is not None:
            self.voice.close()
        self.night.stop()                  # Display wieder hell
        if self._wifi_timer is not None:
            self._wifi_timer.stop()
        self.feed_hub.stop()
        self.web_server.stop()
        if self.clip_player is not None:
            self.clip_player.stop()
        self._timer.stop()
        if self._panel_timer is not None:
            self._panel_timer.stop()
        if self.panel is not None:
            self.panel.close()
            self.panel = None
        self.radio.close()
        super().closeEvent(event)
        if self._restart_requested:
            _log.info("DigiFunk startet neu")
            self._restart()


def attach_voice_assistant(window: DigiFunkWindow, root: Path) -> None:
    """Sprachassistent anschließen; startet erst, wenn er eingeschaltet ist."""
    try:
        from carendmr.digifunk.voice_listener import SpeechFeedback, build_assistant

        audio = window.radio.audio_controls()
        speech = SpeechFeedback(root, audio.speaker_index) if audio is not None else None
        assistant = build_assistant(
            root, audio, settings=lambda: window.settings.settings, busy=window.voice_busy,
            favorites=lambda: [(c.name, str(c.talkgroup)) for c in window.radio.favorites() if c.name],
            receiving=window.voice_receiving, beep=speech.beep if speech is not None else None)
        window.attach_voice(assistant, speech)
    except Exception:
        _log.exception("Sprachassistent nicht verfügbar")


def channel_key(channel) -> tuple | None:
    """Kanal ohne Namen vergleichen (der Name kommt beim Wählen nach); YSF mit Senderaum."""
    if channel is None:
        return None
    return (channel.talkgroup, channel.timeslot, channel.call_type, getattr(channel, "room", None))


def announce_text(channel, language: str) -> str:
    """Ansage beim Kanalwechsel: „TG 26486 Name“ bzw. „Privat 2621234“."""
    key = "announce.private" if channel.call_type == "private" else "announce.group"
    return tr(key, language, channel=channel.label())


def last_channel_to_select(radio, last) -> Channel:
    """Letzten Kanal wiederherstellen; YSF: den Favoriten mit demselben Raum (Mithör-Räume, Name)."""
    wanted = Channel(last.talkgroup, "", last.timeslot, last.call_type, room=getattr(last, "room", None))
    for channel in radio.favorites():
        if channel.key() == wanted.key():
            return channel
    return wanted


def remember_channel(settings: SettingsStore):
    def save(network: str, channel: Channel) -> None:
        settings.update(last_channel=LastChannel(network, channel.talkgroup, channel.timeslot,
                                                 channel.call_type, getattr(channel, "room", None)))
    return save


def build_backends(root: Path) -> dict:
    """Netze für DigiFunk: DMR immer, YSF dazu, sobald ein Rufzeichen bekannt ist (0.2.1.290)."""
    from carendmr.digifunk.radio import DmrBackend

    dmr = DmrBackend(root)
    backends = {"dmr": dmr}
    try:
        from carendmr.digifunk.ysf_backend import make_ysf_backend

        ysf = make_ysf_backend(root, dmr)
    except Exception as error:          # YSF darf den Start nie verhindern
        _log.warning("YSF nicht verfügbar: %s", error)
        ysf = None
    if ysf is not None:
        backends["ysf"] = ysf
    return backends


def run_digifunk(project_root: Path, *, windowed: bool = False) -> int:
    """Startet DigiFunk (``python main.py --digifunk``)."""
    from PySide6.QtWidgets import QApplication

    from carendmr.digifunk.net_favorites import NetworkFavorites
    from carendmr.digifunk.logs import configure_digifunk_logging

    from carendmr.digifunk.instance import InstanceLock, already_running_message, lock_path

    root = Path(project_root)
    instance = InstanceLock(lock_path(root))
    if not instance.acquire():
        print(already_running_message(instance.other_pid()), flush=True)
        return 1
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
    from carendmr.digifunk.stations import StationBook, StationError

    try:                                         # Stationswechsel vor dem Funkkern (0.2.1.329)
        switched = StationBook(root).apply_pending()
        if switched is not None:
            _log.info("Station gewechselt: %s", switched.label())
    except (OSError, StationError) as error:
        _log.error("Stationswechsel fehlgeschlagen: %s", error)
    from carendmr.digifunk.first_run import run_first_run_if_needed

    run_first_run_if_needed(root, settings, fullscreen=settings.settings.fullscreen and not windowed)
    from carendmr.digifunk.blocklist import Blocklist

    from carendmr.digifunk.server_switch import ServerSwitch

    home = ServerSwitch(root, lambda: settings.settings, settings.update).restore_home()
    if home:
        _log.info("Start: wieder am eigenen Server %s", home)
    radio = DigiFunkRadio(build_backends(root), favorites=NetworkFavorites(root),
                          on_channel_changed=remember_channel(settings), blocklist=Blocklist(root))
    from carendmr.digifunk.panel import open_panel

    window = DigiFunkWindow(radio, settings, ContactUpdater(root), bindings=KeyBindings(root),
                            log_path=log_path, panel=open_panel(reverse=settings.settings.knob_reverse))
    attach_voice_assistant(window, root)
    last = settings.settings.last_channel
    radio.use_network(last.network)              # zuletzt benutztes Netz (0.2.1.290)
    if last.talkgroup > 0 and last.network == radio.network:
        radio.select(last_channel_to_select(radio, last))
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
        instance.release()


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
