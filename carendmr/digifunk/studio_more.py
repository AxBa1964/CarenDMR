"""DigiFunk Studio: Runden, Aktivität mit Spektrum, QSO-Ansicht (Qt-frei, 0.2.1.341, Wunsch Axel 13.12.).

Alles aus dem Gerätemenü soll auch im Studio zu pflegen sein:

- ``/rounds``: Funkrunden wie am Gerät (Name, TG, Zeitschlitz, Wochentage, Beginn,
  Erinnerung, automatisch wechseln, aktiv, Aufnahme). Änderungen laufen über das Journal
  (Bereich „rounds“), stehen im Verlauf und sind rückgängig zu machen.
- ``/activity``: wer spricht gerade wo (Favoriten des aktuellen Netzes, aus dem
  Last-Heard-Feed von BrandMeister), Scanner ein/aus, Spektrum-Liste. Der Feed läuft, solange
  der Browser die Seite abfragt (``need_feed``), danach geht er wieder aus.
  Die Spektrum-Liste selbst wird über ``/settings`` geändert (``spectrum_*``), damit sie
  denselben Weg wie jede Einstellung nimmt (Verlauf, Rückgängig).
- ``/qso``: QRZ.com-Angaben zur Station wie im QSO-Modus am Gerät (Name, Ort, Locator,
  Entfernung, Richtung), ``/qso/photo`` das Profilbild – das lädt das Gerät, der Browser
  fragt QRZ.com nie selbst. „Ins Logbuch“ wie am Gerät.

Nie Senden: hier gibt es nichts, was PTT auslöst.
"""
from __future__ import annotations

import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

ROUND_ACTIONS = ("put", "remove", "enabled")
ACTIVITY_ACTIONS = ("scan", "go", "visit")
FEED_LEASE_SECONDS = 30.0


@dataclass
class MoreBridge:
    """Was Runden, Aktivität und QSO von DigiFunk brauchen (Aufrufe mit „Qt“ über ``call``)."""

    rounds_store: Any = None                                    # RoundsStore
    rounds_next: Callable[[datetime], Any] | None = None        # RoundScheduler.next_start
    board: Any = None                                           # ActivityBoard (thread-sicher)
    channels: Callable[[], list] | None = None                  # Qt: Favoriten des aktuellen Netzes
    network: Callable[[], str] = lambda: ""                     # Qt: "dmr" / "ysf"
    scanner_enabled: Callable[[], bool] = lambda: False
    set_scanner: Callable[[bool], None] | None = None           # Qt
    select: Callable[[Any], None] | None = None                 # Qt: Kanal wählen (wie „Hinspringen“)
    feed_state: Callable[[], str] = lambda: "off"
    need_feed: Callable[[], None] | None = None                 # Qt: Feed für ``FEED_LEASE_SECONDS``
    spectrum: Callable[[], tuple] | None = None                 # Qt: wirksame Spektrum-TGs
    channel_name: Callable[[int], str] | None = None
    logbook: Callable[[], Any] | None = None                    # Qt: DigiLogbook oder None
    station_info: Callable[[], Any] | None = None               # StationInfo oder None (thread-sicher)
    current: Callable[[], Any] | None = None                    # Qt: wer spricht / zuletzt gehört
    visit: Callable[[int], str] | None = None                   # Qt: Spektrum-Balken → vorübergehend hin (0.2.1.342)


def _error(message: str, status: int = 400):
    from carendmr.digifunk.studio import ApiError

    return ApiError(message, status)


def round_dict(item, language: str = "de") -> dict:
    from carendmr.digifunk.rounds import days_text

    return {"id": item.id, "name": item.name, "talkgroup": item.talkgroup, "timeslot": item.timeslot,
            "days": list(item.days), "start": item.start, "remind_minutes": item.remind_minutes,
            "switch": item.switch, "enabled": item.enabled, "record_minutes": item.record_minutes,
            "protocol": item.protocol,
            "label": item.label(), "days_text": days_text(item.days, language)}


