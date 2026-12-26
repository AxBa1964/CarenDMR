"""QSO-Maske des DigiFunkPortable (0.2.1.441, Axel 26.12.2026).

Wie beim großen DigiFunk: Spricht jemand, steht rechts im grünen Band „QSO“. Antippen öffnet
eine Seite fest auf diese Station – Bild und Angaben von QRZ.com, Entfernung und Richtung,
„gearbeitet“ aus dem Logbuch, darunter Ins Logbuch, Rückruf, Funkfreund, Sperren, QSO beenden.

Die Abfrage ist dieselbe wie beim DigiFunk (``digifunk/station_info.py``, Qt-frei): QRZ.com-XML
mit Benutzername und Kennwort aus ``config/qrz.local.json`` (andere Datei als der
Logbuch-Schlüssel). Geladen wird erst beim Antippen von „QSO“, einmal je Rufzeichen und
Programmlauf. Das Bild ist am Portable auf ``PHOTO_MAX_BYTES`` begrenzt und wird nur verkleinert
im Speicher gehalten (``thumbnail``), damit die Anzeige es ohne Rechenaufwand zeichnet.
"""
from __future__ import annotations

import io
import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

_log = logging.getLogger("carendmr.portable")

PHOTO_MAX_BYTES = 500_000          # QRZ-Bilder meist 50–300 KB; DigiFunk erlaubt 2 MB
PHOTO_W, PHOTO_H = 120, 150        # Platz links auf der QSO-Seite
BIG_W, BIG_H = 262, 274            # Bild groß (antippen, 0.2.1.445) – pages.QSO_BIG
BIG_PREFIX = "big:"
_thumbs: dict[str, object] = {}    # Rufzeichen (bzw. „big:“ + Rufzeichen) → PIL-Bild (für render)
_thumb_lock = threading.Lock()


@dataclass(frozen=True)
class QsoPartner:
    callsign: str
    source_id: int = 0
    name: str = ""
    city: str = ""
    country: str = ""
    talkgroup: int = 0


def partner_from_call(call) -> QsoPartner | None:
    """Laufender Empfang (``operation.current_call()``) → Partner, sonst None."""
    if call is None:
        return None
    contact = getattr(call, "contact", None)
    source_id = int(getattr(call, "source_id", 0) or 0)
    callsign = ((getattr(contact, "callsign", "") or "") if contact else "").strip().upper()
    if not callsign and not source_id:
        return None
    return QsoPartner(
        callsign=callsign or str(source_id), source_id=source_id,
        name=((getattr(contact, "display_name", "") or "") if contact else "").strip(),
        city=((getattr(contact, "city", "") or "") if contact else "").strip(),
        country=((getattr(contact, "country", "") or "") if contact else "").strip(),
        talkgroup=int(getattr(call, "talkgroup", 0) or 0))


def thumbnail(key: str):
    """Verkleinertes Bild zu ``key`` (Rufzeichen) oder None – für ``render``."""
    with _thumb_lock:
        return _thumbs.get(key)


def make_thumbnail(data: bytes, width: int = PHOTO_W, height: int = PHOTO_H):
    """Bild-Bytes → PIL-Bild höchstens ``width`` × ``height`` (JPEG schnell per ``draft``)."""
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    try:
        image.draft("RGB", (width * 2, height * 2))
    except Exception:
        pass
    image = image.convert("RGB")
    image.thumbnail((width, height))
    return image


