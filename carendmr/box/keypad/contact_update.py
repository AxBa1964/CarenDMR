"""Fälligkeit der automatischen Kontaktdaten-Aktualisierung (rein, gut testbar)."""
from __future__ import annotations

from datetime import datetime, timezone


def contact_update_due(updated_at_iso: str, interval_days: int, *, now=None) -> bool:
    """True, wenn die Kontaktdaten neu geladen werden sollten.

    - ``interval_days <= 0``: nie automatisch (immer False).
    - noch nie geladen (leeres/ungültiges Datum): True.
    - sonst: True, sobald das Alter das Intervall erreicht.
    """
    if interval_days <= 0:
        return False
    if not updated_at_iso:
        return True
    try:
        last = datetime.fromisoformat(updated_at_iso)
    except (TypeError, ValueError):
        return True
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return (current - last).total_seconds() >= interval_days * 86400
