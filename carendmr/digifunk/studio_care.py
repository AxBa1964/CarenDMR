"""DigiFunk Studio Stufe 2 – Pflege (Qt-frei, 0.2.1.338).

Konzept ``docs/digifunk/software/DIGIFUNK_WEBAPP_KONZEPT.md``, Stufe 2:

- ``/people``: Funkfreunde, Ausguck (beobachten), Sperrliste,
- ``/stations``: Stationen (E7) – Kennwörter nur schreibbar, nie angezeigt,
- ``/wifi``: WLAN-Profile wie am Gerät (``wifi_profiles``); nmcli läuft im Server-Faden,
  nicht im Qt-Faden. Beim Senden kein Wechsel; bei Funkverbindung fragt der Browser nach,
- ``/keys``: Tasten belegen (der Letzte gewinnt, wie am Gerät),
- ``/backup``: Pakete und Sicherungen – Vorschau, Laden, Hochladen, Herunterladen,
- ``/history`` und ``/undo``: Änderungsverlauf und Rückgängig (``studio_journal``),
- ``/restart``: DigiFunk neu starten (nicht beim Senden).

Alles, was Dateien von DigiFunk ändert, läuft über ``StudioBridge.call`` im Qt-Faden und
über das Journal (damit es im Verlauf steht und rückgängig zu machen ist).
"""
from __future__ import annotations

import threading
import urllib.parse
from dataclasses import dataclass
from typing import Any, Callable

from carendmr.digifunk.studio_journal import ChangeJournal, JournalError, area_name, entry_public

PEOPLE_ACTIONS = ("friend_add", "friend_update", "friend_notify", "friend_remove",
                  "watch_add", "watch_remove", "block_add", "block_remove")
STATION_ACTIONS = ("add", "update", "remove", "switch")
WIFI_ACTIONS = ("add", "connect", "rename", "password", "remove", "order")
KEY_ACTIONS = ("assign", "reset", "knob_reverse")
BACKUP_ACTIONS = ("save_package", "save_backup", "remove", "apply", "upload")
ALL_AREAS = ("dmr", "rounds", "settings", "keys", "station")


@dataclass
class CareBridge:
    """Was Stufe 2 von DigiFunk braucht (Aufrufe mit „Qt“ laufen über ``call``)."""

    journal: ChangeJournal
    reload: Callable[[tuple], bool]                     # Qt: Dienste neu laden; True = Neustart nötig
    language: Callable[[], str] = lambda: "de"
    friends: Any = None                                 # FriendList
    watch: Any = None                                   # Watchlist
    block: Any = None                                   # Blocklist
    sync_people: Callable[[], None] | None = None       # Qt: Feeds abgleichen
    last_seen: Callable[[str, int], Any] | None = None  # jeder Faden: Sighting oder None
    suggest_name: Callable[[str], str] | None = None    # jeder Faden
    stations: Callable[[], Any] | None = None           # → StationBook
    switch_station: Callable[[str], None] | None = None  # Qt: wechseln und neu starten
    wifi: Any = None                                    # WifiProfiles (Server-Faden)
    radio_busy: Callable[[], str] = lambda: ""          # Qt: "transmitting" / "connected" / ""
    wifi_changed: Callable[[], None] = lambda: None     # Qt
    bindings: Callable[[], Any] | None = None           # Qt → KeyBindings
    buttons: Callable[[], tuple] = lambda: ()
    knob_reverse: Callable[[], bool] | None = None
    set_knob_reverse: Callable[[bool], None] | None = None
    packages: Callable[[], Any] | None = None           # → PackageService oder None
    restart: Callable[[], None] | None = None           # Qt


def _error(message: str, status: int = 400, **extra):
    from carendmr.digifunk.studio import ApiError

    return ApiError(message, status, **extra)


def _index(data: dict, count: int) -> int:
    from carendmr.digifunk.studio import _int

    value = _int(data.get("index"), "Eintrag")
    if not 0 <= value < count:
        raise _error("Diesen Eintrag gibt es nicht mehr – Liste neu laden.", 409)
    return value


