"""Statusdaten für die Anzeige sammeln (ohne Hardware, testbar).

``collect_status`` liest alles über die Tastatur-Aktionen (aktives Netz und
Operation) und wirft nie: fehlt eine Angabe, bleibt das Feld leer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

RECENT_COUNT = 4


@dataclass(frozen=True)
class Speaker:
    callsign: str
    name: str = ""
    country: str = ""
    talkgroup: int | None = None
    seconds: int = 0
    city: str = ""


@dataclass(frozen=True)
class Heard:
    callsign: str
    name: str = ""
    talkgroup: int | None = None
    ago: str = ""
    city: str = ""


@dataclass(frozen=True)
class HotSlot:
    slot: int
    talkgroup: int | None = None
    name: str = ""
    active: bool = False


@dataclass(frozen=True)
class DisplayStatus:
    network: str = "DMR"              # "DMR", "YSF" oder "FM"
    room: int = 0                     # nur YSF: Raum (DG-ID)
    talkgroup: int | None = None
    talkgroup_name: str = ""
    call_type: str = "group"
    timeslot: int | None = None
    ready: bool = False
    transmitting: bool = False
    speaker: Speaker | None = None
    recent: tuple[Heard, ...] = field(default_factory=tuple)
    volume_level: int = 0
    volume_levels: int = 10
    muted: bool = False
    agc: bool = False
    clock: str = ""
    ip: str = ""
    hotlist: tuple[HotSlot, ...] = field(default_factory=tuple)


def _speaker_from_call(call) -> Speaker:
    contact = getattr(call, "contact", None)
    source_id = getattr(call, "source_id", 0)
    callsign = (getattr(contact, "callsign", "") or "").strip() if contact else ""
    return Speaker(
        callsign=callsign or f"DMR-ID {source_id}",
        name=(getattr(contact, "display_name", "") or "").strip() if contact else "",
        country=(getattr(contact, "country", "") or "").strip() if contact else "",
        talkgroup=getattr(call, "talkgroup", None),
        seconds=int(getattr(call, "elapsed_seconds", 0.0) or 0),
        city=(getattr(contact, "city", "") or "").strip() if contact else "",
    )


def _heard_from_entry(entry, now) -> Heard:
    from carendmr.box.keypad.actions import spoken_ago

    callsign = (getattr(entry, "callsign", "") or "").strip()
    return Heard(
        callsign=callsign or f"DMR-ID {getattr(entry, 'source_id', 0)}",
        name=(getattr(entry, "name", "") or "").strip(),
        talkgroup=getattr(entry, "talkgroup", None),
        ago=spoken_ago(getattr(entry, "ended_at", ""), now=now),
        city=(getattr(entry, "city", "") or "").strip(),
    )


def _safe(func, default):
    try:
        return func()
    except Exception:
        return default


def _hotlist(actions, talkgroup, reload: bool, room: int | None = None) -> tuple[HotSlot, ...]:
    slots = _safe(lambda: actions.hotlist_slots(reload=reload), ())
    result = []
    for index in range(4):
        channel = slots[index] if index < len(slots) else None
        if channel is None:
            result.append(HotSlot(index + 1))
            continue
        tg = getattr(channel, "talkgroup", None)
        active = tg is not None and tg == talkgroup
        if active and room is not None:     # YSF: gleicher Reflektor UND gleicher Raum
            active = int(getattr(channel, "room", 0) or 0) == int(room)
        result.append(HotSlot(index + 1, tg, (getattr(channel, "name", "") or "").strip(),
                              active=active))
    return tuple(result)


def collect_status(
    actions,
    *,
    reload_hotlist: bool = False,
    talkgroup_name: Callable[[int], str] | None = None,
    ip_address: Callable[[], str] | None = None,
    now: Callable[[], datetime] | None = None,
) -> DisplayStatus:
    """Momentaufnahme für die Anzeige. ``actions`` = BoxKeypadActions."""
    op = actions.operation
    network = {"fm": "FM", "ysf": "YSF"}.get(_safe(lambda: actions.network, "dmr"), "DMR")
    talkgroup = getattr(op, "talkgroup", None)

    name = _safe(lambda: actions.favorite_name(talkgroup), "")
    if not name and talkgroup is not None and talkgroup_name is not None:
        name = _safe(lambda: talkgroup_name(int(talkgroup)), "")

    utc_now = None
    if now is not None:
        utc_now = _safe(now, None)

    speaker = None
    recent: tuple[Heard, ...] = ()
    if network in ("FM", "YSF"):
        talker = _safe(lambda: op.current_talker(), "")
        if talker:
            speaker = Speaker(callsign=talker, talkgroup=talkgroup)
        last = _safe(lambda: op.last_talker, "")
        if last:
            recent = (Heard(callsign=last, talkgroup=talkgroup),)
    else:
        call = _safe(lambda: op.current_call(), None)
        if call is not None:
            speaker = _speaker_from_call(call)
        entries = _safe(lambda: op.recent_heard(RECENT_COUNT), ())
        recent = tuple(_heard_from_entry(e, utc_now) for e in entries)

    level, levels = _safe(lambda: actions.volume_level(), (0, 10))
    local = datetime.now()
    return DisplayStatus(
        network=network,
        room=int(getattr(op, "room", 0) or 0) if network == "YSF" else 0,
        talkgroup=talkgroup,
        talkgroup_name=name or "",
        call_type=getattr(op, "call_type", "group") or "group",
        timeslot=getattr(op, "timeslot", None),
        ready=bool(_safe(lambda: op.ready, False)),
        transmitting=bool(getattr(op, "transmitting", False)),
        speaker=speaker,
        recent=recent,
        volume_level=int(level),
        volume_levels=int(levels),
        muted=bool(_safe(lambda: op.receive_muted, False)),
        agc=bool(_safe(lambda: op.agc_enabled, False)),
        clock=local.strftime("%H:%M"),
        ip=_safe(ip_address, "") if ip_address is not None else "",
        hotlist=_hotlist(actions, talkgroup, reload_hotlist,
                         room=int(getattr(op, "room", 0) or 0) if network == "YSF" else None),
    )
