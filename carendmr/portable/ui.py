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
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from . import pages
from .pages import (
    ANNOUNCE_ACTION, ENTRY, FAVS, HEARD, MAIN, MAX_DIGITS, MENU, NET, PARENT, ROWS_PER_PAGE,
    SETTINGS, SHUTDOWN_ACTION, SOUND, SYSTEM, Row, UiView,
)
from carendmr.box.keypad.controller import FAV, LOUDER, POWER, PTT, QUIETER

from .render import BROWSE_ZONE, MENU_ZONE, key_at

BROWSE_SECONDS = 8.0          # so lange bleibt das Blättern ohne Tastendruck stehen
CONFIRM_SECONDS = 4.0         # „Ausschalten“: zweites Tippen innerhalb dieser Zeit

# Tastenaktion → Taste des Box-Controllers (dort liegen Gesten wie lang halten = speichern)
CONTROLLER_KEYS = {"fav1": FAV[0], "fav2": FAV[1], "fav3": FAV[2], "fav4": FAV[3],
                   "louder": LOUDER, "quieter": QUIETER, "mute": POWER, "ptt": PTT}
ANY_PAGE = frozenset({"louder", "quieter", "ptt"})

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
                 connection=None, system=None) -> None:
        self._actions = actions
        self._announce = announce          # AnnounceSetting (Ansagen ein/aus) oder None
        self._settings = settings          # PortableSettings oder None
        self._internet = internet          # liefert „WLAN“/„LTE“/„offline“ (0.2.1.421)
        self._connection = connection      # internet.ConnectionInfo (Seite Verbindung, 0.2.1.422)
        self._system = system              # system.PortableSystem (Seite System)
        self._confirm_action = ""          # „Gerät neu starten“: wartet auf zweites Tippen
        self._browse: int | None = None    # Index des geblätterten Favoriten
        self._browse_until = 0.0
        self._confirm_until = 0.0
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
        elif self.page == HEARD:
            try:
                entries = list(self._actions.operation.recent_heard(30))
            except Exception:
                entries = []
        self._cache = (self.page, now, entries)
        return entries

    def _row(self, entry) -> Row:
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

    def view(self) -> UiView:
        with self._lock:
            announce = bool(getattr(self._announce, "enabled", False))
            if self.page == MAIN:
                channel = self._browsed()
                browse = None if channel is None else (
                    channel.talkgroup, (getattr(channel, "name", "") or "").strip())
                internet = self._internet() if self._internet is not None else ""
                return UiView(MAIN, announce=announce, browse=browse, internet=internet)
            if self.page == SETTINGS:
                return UiView(SETTINGS, announce=announce)
            if self.page == SOUND:
                values = self._settings.values() if self._settings is not None else ()
                return UiView(SOUND, announce=announce, settings=values)
            if self.page == NET:
                lines = self._connection.lines() if self._connection is not None else ()
                return UiView(NET, announce=announce, lines=tuple(lines))
            if self.page == SYSTEM:
                return self._system_view(announce)
            if self.page not in (FAVS, HEARD):
                return UiView(self.page, digits=self.digits, announce=announce,
                              confirm_shutdown=self._clock() < self._confirm_until)
            entries = self._entries()
            self.offset = max(0, min(self.offset, max(0, len(entries) - 1)))
            shown = entries[self.offset:self.offset + ROWS_PER_PAGE]
            return UiView(self.page, self.offset, rows=tuple(self._row(e) for e in shown),
                          total=len(entries), announce=announce)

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

    # ------------------------------------------------------------ Touch
    def press(self, x: float, y: float) -> None:
        if self.page == MAIN:
            if (MENU_ZONE.x <= x < MENU_ZONE.x + MENU_ZONE.w
                    and MENU_ZONE.y <= y < MENU_ZONE.y + MENU_ZONE.h):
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
            if self._held is not None:
                self.release()
            self._held = key
            self._feed(key, True, self._clock())
            return
        action = pages.action_at(self.view(), x, y)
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
            else:
                self._do("back")
        elif self.page == MENU and number is not None:
            self._do(pages.menu_actions()[number])
        elif self.page == SETTINGS and number is not None:
            self._do(pages.settings_actions()[number])
        elif self.page in (NET, SYSTEM) and number is not None:
            buttons = self.view().buttons
            if number < len(buttons) and buttons[number][2]:
                self._do(buttons[number][0])
        elif self.page in (FAVS, HEARD):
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

    def _connect_browsed(self) -> None:
        index, self._browse = self._browse, None
        if index is None:
            return

        def job() -> None:
            self._actions._browse_index = index
            self._actions.select_browsed()
        self._run(job)

    # ------------------------------------------------------------ Aktionen
    def _open(self, page: str) -> None:
        with self._lock:
            self.page, self.offset, self.digits = page, 0, ""
            self._confirm_until = 0.0
            self._confirm_action = ""
            self._cache = ("", -1e9, [])

    def _do(self, action: str) -> None:
        if action == "back":
            self._open(PARENT.get(self.page, MENU))
        elif action.startswith("do:"):
            self._system_action(action)
        elif action == ANNOUNCE_ACTION:
            if self._announce is not None:
                self._announce.toggle()
        elif action == SHUTDOWN_ACTION:
            if self._clock() < self._confirm_until:
                self._confirm_until = 0.0
                _log.info("Ausschalten aus dem Menü")
                self._run(self._actions.shutdown)
            else:
                self._confirm_until = self._clock() + CONFIRM_SECONDS
        elif action.startswith("set:"):
            parts = action.split(":")
            if self._settings is not None:
                step = int(parts[2]) if len(parts) == 3 else 0
                self._run(lambda: self._settings.change(parts[1], step))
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
                self._run(lambda: self._actions.tg_entry_finish(digits))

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

    def _choose(self, index: int) -> None:
        page = self.page
        entries = self._entries(fresh=True)
        if not 0 <= index < len(entries):
            return
        entry = entries[index]
        self._open(MAIN)
        if page == FAVS:
            def job() -> None:
                self._actions._browse_index = index
                self._actions.select_browsed()
        else:
            tg = getattr(entry, "talkgroup", None)
            if not tg:
                return

            def job() -> None:
                self._actions.tg_entry_finish(str(int(tg)))
        self._run(job)
