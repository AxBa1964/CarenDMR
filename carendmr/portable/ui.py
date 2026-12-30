"""Seitensteuerung des DigiFunkPortable (Betrieb, Menü, Favoriten, TG-Eingabe, Zuletzt gehört).

Auf der Betriebsseite gehen Fingerdrücke als Tasten an den Box-Controller (gleiche Gesten
wie die Box: PTT halten, Platz lang = speichern, Stumm 3 s = aus). Die übrigen Seiten
bedienen die Box-Aktionen direkt: Favorit wählen (``select_browsed``), Nummer eingeben
(``tg_entry_finish`` – legt wie die Box einen Favoriten an, 9990 automatisch privat).

Die 9 Tasten der Front (0.2.1.413) kommen über ``key(action, pressed)``. Aktionen siehe
``config.KEY_ACTIONS``. Lautstärke und PTT gehen auf jeder Seite; auf der Betriebsseite wählen
fav1–4 die Plätze (lang = speichern), prev/next den vorigen/nächsten Favoriten, menu öffnet das
Menü. Im Menü wählen fav1–4 die ersten vier Knöpfe, in Listen die ersten vier Zeilen,
prev/next blättern, menu geht zurück (bei TG-Eingabe mit Nummer: verbinden).

Seit 0.2.1.419 (Axel 25.12.2026, wie die CarenDMR-Box): prev/next blättern auf der Betriebsseite
nur – ein blaues Band zeigt den Favoriten, erst menu (OK) oder Tippen aufs Band verbindet. Ohne
Tastendruck endet das Blättern nach ``BROWSE_SECONDS``; dann öffnet OK wieder das Menü.
Menü: Einstellungen (``settings.PortableSettings``) und Ausschalten (zweimal tippen, nimmt den
Weg der Box ``actions.shutdown`` – im Dienst also sauber herunterfahren).

Seit 0.2.1.422: Einstellungen → Klang / Verbindung / System. „Zurück“ (und OK) geht eine Ebene
hoch (``pages.PARENT``). Auf Seiten mit Knöpfen lösen F1–F4 die ersten vier Knöpfe aus.
"Gerät neu starten“ verlangt wie „Ausschalten“ ein zweites Tippen.

Seit 0.2.1.423: Verbindung → WLAN … (gespeicherte Netze, Rangfolge, löschen), Suchen (Netze in
Reichweite), Kennwort über die Bildschirmtastatur, danach „speichern als“ Zuhause/Handy/OV/Sonstiges.
Die Arbeit macht ``wifi.PortableWifi`` im Hintergrund.

Seit 0.2.1.439 (Abgleich DigiFunk): „Zuletzt gehört“ → Station (TG verbinden, Rückruf, QSO loggen,
Funkfreund, sperren), Menü → Rückruf (Rufzeichen über die Tastatur) und Funkfreunde, Einstellungen →
Mikrofon und Station. Die Tastatur dient je nach ``_kb_purpose`` für WLAN-Kennwort, Rückruf, Standort,
QRZ-Schlüssel, neuen Funkfreund oder Sperre. Die Arbeit macht ``stations.PortableStations``.
Seit 0.2.1.440: Einstellungen → Studio – DigiFunk Studio im Browser ein/aus, „Code zeigen“ öffnet die
Seite mit QR-Code und sechsstelligem Code (``studio.PortableStudio``).
"""
from __future__ import annotations

import dataclasses
import logging
import threading
import time
from typing import Callable

from . import pages
from .pages import (
    ANNOUNCE_ACTION, ENTRY, FAVS, HEARD, INFO_PAGES, KEYBOARD, LIST_PAGES, MAIN, MAX_DIGITS,
    MAX_PASSWORD, MENU, NET, PARENT, ROWS_PER_PAGE, SETTINGS, SHUTDOWN_ACTION, SOUND, SYSTEM, WIFI,
    WIFI_KIND, WIFI_PROFILE, WIFI_SCAN, WIFI_SCAN_ACTION, LTE, LTE_CHECK, OPERATION, KEYS, SETTING_PAGES, Row, UiView,
    BLOCKS, CALLBACK, CALLIN, FRIEND, FRIENDS, MIC, NEW_ACTION, PICK, STATION, STATION_SET,
    QSO, QSO_END_ACTION,
    YSF_HOSTS, YSF_ROOMS, YSF_SEARCH, YSF_ROOM, NET_SWITCH_ACTION, REC_ACTION, QSO_PHOTO_ACTION, REC_BOX,
)
from carendmr.box.keypad.controller import FAV, LOUDER, POWER, PTT, QUIETER

from .render import BROWSE_ZONE, MENU_HIT, MUTE_KEY, NET_HIT, QSO_ZONE, REC_ZONE, key_at

BROWSE_SECONDS = 8.0          # so lange bleibt das Blättern ohne Tastendruck stehen
LTE_CHECK_ACTION = "do:lte_check"   # Knopf „LTE prüfen“ (0.2.1.448)
CONFIRM_SECONDS = 4.0         # „Ausschalten“: zweites Tippen innerhalb dieser Zeit
DOUBLE_OK_SECONDS = 0.5       # OK zweimal so schnell = direkt auf die Funkseite (0.2.1.434)

# Tastatur (0.2.1.439): Zweck → (Überschrift, Hinweis, Startmodus, Seite für „Zurück“)
KB_PURPOSES = {
    "wifi": ("Kennwort", "Kennwort eingeben", "abc", WIFI_SCAN),
    "callback": ("Rückruf", "Rufzeichen oder DMR-ID", "ABC", MENU),
    "locator": ("Standort", "Locator, z. B. JO52AB (leer = aus)", "ABC", STATION_SET),
    "qrzkey": ("QRZ-Schlüssel", "Schlüssel von qrz.com/logbook", "ABC", STATION_SET),
    "friend": ("Neuer Funkfreund", "Rufzeichen oder DMR-ID", "ABC", FRIENDS),
    "block": ("Sperren", "Rufzeichen oder DMR-ID", "ABC", BLOCKS),
    "studiopw": ("Studio-Kennwort", "mindestens 6 Zeichen", "abc", pages.STUDIO),   # 0.2.1.444
    "ysf": ("Reflektor suchen", "Name oder Nummer, z. B. 26200", "ABC", MENU),        # 0.2.1.445
}

# Tastenaktion → Taste des Box-Controllers (dort liegen Gesten wie lang halten = speichern)
CONTROLLER_KEYS = {"fav1": FAV[0], "fav2": FAV[1], "fav3": FAV[2], "fav4": FAV[3],
                   "louder": LOUDER, "quieter": QUIETER, "mute": POWER, "ptt": PTT}
ANY_PAGE = frozenset({"louder", "quieter", "ptt"})
# Frei belegbare F-Tasten, die eine Seite öffnen (0.2.1.426)
OPEN_KEYS = {"favs": FAVS, "heard": HEARD, "entry": ENTRY, "settings": SETTINGS}
# Funktionen für F1–F4 kurz, lang und zusammen (0.2.1.445, ``keymap.FUNCTIONS``)
FUNCTION_KEYS = frozenset({"agc", "record", "qso", "recall", "net", "reflector", "room", "friends",
                           "sound", "announce", "screen", "night"})
FUNCTION_PAGES = {"favs": FAVS, "heard": HEARD, "entry": ENTRY, "settings": SETTINGS,
                  "friends": FRIENDS, "sound": SOUND}

_log = logging.getLogger("carendmr.portable")


def _favorites(actions) -> list:
    try:
        return list(actions._favorites())
    except Exception:
        return []


def install_save_current(actions) -> None:
    """Platz lang halten speichert die gerade aktive TG (statt „erst mit den Pfeiltasten …“)."""
    original = actions.save_hotlist

    def save_hotlist(slot: int) -> None:
        current = getattr(actions.operation, "talkgroup", None)
        for index, channel in enumerate(_favorites(actions)):
            if current is not None and int(channel.talkgroup) == int(current):
                actions._browse_index = index
                break
        original(slot)
    actions.save_hotlist = save_hotlist