class PortableQso:
    def __init__(self, project_root: Path, history: Callable[[], object] | None = None, *,
                 locator: Callable[[], str] | None = None, info=None,
                 run_async: Callable[[Callable[[], None]], None] | None = None) -> None:
        self.root = Path(project_root)
        self._history = history or (lambda: None)
        self._locator = locator or (lambda: "")
        self._run_async = run_async
        self._info = info
        self.partner: QsoPartner | None = None
        self.big = False                    # Bild groß (antippen wechselt, 0.2.1.445)
        self._configured: tuple[float, bool] | None = None

    # ------------------------------------------------------------ Abfrage
    @property
    def info(self):
        if self._info is None:
            from carendmr.digifunk import station_info

            station_info.PHOTO_MAX_BYTES = PHOTO_MAX_BYTES     # nur dieser Prozess (Portable)
            self._info = station_info.StationInfo(self.root, self._history(),
                                                  station_position=self._own_position,
                                                  run_async=self._run_async)
        elif getattr(self._info, "history", None) is None:
            self._info.history = self._history()
        return self._info

    def _own_position(self):
        from carendmr.digifunk.station_info import locator_position

        try:
            return locator_position(self._locator() or "")
        except Exception:
            return None

    def configured(self) -> bool:
        """QRZ-Zugang eingerichtet? (Datei höchstens alle 10 s lesen – die Anzeige fragt oft.)"""
        import time

        now = time.monotonic()
        if self._configured is None or now - self._configured[0] >= 10.0:
            try:
                value = bool(self.info.qrz_configured())
            except Exception:
                value = False
            self._configured = (now, value)
        return self._configured[1]

    def start(self, partner: QsoPartner) -> None:
        self.partner = partner
        self.big = False
        _log.info("QSO-Maske: %s", partner.callsign)
        if self.configured() and not partner.callsign.isdigit():
            self.info.profile(partner.callsign)            # Abfrage im Hintergrund starten

    def stop(self) -> None:
        self.partner = None
        self.big = False

    def toggle_big(self) -> bool:
        """Bild groß ↔ klein (nur wenn ein Bild da ist). Kein neuer Abruf: die Bytes sind schon geladen."""
        if self.big:
            self.big = False
            return False
        partner = self.partner
        if partner is None or self.photo_key() in ("off", "none", "loading"):
            return False
        key = BIG_PREFIX + partner.callsign
        if thumbnail(key) is None:
            try:
                data = self.info.photo(partner.callsign)
                image = make_thumbnail(data, BIG_W, BIG_H) if data else None
            except Exception as error:
                _log.info("QRZ-Bild groß %s: %s", partner.callsign, error)
                image = None
            if image is None:
                return False
            with _thumb_lock:
                _thumbs[key] = image
        self.big = True
        return True

    def big_key(self) -> str:
        partner = self.partner
        return BIG_PREFIX + partner.callsign if self.big and partner is not None else ""

    def forget_worked(self) -> None:
        try:
            self.info.forget_worked()
        except Exception:
            pass

    # ------------------------------------------------------------ Anzeige
    def photo_key(self) -> str:
        """Rufzeichen, wenn ein Bild bereitliegt; „loading“, „none“ oder „off“ (kein QRZ-Zugang)."""
        partner = self.partner
        if partner is None or not self.configured():
            return "off"
        call = partner.callsign
        if thumbnail(call) is not None:
            return call
        try:
            data = self.info.photo(call)
        except Exception:
            return "none"
        if data is None:
            profile = self.info.profile(call)
            return "loading" if profile is None or getattr(profile, "image_url", "") else "none"
        if not data:
            return "none"
        try:
            image = make_thumbnail(data)
        except Exception as error:
            _log.info("QRZ-Bild %s nicht lesbar: %s", call, error)
            with _thumb_lock:
                _thumbs[call] = None
            return "none"
        with _thumb_lock:
            _thumbs[call] = image
        return call

    def lines(self) -> tuple[tuple[str, str], ...]:
        partner = self.partner
        if partner is None:
            return ()
        profile = None
        facts = None
        if self.configured() and not partner.callsign.isdigit():
            try:
                profile = self.info.profile(partner.callsign)
                facts = self.info.facts(partner.callsign, partner.source_id)
            except Exception as error:
                _log.debug("QRZ: %s", error)
        elif self._history() is not None:
            try:
                facts = self.info.facts(partner.callsign, partner.source_id)
            except Exception:
                facts = None
        name = (getattr(profile, "display_name", "") or partner.name or "-")
        city = (getattr(profile, "city", "") or partner.city or "-")
        country = (getattr(profile, "country", "") or partner.country or "-")
        grid = (getattr(profile, "grid", "") or "-")
        distance = "-"
        if facts is not None and facts.distance_km is not None and facts.bearing is not None:
            from carendmr.digifunk.station_info import compass

            distance = f"{int(round(facts.distance_km))} km {compass(facts.bearing)}"
        elif not self.configured():
            distance = "QRZ-Zugang fehlt"
        elif facts is not None and facts.hint == "locator":
            distance = "eigener Standort fehlt"
        worked = "nein"
        if facts is not None and facts.worked_at:
            try:
                worked = "ja, " + datetime.fromisoformat(facts.worked_at).astimezone().strftime("%d.%m.%Y")
            except ValueError:
                worked = "ja"
        return (("Name", name), ("QTH", city), ("Land", country), ("Locator", grid),
                ("Entfernung", distance), ("Gearbeitet", worked))
