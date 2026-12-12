"""Einstellungs-Katalog von DigiFunk (Qt-frei, DigiFunk Studio Stufe 1, 0.2.1.337).

Jede Einstellung aus ``settings.DigiFunkSettings`` steht hier genau einmal: Art, Gruppe,
erlaubte Werte, Texte (Deutsch/Englisch) und ob DigiFunk danach etwas nachziehen muss.
Die Web-App baut ihre Formulare daraus; ein Test sorgt dafür, dass keine Einstellung fehlt.

Arten: ``bool``, ``choice`` (feste Werte), ``int`` (Bereich), ``time`` (HH:MM),
``tglist`` (Liste von TG-Nummern), ``tg`` (eine TG, 0 = keine). ``internal`` sind
Einträge, die DigiFunk selbst führt (letzter Kanal …) – sie erscheinen nicht im Browser.
``readonly`` wird gezeigt, aber nur am Gerät geändert (z. B. die Web-Verwaltung selbst).
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any

GROUPS = (
    ("sound", {"de": "Klang", "en": "Sound"}),
    ("assist", {"de": "Sprachhilfe", "en": "Voice help"}),
    ("display", {"de": "Anzeige", "en": "Display"}),
    ("operation", {"de": "Funkbetrieb", "en": "Operation"}),
    ("lookout", {"de": "Ausguck und Spektrum", "en": "Lookout and spectrum"}),
    ("setup", {"de": "Einrichtung", "en": "Setup"}),
    ("keys", {"de": "Tasten und Regler", "en": "Buttons and knob"}),
)


@dataclass(frozen=True)
class Entry:
    key: str
    kind: str
    group: str = ""
    de: str = ""
    en: str = ""
    hint_de: str = ""
    hint_en: str = ""
    choices: tuple = ()               # (Wert, Text de, Text en)
    minimum: int = 0
    maximum: int = 0
    step: int = 1
    unit: str = ""
    readonly: bool = False
    restart: bool = False             # wirkt erst nach Neustart

    def label(self, language: str) -> str:
        return self.en if language == "en" and self.en else self.de

    def hint(self, language: str) -> str:
        return self.hint_en if language == "en" and self.hint_en else self.hint_de


def _onoff(key, group, de, en, **kw) -> Entry:
    return Entry(key, "bool", group, de, en, **kw)


def _numbers(values, unit_de="", unit_en="", off: str | None = None) -> tuple:
    result = []
    for value in values:
        if value == 0 and off is not None:
            result.append((0, off, "off" if off == "aus" else off))
        else:
            result.append((value, f"{value}{unit_de}", f"{value}{unit_en}"))
    return tuple(result)


def _choices() -> dict[str, tuple]:
    from carendmr.digifunk.clips import RETENTION_CHOICES
    from carendmr.digifunk.night import NIGHT_VOLUMES
    from carendmr.digifunk.panel import LED_BRIGHTNESS_CHOICES
    from carendmr.digifunk.radio import MIN_CALL_CHOICES
    from carendmr.digifunk.rx_output import TONE_CHOICES
    from carendmr.digifunk.tx_warning import WARNING_CHOICES

    tones = tuple((v, f"{v:+d} dB" if v else "0 dB", f"{v:+d} dB" if v else "0 dB") for v in sorted(TONE_CHOICES))
    return {
        "tone": tones,
        "warning": _numbers(WARNING_CHOICES, " s vorher", " s before", off="aus"),
        "min_call": _numbers(MIN_CALL_CHOICES, " s", " s", off="aus"),
        "night_volume": _numbers(NIGHT_VOLUMES, " %", " %"),
        "clips_days": tuple((v, f"{v} Tag" + ("e" if v != 1 else ""), f"{v} day" + ("s" if v != 1 else ""))
                            for v in RETENTION_CHOICES),
        "led": _numbers(sorted(LED_BRIGHTNESS_CHOICES, reverse=True), " %", " %"),
    }


def catalog() -> tuple[Entry, ...]:
    from carendmr.digifunk.menu_services import MIC_GAIN_MAX_DB, MIC_GAIN_MIN_DB, MIC_GAIN_STEP_DB

    c = _choices()
    return (
        # Klang
        Entry("rx_bass_db", "choice", "sound", "Tiefen (Empfang)", "Bass (receive)", choices=c["tone"]),
        Entry("rx_treble_db", "choice", "sound", "Höhen (Empfang)", "Treble (receive)", choices=c["tone"]),
        Entry("mic_rj45_gain_db", "int", "sound", "Mikrofon RJ45 (Yaesu)", "Microphone RJ45 (Yaesu)",
              "Gilt nur, wenn das Relais angezogen ist (PTT am Mikrofon).",
              "Applies only while the relay is on (PTT on the microphone).",
              minimum=int(MIC_GAIN_MIN_DB), maximum=int(MIC_GAIN_MAX_DB), step=int(MIC_GAIN_STEP_DB), unit="dB"),
        _onoff("tx_noise", "sound", "Rauschfilter beim Senden", "Noise filter while transmitting"),
        Entry("volume_step", "int", "sound", "Lautstärke-Schritt", "Volume step", minimum=1, maximum=50,
              unit="%"),
        Entry("headset_ptt", "choice", "sound", "Headset-Taste", "Headset button",
              choices=(("off", "aus", "off"), ("toggle", "Senden ein/aus", "transmit on/off"))),
        # Sprachhilfe
        _onoff("voice_enabled", "assist", "Sprachassistent", "Voice assistant"),
        _onoff("voice_wake_word", "assist", "Weckwort „Hey Digi“", "Wake word “Hey Digi”"),
        _onoff("voice_echo", "assist", "Beim Empfang zuhören", "Listen while receiving"),
        Entry("voice_feedback", "choice", "assist", "Quittung", "Feedback",
              choices=(("display", "Anzeige", "display"), ("speech", "Sprache", "speech"),
                       ("both", "Anzeige und Sprache", "display and speech"))),
        # Anzeige
        Entry("language", "choice", "display", "Sprache der Oberfläche", "Interface language",
              choices=(("de", "Deutsch", "German"), ("en", "Englisch", "English"))),
        Entry("main_tab", "choice", "display", "Hauptansicht unten", "Main view bottom",
              choices=(("recent", "Zuletzt gehört", "Last heard"), ("spectrum", "Spektrum", "Spectrum"))),
        _onoff("night_enabled", "display", "Nachtbetrieb", "Night mode"),
        Entry("night_start", "time", "display", "Nacht beginnt", "Night starts"),
        Entry("night_end", "time", "display", "Nacht endet", "Night ends"),
        Entry("night_volume", "choice", "display", "Lautstärke nachts", "Volume at night", choices=c["night_volume"]),
        _onoff("night_dim", "display", "Display nachts abdunkeln", "Dim display at night"),
        Entry("led_brightness", "choice", "display", "LED-Helligkeit", "LED brightness", choices=c["led"]),
        _onoff("fullscreen", "display", "Vollbild", "Full screen", restart=True),
        # Funkbetrieb
        Entry("tx_warning_seconds", "choice", "operation", "Vorwarnung vor Sendezeitende",
              "Transmit time warning", choices=c["warning"]),
        Entry("min_call_seconds", "choice", "operation", "Kurze Durchgänge ausblenden", "Hide short transmissions",
              "In „Zuletzt gehört“ und im Logbuch.", "In “last heard” and the logbook.", choices=c["min_call"]),
        _onoff("clips_enabled", "operation", "Mitschnitte je Durchgang", "Clips per transmission"),
        Entry("clips_days", "choice", "operation", "Mitschnitte aufheben", "Keep clips", choices=c["clips_days"]),
        _onoff("server_auto", "operation", "Automatischer Serverwechsel", "Automatic server change",
               hint_de="Nur bei master1/master2: weicht nach drei Fehlversuchen auf den anderen Master aus.",
               hint_en="Only with master1/master2: switches to the other master after three failures."),
        # Ausguck und Spektrum
        _onoff("watch_enabled", "lookout", "Beobachtete Rufzeichen melden", "Report watched callsigns"),
        _onoff("activity_always", "lookout", "Aktivität immer mitschreiben", "Always record activity",
               hint_de="Für den Wasserfall auch dann, wenn die Seite nicht offen ist.",
               hint_en="For the waterfall even when the page is not open."),
        Entry("waterfall_minutes", "choice", "lookout", "Zeitraum Wasserfall", "Waterfall period",
              choices=tuple((v, f"{v} min", f"{v} min") for v in (10, 30, 60))),
        Entry("spectrum_talkgroups", "tglist", "lookout", "TGs im Spektrum", "TGs in the spectrum",
              "Leer = deine Gruppen.", "Empty = your groups."),
        Entry("spectrum_alerts", "tglist", "lookout", "TGs melden (Wächter)", "Report TGs (guard)"),
        Entry("spectrum_home", "tg", "lookout", "Hauskanal", "Home channel",
              "Bei Betrieb dort hinwechseln anbieten; 0 = keiner.", "Offer to switch there on activity; 0 = none."),
        _onoff("spectrum_alert_speech", "lookout", "Meldung sprechen", "Speak alert"),
        _onoff("spectrum_confirm", "lookout", "Balken antippen: erst fragen", "Tap bar: ask first"),
        # Einrichtung
        _onoff("web_enabled", "setup", "Web-Verwaltung", "Web admin", readonly=True,
               hint_de="Ein- und ausschalten nur am Gerät.", hint_en="Switch on and off only on the device."),
        # Tasten
        _onoff("knob_reverse", "keys", "Drehregler umkehren", "Reverse knob"),
        # intern
        Entry("last_channel", "internal"),
        Entry("setup_requested", "internal"),
        Entry("night_saved_volume", "internal"),
        Entry("server_home", "internal"),
    )


def entries(*, visible_only: bool = True) -> tuple[Entry, ...]:
    return tuple(e for e in catalog() if not visible_only or e.kind != "internal")


def entry(key: str) -> Entry | None:
    return next((e for e in catalog() if e.key == key), None)


def missing_fields() -> list[str]:
    """Felder von ``DigiFunkSettings`` ohne Eintrag (für den Test)."""
    from carendmr.digifunk.settings import DigiFunkSettings

    known = {e.key for e in catalog()}
    return [f.name for f in fields(DigiFunkSettings) if f.name not in known]


class CatalogError(ValueError):
    """Ungültiger Wert (Klartext)."""


def parse_value(item: Entry, value: Any, language: str = "de") -> Any:
    """Wert aus dem Browser prüfen und in den richtigen Typ bringen."""
    label = item.label(language)
    if item.kind in ("internal",) or item.readonly:
        raise CatalogError(f"„{label}“ lässt sich nur am Gerät ändern.")
    if item.kind == "bool":
        if not isinstance(value, bool):
            raise CatalogError(f"„{label}“: ein oder aus erwartet.")
        return value
    if item.kind == "choice":
        for allowed, _de, _en in item.choices:
            if value == allowed and type(value) is type(allowed):
                return allowed
        raise CatalogError(f"„{label}“: Wert nicht erlaubt.")
    if item.kind == "int":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
            raise CatalogError(f"„{label}“: ganze Zahl erwartet.")
        if not item.minimum <= value <= item.maximum:
            raise CatalogError(f"„{label}“: {item.minimum} bis {item.maximum} erlaubt.")
        return int(value)
    if item.kind == "time":
        from carendmr.digifunk.rounds import RoundsError, parse_time

        try:
            return parse_time(str(value)).strftime("%H:%M")
        except RoundsError:
            raise CatalogError(f"„{label}“: Uhrzeit wie 22:00 erwartet.") from None
    if item.kind in ("tglist", "tg"):
        from carendmr.digifunk.spectrum import parse_talkgroups

        values = value if isinstance(value, list) else [value]
        if any(isinstance(v, bool) or not str(v).strip().isdigit() for v in values if str(v).strip()):
            raise CatalogError(f"„{label}“: nur TG-Nummern.")
        groups = parse_talkgroups([int(v) for v in values if str(v).strip()])
        if item.kind == "tg":
            return groups[0] if groups else 0
        return groups
    raise CatalogError(f"„{label}“: unbekannte Art.")


def describe(settings, language: str = "de") -> dict:
    """Katalog mit aktuellen Werten für die Web-App (JSON-fähig)."""
    groups = []
    for key, names in GROUPS:
        items = []
        for item in entries():
            if item.group != key:
                continue
            value = getattr(settings, item.key)
            items.append({
                "key": item.key, "kind": item.kind, "label": item.label(language), "hint": item.hint(language),
                "value": list(value) if isinstance(value, tuple) else value,
                "choices": [{"value": v, "label": en if language == "en" else de} for v, de, en in item.choices],
                "min": item.minimum, "max": item.maximum, "step": item.step, "unit": item.unit,
                "readonly": item.readonly, "restart": item.restart,
            })
        if items:
            groups.append({"key": key, "label": names.get(language, names["de"]), "items": items})
    return {"groups": groups}
