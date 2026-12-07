"""TG-Wächter: wichtige TGs melden, auf den Hauskanal springen (Qt-frei, Wunsch 07.12.2026, 0.2.1.286).

Baut auf dem Spektrum auf (``scanner.ActivityBoard``, BrandMeister-Last-Heard-Feed):

- **Melden:** TGs, die in der Liste „Spektrum-TGs …“ als „melden“ markiert sind. Läuft dort ein
  Durchgang länger als ``spectrum.MIN_SECONDS`` (3 s – Antasten zählt nicht), gibt es eine Meldung
  („Auf TG 26538 Nordharz spricht DL1ABC“), gesprochen, wenn eingeschaltet, mit „Hinwechseln“.
  Je TG höchstens alle ``ALERT_REPEAT_SECONDS``.
- **Hauskanal:** genau eine TG (entschieden 07.12.). Spricht dort jemand ≥ 3 s, wechselt DigiFunk
  hin – aber nur, wenn auf dem eigenen Kanal gerade Ruhe ist und nicht gesendet wird, sonst nur
  Meldung. Danach **bleibt** es dort (entschieden 07.12.); „zurück“ führt von Hand zurück.
- Jeder Durchgang löst höchstens einmal etwas aus. Auf der eigenen TG wird nichts gemeldet.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass

from carendmr.digifunk.spectrum import MIN_SECONDS

ALERT_REPEAT_SECONDS = 600.0
HANDLED_LIMIT = 500


@dataclass(frozen=True)
class GuardEvent:
    kind: str               # "alert" oder "jump"
    talkgroup: int
    station: str


class TalkgroupGuard:
    def __init__(self) -> None:
        self._handled: OrderedDict[tuple[int, float], None] = OrderedDict()
        self._reported: dict[int, float] = {}

    def watched(self, alerts, home: int) -> set[int]:
        result = {int(tg) for tg in alerts or () if int(tg) > 0}
        if home and int(home) > 0:
            result.add(int(home))
        return result

    def check(self, board, alerts, home: int, own_talkgroup: int | None, own_busy: bool) -> list[GuardEvent]:
        """Neue Meldungen bzw. ein Sprung; ``own_busy`` = eigener Kanal belegt oder Senden."""
        now = board.now()
        events: list[GuardEvent] = []
        alert_set = {int(tg) for tg in alerts or ()}
        jumped = False
        for tg in sorted(self.watched(alerts, home), key=lambda t: t != home):   # Hauskanal zuerst
            span = board.state(tg).active
            if span is None or now - span.start < MIN_SECONDS:
                continue
            key = (tg, span.start)
            if key in self._handled:
                continue
            self._handled[key] = None
            while len(self._handled) > HANDLED_LIMIT:
                self._handled.popitem(last=False)
            if own_talkgroup == tg:
                continue                            # dort ist man schon
            if tg == home and not own_busy and not jumped:
                jumped = True
                self._reported[tg] = now
                events.append(GuardEvent("jump", tg, span.station))
                continue
            if tg not in alert_set and tg != home:
                continue
            last = self._reported.get(tg)
            if last is not None and now - last < ALERT_REPEAT_SECONDS:
                continue
            self._reported[tg] = now
            events.append(GuardEvent("alert", tg, span.station))
        return events