def round_from(data: dict, current=None):
    """Runde aus den Feldern des Browsers (fehlende Felder: wie bisher bzw. Vorgabe)."""
    from dataclasses import replace

    from carendmr.digifunk.rounds import Round, RoundsError

    base = current or Round()
    try:
        talkgroup = int(str(data.get("talkgroup", base.talkgroup)).strip() or 0)
        timeslot = int(data.get("timeslot", base.timeslot))
        days = tuple(int(d) for d in data.get("days", base.days))
        remind = int(data.get("remind_minutes", base.remind_minutes))
        record = int(data.get("record_minutes", base.record_minutes))
    except (TypeError, ValueError) as error:
        raise RoundsError("Bitte nur Zahlen bei TG, Zeitschlitz, Erinnerung und Aufnahme.") from error
    return replace(base, name=str(data.get("name", base.name) or "")[:40], talkgroup=talkgroup,
                   timeslot=timeslot, days=days, start=str(data.get("start", base.start) or ""),
                   remind_minutes=remind, record_minutes=record,
                   switch=bool(data.get("switch", base.switch)), enabled=bool(data.get("enabled", base.enabled)),
                   protocol=bool(data.get("protocol", base.protocol)))


def activity_rows(board, channels, channel_name=None) -> list[dict]:
    """Zeilen wie auf der Seite Aktivität am Gerät (nur Gruppen-TGs)."""
    now = board.now()
    rows = []
    for index, channel in enumerate(channels):
        if getattr(channel, "call_type", "group") != "group":
            continue
        state = board.state(channel.talkgroup)
        row = {"index": index, "talkgroup": int(channel.talkgroup), "name": channel.name or "",
               "label": channel.label(), "count": state.count, "active": None, "last": None}
        if state.active is not None:
            row["active"] = {"station": state.active.station,
                             "seconds": int(max(0.0, now - state.active.start))}
        if state.last is not None:
            row["last"] = {"station": state.last.station, "ago": int(max(0.0, now - state.last.stop(now)))}
        rows.append(row)
    return rows


def qso_facts(info, callsign: str, partner: dict) -> dict:
    """Angaben wie im QSO-Modus am Gerät (``qso_mode.QsoPage``), ohne Qt."""
    from carendmr.digifunk.station_info import compass, distance_bearing, locator_position

    result = {"callsign": callsign, "name": partner.get("name", ""), "place": "", "grid": "", "extra": [],
              "distance_km": None, "bearing": None, "compass": "", "photo": False,
              "qrz": bool(info is not None and info.qrz_configured()), "hint": ""}
    profile = None
    if info is not None and callsign:
        try:
            profile = info.profile(callsign)
        except Exception:
            profile = None
    place = []
    if profile is not None:
        result["name"] = (getattr(profile, "display_name", "") or result["name"]).strip()
        place = [p for p in (profile.city, profile.state, profile.country) if p]
        result["grid"] = (profile.grid or "").upper()
        extra = []
        if profile.cq_zone or profile.itu_zone:
            extra.append(f"CQ {profile.cq_zone or '–'} · ITU {profile.itu_zone or '–'}")
        for caption, value in (("LoTW", profile.lotw), ("eQSL", profile.eqsl)):
            if str(value or "").strip().lower() in ("1", "y", "yes", "true"):
                extra.append(f"{caption} ✓")
        if profile.qsl_manager:
            extra.append(f"QSL {profile.qsl_manager}")
        result["extra"] = extra
        result["photo"] = bool(str(getattr(profile, "image_url", "") or "").startswith(("https://", "http://")))
    if not place:
        place = [p for p in (partner.get("city", ""), partner.get("country", "")) if p]
    result["place"] = ", ".join(place)
    own = None
    if info is not None:
        try:
            own = info.own_position()
        except Exception:
            own = None
    other = None
    if profile is not None:
        if profile.latitude is not None and profile.longitude is not None:
            other = (float(profile.latitude), float(profile.longitude))
        elif profile.grid:
            other = locator_position(profile.grid)
    if own is not None and other is not None:
        distance, bearing = distance_bearing(own, other)
        result.update(distance_km=int(round(distance)), bearing=int(round(bearing)) % 360,
                      compass=compass(bearing))
    elif not result["qrz"]:
        result["hint"] = "QRZ.com ist nicht eingerichtet (Einstellungen → Logbuch)."
    elif profile is None:
        result["hint"] = "QRZ.com wird gefragt …"
    elif own is None:
        result["hint"] = "Eigener Standort fehlt (Locator unter Einstellungen → Logbuch)."
    else:
        result["hint"] = "Keine Richtung – QRZ.com kennt den Standort nicht."
    return result


