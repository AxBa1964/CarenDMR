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
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from . import pages
from .pages import (
    ANNOUNCE_ACTION, ENTRY, FAVS, HEARD, INFO_PAGES, KEYBOARD, LIST_PAGES, MAIN, MAX_DIGITS,
    MAX_PASSWORD, MENU, NET, PARENT, ROWS_PER_PAGE, SETTINGS, SHUTDOWN_ACTION, SOUND, SYSTEM, WIFI,
    WIFI_KIND, WIFI_PROFILE, WIFI_SCAN, WIFI_SCAN_ACTION, LTE, OPERATION, KEYS, SETTING_PAGES, Row, UiView,
)
from carendmr.box.keypad.controller import FAV, LOUDER, POWER, PTT, QUIETER

from .render import BROWSE_ZONE, MENU_HIT, MUTE_KEY, key_at

BROWSE_SECONDS = 8.0          # so lange bleibt das Blättern ohne Tastendruck stehen
CONFIRM_SECONDS = 4.0         # „Ausschalten“: zweites Tippen innerhalb dieser Zeit
DOUBLE_OK_SECONDS = 0.5       # OK zweimal so schnell = direkt auf die Funkseite (0.2.1.434)

# Tastenaktion → Taste des Box-Controllers (dort liegen Gesten wie lang halten = speichern)
CONTROLLER_KEYS = {"fav1": FAV[0], "fav2": FAV[1], "fav3": FAV[2], "fav4": FAV[3],
                   "louder": LOUDER, "quieter": QUIETER, "mute": POWER, "ptt": PTT}
ANY_PAGE = frozenset({"louder", "quieter", "ptt"})
# Frei belegbare F-Tasten, die eine Seite öffnen (0.2.1.426)
OPEN_KEYS = {"favs": FAVS, "heard": HEARD, "entry": ENTRY, "settings": SETTINGS}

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
                 operation_settings=None, keys=None, touch_cal=None) -> None:
        self._actions = actions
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
        self._last_activity = clock()      # Display aus nach x Minuten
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
                entries = list(self._actions.operation.recent_heard(30))
            except Exception:
                entries = []
        self._cache = (self.page, now, entries)
        return entries

    def _row(self, entry) -> Row:
        if self.page == WIFI:
            state = "verbunden" if entry.active else "in Reichweite" if entry.in_range else ""
            rank = self._entries().index(entry) + 1 if entry in self._entries() else 0
            return Row(f"{rank}. {entry.name}", " · ".join(p for p in (entry.ssid, state) if p), entry.active)
        if self.page == WIFI_SCAN:
            security = {"open": "offen", "psk": "Kennwort", "sae": "Kennwort (WPA3)",
                        "enterprise": "Firmen-Anmeldung"}.get(entry.security, entry.security)
            parts = (f"{entry.signal} %", security, "gespeichert" if entry.known else "")
            return Row(entry.ssid, " · ".join(p for p in parts if p), entry.active)
        current = getattr(self._actions.operation, "talkgroup", None)
        tg = getattr(entry, "talkgroup", None)
        if self.page == FAVS:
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
        with self._lock:
            announce = bool(getattr(self._announce, "enabled", False))
            if self.page == MAIN:
                channel = self._browsed()
                browse = None if channel is None else (
                    channel.talkgroup, (getattr(channel, "name", "") or "").strip())
                internet = self._internet() if self._internet is not None else ""
                return UiView(MAIN, announce=announce, browse=browse, internet=internet, dark=self._dark())
            if self.page == SETTINGS:
                return UiView(SETTINGS, announce=announce)
            if self.page in SETTING_PAGES:
                source = self._setting_source()
                values = source.values() if source is not None else ()
                return UiView(self.page, announce=announce, settings=values, dark=self._dark())
            if self.page == NET:
                lines = self._connection.lines() if self._connection is not None else ()
                buttons = ((("open:wifi", "WLAN ...", True),) if self._wifi is not None else ()) + \
                          ((("open:lte", "LTE ...", True),) if self._lte is not None else ())
                return UiView(NET, announce=announce, lines=tuple(lines), buttons=buttons)
            if self.page == SYSTEM:
                return self._system_view(announce)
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
            if self.page == WIFI_PROFILE:
                return self._wifi_profile_view(announce)
            if self.page == WIFI_KIND:
                from .wifi import KINDS

                return UiView(WIFI_KIND, announce=announce, lines=(("Netz", self._wifi_target[0]),),
                              buttons=tuple((f"do:kind:{k}", label, True) for k, label in KINDS))
            if self.page == KEYBOARD:
                return UiView(KEYBOARD, announce=announce, text=self.kb_text, kb_mode=self.kb_mode,
                              message=self._kb_message)
            if self.page not in LIST_PAGES:
                return UiView(self.page, digits=self.digits, announce=announce,
                              confirm_shutdown=self._clock() < self._confirm_until)
            entries = self._entries()
            self.offset = max(0, min(self.offset, max(0, len(entries) - 1)))
            shown = entries[self.offset:self.offset + ROWS_PER_PAGE]
            wifi_page = self._wifi is not None and self.page in (WIFI, WIFI_SCAN)
            message = self._wifi.message if wifi_page else ""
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
        return {SOUND: self._settings, OPERATION: self._operation_settings, KEYS: self._keys}.get(self.page)

    # ------------------------------------------------------------ Display aus (0.2.1.426)
    def note_activity(self) -> None:
        """Tippen, Taste, Empfang oder Senden: Display bleibt bzw. wird wieder an."""
        self._last_activity = self._clock()

    def _dark(self) -> bool:
        minutes = getattr(self._operation_settings, "screen", 0) or 0
        return bool(minutes) and self._clock() - self._last_activity >= minutes * 60.0

    def _wake(self) -> bool:
        """True, wenn der Druck nur geweckt hat (dann wirkt er nicht)."""
        dark = self._dark()
        self.note_activity()
        return dark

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
        if self.page == MAIN:
            if (MENU_HIT.x <= x < MENU_HIT.x + MENU_HIT.w
                    and MENU_HIT.y <= y < MENU_HIT.y + MENU_HIT.h):
                self._open(MENU)
                return
            if (BROWSE_ZONE.x <= x < BROWSE_ZONE.x + BROWSE_ZONE.w
                    and BROWSE_ZONE.y <= y < BROWSE_ZONE.y + BROWSE_ZONE.h
                    and self._browsed() is not None):
                self._connect_browsed()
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
            self._do(pages.menu_actions()[number])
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
            self._open(PARENT.get(self.page, MENU))
        elif action == WIFI_SCAN_ACTION:
            if self._wifi is not None:
                if self.page != WIFI_SCAN:
                    self._open(WIFI_SCAN)
                self._wifi.scan()
        elif action.startswith("do:mode:"):
            self._mode_action(action)
        elif action.startswith("do:wifi_") or action.startswith("do:kind:"):
            self._wifi_action(action)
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
            if len(self.kb_text) < 8:
                self._kb_message = "mindestens 8 Zeichen"
            else:
                self._open(WIFI_KIND)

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
        self._open(KEYBOARD)
        self.kb_text, self.kb_mode = "", "abc"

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
