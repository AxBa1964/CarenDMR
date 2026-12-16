"""Einheitliches Aussehen der DigiFunk-Seiten (Wunsch 06.12.2026, „aus einem Guss“).

Statt jede Seite einzeln umzubauen, gibt ``apply_look`` beim Zeigen jedem Knopf
anhand seines Textes (über die Schlüssel in ``i18n``, also in beiden Sprachen)
ein kleines Symbol und eine Rolle:

- ``danger``: Herunterfahren, Neustart, Beenden, Löschen – rot hinterlegt.
- ``primary``: Hauptaktion (Wählen, OK, Ja, QSO loggen, Speichern) – blau.
- ``toggle``: Ein/Aus-Knöpfe – zeigen einen Schalter (grün = ein) statt Blau.
- ``mute``: STUMM – rot, wenn eingeschaltet.

Knöpfe ohne passenden Schlüssel (Listeneinträge, Ziffern) bleiben ohne Symbol;
ein gewählter Listeneintrag ist gold hinterlegt. Die Kopfzeile jeder Seite
(``page_header``) trägt Farbe und Symbol ihrer Kachel.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from carendmr.digifunk.i18n import TEXTS

ICON_DIR = Path(__file__).resolve().parent / "icons"
UI_DIR = ICON_DIR / "ui"
BUTTON_ICON_PX = 28
HEADER_ICON_PX = 40
SWITCH_ICON_W, SWITCH_ICON_H = 52, 30

# i18n-Schlüssel → Symbol in ``icons/ui``.
KEY_ICONS: dict[str, str] = {
    "back": "back", "setup.back": "back", "ok": "ok", "yes": "ok", "cancel": "cancel", "no": "cancel",
    "close": "close", "delete": "delete", "fav.remove": "delete", "pkg.remove": "delete",
    "rnd.remove": "delete", "sys.shutdown": "power", "sys.reboot": "reboot",
    "sys.restart_app": "restart", "quit": "quit", "sys.info": "info", "sys.settings": "gear",
    "sys.setup": "setup", "sys.check": "search", "sys.install": "download",
    "autostart.on": "rocket", "autostart.off": "rocket", "device.on": "monitor", "device.off": "monitor",
    "audio.speaker": "speaker", "audio.microphone": "mic", "audio.mic_test": "mic_test",
    "audio.agc_on": "agc", "audio.agc_off": "agc", "mute": "mute", "menu": "menu", "language": "globe",
    "set.voice_on": "voice", "set.voice_off": "voice", "set.wake_on": "bell", "set.wake_off": "bell",
    "set.echo_on": "ear", "set.echo_off": "ear", "set.feedback.display": "chat",
    "set.feedback.speech": "chat", "set.feedback.both": "chat", "set.min_call": "filter",
    "set.min_call_off": "filter", "set.tx_warning": "timer", "set.tx_warning_off": "timer",
    "fav.new": "add", "rnd.new": "add", "fav.select": "select", "fav.timeslot": "timeslot",
    "fav.call_type": "people", "fav.hotlist": "star", "pkg.open": "box", "keys.reverse_short": "rotate",
    "keys.reset": "reset", "log.send_qrz": "upload", "log.settings": "gear", "cb.private": "phone",
    "cb.talkgroup": "group_go", "cb.talkgroup_none": "group_go", "cb.enter": "keyboard",
    "log.log": "logbook", "log.udp_on": "network", "log.udp_off": "network", "log.udp_target": "network",
    "sta.locator": "pin", "sta.locator_station": "pin", "sta.locator_missing": "pin",
    "sta.qrz_missing": "search", "log.qrz_key_missing": "key", "log.qrz_on": "upload",
    "log.qrz_off": "upload", "pkg.save": "save", "pkg.backup": "save", "pkg.folder_missing": "folder",
    "pkg.import": "download", "pkg.load": "open", "pkg.export": "share", "rnd.edit": "edit",
    "rnd.save": "save", "rnd.name": "edit", "rnd.talkgroup": "people", "rnd.time": "clock",
    "rnd.remind": "bell", "rnd.no_remind": "bell", "rnd.switch_on": "group_go",
    "rnd.switch_off": "group_go", "rnd.enabled_on": "calendar", "rnd.enabled_off": "calendar",
    "rnd.record": "record", "rnd.record_off": "record",
    "rlog.open": "people", "rlog.on": "logbook", "rlog.off": "logbook", "rlog.end": "timer",
    "rlog.start": "timer", "rlog.saved_back": "back",
    "rview.open": "people", "rview.button": "people", "rview.new_end": "down", "rview.new_after": "select", "rview.new_drop": "cancel",
    "rview.up": "up", "rview.down": "down", "rview.leader": "star", "rview.remove": "delete",
    "rview.quieter": "minus", "rview.louder": "plus", "rview.mute": "mute", "rview.normal": "home", "rview.done": "ok",
    "set.blocklist": "block", "blk.add": "block", "blk.remove": "ok", "blk.station": "block",
    "audio.bass": "eq", "audio.treble": "eq",
    "set.night": "moon", "set.night_off": "moon", "night.on": "moon", "night.off": "moon",
    "night.start": "clock", "night.end": "clock", "night.volume": "speaker",
    "night.dim_on": "monitor", "night.dim_off": "monitor",
    "audio.clips": "replay", "clip.play": "replay", "clip.stop": "cancel", "clip.remove": "delete",
    "clip.on": "record", "clip.off": "record", "clip.days": "calendar", "clip.days_one": "calendar",
    "set.watch": "watch", "watch.add": "watch", "watch.station": "watch", "watch.search": "search",
    "watch.remove": "delete", "watch.on": "watch", "watch.off": "watch", "watch.edit": "edit",
    "watch.go": "group_go",
    "set.position": "pin", "set.position_off": "pin", "set.position_missing": "pin",
    "fav.activity": "signal", "act.go": "group_go", "act.scan_on": "rotate", "act.scan_off": "rotate",
    "wf.view_waterfall": "eq", "wf.view_list": "menu", "wf.range": "clock",
    "wf.always_on": "record", "wf.always_off": "record",
    "audio.noise_on": "filter", "audio.noise_off": "filter",
    "set.bluetooth": "speaker", "bt.scan": "search", "bt.connect": "ok", "bt.disconnect": "cancel",
    "bt.remove": "delete", "bt.ptt_toggle": "ptt", "bt.ptt_off": "ptt",
    "set.web_on": "globe", "set.web_off": "globe", "set.web_password": "key",
    "set.server_on": "server", "set.server_off": "server", "set.server_unsupported": "server",
    # Spektrum (0.2.1.278/284): Knopf auf Aktivität mit Balken-Symbol, damit er auffällt
    "spec.list": "spectrum", "spec.add": "add", "spec.remove": "delete", "spec.reset": "reset",
    "spec.up": "up", "spec.down": "down",
    "guard.alert_on": "bell", "guard.alert_off": "bell", "guard.home_on": "home", "guard.home_off": "home",
    "guard.speech_on": "voice", "guard.speech_off": "voice",
    "spec.confirm_on": "question", "spec.confirm_off": "question",
    # 0.2.1.340 (Wunsch Axel 13.12.): jeder Knopf mit Symbol – so erkennt man ihn als Knopf
    "set.wifi": "wifi", "set.wifi_none": "wifi", "setup.wifi_button": "wifi", "wifi.add": "add",
    "wifi.connect": "wifi", "wifi.up": "up", "wifi.down": "down", "wifi.edit": "edit", "wifi.remove": "delete",
    "set.stations": "station", "set.stations_none": "station", "stn.use": "ok", "stn.add": "add",
    "stn.edit": "edit", "stn.remove": "delete", "set.web_pair": "qr", "pair.new": "reset",
    "set.led": "monitor", "contacts_update": "download", "tgnames_update": "download",
    "page.packages": "box", "pkg.folder": "folder", "friends.add": "add",
    "friends.notify_on": "bell", "friends.notify_off": "bell", "log.delete": "delete",
    "log.qrz_key_set": "key", "rec.clips": "replay", "kbd.show": "keyboard", "audio.mic_stop": "cancel",
}
DANGER = {"sys.shutdown", "sys.reboot", "quit", "delete", "fav.remove", "pkg.remove", "rnd.remove",
          "clip.remove", "log.delete"}
PRIMARY = {"ok", "yes", "fav.select", "log.log", "rnd.save", "clip.play"}
TOGGLES = {
    "autostart.on", "autostart.off", "device.on", "device.off", "audio.agc_on", "audio.agc_off",
    "set.voice_on", "set.voice_off", "set.wake_on", "set.wake_off", "set.echo_on", "set.echo_off",
    "log.udp_on", "log.udp_off", "log.qrz_on", "log.qrz_off", "rnd.switch_on", "rnd.switch_off",
    "rnd.enabled_on", "rnd.enabled_off", "rnd.record", "rnd.record_off", "rlog.on", "rlog.off",
    "night.on", "night.off", "night.dim_on", "night.dim_off", "clip.on", "clip.off",
    "set.server_on", "set.server_off", "set.server_unsupported", "watch.on", "watch.off",
    "act.scan_on", "act.scan_off", "wf.always_on", "wf.always_off",
    "audio.noise_on", "audio.noise_off", "bt.ptt_toggle", "bt.ptt_off",
    "set.web_on", "set.web_off",
    "guard.alert_on", "guard.alert_off", "guard.home_on", "guard.home_off", "guard.speech_on", "guard.speech_off",
    "spec.confirm_on", "spec.confirm_off",
}


def ui_icon(name: str) -> QIcon:
    path = UI_DIR / f"{name}.svg"
    return QIcon(str(path)) if path.is_file() else QIcon()


def _prefix(template: str) -> tuple[str, bool]:
    """Fester Anfang eines Textes: bis zum ersten Platzhalter bzw. Doppelpunkt."""
    open_ended = "{" in template or ":" in template
    text = template.split("{")[0].split(":")[0].rstrip()
    return text, open_ended


@lru_cache(maxsize=4)
def _table(language: str) -> tuple[tuple[str, bool, str], ...]:
    rows = []
    for key in KEY_ICONS:
        texts = TEXTS.get(key, {})
        template = texts.get(language) or texts.get("de") or ""
        prefix, open_ended = _prefix(template)
        if prefix:
            rows.append((prefix, open_ended, key))
    rows.sort(key=lambda row: len(row[0]), reverse=True)   # „Mikrofon testen“ vor „Mikrofon“
    return tuple(rows)


def key_for(text: str, language: str) -> str | None:
    """i18n-Schlüssel, dessen Text zum Knopf passt (oder None)."""
    text = text.strip()
    for prefix, open_ended, key in _table(language):
        if text == prefix:
            return key
        if open_ended and (text.startswith(prefix + ":") or text.startswith(prefix + " ")):
            return key
    return None


def _repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def switch_label(button: QPushButton) -> QLabel | None:
    """Schalter-Bild rechts im Knopf (nur bei Ein/Aus-Knöpfen)."""
    return button.findChild(QLabel, "switch")


def _update_switch(button: QPushButton) -> None:
    label = switch_label(button)
    if label is None:
        # Schalter rechts im Knopf, links bleibt das Symbol der Funktion (Wunsch 06.12.).
        row = QHBoxLayout(button)
        row.setContentsMargins(0, 0, 14, 0)
        row.addStretch(1)
        label = QLabel(button)
        label.setObjectName("switch")
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        label.setFixedSize(SWITCH_ICON_W, SWITCH_ICON_H)
        row.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
    state = "switch_on" if button.isChecked() else "switch_off"
    label.setProperty("state", state)
    label.setPixmap(ui_icon(state).pixmap(SWITCH_ICON_W, SWITCH_ICON_H))


def style_button(button: QPushButton, language: str) -> str | None:
    """Symbol und Rolle eines Knopfs setzen; gibt den erkannten Schlüssel zurück."""
    if button.property("looked"):
        return None
    button.setProperty("looked", True)
    key = key_for(button.text(), language)
    if key is None:
        return None
    role = ""
    if button.icon().isNull():
        button.setIcon(ui_icon(KEY_ICONS[key]))
        button.setIconSize(QSize(BUTTON_ICON_PX, BUTTON_ICON_PX))
    if key in TOGGLES and button.isCheckable():
        role = "toggle"
        _update_switch(button)
        button.toggled.connect(lambda _checked, b=button: _update_switch(b))
    else:
        if key == "mute" and button.isCheckable():
            role = "mute"
        elif key in DANGER:
            role = "danger"
        elif key in PRIMARY:
            role = "primary"
    if role and not button.property("role"):
        button.setProperty("role", role)
        _repolish(button)
    return key


CENTER_KEYS = {"fav.hotlist", "mute"}      # kurze Einzelknöpfe bleiben mittig


def center_button(button: QPushButton) -> None:
    """Knopf im (linksbündigen) Seiteninhalt mittig lassen."""
    if button.property("center") is not True:
        button.setProperty("center", True)
        _repolish(button)


def center_short_buttons(root: QWidget, language: str) -> None:
    """Kurze Knöpfe (−, +, Mo, TS2), FAV 1–4 und STUMM mittig – nur Blöcke sind linksbündig."""
    for button in root.findChildren(QPushButton):
        text = button.text().strip()
        if (len(text) <= 3 and button.icon().isNull()) or key_for(text, language) in CENTER_KEYS:
            center_button(button)


def apply_look(root: QWidget, language: str) -> None:
    """Alle Knöpfe unter ``root`` gestalten (mehrfach aufrufbar, neue Knöpfe kommen dazu)."""
    for button in root.findChildren(QPushButton):
        style_button(button, language)
    center_short_buttons(root, language)


def header_icon_path(tile: str) -> Path | None:
    for path in (ICON_DIR / f"{tile}.svg", UI_DIR / ("box.svg" if tile == "packages" else f"{tile}.svg")):
        if path.is_file():
            return path
    return None


def page_header(tile: str, title: QLabel, message: QLabel | None = None,
                icon: str | None = None) -> QFrame:
    """Kopfzeile in Kachelfarbe mit Symbol, Titel und (rechts) Meldung."""
    frame = QFrame()
    frame.setObjectName("pagehead")
    frame.setProperty("tile", tile or "dialog")
    row = QHBoxLayout(frame)
    row.setContentsMargins(12, 6, 12, 6)
    row.setSpacing(12)
    path = UI_DIR / f"{icon}.svg" if icon else header_icon_path(tile)
    if path is not None and path.is_file():
        picture = QLabel()
        picture.setObjectName("headicon")
        picture.setPixmap(QIcon(str(path)).pixmap(HEADER_ICON_PX, HEADER_ICON_PX))
        picture.setFixedSize(HEADER_ICON_PX, HEADER_ICON_PX)
        row.addWidget(picture, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addWidget(title)
    if message is not None:
        message.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(message, 1)
    else:
        row.addStretch(1)
    return frame
