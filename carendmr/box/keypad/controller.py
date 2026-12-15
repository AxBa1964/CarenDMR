"""Tastatur-Steuerung der Box: je ``(Taste, Geste)`` eine Aktion.

Die Aktionen liegen hinter einer schlanken Schnittstelle (``KeypadActions``),
damit Dispatch und Gestenerkennung ohne Funkkern, ohne Audio und ohne GPIO
getestet werden können. Die konkrete Umsetzung (BoxOperation, Favoriten,
Ansager, Herunterfahren) kommt in den folgenden Schritten.

Belegung (12-Tasten-Layout, docs/box/CARENDMR_BOX_KONZEPT.md):
- PTT: halten = senden
- 1–4: kurz Hotlist-Platz wählen, lang Favorit speichern
- ◀/▶ (prev/next): kurz blättern, doppelt angesagten Eintrag wählen
- +/− (louder/quieter): kurz lauter/leiser; **beide zusammen** = AGC an/aus
- Info: kurz „Wo bin ich", lang voller Status, doppelt letzte Ansage wiederholen
- Info + ◯ zusammen: WLAN-Einrichtungs-Hotspot starten (nochmal: abbrechen)
- Platz 1 + ◯ zusammen **halten** (3 s): Box neu starten (Hinweis beim Drücken)
- X + Info zusammen **halten** (3 s): angesagten Favoriten löschen (0.2.1.202)
- X: kurz „Wer war das?", doppelt Netz wechseln (0.2.1.201)
- X halten: Talkgroup-Nummer eingeben (Ziffern siehe ``DIGIT_KEYS``, PTT löscht
  die letzte Ziffer); beim Loslassen verbinden, neue Nummer als Favorit anlegen
- ◀ + ▶ zusammen **halten**: Sprachbefehl sprechen, loslassen = erkennen (0.2.1.208)
- ◯ (power): kurz Empfang stumm/laut, lang (3 s) Herunterfahren, dreimal Web-Verwaltung

Jede andere Taste hebt eine mit der Kreis-Taste gesetzte Empfang-Stummschaltung
wieder auf (damit man nach einem Talkgroup-Wechsel nicht rätselt, warum nichts
zu hören ist).
"""
from __future__ import annotations

from typing import Callable, Protocol, runtime_checkable

from .gestures import Gesture, GestureRecognizer, KeyConfig

# Interne Tastennamen. Die GPIO-Quelle bildet die physischen Pins darauf ab.
PTT = "ptt"
FAV = ("fav1", "fav2", "fav3", "fav4")
PREV, NEXT = "prev", "next"
LOUDER, QUIETER = "louder", "quieter"
INFO, X, POWER = "info", "x", "power"
# Kombination: + und − zusammen schaltet die AGC um (0.2.1.187)
VOLUME_BOTH = "louder+quieter"
# Info + großer Kreis zusammen: WLAN-Einrichtungs-Hotspot (0.2.1.189)
INFO_POWER = "info+power"
# Platz 1 + großer Kreis zusammen halten: Box neu starten (0.2.1.199)
FAV1_POWER = "fav1+power"
# Platz 4 + großer Kreis zusammen 3 s halten: Fernwartung starten/beenden (0.2.1.310)
FAV4_POWER = "fav4+power"
# X + Info zusammen halten: angesagten Favoriten löschen (0.2.1.202)
X_INFO = "x+info"
# ◀ + ▶ zusammen halten: Sprachbefehl (drücken = zuhören, loslassen = erkennen, 0.2.1.208)
VOICE = "prev+next"
DEFAULT_COMBOS: dict[str, tuple[str, str]] = {
    VOLUME_BOTH: (LOUDER, QUIETER),
    INFO_POWER: (INFO, POWER),
    FAV1_POWER: (FAV[0], POWER),
    FAV4_POWER: (FAV[3], POWER),
    X_INFO: (X, INFO),
    VOICE: (PREV, NEXT),
}
DEFAULT_COMBO_RELEASES = frozenset({VOICE})

# X halten: Nummerneingabe (0.2.1.201). Ziffernbelegung nach Wunsch des Nutzers.
DIGIT_KEYS: dict[str, str] = {
    FAV[0]: "1", FAV[1]: "2", FAV[2]: "3", FAV[3]: "4",
    POWER: "5", PREV: "6", NEXT: "7", QUIETER: "8", LOUDER: "9", INFO: "0",
}
MAX_TG_DIGITS = 7

POWER_LONG_SECONDS = 3.0
REBOOT_HOLD_SECONDS = 3.0
DELETE_HOLD_SECONDS = 3.0
MAINTENANCE_HOLD_SECONDS = 3.0
DEFAULT_COMBO_HOLDS: dict[str, float] = {FAV1_POWER: REBOOT_HOLD_SECONDS,
                                         FAV4_POWER: MAINTENANCE_HOLD_SECONDS,
                                         X_INFO: DELETE_HOLD_SECONDS}


