"""Spektrum im YSF-Netz: Balken je Raum (DG-ID) statt je TG (Qt-frei, 0.2.1.294).

Die Raumdaten kommen aus dem Dashboard des Reflektors (``ysf/dashboard.py``, zurzeit
nur YSF 26200). Gezeigt werden:

- die eigenen Räume aus den Optionen (z. B. „63;76;79“), auch wenn dort ruhig ist;
- dazu jeder Raum mit Betrieb in den letzten 15 Minuten.

Ein Balken ist **voll und grün**, wenn dort gerade gesprochen wird – laut Dashboard
(Status „TX“) oder weil DigiFunk den Sprecher gerade selbst hört und das Dashboard
seinen Raum kennt. Kürzlicher Betrieb: gelber Balken, der in 15 Minuten abklingt.

Ohne Dashboard (anderer Reflektor, Abruf gescheitert): ein Balken für den ganzen
Reflektor, grün, solange DigiFunk jemanden hört.
"""
from __future__ import annotations

from carendmr.digifunk.spectrum import IDLE_LEVEL, MAX_TALKGROUPS, SpectrumBar
from carendmr.ysf.dashboard import RECENT_SECONDS, DashboardSnapshot

RECENT_LEVEL = 0.85
LIVE_SECONDS = 40.0


def option_rooms(options: str) -> tuple[int, ...]:
    """DG-IDs aus den Optionen („63;76;79“) in ihrer Reihenfolge."""
    result: list[int] = []
    for part in str(options or "").replace(",", ";").split(";"):
        part = part.strip()
        if part.isdigit() and 0 < int(part) <= 99 and int(part) not in result:
            result.append(int(part))
    return tuple(result)


def _age_text(seconds: float, language: str) -> str:
    minutes = int(seconds // 60)
    if language == "de":
        return "vor weniger als 1 Min." if minutes < 1 else f"vor {minutes} Min."
    return "less than 1 min ago" if minutes < 1 else f"{minutes} min ago"


def describe_bar(bar: SpectrumBar, language: str = "de") -> str:
    de = language == "de"
    if bar.kind == "reflector":
        head = f"YSF {bar.talkgroup}"
    else:
        head = (f"Raum {bar.talkgroup}" if de else f"Room {bar.talkgroup}") + \
            (f" {bar.name}" if bar.name else "")
    if bar.own:
        head += " (dein Raum)" if de else " (your room)"
    if bar.active:
        who = f" ({bar.station})" if bar.station else ""
        return f"{head}: läuft gerade{who}" if de else f"{head}: active now{who}"
    if bar.station and bar.age_seconds is not None:
        return (f"{head}: zuletzt {bar.station} {_age_text(bar.age_seconds, language)}" if de
                else f"{head}: last {bar.station} {_age_text(bar.age_seconds, language)}")
    return f"{head}: ruhig" if de else f"{head}: quiet"


def ysf_spectrum_bars(snapshot: DashboardSnapshot | None, *, reflector: int, options: str = "",
                      talker: str | None = None, elapsed: float = 0.0,
                      talker_room: int | None = None, own_room: int | None = None) -> list[SpectrumBar]:
    """Balken für das YSF-Spektrum.

    ``talker`` = wen DigiFunk gerade selbst hört; ``elapsed`` = Alter des Abrufs in
    Sekunden (zählt zu den Zeiten dazu; „spricht gerade“ aus dem Dashboard gilt nur,
    solange der Abruf jünger als ``LIVE_SECONDS`` ist). ``talker_room`` = Raum des
    gehörten Sprechers aus den Funkdaten („76/DC6PZ“, 0.2.1.300) – sofort und genauer als
    der letzte Raum laut Dashboard.
    """
    bars = _bars(snapshot, reflector=reflector, options=options, talker=talker, elapsed=elapsed,
                 talker_room=talker_room)
    if own_room is None:
        return bars
    from dataclasses import replace

    return [replace(bar, own=True) if bar.kind == "room" and bar.talkgroup == own_room else bar for bar in bars]


def _bars(snapshot: DashboardSnapshot | None, *, reflector: int, options: str, talker: str | None,
          elapsed: float, talker_room: int | None) -> list[SpectrumBar]:
    elapsed = max(0.0, float(elapsed or 0.0))
    talker = (talker or "").strip().upper() or None
    if snapshot is None:
        if talker_room is not None and option_rooms(options):
            snapshot = DashboardSnapshot()           # Räume aus den Optionen, Sprecher aus den Funkdaten
        else:
            return [SpectrumBar(int(reflector), 1.0 if talker else IDLE_LEVEL, bool(talker),
                                talker or "", kind="reflector")]
    if talker and talker_room is None:
        talker_room = snapshot.last_room.get(talker)
    rooms = [r for r in option_rooms(options) if r != snapshot.local_dgid or not snapshot.local_dgid]

    def current(activity):
        """Noch gültig? „spricht gerade“ nur bei frischem Abruf, sonst wie ein Ende jetzt."""
        if activity is None:
            return None
        if activity.live and elapsed < LIVE_SECONDS:
            return activity, 0.0
        age = activity.age_seconds + elapsed
        return (activity, age) if age <= RECENT_SECONDS else None

    for activity in snapshot.activity:
        if current(activity) is None:
            continue
        if activity.dgid not in rooms and activity.dgid != snapshot.local_dgid:
            rooms.append(activity.dgid)
    if talker_room is not None and talker_room not in rooms:
        rooms.append(talker_room)
    rooms = sorted(rooms[:MAX_TALKGROUPS])
    bars = []
    for dgid in rooms:
        name = snapshot.room_name(dgid)
        found = current(snapshot.activity_for(dgid))
        activity, age = found if found is not None else (None, None)
        if dgid == talker_room:
            bars.append(SpectrumBar(dgid, 1.0, True, talker or "", kind="room", name=name, age_seconds=0.0))
        elif activity is not None and activity.live and age == 0.0:
            bars.append(SpectrumBar(dgid, 1.0, True, activity.station, kind="room", name=name,
                                    age_seconds=0.0))
        elif activity is not None:
            level = max(IDLE_LEVEL, RECENT_LEVEL * (1.0 - min(age, RECENT_SECONDS) / RECENT_SECONDS))
            bars.append(SpectrumBar(dgid, level, False, activity.station, kind="room", name=name,
                                    age_seconds=age))
        else:
            bars.append(SpectrumBar(dgid, IDLE_LEVEL, False, "", kind="room", name=name))
    return bars