def find_summary(logbook, callsign: str, source_id: int):
    """Eintrag der Empfangshistorie zu dieser Station (wie ``QsoPage.summary``)."""
    from carendmr.digifunk.ysf_history import base_callsign

    if logbook is None:
        return None
    call = callsign.upper()
    for summary in logbook.stations():
        if source_id and summary.source_id == source_id:
            return summary
        if summary.callsign and summary.callsign.upper() in (call, base_callsign(call)):
            return summary
    return None


class StudioMore:
    """Routen für Runden, Aktivität und QSO; ``api`` ist die ``StudioApi``."""

    def __init__(self, api) -> None:
        self.api = api

    @property
    def more(self) -> MoreBridge:
        bridge = self.api.bridge
        more = getattr(bridge, "more", None) if bridge is not None else None
        if more is None:
            raise _error("Diese Funktion ist hier nicht verfügbar.", 503)
        return more

    def routes(self) -> dict:
        return {"/rounds": self.rounds, "/activity": self.activity, "/qso": self.qso, "/qso/photo": self.qso_photo}

    def call(self, work):
        return self.api.bridge.call(work)

    def lang(self) -> str:
        try:
            return self.api.bridge.settings.settings.language
        except Exception:
            return "de"

    @staticmethod
    def params(request) -> dict:
        return {k: v[0] for k, v in urllib.parse.parse_qs(request.query).items() if v}

    # ------------------------------------------------------------ Runden
    def _rounds_dict(self) -> dict:
        from carendmr.digifunk.rounds import RECORD_CHOICES, REMIND_CHOICES, WEEKDAYS

        more = self.more
        lang = self.lang()
        items = more.rounds_store.load()
        upcoming = None
        if more.rounds_next is not None:
            try:
                event = more.rounds_next(datetime.now())
            except Exception:
                event = None
            if event is not None:
                upcoming = {"id": event.round.id, "label": event.round.label(),
                            "at": event.at.strftime("%d.%m. %H:%M")}
        return {"rounds": [round_dict(r, lang) for r in items], "next": upcoming,
                "weekdays": list(WEEKDAYS.get(lang, WEEKDAYS["de"])),
                "remind_choices": list(REMIND_CHOICES), "record_choices": list(RECORD_CHOICES)}

    def rounds(self, request, data):
        from carendmr.digifunk.rounds import RoundsError

        more = self.more
        if more.rounds_store is None:
            raise _error("Funkrunden gibt es hier nicht.", 404)
        change = None
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in ROUND_ACTIONS:
                raise _error("Unbekannte Aktion.")
            store = more.rounds_store
            round_id = str(data.get("id", "") or "")[:20]
            current = next((r for r in store.load() if r.id == round_id), None) if round_id else None
            if action != "put" and current is None:
                raise _error("Diese Runde gibt es nicht mehr – Liste neu laden.", 409)
            if action == "put" and round_id and current is None:
                raise _error("Diese Runde gibt es nicht mehr – Liste neu laden.", 409)
            try:
                if action == "remove":
                    item, text = current, f"Funkrunde {current.label()} gelöscht"
                else:
                    item = round_from({"enabled": data.get("enabled") is True} if action == "enabled" else data,
                                      current)
                    from carendmr.digifunk.rounds import _validated

                    item = _validated(item)            # Fehler vor dem Journal melden
                    if action == "enabled":
                        text = f"Funkrunde {item.label()} {'aktiv' if item.enabled else 'aus'}"
                    else:
                        text = f"Funkrunde {item.label()} {'geändert' if current else 'angelegt'}"
            except RoundsError as error:
                raise _error(str(error)) from None

            def work():
                if action == "remove":
                    store.remove(item.id)
                else:
                    store.put(item)

            change = self.api._journaled(("rounds",), text, work)
        result = self.call(self._rounds_dict)
        result["change"] = change
        return self.api.json(result)

    # ------------------------------------------------------------ Aktivität
    def _activity_dict(self) -> dict:
        from carendmr.digifunk.spectrum import MAX_TALKGROUPS

        more = self.more
        if more.need_feed is not None:
            more.need_feed()
        try:
            channels = list(more.channels()) if more.channels is not None else []
        except Exception:
            channels = []
        network = more.network()
        settings = self.api.bridge.settings.settings
        spectrum = list(more.spectrum()) if more.spectrum is not None else []

        def name(tg: int) -> str:
            try:
                return more.channel_name(tg) if more.channel_name is not None else ""
            except Exception:
                return ""

        bars = []
        if more.board is not None and network == "dmr":   # Spektrum wie im Cockpit am Gerät (0.2.1.342)
            from carendmr.digifunk.spectrum import spectrum_bars

            bars = [{"talkgroup": bar.talkgroup, "name": name(bar.talkgroup), "level": round(bar.level, 3),
                     "active": bool(bar.active), "station": bar.station}
                    for bar in spectrum_bars(more.board, spectrum)]
        return {"network": network, "dmr": network == "dmr", "bars": bars,
                "rows": activity_rows(more.board, channels) if more.board is not None and network == "dmr" else [],
                "scanner": bool(more.scanner_enabled()), "feed": more.feed_state(),
                "spectrum": {"own": list(settings.spectrum_talkgroups), "effective": spectrum,
                             "names": {str(tg): name(tg) for tg in spectrum},
                             "alerts": list(settings.spectrum_alerts), "home": settings.spectrum_home,
                             "speech": settings.spectrum_alert_speech, "confirm": settings.spectrum_confirm,
                             "main_tab": settings.main_tab, "max": MAX_TALKGROUPS}}

    def activity(self, request, data):
        more = self.more
        message = ""
        if request.method == "POST":
            action = str(data.get("action", ""))
            if action not in ACTIVITY_ACTIONS:
                raise _error("Unbekannte Aktion.")
            if action == "scan":
                if more.set_scanner is None:
                    raise _error("Den Scanner gibt es hier nicht.", 404)
                on = data.get("on") is True
                self.call(lambda: more.set_scanner(on))
                message = "Scanner ein" if on else "Scanner aus"
            elif action == "visit":
                talkgroup = _talkgroup(data.get("talkgroup"))
                if more.visit is None:
                    raise _error("Hinwechseln gibt es hier nicht.", 404)
                if more.network() != "dmr":
                    raise _error("Das Spektrum gibt es im Browser nur im DMR-Netz.", 409)
                message = self.call(lambda: more.visit(talkgroup))
            else:
                talkgroup = int(data.get("talkgroup", 0) or 0)

                def go():
                    channel = next((c for c in more.channels() if c.call_type == "group"
                                    and int(c.talkgroup) == talkgroup), None)
                    if channel is None:
                        raise _error("Diese Gruppe ist nicht mehr in „Meine Gruppen“.", 409)
                    more.select(channel)
                    return channel.label()

                message = f"{self.call(go)} gewählt"
        result = self.call(self._activity_dict)
        result["message"] = message
        return self.api.json(result)

    # ------------------------------------------------------------ QSO
    def _partner(self, request, data) -> dict:
        params = self.params(request) if request.method == "GET" else data
        callsign = str(params.get("callsign", "") or "").strip().upper()[:20]
        try:
            source_id = int(params.get("source_id", 0) or 0)
        except (TypeError, ValueError):
            source_id = 0
        partner = {"callsign": callsign, "source_id": source_id}
        if not callsign and not source_id:
            more = self.more
            heard = self.call(more.current) if more.current is not None else None
            if heard is None:
                raise _error("Noch niemand gehört.", 404)
            partner = {"callsign": str(heard.callsign or "").strip().upper(),
                       "source_id": int(getattr(heard, "source_id", 0) or 0),
                       "name": heard.name or "", "city": heard.city or "", "country": heard.country or "",
                       "talkgroup": int(heard.talkgroup or 0)}
        return partner

    def qso(self, request, data):
        from carendmr.digifunk.logbook import LogbookError

        more = self.more
        partner = self._partner(request, data)
        callsign = partner["callsign"]
        message = ""
        if request.method == "POST":
            if str(data.get("action", "")) != "log":
                raise _error("Unbekannte Aktion.")

            def log():
                from carendmr.digifunk.pages import log_result_text

                logbook = more.logbook() if more.logbook is not None else None
                summary = find_summary(logbook, callsign, partner["source_id"])
                if summary is None:
                    raise _error("Diese Station steht nicht in der Empfangshistorie – erst hören, dann loggen.", 409)
                qrz = data.get("qrz") is True and logbook.qrz_has_key()
                try:
                    result = logbook.log_qso(summary, adif=data.get("adif") is not False, qrz=qrz)
                except LogbookError as error:
                    raise _error(str(error)) from None
                return log_result_text(result, self.lang())

            message = self.call(log)
        info = more.station_info() if more.station_info is not None else None
        result = qso_facts(info, callsign if not callsign.isdigit() else "", partner)
        result.update(callsign=callsign or str(partner["source_id"]), source_id=partner["source_id"],
                      talkgroup=partner.get("talkgroup", 0))

        def logbook_state():
            logbook = more.logbook() if more.logbook is not None else None
            if logbook is None:
                return {"loggable": False, "qrz_ready": False}
            return {"loggable": find_summary(logbook, callsign, partner["source_id"]) is not None,
                    "qrz_ready": bool(logbook.qrz_has_key())}

        result.update(self.call(logbook_state))
        if result["photo"]:
            result["photo_url"] = "/api/v1/qso/photo?" + urllib.parse.urlencode({"callsign": callsign})
        result["message"] = message
        result["at"] = time.time()
        return self.api.json(result)

    def qso_photo(self, request, data):
        from carendmr.digifunk.web import Response

        more = self.more
        callsign = str(self.params(request).get("callsign", "") or "").strip().upper()[:20]
        info = more.station_info() if more.station_info is not None else None
        photo = info.photo(callsign) if info is not None and callsign else None
        if not photo:
            raise _error("Bild noch nicht da." if photo is None else "Bild nicht ladbar.", 404)
        kind = ("image/png" if photo[:8] == b"\x89PNG\r\n\x1a\n" else "image/gif" if photo[:4] == b"GIF8"
                else "image/webp" if photo[8:12] == b"WEBP" else "image/jpeg")
        return Response(photo, content_type=kind, headers={"Cache-Control": "private, max-age=3600"})


def _talkgroup(raw) -> int:
    try:
        talkgroup = int(raw)
    except (TypeError, ValueError):
        talkgroup = 0
    if not 1 <= talkgroup <= 99_999_999:
        raise _error("Bitte eine gültige TG angeben.")
    return talkgroup