def default_key_configs() -> dict[str, KeyConfig]:
    """Gesten-Schwellen je Taste nach dem entschiedenen Layout."""
    configs: dict[str, KeyConfig] = {PTT: KeyConfig(is_hold=True)}
    for name in FAV:
        configs[name] = KeyConfig(has_long=True)            # kurz wählen, lang speichern
    configs[PREV] = KeyConfig(has_double=True)              # kurz blättern, doppelt wählen
    configs[NEXT] = KeyConfig(has_double=True)
    configs[LOUDER] = KeyConfig()                            # nur kurz
    configs[QUIETER] = KeyConfig()
    # Info: kurz wo bin ich, lang Status, doppelt wiederholen, dreimal Tastenhilfe (0.2.1.311).
    configs[INFO] = KeyConfig(has_long=True, has_double=True, has_triple=True)
    configs[X] = KeyConfig(has_long=True, has_double=True)  # kurz wer, doppelt Netz, halten Nummer
    # Großer Kreis: lang (3 s) Herunterfahren, dreimal kurz = Web-Verwaltung starten.
    configs[POWER] = KeyConfig(has_long=True, has_triple=True, long_seconds=POWER_LONG_SECONDS)
    return configs


@runtime_checkable
class KeypadActions(Protocol):
    """Was die Tastatur auslösen kann. Konkrete Umsetzung folgt (0.2.1.118+)."""
    def ptt_start(self) -> None: ...
    def ptt_stop(self) -> None: ...
    def select_hotlist(self, slot: int) -> None: ...
    def save_hotlist(self, slot: int) -> None: ...
    def browse(self, direction: int) -> None: ...
    def select_browsed(self) -> None: ...
    def volume_step(self, direction: int) -> None: ...
    def where_am_i(self) -> None: ...
    def full_status(self) -> None: ...
    def repeat_last(self) -> None: ...
    def who_was_that(self) -> None: ...
    def switch_network(self) -> None: ...
    def shutdown(self) -> None: ...
    def start_admin(self) -> None: ...
    def toggle_receive_mute(self) -> None: ...
    def clear_receive_mute(self) -> bool: ...
    def toggle_agc(self) -> None: ...
    def wifi_setup(self) -> None: ...
    def reboot_hint(self) -> None: ...
    def reboot(self) -> None: ...
    def delete_hint(self) -> None: ...
    def delete_favorite(self) -> None: ...
    def tg_entry_start(self) -> bool: ...
    def tg_entry_digit(self, digit: str, digits: str) -> None: ...
    def tg_entry_delete(self, digits: str) -> None: ...
    def tg_entry_finish(self, digits: str) -> None: ...