def _text(data: dict, key: str, limit: int = 60) -> str:
    return str(data.get(key, "") or "").strip()[:limit]


def _seen(care: CareBridge, callsign: str, dmr_id: int) -> float | None:
    if care.last_seen is None:
        return None
    try:
        sighting = care.last_seen(callsign, dmr_id)
    except Exception:
        return None
    return float(sighting.at) if sighting is not None else None


class StudioCare:
    """Routen der Stufe 2; ``api`` ist die ``StudioApi`` (Antworten, Bridge)."""

    def __init__(self, api) -> None:
        self.api = api
        self._wifi_lock = threading.Lock()

    @property
    def care(self) -> CareBridge:
        bridge = self.api.bridge
        care = getattr(bridge, "care", None) if bridge is not None else None
        if care is None:
            raise _error("Diese Funktion ist hier nicht verfügbar.", 503)
        return care

    def routes(self) -> dict:
        return {"/people": self.people, "/people/suggest": self.people_suggest, "/stations": self.stations,
                "/wifi": self.wifi, "/wifi/scan": self.wifi_scan, "/keys": self.keys,
                "/backup": self.backup, "/backup/preview": self.backup_preview,
                "/backup/download": self.backup_download, "/history": self.history, "/undo": self.undo,
                "/restart": self.restart}

    # ------------------------------------------------------------ Hilfen
    def call(self, work):
        return self.api.bridge.call(work)

    def lang(self) -> str:
        try:
            return self.care.language()
        except Exception:
            return "de"

    def change(self, areas: tuple, text: str, work, *, undoable: bool = True):
        """Im Qt-Faden ausführen und im Verlauf merken; Rückgabe (Ergebnis, Eintrag als dict)."""
        journal = self.care.journal
        result, entry = self.call(lambda: journal.change(areas, text, work, undoable=undoable))
        return result, entry_public(journal, entry)

    @staticmethod
    def params(request) -> dict:
        return {k: v[0] for k, v in urllib.parse.parse_qs(request.query).items() if v}

    # ------------------------------------------------------------ Leute
    def _people_dict(self) -> dict:
        care = self.care
        friends = [{"index": i, "callsign": f.callsign, "dmr_id": f.dmr_id, "name": f.name,
                    "notify": f.notify, "label": f.label(), "seen": _seen(care, f.callsign, f.dmr_id)}
                   for i, f in enumerate(care.friends.entries())] if care.friends is not None else None

        def plain(target):
            if target is None:
                return None
            return [{"index": i, "callsign": e.callsign, "dmr_id": e.dmr_id, "label": e.label(),
                     "seen": _seen(care, e.callsign, e.dmr_id)} for i, e in enumerate(target.entries())]

        return {"friends": friends, "watch": plain(care.watch), "block": plain(care.block)}

    def people(self, request, data):
        from carendmr.digifunk.blocklist import BlocklistError

        care = self.care
        change = None
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in PEOPLE_ACTIONS:
                raise _error("Unbekannte Aktion.")
            kind = action.split("_", 1)[0]
            target = {"friend": care.friends, "watch": care.watch, "block": care.block}[kind]
            if target is None:
                raise _error("Diese Liste gibt es hier nicht.", 404)
            area = {"friend": "friends", "watch": "watch", "block": "block"}[kind]
            listname = area_name(area, self.lang())

            def work():
                count = len(target.entries())
                if action == "friend_add":
                    friend = target.add(_text(data, "station", 20), _text(data, "name", 40))
                    return f"{listname}: {friend.label()} eingetragen"
                if action == "friend_update":
                    friend = target.update(_index(data, count), _text(data, "station", 20), _text(data, "name", 40))
                    return f"{listname}: {friend.label()} geändert"
                if action == "friend_notify":
                    friend = target.set_notify(_index(data, count), data.get("notify") is True)
                    return f"{listname}: {friend.label()} melden {'ein' if friend.notify else 'aus'}"
                if action == "friend_remove":
                    index = _index(data, count)
                    label = target.entries()[index].label()
                    target.remove(index)
                    return f"{listname}: {label} entfernt"
                if action.endswith("_add"):
                    entry = target.add_text(_text(data, "station", 20))
                    return f"{listname}: {entry.label()} eingetragen"
                entry = target.remove(_index(data, count))
                return f"{listname}: {entry.label()} entfernt"

            holder: dict = {}

            def run():
                holder["text"] = work()
                if care.sync_people is not None:
                    try:
                        care.sync_people()
                    except Exception:
                        pass

            try:
                _result, change = self.change((area,), lambda: holder.get("text", listname), run)
            except BlocklistError as error:
                raise _error(str(error)) from None
        result = self.call(self._people_dict)
        result["change"] = change
        return self.api.json(result)

    def people_suggest(self, request, data):
        text = self.params(request).get("q", "")
        care = self.care
        name = ""
        if care.suggest_name is not None and text.strip():
            try:
                name = care.suggest_name(text)
            except Exception:
                name = ""
        return self.api.json({"name": name})

    # ------------------------------------------------------------ Stationen
    def stations(self, request, data):
        from carendmr.digifunk.stations import StationError

        care = self.care
        if care.stations is None:
            raise _error("Stationen gibt es hier nicht.", 404)
        change = None
        restart = False
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in STATION_ACTIONS:
                raise _error("Unbekannte Aktion.")
            book = care.stations()
            if action == "switch":
                station_id = _text(data, "id", 20)
                if self.call(care.radio_busy) == "transmitting":
                    raise _error("Gerade wird gesendet – Station erst danach wechseln.", 409)
                station = next((s for s in book.stations() if s.id == station_id), None)
                if station is None:
                    raise _error("Station nicht gefunden.", 404)
                if station_id == book.active_id():
                    raise _error(f"{station.label()} ist schon aktiv.")
                if care.switch_station is None:
                    raise _error("Wechseln geht hier nicht.", 503)
                try:
                    self.call(lambda: care.switch_station(station_id))
                except StationError as error:
                    raise _error(str(error)) from None
                care.journal.note(f"Station gewechselt auf {station.label()} – DigiFunk startet neu",
                                  areas=("station",))
                return self.api.json({"restarting": True})

            def work():
                if action == "add":
                    station = book.add(_text(data, "callsign", 12), _text(data, "dmr_id", 12),
                                       str(data.get("password", "") or ""))
                    return f"Station {station.label()} angelegt", False
                station_id = _text(data, "id", 20)
                if action == "update":
                    active = station_id == book.active_id()
                    station = book.update(station_id, _text(data, "callsign", 12), _text(data, "dmr_id", 12),
                                          str(data.get("password", "") or ""))
                    return f"Station {station.label()} geändert", active
                label = next((s.label() for s in book.stations() if s.id == station_id), station_id)
                book.remove(station_id)
                return f"Station {label} gelöscht", False

            holder: dict = {}

            def run():
                holder["text"], holder["restart"] = work()

            try:
                _result, change = self.change(("station",), lambda: holder.get("text", "Station"), run,
                                              undoable=False)
            except StationError as error:
                raise _error(str(error)) from None
            restart = bool(holder.get("restart"))
            if change is None:                     # nur die Stationsliste geändert (keine Datei im Bereich)
                change = entry_public(care.journal, care.journal.note(holder.get("text", ""), areas=("station",)))
        book = care.stations()
        active, pending = book.active_id(), book.pending_id()
        items = [{"id": s.id, "callsign": s.callsign, "dmr_id": s.dmr_id, "hotspot_suffix": s.hotspot_suffix,
                  "label": s.label(), "active": s.id == active, "pending": s.id == pending}
                 for s in book.stations()]
        return self.api.json({"stations": items, "change": change, "restart": restart})

    # ------------------------------------------------------------ WLAN
    def _wifi_manager(self):
        wifi = self.care.wifi
        if wifi is None or not wifi.available():
            raise _error("WLAN-Verwaltung ist hier nicht verfügbar (NetworkManager fehlt).", 503)
        return wifi

    def _wifi_dict(self, wifi, networks=None) -> dict:
        state = wifi.state()
        return {"available": True,
                "state": {"connected": state.connected, "ssid": state.ssid, "signal": state.signal,
                          "profile": state.profile},
                "profiles": [{"uuid": p.uuid, "name": p.name, "ssid": p.ssid, "priority": p.priority,
                              "active": p.active, "in_range": p.in_range}
                             for p in wifi.profiles(networks)]}

    def wifi(self, request, data):
        from carendmr.digifunk.wifi_profiles import KIND_PRIORITY, WifiError, suggested_name

        care = self.care
        if care.wifi is None or not care.wifi.available():
            return self.api.json({"available": False, "profiles": [], "state": None})
        wifi = self._wifi_manager()
        text = ""
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in WIFI_ACTIONS:
                raise _error("Unbekannte Aktion.")
            uuid = _text(data, "uuid", 80)
            with self._wifi_lock:
                profiles = wifi.profiles()
                current = next((p for p in profiles if p.uuid == uuid), None)
                if action not in ("add", "order") and current is None:
                    raise _error("Dieses Netz gibt es nicht mehr – Liste neu laden.", 409)
                disrupting = action in ("add", "connect") or (action == "remove" and current.active)
                if disrupting:
                    busy = self.call(care.radio_busy)
                    if busy == "transmitting":
                        raise _error("Gerade wird gesendet – das WLAN erst danach wechseln.", 409)
                    if busy == "connected" and data.get("confirm") is not True:
                        raise _error("Die Funkverbindung wird dabei kurz getrennt, und dieser Browser verliert "
                                     "vielleicht die Verbindung zum Gerät. Trotzdem fortfahren?", 409,
                                     confirm=True)
                try:
                    if action == "add":
                        ssid = _text(data, "ssid", 32)
                        kind = str(data.get("kind", "other"))
                        kind = kind if kind in KIND_PRIORITY else "other"
                        name = _text(data, "name", 40) or suggested_name(kind, ssid, self.lang(),
                                                                         [p.name for p in profiles])
                        security = str(data.get("security", "psk"))
                        security = security if security in ("open", "psk", "sae", "enterprise") else "psk"
                        profile = wifi.add(ssid, str(data.get("password", "") or ""), name,
                                           KIND_PRIORITY[kind], security=security, hidden=data.get("hidden") is True)
                        text = f"WLAN „{profile.name}“ ({profile.ssid}) angelegt und verbunden"
                    elif action == "connect":
                        wifi.connect(uuid)
                        text = f"WLAN „{current.name}“ verbunden"
                    elif action == "rename":
                        wifi.rename(uuid, _text(data, "name", 40))
                        text = f"WLAN „{current.name}“ umbenannt in „{_text(data, 'name', 40)}“"
                    elif action == "password":
                        wifi.set_password(uuid, str(data.get("password", "") or ""), reconnect=current.active)
                        text = f"WLAN „{current.name}“: Kennwort geändert"
                    elif action == "remove":
                        wifi.remove(uuid)
                        text = f"WLAN „{current.name}“ entfernt"
                    else:
                        order = data.get("order")
                        known = {p.uuid for p in profiles}
                        if not isinstance(order, list) or set(order) != known or len(order) != len(known):
                            raise _error("Reihenfolge passt nicht mehr – Liste neu laden.", 409)
                        wifi.set_order([str(u) for u in order])
                        text = "WLAN-Rangfolge geändert"
                except WifiError as error:
                    raise _error(str(error)) from None
                finally:
                    try:
                        self.call(care.wifi_changed)
                    except Exception:
                        pass
        with self._wifi_lock:
            result = self._wifi_dict(wifi)
        result["change"] = entry_public(care.journal, care.journal.note(text, areas=())) if text else None
        return self.api.json(result)

    def wifi_scan(self, request, data):
        wifi = self._wifi_manager()
        with self._wifi_lock:
            networks = wifi.scan()
            result = self._wifi_dict(wifi, networks)
        result["networks"] = [{"ssid": n.ssid, "signal": n.signal, "security": n.security, "active": n.active,
                               "known": n.known} for n in networks]
        return self.api.json(result)

    # ------------------------------------------------------------ Tasten
    def _keys_dict(self) -> dict:
        from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label
        from carendmr.digifunk.bindings import PRESSES
        from carendmr.digifunk.i18n import tr

        care = self.care
        lang = self.lang()
        bindings = care.bindings()

        def name(button: str) -> str:
            text = tr(f"keys.{button}", lang)
            return button if text == f"keys.{button}" else text

        def action_dict(action) -> dict:
            return {"action": action.value,
                    "label": tr("keys.none", lang) if action is Action.NONE else label(action, lang)}

        buttons = [{"id": b, "name": name(b), **{p: action_dict(bindings.action_for(b, p)) for p in PRESSES}}
                   for b in care.buttons()]
        return {"buttons": buttons, "presses": list(PRESSES),
                "actions": [{"value": a.value, "label": tr("keys.none", lang) if a is Action.NONE else label(a, lang)}
                            for a in ASSIGNABLE_ACTIONS],
                "knob_reverse": care.knob_reverse() if care.knob_reverse is not None else None}

    def keys(self, request, data):
        from carendmr.digifunk.actions import Action, parse_action
        from carendmr.digifunk.bindings import PRESSES

        care = self.care
        if care.bindings is None:
            raise _error("Tasten gibt es hier nicht.", 404)
        change = None
        if request.method == "POST":
            action_name = str(data.get("action", ""))
            if action_name not in KEY_ACTIONS:
                raise _error("Unbekannte Aktion.")
            if action_name == "knob_reverse":
                if care.set_knob_reverse is None:
                    raise _error("Drehrichtung gibt es hier nicht.", 404)
                value = data.get("value") is True
                _r, change = self.change(("settings",), f"Drehregler {'umgekehrt' if value else 'normal'}",
                                         lambda: care.set_knob_reverse(value))
            elif action_name == "reset":
                _r, change = self.change(("keys",), "Tasten auf Werkseinstellung",
                                         lambda: care.bindings().reset())
            else:
                button, press = _text(data, "button", 12), _text(data, "press", 8)
                buttons = tuple(care.buttons())
                if button not in buttons or press not in PRESSES:
                    raise _error("Diese Taste gibt es hier nicht.")
                action = parse_action(data.get("value"))
                if action is None:
                    raise _error("Unbekannte Funktion.")
                holder: dict = {}

                def assign_text() -> str:
                    from carendmr.digifunk.actions import label
                    from carendmr.digifunk.i18n import tr

                    lang = self.lang()
                    shown = tr("keys.none", lang) if action is Action.NONE else label(action, lang)
                    text = f"Taste {button} {'kurz' if press == 'short' else 'lang'}: {shown}"
                    if holder.get("freed"):
                        text += f" (vorher auf {', '.join(holder['freed'])})"
                    return text

                def assign():
                    bindings = care.bindings()
                    freed = []
                    if action is not Action.NONE:
                        for other in buttons:
                            for other_press in PRESSES:
                                if (other, other_press) != (button, press) \
                                        and bindings.action_for(other, other_press) is action:
                                    bindings.assign(other, other_press, Action.NONE)
                                    freed.append(f"{other} {other_press}")
                    bindings.assign(button, press, action)
                    holder["freed"] = freed

                _r, change = self.change(("keys",), assign_text, assign)
        result = self.call(self._keys_dict)
        result["change"] = change
        return self.api.json(result)

    # ------------------------------------------------------------ Sicherung
    def _service(self):
        care = self.care
        service = care.packages() if care.packages is not None else None
        if service is None:
            raise _error("Pakete sind hier nicht verfügbar.", 503)
        return service

    def _info_dict(self, service, info) -> dict:
        return {"id": service.file_id(info), "name": info.name, "kind": info.kind, "created": info.created,
                "favorites": info.favorites, "rounds": info.rounds,
                "auto": info.path.parent == service.auto_folder()}

    def backup(self, request, data):
        from carendmr.digifunk.packages import PackageError

        care = self.care
        service = self._service()
        change = None
        message = ""
        restart = False
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in BACKUP_ACTIONS:
                raise _error("Unbekannte Aktion.")
            try:
                if action == "save_package":
                    info = self.call(lambda: service.save_package(_text(data, "name", 40)))
                    message = f"Paket „{info.name}“ gespeichert."
                elif action == "save_backup":
                    info = self.call(service.save_backup)
                    message = f"{info.name} gespeichert."
                elif action == "upload":
                    content = data.get("content")
                    if not isinstance(content, str):
                        raise _error("Keine Datei erhalten.")
                    info = self.call(lambda: service.upload(_text(data, "file_name", 80), content))
                    message = f"„{info.name}“ ins Archiv übernommen – mit „Laden“ übernehmen."
                elif action == "remove":
                    info = service.find(_text(data, "id", 120))
                    self.call(lambda: service.remove(info))
                    message = f"„{info.name}“ gelöscht."
                else:
                    info = service.find(_text(data, "id", 120))
                    holder: dict = {}

                    def run():
                        holder["done"] = service.apply(info)
                        holder["restart"] = care.reload(ALL_AREAS)

                    _r, change = self.change(
                        ALL_AREAS, lambda: f"„{info.name}“ geladen ({', '.join(holder.get('done') or [])})", run)
                    done = holder.get("done") or []
                    restart = bool(holder.get("restart"))
                    message = f"„{info.name}“ geladen: {', '.join(done)}."
            except PackageError as error:
                raise _error(str(error)) from None
        packages = self.call(lambda: [self._info_dict(service, i) for i in service.list()])
        auto = self.call(lambda: [self._info_dict(service, i) for i in service.list_auto()])
        return self.api.json({"packages": packages, "auto": auto, "message": message, "change": change,
                              "restart": restart})

    def backup_preview(self, request, data):
        from carendmr.digifunk.packages import PackageError
        from carendmr.digifunk.settings_catalog import entry

        service = self._service()
        try:
            info = service.find(self.params(request).get("id", ""))
            result = self.call(lambda: service.preview(info))
        except PackageError as error:
            raise _error(str(error), 404) from None
        lang = self.lang()
        names = []
        for key in result.pop("settings_changed", []):
            item = entry(key)
            if item is not None and item.kind != "internal":
                names.append(item.en if lang == "en" else item.de)
        result["settings"] = names
        return self.api.json(result)

    def backup_download(self, request, data):
        from carendmr.digifunk.packages import PackageError
        from carendmr.digifunk.web import Response

        service = self._service()
        try:
            info = service.find(self.params(request).get("id", ""))
        except PackageError as error:
            raise _error(str(error), 404) from None
        return Response(info.path.read_bytes(), content_type="application/json; charset=utf-8",
                        download_name=info.path.name)

    # ------------------------------------------------------------ Verlauf
    def history(self, request, data):
        journal = self.care.journal
        lang = self.lang()
        self.call(lambda: journal.scan(lang))
        return self.api.json({"entries": journal.entries(100)})

    def undo(self, request, data):
        from carendmr.digifunk.studio import _int

        if request.method != "POST":
            raise _error("POST erwartet.", 405)
        care = self.care
        entry_id = _int(data.get("id"), "Eintrag")
        holder: dict = {}

        def reload(areas):
            holder["restart"] = care.reload(tuple(areas))

        try:
            entry = self.call(lambda: care.journal.undo(entry_id, reload=reload, language=self.lang()))
        except JournalError as error:
            raise _error(str(error), 409) from None
        return self.api.json({"change": entry_public(care.journal, entry), "restart": bool(holder.get("restart")),
                              "entries": care.journal.entries(100)})

    # ------------------------------------------------------------ Neustart
    def restart(self, request, data):
        """DigiFunk neu starten (nach Paket/Rückgängig an der Station); nie beim Senden."""
        if request.method != "POST":
            raise _error("POST erwartet.", 405)
        care = self.care
        if care.restart is None:
            raise _error("Neustart geht hier nicht.", 503)
        if self.call(care.radio_busy) == "transmitting":
            raise _error("Gerade wird gesendet – erst danach neu starten.", 409)
        self.call(care.restart)
        return self.api.json({"restarting": True})
