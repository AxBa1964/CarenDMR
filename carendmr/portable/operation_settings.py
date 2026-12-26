"""Seiten „Betrieb“ und „Tasten“ des DigiFunkPortable (0.2.1.426, Abgleich mit DigiFunk, Axel 25.12.2026).

Betrieb:
- **Sendezeit** – Sendezeitlimit des Funkkerns (0–300 s in 30-s-Schritten, 0 = unbegrenzt), wie am
  DigiFunk über ``AudioSendService.set_tx_safety_limit_seconds`` (gespeichert in ``audio_send.local.json``).
- **Vorwarnung** – kurzer Doppelton einige Sekunden vor dem Sendezeitende (aus/5/10/20/30 s), Logik
  ``carendmr.digifunk.tx_warning.TxWarning``.
- **Serverwechsel** – antwortet der BrandMeister-Master nach einem Abriss länger nicht, auf den anderen
  deutschen Master ausweichen (``carendmr.digifunk.server_switch.ServerSwitch``, Vorgabe aus; nur bei
  master1/master2 direkt). Ob das Kennwort auf beiden Mastern gilt, ist wie beim DigiFunk nicht belegt.
- **Display aus** – nach x Minuten ohne Tippen/Taste wird das Bild schwarz (nie/1/2/5/10 min); Tippen
  oder Taste weckt nur, erst der nächste Druck wirkt. Läuft ein Empfang, bleibt es an.

Tasten: F1–F4 frei belegbar (Platz 1–4, Stumm, Favoriten, Zuletzt gehört, TG eingeben, Einstellungen,
nichts). Gespeichert unter ``key_actions`` in ``portable.local.json``, wirkt sofort.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Callable

from .config import CONFIG_FILE, DEFAULT_KEY_ACTIONS
from .sound import save_key

_log = logging.getLogger("carendmr.portable")

TX_LIMIT_STEP, TX_LIMIT_MAX = 30, 300
WARNING_CHOICES = (0, 5, 10, 20, 30)
DEFAULT_WARNING = 10
SCREEN_CHOICES = (0, 1, 2, 5, 10)          # Minuten; 0 = nie
DEFAULT_SCREEN = 0

# 0.2.1.439: dazu Nachts dunkel, Kurze Durchgänge ausblenden (wie DigiFunk) und Ansagen (aus Klang).
NIGHT_CHOICES = ("aus", "22-6", "21-7", "23-7")
NIGHT_LABELS = {"aus": "Aus", "22-6": "22 - 6 Uhr", "21-7": "21 - 7 Uhr", "23-7": "23 - 7 Uhr"}
NIGHT_DIM = 0.35                            # so hell bleibt das Bild nachts (Anteil)
MIN_CALL_CHOICES = (0, 1, 2, 3)             # Sekunden, 0 = alle zeigen
DEFAULT_MIN_CALL = 1
ROWS = (("txlimit", "Sendezeit", "step"), ("warn", "Vorwarnung", "toggle"),
        ("server", "Serverwechsel", "toggle"), ("screen", "Display aus", "toggle"),
        ("night", "Nachts dunkel", "toggle"), ("mincall", "Kurze Durchg.", "toggle"),
        ("announce", "Ansagen", "toggle"))

F_KEYS = ("F1", "F2", "F3", "F4")
KEY_ROWS = tuple((name, name, "toggle") for name in F_KEYS)
# 0.2.1.444: F1–F4 kurz können jetzt jede Funktion außer „Platz speichern“ (``keymap.FUNCTIONS``).
F_CHOICES = ("fav1", "fav2", "fav3", "fav4", "mute", "favs", "heard", "entry", "settings",
             "agc", "record", "qso", "recall", "net", "reflector", "room", "friends", "sound",
             "announce", "screen", "night", "none")
F_LABELS = {"fav1": "Platz 1", "fav2": "Platz 2", "fav3": "Platz 3", "fav4": "Platz 4", "mute": "Stumm",
            "favs": "Favoriten", "heard": "Zuletzt gehört", "entry": "TG eingeben",
            "settings": "Einstellungen", "none": "nichts"}
# Tasten-Seite am Gerät (0.2.1.444): oben „Ansicht“ (kurz / lang F1-F4 / lang OK < > / zusammen).
KEY_TABS = ("kurz", "langF", "langOK", "zusammen")
KEY_TAB_LABELS = {"kurz": "kurz F1-F4", "langF": "lang F1-F4", "langOK": "lang OK < >", "zusammen": "zusammen"}
GESTURE_ROW_LABELS = {"F1:lang": "F1 lang", "F2:lang": "F2 lang", "F3:lang": "F3 lang", "F4:lang": "F4 lang",
                      "OK:lang": "OK lang", "LEFT:lang": "< lang", "RIGHT:lang": "> lang",
                      "PLUS+MINUS": "+ und -", "LEFT+RIGHT": "< und >", "F1+F4": "F1 und F4",
                      "F2+F3": "F2 und F3"}
TAB_KEYS = {"kurz": F_KEYS, "langF": ("F1:lang", "F2:lang", "F3:lang", "F4:lang"),
            "langOK": ("OK:lang", "LEFT:lang", "RIGHT:lang"),
            "zusammen": ("PLUS+MINUS", "LEFT+RIGHT", "F1+F4", "F2+F3")}
# Fest belegt (nicht umbelegbar, Axel 26.12.2026)
FIXED_SHORT = {"PLUS": "lauter", "MINUS": "leiser", "LEFT": "voriger Favorit", "RIGHT": "nächster Favorit",
               "OK": "Menü bzw. bestätigen, doppelt = Funkseite"}


def function_label(value: str) -> str:
    from .keymap import FUNCTION_LABELS

    return F_LABELS.get(value) or FUNCTION_LABELS.get(value, value)


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _next(choices, value, step: int = 1):
    index = choices.index(value) if value in choices else 0
    return choices[(index + step) % len(choices)]


class OperationSettings:
    def __init__(self, project_root: Path, actions=None) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        self._actions = actions
        data = _load(self._path)
        self.warning = data.get("tx_warning_seconds", DEFAULT_WARNING)
        if self.warning not in WARNING_CHOICES:
            self.warning = DEFAULT_WARNING
        self.server_auto = data.get("server_auto") is True
        self.server_home = str(data.get("server_home", "") or "")
        self.screen = data.get("screen_off_minutes", DEFAULT_SCREEN)
        if self.screen not in SCREEN_CHOICES:
            self.screen = DEFAULT_SCREEN
        self.night = data.get("night_dim", "aus") if data.get("night_dim", "aus") in NIGHT_CHOICES else "aus"
        self.min_call = data.get("min_call_seconds", DEFAULT_MIN_CALL)
        if self.min_call not in MIN_CALL_CHOICES:
            self.min_call = DEFAULT_MIN_CALL
        self.announce_row = None            # PortableSettings (Ansagen), vom Aufbau gesetzt

    def is_night(self, now=None) -> bool:
        """Liegt ``now`` (Uhrzeit, Vorgabe jetzt) im Nachtfenster?"""
        if self.night == "aus":
            return False
        from datetime import datetime, time as clock_time

        from carendmr.digifunk.night import in_window

        start, end = (int(part) for part in self.night.split("-"))
        now = now or datetime.now().time()
        return in_window(now, clock_time(start, 0), clock_time(end, 0))

    # ----------------------------------------------------------- Funkkern
    def _audio(self):
        operation = getattr(self._actions, "operation", None)
        core = getattr(operation, "_core", None)
        return getattr(core, "audio_send_service", None)

    def tx_limit(self) -> int | None:
        try:
            return int(self._audio().tx_safety_limit_seconds)
        except Exception:
            return None

    def _set_tx_limit(self, step: int) -> None:
        audio, current = self._audio(), self.tx_limit()
        if audio is None or current is None:
            return
        base = int(round(current / TX_LIMIT_STEP)) * TX_LIMIT_STEP
        value = max(0, min(TX_LIMIT_MAX, base + (TX_LIMIT_STEP if step > 0 else -TX_LIMIT_STEP)))
        try:
            audio.set_tx_safety_limit_seconds(value)
            # Der Audio-Dienst speichert auch „agc_enabled“ – vorher mit dem Empfang abgleichen.
            audio.set_agc_enabled(bool(getattr(getattr(self._actions, "operation", None), "agc_enabled", True)))
            audio.save_settings()
        except Exception as error:
            _log.warning("Sendezeit nicht geändert: %s", error)
            return
        _log.info("Sendezeitlimit: %s s", value)

    # ----------------------------------------------------------- Seite
    def values(self) -> tuple[tuple[str, str, bool], ...]:
        limit = self.tx_limit()
        limit_text = "?" if limit is None else ("unbegrenzt" if limit == 0 else f"{limit} s")
        return (("txlimit", limit_text, False),
                ("warn", f"{self.warning} s vorher" if self.warning else "Aus", bool(self.warning)),
                ("server", "Ein" if self.server_auto else "Aus", self.server_auto),
                ("screen", f"nach {self.screen} min" if self.screen else "Nie", bool(self.screen)),
                ("night", NIGHT_LABELS[self.night], self.night != "aus"),
                ("mincall", f"unter {self.min_call} s" if self.min_call else "alle zeigen", bool(self.min_call)),
                self.announce_row.announce_value() if self.announce_row is not None else ("announce", "-", False))

    def change(self, key: str, step: int = 0) -> None:
        if key == "txlimit":
            self._set_tx_limit(step or 1)
        elif key == "warn":
            self.warning = _next(WARNING_CHOICES, self.warning)
            save_key(self._path, "tx_warning_seconds", self.warning)
        elif key == "server":
            self.server_auto = not self.server_auto
            save_key(self._path, "server_auto", self.server_auto)
        elif key == "screen":
            self.screen = _next(SCREEN_CHOICES, self.screen)
            save_key(self._path, "screen_off_minutes", self.screen)
        elif key == "night":
            self.night = _next(NIGHT_CHOICES, self.night)
            save_key(self._path, "night_dim", self.night)
        elif key == "mincall":
            self.min_call = _next(MIN_CALL_CHOICES, self.min_call)
            save_key(self._path, "min_call_seconds", self.min_call)
        elif key == "announce" and self.announce_row is not None:
            self.announce_row.change("announce")

    # ----------------------------------------------------------- für ServerSwitch
    @property
    def settings(self):
        return self

    def update(self, **values) -> None:
        if "server_home" in values:
            self.server_home = str(values["server_home"] or "")
            save_key(self._path, "server_home", self.server_home)


class KeyAssignment:
    """Tasten belegen: F1–F4 kurz, lang (F1–F4, OK, ◀, ▶) und zusammen (0.2.1.444).

    ``router`` ist der ``KeyRouter`` (wirkt sofort). Für Gerät und Studio dieselben Funktionen:
    ``key_binding(taste, art)`` → (Wert, fest) und ``set_key(schlüssel, wert)`` mit Prüfung."""

    def __init__(self, project_root: Path, router=None) -> None:
        self._path = Path(project_root) / "config" / CONFIG_FILE
        self._router = router
        self.tab = KEY_TABS[0]

    def current(self) -> dict:
        actions = getattr(self._router, "_actions", None)
        if isinstance(actions, dict):
            return dict(actions)
        saved = _load(self._path).get("key_actions")        # ohne Tasten-Router: gespeicherte Belegung
        return {**DEFAULT_KEY_ACTIONS, **(saved if isinstance(saved, dict) else {})}

    def gestures(self) -> dict:
        """Belegung von lang und zusammen (Schlüssel wie ``keymap.DEFAULT_GESTURES``)."""
        from .keymap import clean_gestures

        gestures = getattr(self._router, "_gestures", None)
        if isinstance(gestures, dict):
            return dict(gestures)
        return clean_gestures(_load(self._path).get("key_gestures"))

    # ------------------------------------------------------------ Gerät: Seite Tasten
    def rows(self) -> tuple:
        rows = [("tab", "Ansicht", "toggle")]
        for name in TAB_KEYS[self.tab]:
            rows.append((name, GESTURE_ROW_LABELS.get(name, name), "step"))
        return tuple(rows)

    def values(self) -> tuple[tuple[str, str, bool], ...]:
        current, gestures = self.current(), self.gestures()
        result = [("tab", KEY_TAB_LABELS[self.tab], True)]
        for name in TAB_KEYS[self.tab]:
            value = current.get(name, "none") if name in F_KEYS else gestures.get(name, "none")
            result.append((name, function_label(value), value != "none"))
        return tuple(result)

    def change(self, key: str, step: int = 0) -> None:
        if key == "tab":
            self.tab = _next(KEY_TABS, self.tab)
            return
        choices = self.choices(key)
        if not choices:
            return
        value = self.current().get(key, "none") if key in F_KEYS else self.gestures().get(key, "none")
        self.set_key(key, _next(choices, value, -1 if step < 0 else 1))

    # ------------------------------------------------------------ gemeinsam mit dem Studio
    def choices(self, key: str) -> tuple[str, ...]:
        """Wählbare Funktionen für einen Schlüssel (leer = fest belegt)."""
        from .keymap import GESTURE_NAMES, gesture_choices

        if key in F_KEYS:
            return F_CHOICES
        if key in GESTURE_NAMES:
            return gesture_choices(key)
        return ()

    def key_binding(self, key: str, press: str = "short") -> tuple[str, bool]:
        """(Funktion, fest) einer Taste je Druckart „short“, „long“ oder „combo“ (``key`` = „F1+F4“)."""
        from .keymap import LONG_KEYS, LONG_SUFFIX

        if press == "short":
            if key in F_KEYS:
                return self.current().get(key, "none"), False
            return ("fixed", True) if key in FIXED_SHORT else ("none", True)
        if press == "long":
            if key in LONG_KEYS:
                return self.gestures().get(key + LONG_SUFFIX, "none"), False
            return "none", True
        if press == "combo":
            gestures = self.gestures()
            return (gestures[key], False) if key in gestures and "+" in key else ("none", True)
        raise ValueError(f"Unbekannte Druckart {press}")

    def set_key(self, name: str, value: str) -> None:
        """``name`` = „F1“ (kurz), „F1:lang“, „OK:lang“ … oder „PLUS+MINUS“ …; wirkt sofort, gespeichert."""
        if name in F_KEYS:
            self.set(name, value)
            return
        if value not in self.choices(name):
            raise ValueError(f"Taste {name}: unbekannte Belegung {value}")
        if self._router is not None and isinstance(getattr(self._router, "_gestures", None), dict):
            self._router._gestures[name] = value
        data = _load(self._path).get("key_gestures")
        saved = dict(data) if isinstance(data, dict) else {}
        saved[name] = value
        save_key(self._path, "key_gestures", saved)
        _log.info("Taste %s: %s", name, value)

    def set(self, key: str, value: str) -> None:
        """F1–F4 kurz direkt setzen (Studio-Tastenbild, 0.2.1.441); wirkt sofort und wird gespeichert."""
        if key not in F_KEYS or value not in F_CHOICES:
            raise ValueError(f"Taste {key}: unbekannte Belegung {value}")
        if self._router is not None:
            self._router._actions[key] = value
        data = _load(self._path).get("key_actions")
        saved = dict(data) if isinstance(data, dict) else {}
        saved[key] = value
        save_key(self._path, "key_actions", saved)
        _log.info("Taste %s: %s", key, value)

    def reset(self) -> None:
        """Alles auf die Startbelegung (F1–F4 Platz 1–4, lang/zusammen wie ``keymap.DEFAULT_GESTURES``)."""
        from .keymap import DEFAULT_GESTURES

        for key in F_KEYS:
            self.set(key, DEFAULT_KEY_ACTIONS[key])
        for name, value in DEFAULT_GESTURES.items():
            self.set_key(name, value)


class OperationWatch:
    """Hintergrund: Vorwarnung vor Sendezeitende und automatischer Serverwechsel."""

    def __init__(self, settings: OperationSettings, operation, *, tone: Callable[[], None] | None = None,
                 switcher=None, interval: float = 0.25, clock: Callable[[], float] = time.monotonic) -> None:
        from carendmr.digifunk.tx_warning import TxWarning

        self._settings = settings
        self._operation = operation
        self._switcher = switcher
        self._interval = interval
        self._clock = clock
        self._stop = threading.Event()
        self.tx = TxWarning(settings.tx_limit, lambda: settings.warning, tone=tone, clock=clock)
        self._silent_since: float | None = None
        self.switch_after = 40.0       # Sekunden „Server antwortet nicht“ bis zum Wechsel

    def tick(self) -> None:
        self.tx.update(bool(getattr(self._operation, "transmitting", False)))
        self._server_tick()

    def _server_tick(self) -> None:
        if self._switcher is None or not self._settings.server_auto or self._switcher.blocked:
            self._silent_since = None
            return
        try:
            state, message = self._operation.connection_state()
        except Exception:
            return
        from carendmr.box.connection_watch import SERVER_SILENT, reason_text

        if str(state).lower() != "error" or reason_text(message) != SERVER_SILENT:
            self._silent_since = None
            return
        now = self._clock()
        if self._silent_since is None:
            self._silent_since = now
            return
        if now - self._silent_since < self.switch_after:
            return
        self._silent_since = None
        host = self._switcher.switch()
        if host:
            _log.info("Automatischer Serverwechsel auf %s", host)
            self._switcher.blocked = True          # in dieser Sitzung nur einmal
            reconnect = getattr(self._operation, "reconnect", None)
            if callable(reconnect):
                threading.Thread(target=reconnect, daemon=True).start()

    def start(self) -> None:
        def loop() -> None:
            while not self._stop.wait(self._interval):
                try:
                    self.tick()
                except Exception as error:
                    _log.warning("Betriebswächter: %s", error)
        threading.Thread(target=loop, name="portable-betrieb", daemon=True).start()

    def close(self) -> None:
        self._stop.set()
