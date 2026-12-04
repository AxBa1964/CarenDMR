"""Oberflächentexte Deutsch/Englisch (Anforderung E8)."""
from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    "state.disconnected": {"de": "getrennt", "en": "disconnected"},
    "state.connecting": {"de": "verbindet …", "en": "connecting …"},
    "state.connected": {"de": "verbunden", "en": "connected"},
    "state.transmitting": {"de": "sendet", "en": "transmitting"},
    "state.error": {"de": "Fehler", "en": "error"},
    "group": {"de": "Gruppe", "en": "group"},
    "private": {"de": "privat", "en": "private"},
    "menu": {"de": "Menü", "en": "Menu"},
    "ptt": {"de": "PTT", "en": "PTT"},
    "mute": {"de": "STUMM", "en": "MUTED"},
    "volume": {"de": "Lautstärke", "en": "Volume"},
    "last_heard": {"de": "Zuletzt gehört", "en": "Last heard"},
    "nobody_heard": {"de": "noch niemand gehört", "en": "nobody heard yet"},
    "minutes_ago": {"de": "vor {n} Min.", "en": "{n} min ago"},
    "just_now": {"de": "gerade eben", "en": "just now"},
    "enter_tg": {"de": "Talkgroup eingeben", "en": "Enter talkgroup"},
    "ok": {"de": "OK", "en": "OK"},
    "cancel": {"de": "Abbrechen", "en": "Cancel"},
    "delete": {"de": "Löschen", "en": "Delete"},
    "language": {"de": "Sprache: Deutsch", "en": "Language: English"},
    "quit": {"de": "Programm beenden", "en": "Quit program"},
    "close": {"de": "Schließen", "en": "Close"},
    "not_ready": {"de": "Nicht verbunden – Senden nicht möglich.", "en": "Not connected – cannot transmit."},
    "not_available": {"de": "Kommt in einem späteren Schritt.", "en": "Coming in a later step."},
    "network_only_dmr": {"de": "Zurzeit nur DMR verfügbar.", "en": "Only DMR available for now."},
    "free_slot": {"de": "frei", "en": "empty"},
    "contacts_update": {"de": "Kontakte aktualisieren", "en": "Update contacts"},
    "contacts_none": {"de": "noch keine", "en": "none yet"},
    "contacts_running": {"de": "Kontaktdaten werden geladen …", "en": "Loading contact data …"},
    "contacts_busy": {"de": "Kontaktdaten werden schon geladen.", "en": "Contact data is already loading."},
    "contacts_done": {"de": "Kontaktdaten geladen: {count} Einträge.", "en": "Contact data loaded: {count} entries."},
    "contacts_failed": {"de": "Kontaktdaten nicht geladen: {error}", "en": "Contact data not loaded: {error}"},
}


def tr(key: str, language: str = "de", **values) -> str:
    texts = TEXTS.get(key, {})
    text = texts.get(language) or texts.get("de") or key
    return text.format(**values) if values else text
