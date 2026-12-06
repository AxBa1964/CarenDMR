"""Rückruf (Qt-frei, 0.2.1.245): Station per Rufzeichen oder DMR-ID finden.

Die Kontaktdaten von RadioID (``data/contacts.db``) ordnen einem Rufzeichen eine
oder mehrere DMR-IDs zu (z. B. Handfunkgerät und Hotspot). Die Datenbank wird
nur gelesen; der gemeinsame Kontakt-Code bleibt unverändert.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

from carendmr.domain.radio_contact import RadioContact

CONTACTS_DB = Path("data") / "contacts.db"
MAX_DMR_ID = 9_999_999_999
CALLSIGN_PATTERN = re.compile(r"^[A-Z0-9/]{3,12}$")


class CallbackError(ValueError):
    """Klartext für die Anzeige."""


def find_stations(project_root: Path, text: str) -> tuple[RadioContact, ...]:
    """Rufzeichen oder DMR-ID → passende Kontakte (sortiert nach DMR-ID).

    Eine DMR-ID ohne Eintrag in den Kontaktdaten ist trotzdem gültig (der Ruf geht
    an die ID); ein unbekanntes Rufzeichen ergibt einen Fehler.
    """
    value = str(text or "").strip().upper().replace(" ", "")
    if not value:
        raise CallbackError("Rufzeichen oder DMR-ID fehlt.")
    database = Path(project_root) / CONTACTS_DB
    if value.isdigit():
        dmr_id = int(value)
        if not 1 <= dmr_id <= MAX_DMR_ID:
            raise CallbackError("DMR-ID ist ungültig.")
        found = _query(database, "SELECT dmr_id, callsign, first_name, last_name, city, state, country, "
                                 "remarks FROM contacts WHERE dmr_id = ?", (dmr_id,))
        return found or (RadioContact(dmr_id, ""),)
    if not CALLSIGN_PATTERN.match(value) or not any(c.isdigit() for c in value):
        raise CallbackError("Rufzeichen ist ungültig.")
    if not database.is_file():
        raise CallbackError("Keine Kontaktdaten – bitte DMR-ID eingeben oder Kontakte aktualisieren.")
    found = _query(database, "SELECT dmr_id, callsign, first_name, last_name, city, state, country, "
                             "remarks FROM contacts WHERE callsign = ? ORDER BY dmr_id", (value,))
    if not found:
        raise CallbackError(f"{value} steht nicht in den Kontaktdaten – bitte DMR-ID eingeben.")
    return found


def _query(database: Path, sql: str, args: tuple) -> tuple[RadioContact, ...]:
    if not database.is_file():
        return ()
    try:
        with closing(sqlite3.connect(database)) as connection:
            rows = connection.execute(sql, args).fetchall()
    except sqlite3.Error as error:
        raise CallbackError(f"Kontaktdaten nicht lesbar: {error}") from error
    return tuple(RadioContact(*row) for row in rows)


def contact_text(contact: RadioContact) -> str:
    """„DO4ADK Anna, Kiel · ID 2621234“ für Auswahl und Rückfrage."""
    name = " ".join(p for p in (contact.callsign, contact.display_name) if p)
    if contact.city:
        name = f"{name}, {contact.city}" if name else contact.city
    return f"{name} · ID {contact.dmr_id}" if name else f"ID {contact.dmr_id}"
