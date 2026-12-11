"""Eine Zeile je Station: „DO4ADK   Andreas, Braunschweig (JO52JG)“ (Qt-frei, 0.2.1.315).

Wunsch Axel 11.12.2026 für Ausguck und Funkfreunde: Rufzeichen zuerst, dahinter Name,
Ort und – wenn bekannt – der Locator in Klammern. Was fehlt, entfällt.

- Name: eigener Eintrag (z. B. Funkfreund „Andreas“), sonst Vorname aus den
  Kontaktdaten (RadioID).
- Ort: Kontaktdaten (RadioID).
- Locator: QRZ.com-Abfrage (``station_info.StationInfo.grid``), nur mit QRZ-Zugang;
  er erscheint, sobald die Abfrage im Hintergrund fertig ist.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.digifunk")

GAP = "   "                    # Abstand zwischen Rufzeichen und Angaben
_contacts: dict[tuple[str, str, int], object | None] = {}


def find_contact(project_root: Path | None, callsign: str = "", dmr_id: int = 0):
    """Erster passender Kontakt (RadioID) oder None; Ergebnis wird gemerkt."""
    if project_root is None or not (callsign or dmr_id):
        return None
    key = (str(project_root), str(callsign or "").upper(), int(dmr_id or 0))
    if key in _contacts:
        return _contacts[key]
    from carendmr.digifunk.callback import find_stations

    contact = None
    for text in (callsign, str(dmr_id) if dmr_id else ""):
        if not text:
            continue
        try:
            found = find_stations(project_root, text)
        except Exception:
            continue
        contact = next((c for c in found if c.callsign or c.first_name or c.city), None)
        if contact is not None:
            break
    _contacts[key] = contact
    return contact


def forget_contacts() -> None:
    """Nach dem Aktualisieren der Kontaktdaten neu lesen."""
    _contacts.clear()


def station_line(callsign: str = "", dmr_id: int = 0, *, name: str = "",
                 project_root: Path | None = None,
                 locator: Callable[[str], str] | None = None) -> str:
    contact = find_contact(project_root, callsign, dmr_id)
    call = callsign or (getattr(contact, "callsign", "") if contact else "") or (f"ID {dmr_id}" if dmr_id else "")
    first = str(name or "").strip() or (str(getattr(contact, "first_name", "") or "").strip() if contact else "")
    city = str(getattr(contact, "city", "") or "").strip() if contact else ""
    grid = ""
    if locator is not None and call and not call.startswith("ID "):
        try:
            grid = str(locator(call) or "").strip().upper()
        except Exception as error:
            _log.info("Locator für %s nicht abrufbar: %s", call, error)
    details = ", ".join(part for part in (first, city) if part)
    if grid:
        details = f"{details} ({grid})" if details else f"({grid})"
    return f"{call}{GAP}{details}" if details else call
