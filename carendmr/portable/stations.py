"""Stationen am DigiFunkPortable: Sperrliste, Funkfreunde, Rückruf, Logbuch (QRZ.com), Standort.

0.2.1.439 (Abgleich mit dem DigiFunk, Axel 26.12.2026). Die Bausteine des DigiFunk werden
unverändert mitbenutzt (alle Qt-frei, gleiche Dateien in ``config/``):

- Sperrliste ``digifunk.blocklist`` – gesperrte Station: Empfang stumm, nicht in „Zuletzt gehört“.
- Funkfreunde ``digifunk.friends`` + ``digifunk.callwatch`` – Meldung, wenn ein Freund irgendwo bei
  BrandMeister spricht. Quelle ist der weltweite Last-Heard-Feed (alle Aussendungen, gefiltert am
  Gerät). Gemessen 26.12.2026 (60 s, Feiertag nachmittags): 905 Meldungen, rund 36 MB pro Stunde.
  Deshalb „Freunde melden“: Aus / Nur WLAN (Vorgabe) / Immer – über LTE nur, wenn ausdrücklich gewollt.
- Rückruf ``digifunk.callback`` – Rufzeichen → DMR-ID aus den Kontaktdaten → Privatruf.
- Logbuch ``digifunk.logbook.DigiLogbook`` – QSO loggen: ADIF-Datei ``data/digifunk_qsos.adi`` (für den
  späteren Export) und, wenn eingerichtet, QRZ.com (Schlüssel in ``config/qrz_logbook.local.json``).
- Ruf-Hinweis ``digifunk.private_call`` (0.2.1.442): Privatruf an die eigene DMR-ID, während eine TG
  läuft → Seite „Anruf“ mit Ja/Nein, bei Ja Privatruf zurück. Kommt über die eigene Verbindung, kein Feed.
- Standort ``digifunk.position`` – Maidenhead-Locator an BrandMeister (gilt ab der nächsten Anmeldung).
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Callable

from .config import CONFIG_FILE

_log = logging.getLogger("carendmr.portable")

FRIEND_MODES = ("aus", "wlan", "immer")
FRIEND_LABELS = {"aus": "Aus", "wlan": "Nur WLAN", "immer": "Immer (~36 MB/h)"}
DEFAULT_FRIEND_MODE = "wlan"
FRIEND_NOTICE_SECONDS = 30.0            # so lange steht die Meldung auf der Funkseite
FEED_MB_PER_HOUR = 36                   # gemessen 26.12.2026
PRIVATE_OFFER_SECONDS = 30.0            # so lange steht die Frage „… ruft dich privat“


def _operation(actions):
    return getattr(actions, "operation", None)


def _history(actions):
    core = getattr(_operation(actions), "_core", None)
    service = getattr(core, "receive_service", None)
    return getattr(service, "history", None)


class PortableStations:
    def __init__(self, project_root: Path, actions=None, *,
                 internet: Callable[[], str] | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 run: Callable[[Callable[[], None]], None] | None = None,
                 hub=None) -> None:
        from carendmr.digifunk.blocklist import Blocklist
        from carendmr.digifunk.friends import FriendList

        from .operation_settings import _load

        self.root = Path(project_root)
        self._path = self.root / "config" / CONFIG_FILE
        self._actions = actions
        self._internet = internet or (lambda: "")
        self._clock = clock
        self._run = run or (lambda job: threading.Thread(target=job, daemon=True).start())
        self.blocklist = Blocklist(self.root)
        self.friends = FriendList(self.root)
        mode = _load(self._path).get("friends_mode", DEFAULT_FRIEND_MODE)
        self.friend_mode = mode if mode in FRIEND_MODES else DEFAULT_FRIEND_MODE
        self._hub = hub
        self._watch = None
        self._logbook = None
        self.message = ""                       # Ergebnis der letzten Aktion (Seite)
        self.notice: tuple[str, int, float] | None = None   # (Text, TG, bis) für die Funkseite
        self.on_friend: Callable[[object], None] | None = None   # Ton/Ansage bei einer Meldung
        self.private_calls = None               # digifunk.private_call.IncomingPrivateCalls (0.2.1.442)
        self.private_offer = None               # (PrivateCall, bis): Frage auf der Seite „Anruf“
        self._private_new = False               # neue Frage → Anzeige öffnet die Seite einmal
        self.on_private: Callable[[object], None] | None = None  # Ton/Ansage beim Privatruf

    def attach(self, actions) -> None:
        if self._actions is None:
            self._actions = actions

    # ----------------------------------------------------------- Sperrliste
    def blocked(self, source_id: int = 0, callsign: str = "") -> bool:
        try:
            return self.blocklist.blocked(int(source_id or 0), str(callsign or ""))
        except Exception:
            return False

    def speaker_blocked(self) -> bool:
        """Gerade empfangene Station gesperrt? (für den Empfang: dann Stille)"""
        if not len(self.blocklist):
            return False
        operation = _operation(self._actions)
        try:
            call = operation.current_call()
        except Exception:
            return False
        if call is None:
            return False
        return self.blocked(getattr(call, "source_id", 0), getattr(call, "callsign", "") or "")

    def toggle_block(self, source_id: int, callsign: str) -> bool:
        """Sperren bzw. entsperren; True = jetzt gesperrt."""
        entries = list(self.blocklist.entries())
        for index, entry in enumerate(entries):
            if (source_id and entry.dmr_id == source_id) or (callsign and entry.callsign == callsign.upper()):
                self.blocklist.remove(index)
                self.message = f"{callsign or source_id} entsperrt"
                return False
        self.blocklist.add(callsign=callsign or "", dmr_id=int(source_id or 0))
        self.message = f"{callsign or source_id} gesperrt"
        return True

    def add_block_text(self, text: str) -> None:
        entry = self.blocklist.add_text(text)
        self.message = f"{entry.label()} gesperrt"

    def remove_block(self, index: int) -> None:
        entry = self.blocklist.entries()[index]
        self.blocklist.remove(index)
        self.message = f"{entry.label()} entsperrt"

    # ----------------------------------------------------------- Funkfreunde
    def friend_index(self, source_id: int = 0, callsign: str = "") -> int | None:
        for index, friend in enumerate(self.friends.entries()):
            if (source_id and friend.dmr_id == source_id) or (callsign and friend.callsign == callsign.upper()):
                return index
        return None

    def add_friend(self, text: str, name: str = "") -> None:
        from carendmr.digifunk.friends import suggest_name

        name = name or suggest_name(self.root, text)
        friend = self.friends.add(text, name)
        self.message = f"{friend.label()} ist Funkfreund"
        self.sync()

    def toggle_friend(self, source_id: int, callsign: str, name: str = "") -> bool:
        """Als Funkfreund aufnehmen bzw. entfernen; True = jetzt Freund."""
        index = self.friend_index(source_id, callsign)
        if index is not None:
            self.friends.remove(index)
            self.message = f"{callsign or source_id} kein Funkfreund mehr"
            self.sync()
            return False
        self.add_friend(callsign or str(source_id), (name or "").split(" ")[0])
        return True

    def toggle_notify(self, index: int) -> bool:
        friend = self.friends.entries()[index]
        self.friends.set_notify(index, not friend.notify)
        self.sync()
        return not friend.notify

    def remove_friend(self, index: int) -> None:
        friend = self.friends.entries()[index]
        self.friends.remove(index)
        self.message = f"{friend.label()} entfernt"
        self.sync()

    def cycle_friend_mode(self) -> str:
        from .sound import save_key

        self.friend_mode = FRIEND_MODES[(FRIEND_MODES.index(self.friend_mode) + 1) % len(FRIEND_MODES)]
        save_key(self._path, "friends_mode", self.friend_mode)
        self.sync()
        return self.friend_mode

    def feed_wanted(self) -> bool:
        if self.friend_mode == "aus":
            return False
        if self.friend_mode == "wlan":
            return self._internet() == "WLAN"
        return True

    def _listening(self) -> int:
        operation = _operation(self._actions)
        if getattr(operation, "call_type", "group") != "group":
            return 0
        return int(getattr(operation, "talkgroup", 0) or 0)

    def _ensure_watch(self):
        if self._watch is None:
            from carendmr.digifunk.callwatch import CallWatch
            from carendmr.digifunk.friends import FRIEND_REPEAT_SECONDS
            from carendmr.digifunk.lastheard import FeedHub

            self._hub = self._hub or FeedHub()
            self._watch = CallWatch(self.friends, enabled=self.feed_wanted, hub=self._hub, need="friends",
                                    repeat_seconds=FRIEND_REPEAT_SECONDS, per_talkgroup=False,
                                    listening=self._listening)
        return self._watch

    def sync(self) -> bool:
        """Feed starten/stoppen je nach Modus, Liste und Internetweg. True = läuft."""
        try:
            return bool(self._ensure_watch().sync())
        except Exception as error:
            _log.warning("Funkfreunde: %s", error)
            return False

    def feed_state(self) -> str:
        watch = self._watch
        state = watch.state if watch is not None else "off"
        return {"on": "läuft", "connecting": "verbindet ...", "off": "aus", "lost": "unterbrochen",
                "missing": "Paket fehlt", "error": "gestört"}.get(state, state)

    def tick(self) -> None:
        """Aus der Anzeige-Schleife (alle paar Sekunden): Feed nachführen, neue Meldungen holen."""
        self.sync()
        if self._hub is not None:
            try:
                self._hub.tick()
            except Exception:
                pass
        if self._watch is None:
            return
        for hit in self._watch.take_hits():
            friend = self.friends.find(hit.source_id, hit.callsign)
            who = friend.label() if friend is not None else hit.station()
            where = f"TG {hit.talkgroup}" + (f" {hit.talkgroup_name}" if hit.talkgroup_name else "")
            text = f"Funkfreund {who} auf {where}"
            if len(text) > 38:                  # Band fasst 38 Zeichen: dann ohne TG-Namen
                text = f"{who} auf TG {hit.talkgroup}"
            self.notice = (text[:60], int(hit.talkgroup or 0),
                           self._clock() + FRIEND_NOTICE_SECONDS)
            _log.info("Funkfreund aktiv: %s auf TG %s", who, hit.talkgroup)
            if self.on_friend is not None:
                try:
                    self.on_friend(hit)
                except Exception:
                    pass

    # ----------------------------------------------------------- Ruf-Hinweis (0.2.1.442)
    def install_private_calls(self, operation) -> bool:
        """An den Empfang des Funkkerns hängen (``BoxOperation._core``). True bei Erfolg."""
        from carendmr.digifunk.private_call import IncomingPrivateCalls

        core = getattr(operation, "_core", None)
        if core is None:
            return False
        contacts = getattr(getattr(core, "receive_service", None), "contacts", None)
        lookup = (lambda dmr_id: getattr(contacts.lookup(dmr_id), "callsign", "")) if contacts is not None else None
        calls = IncomingPrivateCalls(lookup)
        if not calls.install(core):
            return False
        self.private_calls = calls
        return True

    def tick_private(self) -> None:
        """Aus der Anzeige-Schleife (jedes Bild): neue Privatrufe abholen."""
        calls = self.private_calls
        if calls is None:
            return
        for call in calls.take():
            if self.blocked(call.source_id, call.callsign):
                continue
            self.private_offer = (call, self._clock() + PRIVATE_OFFER_SECONDS)
            self._private_new = True
            _log.info("Ruf-Hinweis: %s ruft privat", call.station())
            if self.on_private is not None:
                try:
                    self.on_private(call)
                except Exception:
                    pass

    def current_private(self):
        offer = self.private_offer
        if offer is None:
            return None
        if self._clock() >= offer[1]:
            self.private_offer = None
            return None
        return offer[0]

    def take_new_private(self) -> bool:
        """True genau einmal je neuer Frage (die Anzeige wechselt dann auf „Anruf“)."""
        new, self._private_new = self._private_new, False
        return new and self.current_private() is not None

    def answer_private(self, yes: bool) -> None:
        call = self.current_private()
        self.private_offer = None
        if call is None:
            return
        if yes:
            self.call_private(call.source_id, call.station())
        else:
            _log.info("Ruf-Hinweis: %s nicht beantwortet", call.station())

    def current_notice(self) -> tuple[str, int] | None:
        notice = self.notice
        if notice is None:
            return None
        if self._clock() >= notice[2]:
            self.notice = None
            return None
        return notice[0], notice[1]

    def dismiss_notice(self) -> None:
        self.notice = None

    def stop(self) -> None:
        if self._watch is not None:
            self._watch.stop()

    # ----------------------------------------------------------- Rückruf
    def find(self, text: str):
        from carendmr.digifunk.callback import find_stations

        return find_stations(self.root, text)

    def call_private(self, dmr_id: int, label: str = "") -> None:
        operation = _operation(self._actions)
        if operation is None:
            return
        clear = getattr(self._actions, "clear_receive_mute", None)
        if callable(clear):
            clear()
        operation.connect(int(dmr_id), 2, "private")
        self.message = f"Privatruf {label or dmr_id}"
        _log.info("Rückruf: Privatruf an %s", dmr_id)

    # ----------------------------------------------------------- Logbuch
    @property
    def logbook(self):
        if self._logbook is None:
            history = _history(self._actions)
            if history is None:
                return None
            from carendmr.digifunk.logbook import DigiLogbook

            self._logbook = DigiLogbook(self.root, history, run_async=self._run)
            self._logbook.blocked = self.blocked
        return self._logbook

    def log_qso(self, source_id: int, callsign: str) -> str:
        logbook = self.logbook
        if logbook is None:
            raise ValueError("Logbuch nicht bereit")
        summaries = logbook.history.list_station_summaries(limit=200)
        summary = next((s for s in summaries if (source_id and s.source_id == source_id)
                        or (callsign and s.callsign == callsign)), None)
        if summary is None:
            raise ValueError("Station nicht in der Historie")
        result = logbook.log_qso(summary)
        text = f"QSO mit {result.callsign} geloggt" + (", QRZ.com läuft" if result.qrz_started else "")
        if result.errors:
            text = f"{text} ({result.errors[0]})"
        self.message = text
        return text

    def qrz_result(self) -> str:
        """Ergebnis der QRZ.com-Übertragung einmal abholen (für die Meldung)."""
        logbook = self._logbook
        if logbook is None:
            return ""
        result = logbook.take_result()
        if not result:
            return ""
        _name, value, error = result
        self.message = f"QRZ.com: {error}" if error else "QRZ.com: gespeichert"
        return self.message

    def qrz_state(self) -> tuple[bool, bool]:
        """(eingeschaltet, Schlüssel vorhanden)."""
        from carendmr.qrz.logbook import QrzLogbookConfig

        try:
            config = QrzLogbookConfig.load(self.root / "config" / "qrz_logbook.local.json")
        except Exception:
            return False, False
        return bool(config.enabled), bool(config.api_key)

    def toggle_qrz(self) -> bool:
        from carendmr.qrz.logbook import QrzLogbookConfig

        path = self.root / "config" / "qrz_logbook.local.json"
        config = QrzLogbookConfig.load(path)
        if not config.api_key and not config.enabled:
            self.message = "Erst den QRZ-Schlüssel eingeben"
            return False
        QrzLogbookConfig(not config.enabled, config.api_key).save(path)
        return not config.enabled

    def set_qrz_key(self, key: str) -> None:
        from carendmr.qrz.logbook import QrzLogbookConfig

        key = "".join(str(key or "").split()).upper()
        if len(key) < 8:
            raise ValueError("Schlüssel zu kurz")
        QrzLogbookConfig(True, key).save(self.root / "config" / "qrz_logbook.local.json")
        self.message = "QRZ-Schlüssel gespeichert, QRZ.com an"
        _log.info("QRZ.com: Schlüssel gespeichert (nicht protokolliert)")

    # ----------------------------------------------------------- Standort
    def locator(self) -> str:
        from carendmr.digifunk.position import StationPosition

        try:
            return StationPosition(self.root).locator()
        except Exception:
            return ""

    def set_locator(self, text: str) -> None:
        from carendmr.digifunk.position import StationPosition

        result = StationPosition(self.root).set_locator(text)
        self.message = "Standort gelöscht" if result is None else \
            f"Standort {text.strip().upper()} (gilt nach App-Neustart)"


# Zeilen der Seite „Station“ (Einstellungen): (Schlüssel, Beschriftung, Art)
ROWS = (("locator", "Standort", "toggle"), ("qrz", "QRZ.com", "toggle"), ("qrzkey", "QRZ-Schlüssel", "toggle"),
        ("fmode", "Freunde melden", "toggle"), ("friends", "Funkfreunde", "toggle"),
        ("blocks", "Sperrliste", "toggle"))


class StationSettings:
    """Einstellungsseite „Station“; Tippen auf Standort/Schlüssel/Listen öffnet über ``open_page``."""

    def __init__(self, stations: PortableStations) -> None:
        self.stations = stations
        self.open_page: Callable[[str], None] | None = None      # vom UI gesetzt

    def values(self) -> tuple[tuple[str, str, bool], ...]:
        st = self.stations
        enabled, has_key = st.qrz_state()
        friends = st.friends.entries()
        return (("locator", st.locator() or "nicht gesendet", bool(st.locator())),
                ("qrz", "Ein" if enabled else "Aus", enabled),
                ("qrzkey", "gespeichert" if has_key else "eingeben ...", has_key),
                ("fmode", FRIEND_LABELS.get(st.friend_mode, st.friend_mode), st.friend_mode != "aus"),
                ("friends", f"{len(friends)} ...", False),
                ("blocks", f"{len(st.blocklist)} ...", False))

    def change(self, key: str, step: int = 0) -> None:
        st = self.stations
        if key == "qrz":
            st.toggle_qrz()
        elif key == "fmode":
            st.cycle_friend_mode()
        elif self.open_page is not None:
            self.open_page(key)
