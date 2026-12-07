"""Spektrum in der Hauptansicht (Qt-frei, Wunsch 07.12.2026, 0.2.1.278).

DMR hat kein HF-Spektrum. Gezeigt wird die **aktuelle** Belegung der TGs aus dem
Last-Heard-Feed (``scanner.ActivityBoard``, dieselben Daten wie Aktivität/Wasserfall):
je TG ein Balken, die Nummer hochkant darin.

- ruhig: niedriger grauer Balken;
- läuft ein Durchgang länger als ``MIN_SECONDS`` (3 s – kürzer ist kein QSO): Balken
  voll und grün (pulsiert in der Anzeige);
- nach dem Ende klingt er in ``DECAY_SECONDS`` ab. Kein Verlauf – den zeigt der Wasserfall.

Welche TGs: eigene Liste „Spektrum“ (Einstellung ``spectrum_talkgroups``), leer =
die Favoriten-TGs (Gruppenrufe).
"""
from __future__ import annotations

from dataclasses import dataclass

MIN_SECONDS = 3.0
DECAY_SECONDS = 4.0
IDLE_LEVEL = 0.12
MAX_TALKGROUPS = 24


@dataclass(frozen=True)
class SpectrumBar:
    talkgroup: int
    level: float            # 0 … 1 (Höhe)
    active: bool            # läuft gerade ein Durchgang (≥ MIN_SECONDS)
    station: str = ""
    kind: str = "tg"        # "tg" (DMR), "room" (YSF-Raum/DG-ID), "reflector" (YSF ohne Raumdaten)
    name: str = ""
    age_seconds: float | None = None      # YSF: seit dem letzten Durchgang (Dashboard)
    own: bool = False                     # YSF: dein Raum (hier hörst und sprichst du, 0.2.1.303)

    def describe(self, language: str = "de") -> str:
        if self.kind != "tg":
            from carendmr.digifunk.ysf_spectrum import describe_bar

            return describe_bar(self, language)
        if self.active:
            who = f" ({self.station})" if self.station else ""
            return (f"TG {self.talkgroup}: läuft gerade{who}" if language == "de"
                    else f"TG {self.talkgroup}: active now{who}")
        return f"TG {self.talkgroup}: ruhig" if language == "de" else f"TG {self.talkgroup}: quiet"


def spectrum_talkgroups(own: tuple[int, ...] | list[int], favorites) -> tuple[int, ...]:
    """Eigene Liste oder (leer) die Favoriten-TGs; ohne Doppelte, höchstens ``MAX_TALKGROUPS``."""
    if own:
        source = [int(tg) for tg in own]
    else:
        source = [int(c.talkgroup) for c in favorites if getattr(c, "call_type", "group") == "group"]
    result: list[int] = []
    for tg in source:
        if tg > 0 and tg not in result:
            result.append(tg)
    return tuple(result[:MAX_TALKGROUPS])


def spectrum_bars(board, talkgroups) -> list[SpectrumBar]:
    """Balken für die Anzeige – nur der Ist-Zustand."""
    now = board.now()
    bars = []
    for tg in talkgroups:
        state = board.state(tg)
        level, active, station = IDLE_LEVEL, False, ""
        span = state.active
        if span is not None and now - span.start >= MIN_SECONDS:
            level, active, station = 1.0, True, span.station
        else:
            last = next((s for s in reversed(state.spans) if not s.active(now)), None)
            if last is not None and last.stop(now) - last.start >= MIN_SECONDS:
                ago = now - last.stop(now)
                if ago < DECAY_SECONDS:
                    level = max(IDLE_LEVEL, 1.0 - ago / DECAY_SECONDS)
        bars.append(SpectrumBar(int(tg), level, active, station))
    return bars


def parse_talkgroups(raw) -> tuple[int, ...]:
    """Einstellung lesen: Liste von Zahlen, Unsinn fällt heraus."""
    result = []
    for item in raw if isinstance(raw, (list, tuple)) else ():
        try:
            tg = int(item)
        except (TypeError, ValueError):
            continue
        if 0 < tg <= 99_999_999 and tg not in result:
            result.append(tg)
    return tuple(result[:MAX_TALKGROUPS])