class PortableUi:
    def __init__(self, actions, feed: Callable[[str, bool, float], None], *,
                 clock: Callable[[], float] = time.monotonic,
                 run: Callable[[Callable[[], None]], None] | None = None,
                 announce=None, settings=None, internet: Callable[[], str] | None = None,
                 connection=None, system=None, wifi=None, lte=None,
                 operation_settings=None, keys=None, touch_cal=None, stations=None, mic=None,
                 station_settings=None, link=None, studio=None, qso=None, recording=None,
                 ysf=None) -> None:
        self._actions = actions
        self._stations = stations          # stations.PortableStations (0.2.1.439)
        self._mic = mic                    # settings.MicSettings
        self._station_settings = station_settings   # stations.StationSettings
        if station_settings is not None:
            station_settings.open_page = self._station_open
        self._link = link                  # () -> (Farbe, „42 ms“) oder None: Verbindungsampel
        self._kb_purpose = "wifi"
        self._station = None               # gewählte Station (Eintrag aus „Zuletzt gehört“)
        self._qso = qso                    # qso.PortableQso (0.2.1.441)
        self._friend_index = 0
        self._pick: list = []              # Rückruf: mehrere DMR-IDs zum Rufzeichen
        self._announce = announce          # AnnounceSetting (Ansagen ein/aus) oder None
        self._settings = settings          # PortableSettings oder None
        self._internet = internet          # liefert „WLAN“/„LTE“/„offline“ (0.2.1.421)
        self._connection = connection      # internet.ConnectionInfo (Seite Verbindung, 0.2.1.422)
        self._system = system              # system.PortableSystem (Seite System)
        self._confirm_action = ""          # „Gerät neu starten“: wartet auf zweites Tippen
        self._wifi = wifi                  # wifi.PortableWifi (0.2.1.423)
        self._lte = lte                    # lte.PortableLte (0.2.1.424)
        self._operation_settings = operation_settings   # Betrieb (0.2.1.426)
        self._keys = keys                  # Tasten F1–F4 frei belegen
        self._touch_cal = touch_cal        # touch_calibration.TouchCalibrator (0.2.1.433)
        self._studio = studio              # studio.PortableStudio (0.2.1.440)
        self._last_activity = clock()      # Display aus nach x Minuten
        self._forced_dark = False          # Taste „Display aus“ (0.2.1.445)
        self._recording = recording        # recording.PortableRecording (0.2.1.445)
        self._ysf = ysf                    # ysf_pages.PortableYsf (0.2.1.445)
        self._wifi_uuid = ""               # gewähltes gespeichertes Netz
        self._wifi_target = ("", "psk")    # (SSID, Sicherheit) des neuen Netzes
        self.kb_text = ""
        self.kb_mode = "abc"
        self._kb_message = ""
        self._browse: int | None = None    # Index des geblätterten Favoriten
        self._browse_until = 0.0
        self._confirm_until = 0.0
        self._notice = ""                  # „shutdown“ nach dem zweiten Tippen (0.2.1.430)
        self._last_ok = (-1e9, "")         # letzter OK-Druck (Zeit, Seite) für „OK doppelt“
        self._rec_confirm_until = 0.0      # REC einmal angetippt (0.2.1.445)
        self._feed = feed
        self._clock = clock
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self._lock = threading.Lock()
        self.page = MAIN
        self.offset = 0
        self.digits = ""
        self._held: str | None = None
        self._held_keys: set[str] = set()     # über Tasten gedrückte Controller-Tasten
        self._cache: tuple[str, float, list] = ("", -1e9, [])

    # ------------------------------------------------------------ Anzeige
    def _entries(self, *, fresh: bool = False) -> list:
        """Einträge der Listenseite; für die Anzeige höchstens alle 2 s neu gelesen."""
        page, at, entries = self._cache
        now = self._clock()
        if not fresh and page == self.page and now - at < 2.0:
            return entries
        entries = []
        if self.page == FAVS:
            entries = _favorites(self._actions)
        elif self.page == WIFI and self._wifi is not None:
            entries = list(self._wifi.saved)
        elif self.page == WIFI_SCAN and self._wifi is not None:
            entries = list(self._wifi.found)
        elif self.page == HEARD:
            try:
                entries = list(self._actions.operation.recent_heard(60))
            except Exception:
                entries = []
            entries = self._filter_heard(entries)[:30]
        elif self.page == FRIENDS and self._stations is not None:
            entries = list(self._stations.friends.entries())
        elif self.page == BLOCKS and self._stations is not None:
            entries = list(self._stations.blocklist.entries())
        elif self.page == PICK:
            entries = list(self._pick)
        elif self.page == YSF_HOSTS and self._ysf is not None:
            entries = list(self._ysf.found)
        elif self.page == YSF_ROOMS and self._ysf is not None:
            entries = list(self._ysf.room_list)
        self._cache = (self.page, now, entries)
        return entries

    def _filter_heard(self, entries: list) -> list:
        """Kurze Durchgänge (Betrieb → Kurze Durchg.) und gesperrte Stationen ausblenden (0.2.1.439)."""
        minimum = float(getattr(self._operation_settings, "min_call", 0) or 0)
        stations = self._stations
        result = []
        for entry in entries:
            if minimum and float(getattr(entry, "duration_seconds", minimum) or 0) < minimum:
                continue
            if stations is not None and stations.blocked(getattr(entry, "source_id", 0),
                                                         getattr(entry, "callsign", "") or ""):
                continue
            result.append(entry)
        return result

    def _row(self, entry) -> Row:
        if self.page == FRIENDS:
            return Row(entry.label(), "meldet" if entry.notify else "meldet nicht", entry.notify)
        if self.page == BLOCKS:
            return Row(entry.label(), "gesperrt")
        if self.page == PICK:
            from carendmr.digifunk.callback import contact_text

            return Row(entry.callsign or f"ID {entry.dmr_id}", contact_text(entry)[:44])
        if self.page == WIFI:
            state = "verbunden" if entry.active else "in Reichweite" if entry.in_range else ""
            rank = self._entries().index(entry) + 1 if entry in self._entries() else 0
            return Row(f"{rank}. {entry.name}", " · ".join(p for p in (entry.ssid, state) if p), entry.active)
        if self.page == WIFI_SCAN:
            security = {"open": "offen", "psk": "Kennwort", "sae": "Kennwort (WPA3)",
                        "enterprise": "Firmen-Anmeldung"}.get(entry.security, entry.security)
            parts = (f"{entry.signal} %", security, "gespeichert" if entry.known else "")
            return Row(entry.ssid, " · ".join(p for p in parts if p), entry.active)
        if self.page == YSF_HOSTS:
            return Row(f"{entry.number:05d} {entry.name}"[:28], (entry.description or "")[:44])
        if self.page == YSF_ROOMS:
            dgid, name = entry
            ysf = self._ysf
            here = ysf is not None and ysf.current_reflector() == ysf.reflector[0] and \
                int(getattr(self._actions.operation, "room", 0) or 0) == dgid
            return Row(f"Raum {dgid}" if dgid else "ohne Raum", name if dgid else "nur der Reflektor", here)
        current = getattr(self._actions.operation, "talkgroup", None)
        tg = getattr(entry, "talkgroup", None)
        if self.page == FAVS:
            if self._ysf_active():
                room = int(getattr(entry, "room", 0) or 0)
                here = tg == current and room == int(getattr(self._actions.operation, "room", 0) or 0)
                detail = " · ".join(p for p in ((entry.name or "").strip(), f"Raum {room}" if room else "") if p)
                return Row(f"YSF {tg}", detail, active=here)
            private = " · privat" if getattr(entry, "call_type", "group") == "private" else ""
            return Row(f"TG {tg}", f"{(entry.name or '').strip()}{private}", active=tg == current)
        callsign = (getattr(entry, "callsign", "") or "").strip() or f"ID {getattr(entry, 'source_id', 0)}"
        who = " · ".join(p for p in ((getattr(entry, "name", "") or "").strip(),
                                     f"TG {tg}" if tg else "") if p)
        return Row(callsign, who, active=tg == current)

    def _browsed(self):
        """Geblätterter Favorit oder None (abgelaufen, keiner)."""
        if self._browse is None:
            return None
        if self._clock() >= self._browse_until:
            self._browse = None
            return None
        favorites = _favorites(self._actions)
        if not 0 <= self._browse < len(favorites):
            self._browse = None
            return None
        return favorites[self._browse]

    def notice(self) -> str:
        """Grund fürs Beenden („shutdown“, „restart“, „update“, „reboot“) oder leer."""
        return self._notice or str(getattr(self._system, "ending", "") or "")

    def view(self) -> UiView:
        notice = self.notice()
        if notice:
            return UiView(pages.NOTICE, notice=notice)
        self._private_tick()
        view = self._view()
        rec = self._rec_text()
        if rec and not view.rec:
            view = dataclasses.replace(view, rec=rec, rec_confirm=self._rec_confirming())
        if self._night():
            view = dataclasses.replace(view, night=True)
        return view

    # ------------------------------------------------------------ Aufnahme (0.2.1.445)
    def _rec_text(self) -> str:
        recording = self._recording
        return recording.elapsed() if recording is not None and recording.active else ""

    def _rec_confirming(self) -> bool:
        return self._clock() < self._rec_confirm_until

    def toggle_recording(self) -> bool:
        """Aufnahme an/aus (Taste, QSO-Maske). True = läuft jetzt."""
        recording = self._recording
        if recording is None:
            return False
        self._rec_confirm_until = 0.0
        running = recording.toggle()
        if self._stations is not None and recording.message:
            self._stations.message = recording.message[:60]
        return running

    def _rec_tap(self) -> None:
        """REC in der Kopfzeile: erster Tipp fragt („Stopp?“), zweiter beendet."""
        if self._rec_confirming():
            self._rec_confirm_until = 0.0
            self.toggle_recording()
        else:
            self._rec_confirm_until = self._clock() + CONFIRM_SECONDS

    # ------------------------------------------------------------ YSF (0.2.1.445)
    def _ysf_active(self) -> bool:
        return str(getattr(self._actions, "network", "dmr") or "dmr") == "ysf"

    def switch_network(self) -> None:
        """DMR ↔ YSF wie X doppelt an Carens Box (nie während des Sendens, macht die Box selbst)."""
        switch = getattr(self._actions, "switch_network", None)
        if not callable(switch):
            return
        self._browse = None
        if self._qso is not None:
            self._qso.stop()
        self._open(MAIN)
        self._run(switch)

    def _ysf_open(self, name: str) -> None:
        """Reflektor suchen (Tastatur) bzw. Räume des verbundenen Reflektors."""
        ysf = self._ysf
        if ysf is None:
            return
        if name == "reflector":
            self._keyboard_for("ysf")
            return
        number = ysf.current_reflector()
        if not number:
            self._keyboard_for("ysf")           # noch kein Reflektor: erst suchen
            return
        ysf.load_rooms(number)
        self._open(YSF_ROOMS)

    def _private_tick(self) -> None:
        """Ruf-Hinweis (0.2.1.443): neue Frage → Seite „Anruf“; abgelaufen → zurück zur Funkseite."""
        st = self._stations
        if st is None or getattr(st, "private_calls", None) is None:
            return
        try:
            st.tick_private()
            if st.take_new_private() and self.page != pages.TOUCHCAL:
                self._open(CALLIN)
                self.note_activity()            # Display an
            elif self.page == CALLIN and st.current_private() is None:
                self._open(MAIN)
        except Exception as error:
            _log.debug("Ruf-Hinweis: %s", error)

    def _night(self) -> bool:
        is_night = getattr(self._operation_settings, "is_night", None)
        try:
            return bool(is_night()) if callable(is_night) else False
        except Exception:
            return False

    def _friend_notice(self):
        return self._stations.current_notice() if self._stations is not None else None

    def _link_state(self):
        if self._link is None:
            return None
        try:
            return self._link()
        except Exception:
            return None

    def _view(self) -> UiView:
        with self._lock:
            announce = bool(getattr(self._announce, "enabled", False))
            if self.page == MAIN:
                channel = self._browsed()
                browse = None if channel is None else (
                    channel.talkgroup, (getattr(channel, "name", "") or "").strip())
                if browse is not None and int(getattr(channel, "room", 0) or 0):
                    browse = (browse[0], f"R{int(channel.room)} {browse[1]}".strip())
                internet = self._internet() if self._internet is not None else ""
                friend = self._friend_notice()
                return UiView(MAIN, announce=announce, browse=browse, internet=internet, dark=self._dark(),
                              friend=friend[0] if friend else "", link=self._link_state(),
                              rec=self._rec_text(), rec_confirm=self._rec_confirming(),
                              lte_bars=self._lte_bars() if internet == "LTE" else None)
            if self.page == SETTINGS:
                return UiView(SETTINGS, announce=announce)
            if self.page in SETTING_PAGES:
                source = self._setting_source()
                values = source.values() if source is not None else ()
                rows = source.rows() if source is not None and hasattr(source, "rows") else ()
                return UiView(self.page, announce=announce, settings=values, dark=self._dark(),
                              setting_rows=tuple(rows))
            if self.page == NET:
                lines = self._connection.lines() if self._connection is not None else ()
                buttons = ((("open:wifi", "WLAN ...", True),) if self._wifi is not None else ()) + \
                          ((("open:lte", "LTE ...", True),) if self._lte is not None else ())
                return UiView(NET, announce=announce, lines=tuple(lines), buttons=buttons)
            if self.page == SYSTEM:
                return self._system_view(announce)
            if self.page == STATION:
                return self._station_view(announce)
            if self.page == QSO:
                return self._qso_view(announce)
            if self.page == FRIEND:
                return self._friend_view(announce)
            if self.page == CALLIN:
                return self._callin_view(announce)
            if self.page == pages.TOUCHCAL:
                cal = self._touch_cal
                if cal is None:
                    return UiView(pages.TOUCHCAL, calib=("points", 0, 5, None, "Touch nicht verfügbar", 0))
                cal.tick()
                from .touch_calibration import TARGETS

                return UiView(pages.TOUCHCAL, calib=(cal.phase, len(cal.samples), len(TARGETS), cal.target(),
                                                     cal.message, cal.seconds_left()))
            if self.page == LTE:
                return self._lte_view(announce)
            if self.page == LTE_CHECK:
                return self._lte_check_view(announce)
            if self.page == pages.STUDIO:
                return self._studio_view(announce)
            if self.page == pages.STUDIO_QR:
                return self._studio_qr_view(announce)
            if self.page == WIFI_PROFILE:
                return self._wifi_profile_view(announce)
            if self.page == WIFI_KIND:
                from .wifi import KINDS

                return UiView(WIFI_KIND, announce=announce, lines=(("Netz", self._wifi_target[0]),),
                              buttons=tuple((f"do:kind:{k}", label, True) for k, label in KINDS))
            if self.page == KEYBOARD:
                title, hint, _mode, _parent = KB_PURPOSES.get(self._kb_purpose, KB_PURPOSES["wifi"])
                return UiView(KEYBOARD, announce=announce, text=self.kb_text, kb_mode=self.kb_mode,
                              message=self._kb_message, title=title, placeholder=hint)
            if self.page == MENU:
                ysf = self._ysf_active()
                return UiView(MENU, announce=announce, confirm_shutdown=self._clock() < self._confirm_until
                              and self._confirm_action == "", ysf=ysf,
                              buttons=((NET_SWITCH_ACTION, "Zu DMR" if ysf else "Zu YSF", True),))
            if self.page not in LIST_PAGES:
                title = "Reflektor eingeben" if self.page == ENTRY and self._ysf_active() else ""
                return UiView(self.page, digits=self.digits, announce=announce, title=title,
                              confirm_shutdown=self._clock() < self._confirm_until)
            entries = self._entries()
            self.offset = max(0, min(self.offset, max(0, len(entries) - 1)))
            shown = entries[self.offset:self.offset + ROWS_PER_PAGE]
            wifi_page = self._wifi is not None and self.page in (WIFI, WIFI_SCAN)
            message = self._wifi.message if wifi_page else ""
            if self.page in (YSF_HOSTS, YSF_ROOMS) and self._ysf is not None:
                message = self._ysf.message
                if self.page == YSF_ROOMS and self._ysf.reflector[0]:
                    message = message or f"{self._ysf.reflector[0]} {self._ysf.reflector[1]}"
            if self.page in (FRIENDS, BLOCKS, PICK) and self._stations is not None:
                message = self._stations.message
                if self.page == FRIENDS:
                    message = message or f"Feed {self._stations.feed_state()}"
                if self.page == BLOCKS and self._confirm_action.startswith("unblock:") \
                        and self._clock() < self._confirm_until:
                    message = "nochmal tippen = entsperren"
            wifi_off = wifi_page and bool(getattr(self._wifi, "radio_off", False)) and not self._wifi.busy
            if wifi_off:
                shown = []
            return UiView(self.page, self.offset, rows=tuple(self._row(e) for e in shown),
                          total=0 if wifi_off else len(entries), announce=announce, message=message,
                          wifi_off=wifi_off, toast=self._toast())

    def _toast(self) -> str:
        """Fehlerhinweis der WLAN-Seiten (0.2.1.431)."""
        if self._wifi is None or self.page not in (WIFI, WIFI_SCAN, WIFI_PROFILE, WIFI_KIND, KEYBOARD):
            return ""
        toast = getattr(self._wifi, "toast", None)
        return toast() if callable(toast) else ""

    def _setting_source(self):
        return {SOUND: self._settings, OPERATION: self._operation_settings, KEYS: self._keys, MIC: self._mic,
                STATION_SET: self._station_settings}.get(self.page)

    # ------------------------------------------------------------ Stationen (0.2.1.439)
    def _station_view(self, announce: bool) -> UiView:
        entry, st = self._station, self._stations
        if entry is None or st is None:
            return UiView(STATION, announce=announce, lines=(("Station", "-"),))
        source_id = int(getattr(entry, "source_id", 0) or 0)
        callsign = (getattr(entry, "callsign", "") or "").strip()
        name = (getattr(entry, "name", "") or "").strip()
        tg = getattr(entry, "talkgroup", None)
        friend = st.friend_index(source_id, callsign) is not None
        blocked = st.blocked(source_id, callsign)
        enabled, has_key = st.qrz_state()
        lines = (("Station", callsign or f"ID {source_id}"), ("Name", name or "-"),
                 ("Gehört", f"TG {tg}" if tg else "-"))
        buttons = (("do:st_connect", f"TG {tg} hören" if tg else "TG", bool(tg)),
                   ("do:st_call", "Rückruf", bool(source_id)),
                   ("do:st_log", "QSO loggen" + (" + QRZ" if enabled and has_key else ""), bool(callsign)),
                   ("do:st_friend", "Kein Freund mehr" if friend else "Funkfreund", True),
                   ("do:st_block", "Entsperren" if blocked else "Sperren", True))
        return UiView(STATION, announce=announce, lines=lines, buttons=buttons, message=st.message)

    def _qso_view(self, announce: bool) -> UiView:
        qso, st = self._qso, self._stations
        partner = getattr(qso, "partner", None)
        if partner is None:
            return UiView(QSO, announce=announce, title="QSO", buttons=((QSO_END_ACTION, "QSO beenden", True),))
        source_id, callsign = partner.source_id, partner.callsign
        friend = st is not None and st.friend_index(source_id, callsign) is not None
        blocked = st is not None and st.blocked(source_id, callsign)
        enabled, has_key = st.qrz_state() if st is not None else (False, False)
        recording = self._recording
        rec_on = recording is not None and recording.active
        buttons = (("do:st_log", "Loggen" + (" + QRZ" if enabled and has_key else ""), st is not None),
                   ("do:st_call", "Privatruf", bool(source_id)),
                   ("do:st_friend", "Kein Freund" if friend else "Funkfreund", st is not None and bool(source_id)),
                   ("do:st_block", "Entsperren" if blocked else "Sperren", st is not None),
                   (REC_ACTION, "Stopp REC" if rec_on else "Aufnahme", recording is not None, rec_on),
                   (QSO_END_ACTION, "QSO beenden", True))
        big = bool(getattr(qso, "big", False))
        photo = qso.big_key() if big else qso.photo_key()
        return UiView(QSO, announce=announce, title=f"QSO mit {callsign}"[:22], lines=qso.lines(),
                      buttons=buttons, photo=photo, photo_big=big,
                      note=(st.message if st is not None else ""))

    def start_qso(self) -> bool:
        """„QSO“ im grünen Band: Maske für die gerade sprechende Station öffnen."""
        if self._qso is None:
            return False
        from .qso import partner_from_call

        operation = getattr(self._actions, "operation", None)
        try:
            partner = partner_from_call(operation.current_call())
        except Exception:
            partner = None
        if partner is None and self._ysf_active():     # YSF: nur das Rufzeichen (0.2.1.445)
            from .qso import QsoPartner

            talker = str(getattr(operation, "current_talker", lambda: "")() or "").strip().upper()
            if talker:
                partner = QsoPartner(callsign=talker,
                                     talkgroup=int(getattr(operation, "talkgroup", 0) or 0))
        if partner is None:
            return False
        self._qso.start(partner)
        self._station = partner
        self._open(QSO)
        return True

    def _friend_view(self, announce: bool) -> UiView:
        st = self._stations
        friends = st.friends.entries() if st is not None else ()
        if not 0 <= self._friend_index < len(friends):
            return UiView(FRIEND, announce=announce, lines=(("Funkfreund", "nicht mehr da"),))
        friend = friends[self._friend_index]
        confirm = self._confirm_action == "do:fr_remove" and self._clock() < self._confirm_until
        lines = (("Station", friend.station()), ("Name", friend.name or "-"),
                 ("Melden", "ja" if friend.notify else "nein"))
        buttons = (("do:fr_notify", "Nicht melden" if friend.notify else "Melden", True),
                   ("do:fr_call", "Rückruf", True),
                   ("do:fr_remove", "Nochmal = löschen" if confirm else "Löschen", True))
        return UiView(FRIEND, announce=announce, lines=lines, buttons=buttons, message=st.message)

    def _callin_view(self, announce: bool) -> UiView:
        st = self._stations
        call = st.current_private() if st is not None else None
        if call is None:
            return UiView(CALLIN, announce=announce, lines=(("Anruf", "vorbei"),))
        lines = (("Station", call.station()), ("Ruf", "privat an dich"), ("Antworten?", "Ja oder Nein"))
        buttons = (("do:pc_yes", "Ja, antworten", True), ("do:pc_no", "Nein", True))
        return UiView(CALLIN, announce=announce, lines=lines, buttons=buttons)

    def _station_open(self, key: str) -> None:
        """Seite Station: Standort/Schlüssel → Tastatur, Funkfreunde/Sperrliste → Liste."""
        if key == "locator":
            self._keyboard_for("locator", self._stations.locator() if self._stations is not None else "")
        elif key == "qrzkey":
            self._keyboard_for("qrzkey")
        elif key == "friends":
            self._open(FRIENDS)
        elif key == "blocks":
            self._open(BLOCKS)

    def _keyboard_for(self, purpose: str, text: str = "") -> None:
        self._open(KEYBOARD)
        with self._lock:
            self._kb_purpose = purpose
            self.kb_text = text
            self.kb_mode = KB_PURPOSES.get(purpose, KB_PURPOSES["wifi"])[2]

    def _station_action(self, action: str) -> None:
        st = self._stations
        if st is None:
            return
        st.message = ""
        if action.startswith("do:fr_"):
            self._friend_action(action)
            return
        entry = self._station
        if entry is None:
            return
        source_id = int(getattr(entry, "source_id", 0) or 0)
        callsign = (getattr(entry, "callsign", "") or "").strip()
        name = (getattr(entry, "name", "") or "").strip()
        if action == "do:st_connect":
            tg = getattr(entry, "talkgroup", None)
            if tg:
                self._open(MAIN)
                self._run(lambda: (self._unmute(), self._actions.tg_entry_finish(str(int(tg)))))
        elif action == "do:st_call" and source_id:
            self._open(MAIN)
            self._run(lambda: st.call_private(source_id, callsign))
        elif action == "do:st_log":
            self._guard(lambda: st.log_qso(source_id, callsign))
            if self._qso is not None:
                self._qso.forget_worked()
        elif action == "do:st_friend":
            self._guard(lambda: st.toggle_friend(source_id, callsign, name))
        elif action == "do:st_block":
            self._guard(lambda: st.toggle_block(source_id, callsign))

    def _friend_action(self, action: str) -> None:
        st = self._stations
        friends = st.friends.entries()
        if not 0 <= self._friend_index < len(friends):
            return
        friend = friends[self._friend_index]
        if action == "do:fr_notify":
            self._guard(lambda: st.toggle_notify(self._friend_index))
        elif action == "do:fr_call":
            self._callback(friend.callsign or str(friend.dmr_id))
        elif action == "do:fr_remove":
            if self._confirm_action == action and self._clock() < self._confirm_until:
                self._confirm_action, self._confirm_until = "", 0.0
                self._guard(lambda: st.remove_friend(self._friend_index))
                self._open(FRIENDS)
            else:
                self._confirm_action = action
                self._confirm_until = self._clock() + CONFIRM_SECONDS

    def _guard(self, job: Callable[[], object]) -> bool:
        """Aktion ausführen, Fehler als Meldung zeigen statt abzubrechen."""
        try:
            job()
            return True
        except Exception as error:
            if self._stations is not None:
                self._stations.message = str(error)[:60]
            _log.info("Station: %s", error)
            return False

    def _callback(self, text: str) -> bool:
        """Rückruf: eine DMR-ID → gleich Privatruf; mehrere → Auswahl (Seite „Rückruf an“)."""
        st = self._stations
        if st is None:
            return False
        try:
            found = st.find(text)
        except Exception as error:
            self._kb_message = str(error)[:40]
            st.message = str(error)[:60]
            return False
        if len(found) == 1:
            contact = found[0]
            self._open(MAIN)
            self._run(lambda: st.call_private(contact.dmr_id, contact.callsign))
            return True
        self._pick = list(found)
        self._open(PICK)
        return True

    def _keyboard_done(self) -> None:
        """OK auf der Tastatur je nach Zweck."""
        purpose, text = self._kb_purpose, self.kb_text.strip()
        st = self._stations
        if purpose == "wifi":
            if len(self.kb_text) < 8:
                self._kb_message = "mindestens 8 Zeichen"
            else:
                self._open(WIFI_KIND)
            return
        if purpose == "ysf":
            if text and self._ysf is not None:
                self._ysf.search(text)
                self._open(YSF_HOSTS)
            return
        if purpose == "studiopw":
            if self._studio is None:
                return
            if len(self.kb_text) < 6:
                self._kb_message = "mindestens 6 Zeichen"
                return
            try:
                self._studio.set_password(self.kb_text)
            except ValueError as error:
                self._kb_message = str(error)[:40]
                return
            self.kb_text = ""
            self._open(pages.STUDIO)
            return
        if st is None:
            return
        if purpose == "callback":
            if text:
                self._callback(text)
            return
        try:
            if purpose == "locator":
                st.set_locator(text)
                self._open(STATION_SET)
            elif purpose == "qrzkey":
                st.set_qrz_key(text)
                self._open(STATION_SET)
            elif purpose == "friend" and text:
                st.add_friend(text)
                self._open(FRIENDS)
            elif purpose == "block" and text:
                st.add_block_text(text)
                self._open(BLOCKS)
        except Exception as error:
            self._kb_message = str(error)[:40]

    # ------------------------------------------------------------ Display aus (0.2.1.426)
    def note_activity(self) -> None:
        """Tippen, Taste, Empfang oder Senden: Display bleibt bzw. wird wieder an."""
        self._last_activity = self._clock()

    def _dark(self) -> bool:
        if self._forced_dark:                   # Taste „Display aus“ (0.2.1.445)
            return True
        minutes = getattr(self._operation_settings, "screen", 0) or 0
        return bool(minutes) and self._clock() - self._last_activity >= minutes * 60.0

    def _wake(self) -> bool:
        """True, wenn der Druck nur geweckt hat (dann wirkt er nicht)."""
        dark = self._dark()
        self._forced_dark = False
        self.note_activity()
        return dark

    def wake_key(self) -> bool:
        """Fronttaste gedrückt (``KeyRouter``): True, wenn sie nur geweckt hat oder nichts mehr gilt."""
        if self.notice():
            return True
        return self._wake()

    def _system_view(self, announce: bool) -> UiView:
        system = self._system
        if system is None:
            return UiView(SYSTEM, announce=announce)
        busy = bool(system.busy)
        confirm = self._confirm_action == "do:reboot" and self._clock() < self._confirm_until
        buttons = (("do:check", "Update suchen", not busy),
                   ("do:install", "Einspielen", system.update_ready and not busy),
                   ("do:restart", "App neu starten", not busy),
                   ("do:reboot", "Nochmal = Neustart" if confirm else "Gerät neu starten", not busy))
        return UiView(SYSTEM, announce=announce, lines=tuple(system.lines()), buttons=buttons)

    def _studio_view(self, announce: bool) -> UiView:
        studio = self._studio
        if studio is None:
            return UiView(pages.STUDIO, announce=announce, lines=(("Studio", "nicht verfügbar"),))
        on = bool(studio.enabled)
        buttons = (("do:studio_toggle", "Ausschalten" if on else "Einschalten", True),
                   ("do:studio_pair", "Code zeigen", bool(studio.running)),
                   ("do:studio_password", "Kennwort", True))
        return UiView(pages.STUDIO, announce=announce, lines=tuple(studio.lines()), buttons=buttons)

    def _studio_qr_view(self, announce: bool) -> UiView:
        studio = self._studio
        if studio is None:
            return UiView(pages.STUDIO_QR, announce=announce)
        code, left = studio.pair_state()
        lines = [("Adresse", studio.address().replace("http://", ""))]
        ip = studio.ip_address().replace("http://", "")
        if ip:
            lines.append(("IP", ip))
        qr: tuple = ()
        if code:
            lines += [("Code", f"{code[:3]} {code[3:]}"), ("Noch", f"noch {left} s gültig")]
            qr = self._qr(studio.pair_url(code))
        return UiView(pages.STUDIO_QR, announce=announce, lines=tuple(lines), qr=qr)

    def _qr(self, text: str) -> tuple:
        cached = getattr(self, "_qr_cache", ("", ()))
        if cached[0] == text:
            return cached[1]
        from carendmr.digifunk.studio import qr_matrix

        matrix = qr_matrix(text)
        rows = tuple("".join("1" if cell else "0" for cell in row) for row in matrix) if matrix else ()
        self._qr_cache = (text, rows)
        return rows

    def _lte_view(self, announce: bool) -> UiView:
        lte = self._lte
        if lte is None:
            return UiView(LTE, announce=announce)
        from .lte import CONFIRM_MODES, HOTSPOT, MODES

        lines = tuple(lte.lines())
        pending = self._confirm_action if self._clock() < self._confirm_until else ""
        again = {HOTSPOT: "Nochmal = Hotspot"}

        def label_of(mode: str, label: str) -> str:
            if mode in CONFIRM_MODES and pending == f"do:mode:{mode}":
                return again.get(mode, "Nochmal = nur LTE")
            return label

        buttons = tuple((f"do:mode:{mode}", label_of(mode, label),
                         lte.installed and not lte.busy, lte.mode == mode) for mode, label in MODES)
        buttons += ((LTE_CHECK_ACTION, "LTE prüfen", lte.installed and not lte.signal.busy, False),)
        message = lte.message
        if not message and not lte.installed and lines and lines[0][1] == "nicht eingerichtet":
            message = "erst einrichten (Abschn. 9)"
        return UiView(LTE, announce=announce, lines=lines, buttons=buttons, message=message)

    def _wifi_profile_view(self, announce: bool) -> UiView:
        wifi = self._wifi
        profile = wifi.profile(self._wifi_uuid) if wifi is not None else None
        if profile is None:
            return UiView(WIFI_PROFILE, announce=announce, lines=(("Netz", "nicht mehr da"),),
                          message=getattr(wifi, "message", ""))
        order = [p.uuid for p in wifi.saved]
        rank = order.index(profile.uuid) + 1
        state = "verbunden" if profile.active else "in Reichweite" if profile.in_range else "nicht in Reichweite"
        busy = bool(wifi.busy)
        confirm = self._confirm_action == "do:wifi_remove" and self._clock() < self._confirm_until
        buttons = (("do:wifi_connect", "Verbinden", not busy and not profile.active),
                   ("do:wifi_remove", "Nochmal = löschen" if confirm else "Löschen", not busy),
                   ("do:wifi_up", "Nach oben", not busy and rank > 1),
                   ("do:wifi_down", "Nach unten", not busy and rank < len(order)))
        return UiView(WIFI_PROFILE, announce=announce, message=wifi.message, toast=self._toast(),
                      lines=(("Name", profile.name), ("Netz", profile.ssid),
                             ("Rang", f"{rank} von {len(order)}"), ("Zustand", state)),
                      buttons=buttons)

    # ------------------------------------------------------------ Touch
    def press(self, x: float, y: float) -> None:
        if self.notice():
            return                              # fährt herunter/startet neu: nichts mehr tun
        if self._wake():
            return
        rec_box = REC_ZONE if self.page == MAIN else REC_BOX
        if self._rec_text() and rec_box.x <= x < rec_box.x + rec_box.w and y < rec_box.y + rec_box.h + 6 \
                and self.page not in (pages.TOUCHCAL, pages.STUDIO_QR, KEYBOARD):
            self._rec_tap()                     # REC antippen: zweimal = Aufnahme beenden (0.2.1.445)
            return
        if self.page == MAIN:
            if NET_HIT.x <= x < NET_HIT.x + NET_HIT.w and NET_HIT.y <= y < NET_HIT.y + NET_HIT.h:
                self.switch_network()           # Netz-Schild: DMR ↔ YSF (0.2.1.445)
                return
            if (MENU_HIT.x <= x < MENU_HIT.x + MENU_HIT.w
                    and MENU_HIT.y <= y < MENU_HIT.y + MENU_HIT.h):
                self._open(MENU)
                return
            if (self._qso is not None and QSO_ZONE.x <= x < QSO_ZONE.x + QSO_ZONE.w
                    and BROWSE_ZONE.y <= y < BROWSE_ZONE.y + BROWSE_ZONE.h and self._browsed() is None
                    and self.start_qso()):
                return                              # „QSO“ im grünen Band (0.2.1.441)
            in_band = (BROWSE_ZONE.x <= x < BROWSE_ZONE.x + BROWSE_ZONE.w
                       and BROWSE_ZONE.y <= y < BROWSE_ZONE.y + BROWSE_ZONE.h)
            if in_band and self._browsed() is not None:
                self._connect_browsed()
                return
            friend = self._friend_notice() if in_band else None
            if friend is not None:                  # Funkfreund-Meldung antippen = hin (0.2.1.439)
                self._stations.dismiss_notice()
                tg = friend[1]
                if tg:
                    self._run(lambda: (self._unmute(), self._actions.tg_entry_finish(str(int(tg)))))
                return
            key = key_at(x, y)
            _log.info("Touch: x=%.0f y=%.0f → %s", x, y, key or "kein Feld")
            if key is None:
                return
            if key.startswith("open:"):
                self._open(key.split(":", 1)[1])
                return
            if key == MUTE_KEY:                 # Stumm-Feld: nur Empfang, ohne „3 s = aus“
                self._run(self._toggle_mute)
                return
            if self._held is not None:
                self.release()
            self._held = key
            self._feed(key, True, self._clock())
            return
        if self.page == pages.TOUCHCAL and self._touch_cal is not None:
            if self._touch_cal.phase == "done":
                self._open(PARENT[pages.TOUCHCAL])
            else:
                self._touch_cal.press(x, y)
            return
        view = self.view()
        if view.toast:                          # erster Tipp blendet den Fehlerhinweis aus
            self._wifi.dismiss_toast()
            return
        action = pages.action_at(view, x, y)
        _log.info("Touch %s: x=%.0f y=%.0f → %s", self.page, x, y, action or "kein Feld")
        if action is not None:
            self._do(action)

    def release(self) -> None:
        key, self._held = self._held, None
        if key is not None:
            self._feed(key, False, self._clock())

    # ------------------------------------------------------------ Tasten der Front
    def key(self, action: str, pressed: bool) -> None:
        """Eine der 9 Tasten (Aktion aus ``key_actions``) gedrückt oder losgelassen."""
        controller_key = CONTROLLER_KEYS.get(action)
        if pressed and self.notice():
            return
        if pressed and self._wake():
            return
        if pressed and action == "menu" and self._double_ok():
            return
        if not pressed:
            if controller_key is not None and controller_key in self._held_keys:
                self._held_keys.discard(controller_key)
                self._feed(controller_key, False, self._clock())
            return
        if controller_key is not None and (self.page == MAIN or action in ANY_PAGE):
            if self.page == MAIN and action.startswith("fav"):
                self._browse = None             # Platz gewählt: Blättern vorbei
            self._held_keys.add(controller_key)
            self._feed(controller_key, True, self._clock())
            return
        if action in FUNCTION_KEYS:                 # F1–F4 kurz mit Funktion (0.2.1.445)
            if self.page == MAIN:
                self.function(action)
            return
        if self.page == MAIN:
            if action in OPEN_KEYS:                 # frei belegte F-Taste (0.2.1.426)
                self._open(OPEN_KEYS[action])
                return
            if action == "menu":
                if self._browsed() is not None:
                    self._connect_browsed()
                else:
                    self._open(MENU)
            elif action in ("prev", "next"):
                self._browse_step(-1 if action == "prev" else 1)
            return
        self._page_key(action)

    def function(self, name: str, slot: int = 0) -> None:
        """Funktion einer Taste (lang, zusammen oder F1–F4 kurz), auf jeder Seite (0.2.1.445)."""
        if self.notice() or name in ("", "none"):
            return
        actions = self._actions
        if name in ("fav1", "fav2", "fav3", "fav4"):
            number = int(name[-1])
            self._browse = None
            self._open(MAIN)
            self._run(lambda: (self._unmute(), actions.select_hotlist(number)))
        elif name == "save" and slot:
            self._run(lambda: actions.save_hotlist(slot))
        elif name == "mute":
            self._run(self._toggle_mute)
        elif name == "agc":
            toggle = getattr(actions, "toggle_agc", None)
            if callable(toggle):
                self._run(toggle)
        elif name == "record":
            self.toggle_recording()
        elif name == "qso":
            if not self.start_qso() and self._qso is not None and self._qso.partner is not None:
                self._open(QSO)
        elif name == "recall":
            self._recall_last()
        elif name == "net":
            self.switch_network()
        elif name in ("reflector", "room"):
            self._ysf_open(name)
        elif name in FUNCTION_PAGES:
            if name == "friends" and self._ysf_active():
                return                          # Funkfreunde kommen von BrandMeister (nur DMR)
            self._open(FUNCTION_PAGES[name])
        elif name in ("announce", "night") and self._operation_settings is not None:
            source = self._operation_settings
            self._run(lambda: source.change(name, 1))
        elif name == "screen":
            self._forced_dark = True

    def _recall_last(self) -> None:
        """Rückruf an die zuletzt gehörte Station (Privatruf, nur DMR)."""
        st = self._stations
        if st is None or self._ysf_active():
            return
        try:
            entries = self._filter_heard(list(self._actions.operation.recent_heard(10)))
        except Exception:
            entries = []
        entry = next((e for e in entries if int(getattr(e, "source_id", 0) or 0)), None)
        if entry is None:
            return
        source_id, callsign = int(entry.source_id), (getattr(entry, "callsign", "") or "").strip()
        self._open(MAIN)
        self._run(lambda: st.call_private(source_id, callsign))

    def _page_key(self, action: str) -> None:
        number = {"fav1": 0, "fav2": 1, "fav3": 2, "fav4": 3}.get(action)
        if action == "menu":
            if self.page == ENTRY and self.digits:
                self._do("ok")
            elif self.page == KEYBOARD:
                self._do("kb:ok")
            else:
                self._do("back")
        elif self.page == MENU and number is not None:
            self._do(pages.menu_actions(self._ysf_active())[number])
        elif self.page == SETTINGS and number is not None:
            self._do(pages.settings_actions()[number])
        elif self.page == KEYBOARD and action == "prev":
            self._do("kb:del")
        elif self.page in INFO_PAGES and number is not None:
            buttons = self.view().buttons
            if number < len(buttons) and buttons[number][2]:
                self._do(buttons[number][0])
        elif self.page in LIST_PAGES:
            if action in ("prev", "next"):
                self._do("up" if action == "prev" else "down")
            elif number is not None:
                index = self.offset + number
                if index < len(self._entries(fresh=True)):
                    self._choose(index)
        elif self.page == ENTRY and action == "prev":
            self._do("del")

    def _browse_step(self, step: int) -> None:
        """◀/▶: nur blättern (Band), verbunden wird erst mit OK."""
        favorites = _favorites(self._actions)
        if not favorites:
            return
        with self._lock:
            index = self._browse if self._browsed() is not None else None
            if index is None:
                current = getattr(self._actions.operation, "talkgroup", None)
                index = next((i for i, channel in enumerate(favorites)
                              if current is not None and int(channel.talkgroup) == int(current)), None)
            if index is None:
                index = 0 if step > 0 else len(favorites) - 1
            else:
                index = (index + step) % len(favorites)
            self._browse = index
            self._browse_until = self._clock() + BROWSE_SECONDS

    def _double_ok(self) -> bool:
        """OK zum zweiten Mal binnen ``DOUBLE_OK_SECONDS`` → Funkseite (der erste Druck wirkte schon).

        Nicht nach dem Kennwort (Tastatur, „speichern als“): da soll ein schnelles zweites OK nichts verwerfen."""
        now = self._clock()
        last, page = self._last_ok
        self._last_ok = (now, self.page)
        if now - last < DOUBLE_OK_SECONDS and page not in (KEYBOARD, WIFI_KIND):
            self._last_ok = (-1e9, "")
            if self.page != MAIN:
                self._open(MAIN)
            return True
        return False

    def _toggle_mute(self) -> None:
        toggle = getattr(self._actions, "toggle_receive_mute", None)
        if callable(toggle):
            toggle()

    def _unmute(self) -> None:
        """TG-Wechsel über die Seiten hebt „stumm“ auf (wie die Tasten über den Controller)."""
        clear = getattr(self._actions, "clear_receive_mute", None)
        if callable(clear):
            clear()

    def _connect_browsed(self) -> None:
        index, self._browse = self._browse, None
        if index is None:
            return

        def job() -> None:
            self._unmute()
            self._actions._browse_index = index
            self._actions.select_browsed()
        self._run(job)

    # ------------------------------------------------------------ Aktionen
    def _open(self, page: str) -> None:
        if page == CALLBACK:                    # Menü → Rückruf: Tastatur fürs Rufzeichen (0.2.1.439)
            self._keyboard_for("callback")
            return
        if page == YSF_SEARCH:                  # Menü → Reflektor (YSF, 0.2.1.445)
            self._ysf_open("reflector")
            return
        if page == YSF_ROOM:
            self._ysf_open("room")
            return
        if page in (FRIENDS, BLOCKS, STATION, FRIEND, PICK) and self._stations is not None \
                and page != self.page:
            self._stations.message = ""
        if self._touch_cal is not None and self.page == pages.TOUCHCAL and page != pages.TOUCHCAL:
            self._touch_cal.cancel()            # laufende Probe zurücknehmen
        with self._lock:
            self.page, self.offset, self.digits = page, 0, ""
            self._confirm_until = 0.0
            self._confirm_action = ""
            self._cache = ("", -1e9, [])
            self._kb_message = ""
        if page == WIFI and self._wifi is not None:
            self._wifi.refresh()
        if page == pages.TOUCHCAL and self._touch_cal is not None:
            self._touch_cal.start()

    def _do(self, action: str) -> None:
        if action == "back":
            if self.page == KEYBOARD:
                self._open(KB_PURPOSES.get(self._kb_purpose, KB_PURPOSES["wifi"])[3])
            else:
                self._open(PARENT.get(self.page, MENU))
        elif action == NEW_ACTION:
            if self.page in (FRIENDS, BLOCKS):
                self._keyboard_for("friend" if self.page == FRIENDS else "block")
        elif action == QSO_END_ACTION:
            if self._qso is not None:
                self._qso.stop()
            self._open(MAIN)
        elif action == QSO_PHOTO_ACTION:
            if self._qso is not None:
                self._qso.toggle_big()          # Bild groß ↔ klein (0.2.1.445)
        elif action == REC_ACTION:
            self.toggle_recording()
        elif action == NET_SWITCH_ACTION:
            self.switch_network()
        elif action in ("do:pc_yes", "do:pc_no") and self._stations is not None:
            yes, st = action == "do:pc_yes", self._stations
            self._open(MAIN)
            if yes:
                self._run(lambda: (self._unmute(), st.answer_private(True)))
            else:
                st.answer_private(False)
        elif action.startswith("do:st_") or action.startswith("do:fr_"):
            self._station_action(action)
        elif action == WIFI_SCAN_ACTION:
            if self._wifi is not None:
                if self.page != WIFI_SCAN:
                    self._open(WIFI_SCAN)
                self._wifi.scan()
        elif action == LTE_CHECK_ACTION:
            signal = getattr(self._lte, "signal", None)
            if signal is not None and signal.probe():
                self.page = LTE_CHECK
        elif action.startswith("do:mode:"):
            self._mode_action(action)
        elif action.startswith("do:wifi_") or action.startswith("do:kind:"):
            self._wifi_action(action)
        elif action.startswith("do:studio_"):
            self._studio_action(action)
        elif action.startswith("ch:") or action.startswith("kb:"):
            self._keyboard(action)
        elif action.startswith("do:"):
            self._system_action(action)
        elif action == ANNOUNCE_ACTION:
            if self._announce is not None:
                self._announce.toggle()
        elif action == SHUTDOWN_ACTION:
            if self._clock() < self._confirm_until:
                self._confirm_until = 0.0
                self._notice = "shutdown"       # sofort groß melden (0.2.1.430)
                _log.info("Ausschalten aus dem Menü bestätigt")
                self._run(self._actions.shutdown)
            else:
                self._confirm_until = self._clock() + CONFIRM_SECONDS
        elif action.startswith("set:"):
            parts = action.split(":")
            source = self._setting_source()
            if source is not None:
                step = int(parts[2]) if len(parts) == 3 else 0
                self._run(lambda: source.change(parts[1], step))
        elif action.startswith("open:"):
            self._open(action.split(":", 1)[1])
        elif action in ("up", "down"):
            with self._lock:
                step = -ROWS_PER_PAGE if action == "up" else ROWS_PER_PAGE
                self.offset = max(0, self.offset + step)
        elif action.startswith("row:"):
            self._choose(int(action.split(":", 1)[1]))
        elif action.startswith("digit:"):
            with self._lock:
                if len(self.digits) < MAX_DIGITS:
                    self.digits += action.split(":", 1)[1]
        elif action == "del":
            with self._lock:
                self.digits = self.digits[:-1]
        elif action == "ok":
            digits = self.digits
            if digits:
                self._open(MAIN)
                self._run(lambda: (self._unmute(), self._actions.tg_entry_finish(digits)))

    def _studio_action(self, action: str) -> None:
        studio = self._studio
        if studio is None:
            return
        if action == "do:studio_toggle":
            self._run(studio.toggle)            # Server starten/stoppen nicht im Touch-Faden
        elif action == "do:studio_pair" and studio.running:
            studio.pair()
            self._open(pages.STUDIO_QR)
        elif action == "do:studio_password":
            self._keyboard_for("studiopw")

    def _system_action(self, action: str) -> None:
        system = self._system
        if system is None:
            return
        if action == "do:check":
            system.check_update()
        elif action == "do:install":
            system.install_update()
        elif action == "do:restart":
            system.restart_app()
        elif action == "do:reboot":
            if self._confirm_action == action and self._clock() < self._confirm_until:
                self._confirm_action, self._confirm_until = "", 0.0
                system.reboot()
            else:
                self._confirm_action = action
                self._confirm_until = self._clock() + CONFIRM_SECONDS

    def _keyboard(self, action: str) -> None:
        with self._lock:
            self._kb_message = ""
            if action.startswith("ch:") or action == "kb:space":
                if len(self.kb_text) < MAX_PASSWORD:
                    self.kb_text += " " if action == "kb:space" else action[3:]
            elif action == "kb:del":
                self.kb_text = self.kb_text[:-1]
            elif action == "kb:shift":
                self.kb_mode = "abc" if self.kb_mode == "ABC" else "ABC"
            elif action == "kb:sym":
                self.kb_mode = "abc" if self.kb_mode == "sym" else "sym"
        if action == "kb:ok":
            self._keyboard_done()

    def _lte_bars(self) -> tuple | None:
        """(0–4, live) für die Balken hinter „LTE“ oder None (noch nicht gemessen)."""
        signal = getattr(self._lte, "signal", None)
        try:
            return signal.value() if signal is not None else None
        except Exception:
            return None

    def _lte_check_view(self, announce: bool) -> UiView:
        """Ergebnis von „LTE prüfen“ (0.2.1.448): erste Zeile Ergebnis, darunter die Einzelwerte."""
        lte = self._lte
        signal = getattr(lte, "signal", None)
        if signal is None:
            return UiView(LTE_CHECK, announce=announce)
        if signal.busy:
            lines = (("Ergebnis", "prüfe ..."), ("Hinweis", "LTE ist kurz unterbrochen"))
        elif signal.result is not None:
            lines = (("Ergebnis", signal.result.summary),) + tuple(signal.result.lines)
        else:
            lines = (("Ergebnis", signal.message or "-"),)
        buttons = ((LTE_CHECK_ACTION, "Nochmal prüfen", not signal.busy),)
        return UiView(LTE_CHECK, announce=announce, lines=lines[:6], buttons=buttons)

    def _mode_action(self, action: str) -> None:
        """Internet-Modus; „Nur LTE“ und „Hotspot“ trennen das WLAN (und SSH) – deshalb zweimal tippen."""
        if self._lte is None:
            return
        from .lte import CONFIRM_MODES

        mode = action.split(":", 2)[2]
        if mode in CONFIRM_MODES and not (self._confirm_action == action and self._clock() < self._confirm_until):
            self._confirm_action = action
            self._confirm_until = self._clock() + CONFIRM_SECONDS
            return
        self._confirm_action, self._confirm_until = "", 0.0
        self._lte.set_mode(mode)

    def _wifi_action(self, action: str) -> None:
        wifi = self._wifi
        if wifi is None:
            return
        if action.startswith("do:kind:"):
            ssid, security = self._wifi_target
            wifi.add(ssid, self.kb_text if security != "open" else "", action.split(":", 2)[2], security)
            self.kb_text = ""
            self._open(WIFI)
            return
        if action == pages.WIFI_ON_ACTION:
            wifi.turn_on()
            return
        uuid = self._wifi_uuid
        if action == "do:wifi_connect":
            wifi.connect(uuid)
        elif action in ("do:wifi_up", "do:wifi_down"):
            wifi.shift(uuid, -1 if action == "do:wifi_up" else 1)
        elif action == "do:wifi_remove":
            if self._confirm_action == action and self._clock() < self._confirm_until:
                self._confirm_action, self._confirm_until = "", 0.0
                wifi.remove(uuid)
                self._open(WIFI)
            else:
                self._confirm_action = action
                self._confirm_until = self._clock() + CONFIRM_SECONDS

    def _choose_wifi(self, entry) -> None:
        wifi = self._wifi
        if self.page == WIFI:
            self._open(WIFI_PROFILE)
            self._wifi_uuid = entry.uuid
            return
        known = wifi.profile_for_ssid(entry.ssid)
        if known is not None:
            wifi.connect(known.uuid)
            self._open(WIFI)
            return
        if entry.security == "enterprise":
            wifi.message = "Firmen-WLAN geht hier nicht"
            return
        self._wifi_target = (entry.ssid, entry.security)
        if entry.security == "open":
            self._open(WIFI_KIND)
            return
        self._keyboard_for("wifi")

    def _choose(self, index: int) -> None:
        page = self.page
        entries = self._entries(fresh=True)
        if not 0 <= index < len(entries):
            return
        entry = entries[index]
        if page in (WIFI, WIFI_SCAN):
            if self._wifi is not None:
                self._choose_wifi(entry)
            return
        if page == HEARD and self._stations is not None:       # Station: Rückruf, loggen … (0.2.1.439)
            self._open(STATION)
            self._station = entry
            return
        if page == FRIENDS:
            self._open(FRIEND)
            self._friend_index = index
            return
        if page == BLOCKS and self._stations is not None:
            action = f"unblock:{index}"
            if self._confirm_action == action and self._clock() < self._confirm_until:
                self._confirm_action, self._confirm_until = "", 0.0
                self._guard(lambda: self._stations.remove_block(index))
                self._cache = ("", -1e9, [])
            else:
                self._confirm_action = action
                self._confirm_until = self._clock() + CONFIRM_SECONDS
            return
        if page == PICK and self._stations is not None:
            self._open(MAIN)
            self._run(lambda: self._stations.call_private(entry.dmr_id, entry.callsign))
            return
        if page == YSF_HOSTS and self._ysf is not None:     # Reflektor gewählt → Räume (0.2.1.445)
            self._ysf.load_rooms(entry.number, entry.name)
            self._open(YSF_ROOMS)
            return
        if page == YSF_ROOMS and self._ysf is not None:
            dgid, room_name = entry
            number, reflector_name = self._ysf.reflector
            self._open(MAIN)
            self._ysf.connect(number, (room_name if dgid else reflector_name) or reflector_name, dgid)
            return
        self._open(MAIN)
        if page == FAVS:
            def job() -> None:
                self._unmute()
                self._actions._browse_index = index
                self._actions.select_browsed()
        else:
            tg = getattr(entry, "talkgroup", None)
            if not tg:
                return

            def job() -> None:
                self._unmute()
                self._actions.tg_entry_finish(str(int(tg)))
        self._run(job)