class KeypadController:
    def __init__(self, actions: KeypadActions, *, configs: dict[str, KeyConfig] | None = None) -> None:
        self._actions = actions
        self._recognizer = GestureRecognizer(configs or default_key_configs(), self._on_gesture,
                                             combos=DEFAULT_COMBOS,
                                             combo_holds=DEFAULT_COMBO_HOLDS,
                                             hold_paused=self._announcing,
                                             combo_releases=DEFAULT_COMBO_RELEASES)
        self._dispatch = self._build_dispatch()
        # Nummerneingabe (X gehalten): None = aus, sonst bisherige Ziffern.
        self._entry: str | None = None
        # Während der Eingabe gedrückte Tasten – ihr Loslassen wird verschluckt.
        self._entry_keys: set[str] = set()
        # Tasten, die die Tastenhilfe beendet haben – ihr Loslassen wird verschluckt.
        self._help_keys: set[str] = set()

    def _build_dispatch(self) -> dict[tuple[str, Gesture], Callable[[], None]]:
        a = self._actions
        table: dict[tuple[str, Gesture], Callable[[], None]] = {
            (PTT, Gesture.HOLD_START): a.ptt_start,
            (PTT, Gesture.HOLD_END): a.ptt_stop,
            (PREV, Gesture.SHORT): lambda: a.browse(-1),
            (NEXT, Gesture.SHORT): lambda: a.browse(+1),
            (PREV, Gesture.DOUBLE): a.select_browsed,
            (NEXT, Gesture.DOUBLE): a.select_browsed,
            (LOUDER, Gesture.SHORT): lambda: a.volume_step(+1),
            (QUIETER, Gesture.SHORT): lambda: a.volume_step(-1),
            (INFO, Gesture.SHORT): a.where_am_i,
            (INFO, Gesture.LONG): a.full_status,
            (INFO, Gesture.DOUBLE): a.repeat_last,
            (INFO, Gesture.TRIPLE): lambda: getattr(a, "key_help", lambda: None)(),
            (X, Gesture.SHORT): a.who_was_that,
            (X, Gesture.DOUBLE): a.switch_network,
            (X, Gesture.LONG): self._start_entry,
            (POWER, Gesture.SHORT): a.toggle_receive_mute,
            (POWER, Gesture.LONG): a.shutdown,
            (POWER, Gesture.TRIPLE): a.start_admin,
            (VOLUME_BOTH, Gesture.COMBO): lambda: getattr(a, "toggle_agc", lambda: None)(),
            (INFO_POWER, Gesture.COMBO): lambda: getattr(a, "wifi_setup", lambda: None)(),
            (FAV1_POWER, Gesture.COMBO): lambda: getattr(a, "reboot_hint", lambda: None)(),
            (FAV1_POWER, Gesture.LONG): lambda: getattr(a, "reboot", lambda: None)(),
            (FAV4_POWER, Gesture.COMBO): lambda: getattr(a, "maintenance_hint", lambda: None)(),
            (FAV4_POWER, Gesture.LONG): lambda: getattr(a, "maintenance_toggle", lambda: None)(),
            (X_INFO, Gesture.COMBO): lambda: getattr(a, "delete_hint", lambda: None)(),
            (X_INFO, Gesture.LONG): lambda: getattr(a, "delete_favorite", lambda: None)(),
            (VOICE, Gesture.COMBO): lambda: getattr(a, "voice_start", lambda: None)(),
            (VOICE, Gesture.COMBO_END): lambda: getattr(a, "voice_stop", lambda: None)(),
        }
        for slot, name in enumerate(FAV, start=1):
            table[(name, Gesture.SHORT)] = (lambda s=slot: a.select_hotlist(s))
            table[(name, Gesture.LONG)] = (lambda s=slot: a.save_hotlist(s))
        return table

    # Die Kreis-Taste kurz schaltet den Empfang stumm; alle anderen Tasten heben
    # eine solche Stummschaltung zuerst wieder auf.
    _MUTE_TOGGLE = (POWER, Gesture.SHORT)

    def _on_gesture(self, key: str, gesture: Gesture) -> None:
        handler = self._dispatch.get((key, gesture))
        if handler is None:
            return
        try:
            if (key, gesture) != self._MUTE_TOGGLE:
                clear = getattr(self._actions, "clear_receive_mute", None)
                if callable(clear):
                    clear()
            handler()
        except Exception:
            # Ein Fehler in einer Aktion darf nie die Tasten-Erkennung beenden.
            import logging
            logging.getLogger("carendmr.box.keypad").exception(
                "Fehler bei Taste %s / Geste %s", key, getattr(gesture, "value", gesture))

    def _announcing(self) -> bool:
        """Spricht die Box noch? Dann zählt die Haltezeit (Neustart/Löschen) noch nicht."""
        busy = getattr(self._actions, "announcing", None)
        return bool(busy()) if callable(busy) else False

    # ------------------------------------------------- Nummerneingabe (X halten)
    def _start_entry(self) -> None:
        start = getattr(self._actions, "tg_entry_start", None)
        if not callable(start) or not start():
            return
        self._entry = ""

    def _entry_feed(self, key: str, pressed: bool) -> bool:
        """Behandelt eine Taste während der Nummerneingabe. True = verbraucht."""
        if not pressed and key in self._entry_keys:
            self._entry_keys.discard(key)
            return True
        if self._entry is None:
            return False
        a = self._actions
        if key == X:
            if not pressed:
                digits, self._entry = self._entry, None
                a.tg_entry_finish(digits)
            return False  # Erkennung bekommt das Loslassen (Zustand aufräumen)
        if not pressed:
            return False
        self._entry_keys.add(key)
        try:
            if key == PTT:
                self._entry = self._entry[:-1]
                a.tg_entry_delete(self._entry)
            elif key in DIGIT_KEYS and len(self._entry) < MAX_TG_DIGITS:
                self._entry += DIGIT_KEYS[key]
                a.tg_entry_digit(DIGIT_KEYS[key], self._entry)
        except Exception:
            import logging
            logging.getLogger("carendmr.box.keypad").exception("Fehler bei der Nummerneingabe")
        return True

    # ------------------------------------------------- Tastenhilfe (Info dreimal)
    def _help_feed(self, key: str, pressed: bool) -> bool:
        """Jeder Tastendruck beendet eine laufende Tastenhilfe – und tut sonst nichts."""
        if not pressed:
            if key in self._help_keys:
                self._help_keys.discard(key)
                return True
            return False
        # Nur echte Methoden fragen (Test-Doubles mit __getattr__ zählen sonst jeden Aufruf).
        if not callable(getattr(type(self._actions), "help_running", None)):
            return False
        try:
            active = bool(self._actions.help_running())
        except Exception:
            active = False
        if not active:
            return False
        self._help_keys.add(key)
        stop = getattr(self._actions, "stop_help", None)
        if callable(stop):
            stop()
        return True

    # Von der Tastenquelle aufgerufen:
    def feed(self, key: str, pressed: bool, now: float) -> None:
        if self._help_feed(key, pressed):
            return
        if self._entry_feed(key, pressed):
            return
        self._recognizer.feed(key, pressed, now)

    @property
    def entering_number(self) -> bool:
        return self._entry is not None

    def tick(self, now: float) -> None:
        self._recognizer.tick(now)
