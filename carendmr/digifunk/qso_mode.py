"""QSO-Modus (0.2.1.322, Wunsch 12.12.2026).

Ein Vollbild fest auf **eine** Station: Man führt gerade ein QSO mit ihr. Gezeigt werden
die Angaben aus QRZ.com (wenn eingerichtet), das Profilbild und ein kleiner Kompass mit
der Richtung vom eigenen zum fremden Standort – keine Karte. Darunter die Knöpfe fürs QSO.

Spricht eine **andere** Station dazwischen, hört man sie wie immer; auf dieser Seite
ändert sich dann nichts. PTT, lauter, leiser und stumm gelten auch hier.
„QSO beenden“ (Zurück) schließt die Seite, ohne Nachfrage.
"""
from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from carendmr.digifunk.dialogs import Page
from carendmr.digifunk.i18n import tr

_log = logging.getLogger("carendmr.digifunk")

POLL_MS = 400
PHOTO_SIZE = 190


@dataclass(frozen=True)
class QsoPartner:
    """Die Station, mit der das QSO läuft (aus dem Empfang beim Antippen von „QSO“)."""
    callsign: str
    source_id: int = 0
    name: str = ""
    city: str = ""
    country: str = ""
    talkgroup: int = 0

    @classmethod
    def from_heard(cls, heard) -> "QsoPartner":
        return cls(callsign=str(getattr(heard, "callsign", "") or "").strip().upper(),
                   source_id=int(getattr(heard, "source_id", 0) or 0),
                   name=str(getattr(heard, "name", "") or ""),
                   city=str(getattr(heard, "city", "") or ""),
                   country=str(getattr(heard, "country", "") or ""),
                   talkgroup=int(getattr(heard, "talkgroup", 0) or 0))

    @property
    def label(self) -> str:
        return self.callsign or (str(self.source_id) if self.source_id else "")

    def matches(self, heard) -> bool:
        """Spricht gerade diese Station? DMR-ID zuerst, sonst Rufzeichen."""
        if heard is None:
            return False
        source = int(getattr(heard, "source_id", 0) or 0)
        if self.source_id and source:
            return source == self.source_id
        call = str(getattr(heard, "callsign", "") or "").strip().upper()
        return bool(call) and call == self.callsign


class CompassWidget(QWidget):
    """Kleine Windrose mit Pfeil in Richtung der Station (keine Karte)."""

    def __init__(self, language: str = "de", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.language = language
        self.bearing: float | None = None
        self.setFixedSize(150, 150)
        self.setAccessibleName(tr("qso.compass", language))

    def set_bearing(self, bearing: float | None) -> None:
        if bearing != self.bearing:
            self.bearing = bearing
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = min(self.width(), self.height())
        center = QPointF(self.width() / 2, self.height() / 2)
        radius = size / 2 - 22
        painter.setPen(QPen(QColor("#4a6a8a"), 2))
        painter.setBrush(QColor("#1e2530"))
        painter.drawEllipse(center, radius, radius)
        painter.setPen(QPen(QColor("#4a6a8a"), 1))
        for step in range(8):                      # kleine Striche alle 45°
            angle = math.radians(step * 45)
            inner = radius - (8 if step % 2 == 0 else 5)
            painter.drawLine(QPointF(center.x() + inner * math.sin(angle), center.y() - inner * math.cos(angle)),
                             QPointF(center.x() + radius * math.sin(angle), center.y() - radius * math.cos(angle)))
        font = QFont(painter.font())
        font.setPixelSize(15)
        font.setBold(True)
        painter.setFont(font)
        letters = ("N", "E", "S", "W") if self.language == "en" else ("N", "O", "S", "W")
        for index, letter in enumerate(letters):
            angle = math.radians(index * 90)
            spot = QPointF(center.x() + (radius + 12) * math.sin(angle), center.y() - (radius + 12) * math.cos(angle))
            painter.setPen(QColor("#f5c542" if letter == "N" else "#c8d0da"))
            painter.drawText(QRectF(spot.x() - 10, spot.y() - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, letter)
        if self.bearing is None:
            painter.setPen(QColor("#8a94a0"))
            painter.drawText(QRectF(center.x() - 20, center.y() - 12, 40, 24), Qt.AlignmentFlag.AlignCenter, "?")
            return
        angle = math.radians(self.bearing)
        tip = QPointF(center.x() + (radius - 6) * math.sin(angle), center.y() - (radius - 6) * math.cos(angle))
        tail = QPointF(center.x() - (radius - 22) * math.sin(angle), center.y() + (radius - 22) * math.cos(angle))
        side = math.radians(90)
        wide = 7
        left = QPointF(center.x() + wide * math.sin(angle - side), center.y() - wide * math.cos(angle - side))
        right = QPointF(center.x() + wide * math.sin(angle + side), center.y() - wide * math.cos(angle + side))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#3cc864"))
        painter.drawPolygon(QPolygonF([tip, left, right]))
        painter.setBrush(QColor("#6a7480"))
        painter.drawPolygon(QPolygonF([tail, left, right]))
        painter.setBrush(QColor("#c8d0da"))
        painter.drawEllipse(center, 3.5, 3.5)


class TapLabel(QLabel):
    """Bild, das auf Antippen reagiert (Foto groß/klein, Wunsch 12.12.)."""

    def __init__(self, text: str = "", on_tap=None) -> None:
        super().__init__(text)
        self.on_tap = on_tap

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self.on_tap is not None and event.button() == Qt.MouseButton.LeftButton:
            self.on_tap()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class QsoPage(Page):
    """Vollbild „QSO mit …“ – bleibt offen, bis „QSO beenden“ gedrückt wird."""

    TILE = "logbook"

    def __init__(self, window, partner: QsoPartner) -> None:
        language = window.language
        super().__init__(window, language, tr("qso.title", language, station=partner.label))
        self.window_ref = window
        self.partner = partner
        self.started = time.monotonic()
        self.back_button.setText(tr("qso.end", language))
        logbook = window.radio.logbook()
        self.logbook = logbook
        self.info = getattr(logbook, "station_info", None) if logbook is not None else None

        content = QVBoxLayout()
        top = QHBoxLayout()
        top.setSpacing(18)
        self.photo_label = TapLabel(tr("qso.no_photo", language), self.toggle_photo)
        self.photo_label.setObjectName("qsophoto")
        self.photo_label.setFixedSize(PHOTO_SIZE, PHOTO_SIZE)
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label.setWordWrap(True)
        top.addWidget(self.photo_label, 0, Qt.AlignmentFlag.AlignTop)
        facts = QVBoxLayout()
        facts.setSpacing(4)
        self.call_label = QLabel(partner.label)
        self.call_label.setObjectName("qsocall")
        self.name_label = QLabel()
        self.name_label.setObjectName("qsoname")
        self.name_label.setWordWrap(True)
        self.place_label = QLabel()
        self.place_label.setWordWrap(True)
        self.extra_label = QLabel()
        self.extra_label.setObjectName("qsoextra")
        self.extra_label.setWordWrap(True)
        self.speaking_label = QLabel()
        self.speaking_label.setObjectName("qsospeaking")
        self.speaking_label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        for widget in (self.call_label, self.name_label, self.place_label, self.extra_label, self.speaking_label):
            facts.addWidget(widget)
        facts.addStretch(1)
        top.addLayout(facts, 1)
        compass_box = QVBoxLayout()
        self.compass = CompassWidget(language)
        self.distance_label = QLabel()
        self.distance_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        compass_box.addWidget(self.compass, 0, Qt.AlignmentFlag.AlignHCenter)
        compass_box.addWidget(self.distance_label)
        compass_box.addStretch(1)
        top.addLayout(compass_box)
        content.addLayout(top, 1)

        grid = QGridLayout()
        self.log_button = QPushButton(tr("log.log", language))
        self.log_button.setProperty("role", "primary")
        self.log_button.clicked.connect(self.log_qso)
        self.buddy_button = QPushButton(tr("qso.buddy", language))
        self.buddy_button.clicked.connect(self.add_buddy)
        self.watch_button = QPushButton(tr("watch.station", language))
        self.watch_button.clicked.connect(self.watch)
        self.call_button = QPushButton(tr("cb.private", language))
        self.call_button.clicked.connect(self.call_private)
        self.call_button.setEnabled(partner.source_id > 0)
        grid.addWidget(self.log_button, 0, 0)
        grid.addWidget(self.buddy_button, 0, 1)
        grid.addWidget(self.watch_button, 1, 0)
        grid.addWidget(self.call_button, 1, 1)
        content.addLayout(grid)
        self.body.addLayout(content)
        self.buttons = (self.log_button, self.buddy_button, self.watch_button, self.call_button, self.back_button)
        for first, second in zip(self.buttons, self.buttons[1:]):
            QWidget.setTabOrder(first, second)
        self.log_button.setFocus()

        self._photo_shown = False
        self.photo_pixmap: QPixmap | None = None
        # Foto groß (0.2.1.326): liegt über der ganzen Seite, antippen = wieder klein
        self.big_photo = TapLabel("", self.toggle_photo)
        self.big_photo.setParent(self)
        self.big_photo.setObjectName("qsobigphoto")
        self.big_photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.big_photo.setAccessibleName(tr("qso.photo_big", language))
        self.big_photo.hide()
        self.refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(POLL_MS)

    # ------------------------------------------------------------ Anzeige
    def refresh(self) -> None:
        lang = self.language
        partner = self.partner
        profile = None
        if self.info is not None:
            try:
                profile = self.info.profile(partner.callsign)
            except Exception as error:
                _log.info("QSO-Modus: QRZ-Profil %s: %s", partner.callsign, error)
        name = (getattr(profile, "display_name", "") or partner.name).strip()
        self.name_label.setText(name)
        place = []
        if profile is not None:
            place = [p for p in (profile.city, profile.state, profile.country) if p]
        if not place:
            place = [p for p in (partner.city, partner.country) if p]
        self.place_label.setText(", ".join(place))
        self.extra_label.setText(self.extra_text(profile))
        self.render_direction(profile)
        self.render_photo()
        minutes, seconds = divmod(int(time.monotonic() - self.started), 60)
        head = tr("qso.title", lang, station=partner.label)
        tg = f" · TG {partner.talkgroup}" if partner.talkgroup else ""
        self.title_label.setText(f"{head}   {tr('qso.since', lang, time=f'{minutes}:{seconds:02d}')}{tg}")
        self.poll_qrz()
        speaking = partner.matches(self.current_heard())
        self.speaking_label.setText(tr("qso.speaking", lang) if speaking else "")
        self.speaking_label.setProperty("active", "rx" if speaking else "")
        self.speaking_label.style().unpolish(self.speaking_label)
        self.speaking_label.style().polish(self.speaking_label)

    def poll_qrz(self) -> None:
        """QRZ-Ergebnis nach „QSO loggen“ hier melden statt „läuft …“ stehen zu lassen (0.2.1.332)."""
        take = getattr(self.logbook, "take_result", None)
        if not callable(take):
            return
        try:
            done = take()
        except Exception:
            return
        if done is not None:
            from carendmr.digifunk.pages import qrz_result_text

            self.show_message(qrz_result_text(done, self.language))

    def extra_text(self, profile) -> str:
        if profile is None:
            if self.info is not None and not self.info.qrz_configured():
                return tr("qso.no_qrz", self.language)
            return ""
        parts = []
        if profile.grid:
            parts.append(profile.grid.upper())
        if profile.cq_zone or profile.itu_zone:
            parts.append(f"CQ {profile.cq_zone or '–'} · ITU {profile.itu_zone or '–'}")
        for caption, value in (("LoTW", profile.lotw), ("eQSL", profile.eqsl)):
            if str(value or "").strip().lower() in ("1", "y", "yes", "true"):
                parts.append(f"{caption} ✓")
        if profile.qsl_manager:
            parts.append(f"QSL {profile.qsl_manager}")
        return " · ".join(parts)

    def render_direction(self, profile) -> None:
        from carendmr.digifunk.station_info import compass, distance_bearing, locator_position

        bearing = distance = None
        own = None
        if self.info is not None:
            try:
                own = self.info.own_position()
            except Exception:
                own = None
        other = None
        if profile is not None:
            if profile.latitude is not None and profile.longitude is not None:
                other = (float(profile.latitude), float(profile.longitude))
            elif profile.grid:
                other = locator_position(profile.grid)
        if own is not None and other is not None:
            distance, bearing = distance_bearing(own, other)
        self.compass.set_bearing(bearing)
        if bearing is None:
            hint = "qso.no_locator" if self.info is not None and own is None else "qso.no_direction"
            self.distance_label.setText(tr(hint, self.language))
        else:
            self.distance_label.setText(f"{int(round(distance)):,} km".replace(",", ".")
                                        + f"\n{compass(bearing, self.language)} · {int(round(bearing)) % 360}°")

    def render_photo(self) -> None:
        if self._photo_shown or self.info is None:
            return
        try:
            data = self.info.photo(self.partner.callsign)
        except Exception:
            data = None
        if not data:
            profile = self.info.profile(self.partner.callsign)
            if data == b"":
                text = "qso.photo_failed"            # Laden ging schief
            elif getattr(profile, "image_url", ""):
                text = "qso.photo_loading"
            else:
                text = "qso.no_photo"                # QRZ.com meldet kein Bild
            self.photo_label.setText(tr(text, self.language))
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            self.photo_pixmap = pixmap
            self.photo_label.setPixmap(pixmap.scaled(PHOTO_SIZE, PHOTO_SIZE, Qt.AspectRatioMode.KeepAspectRatio,
                                                     Qt.TransformationMode.SmoothTransformation))
        else:                                        # Bildformat, das Qt nicht lesen kann
            _log.info("QSO-Modus: Bild von %s nicht lesbar (%d Byte)", self.partner.callsign, len(data))
            self.photo_label.setText(tr("qso.photo_failed", self.language))
        self._photo_shown = True

    def toggle_photo(self) -> bool:
        """Foto bildschirmfüllend ein/aus; ohne geladenes Foto passiert nichts. True = jetzt groß."""
        if self.big_photo.isVisible():
            self.big_photo.hide()
            return False
        if self.photo_pixmap is None:
            return False
        self.big_photo.setGeometry(self.rect())
        self.big_photo.setPixmap(self.photo_pixmap.scaled(self.big_photo.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                          Qt.TransformationMode.SmoothTransformation))
        self.big_photo.show()
        self.big_photo.raise_()
        return True

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.big_photo.isVisible():          # Vollbild nachträglich: Bild neu einpassen
            self.big_photo.hide()
            self.toggle_photo()

    def current_heard(self):
        try:
            status = self.window_ref.radio.status()
        except Exception:
            return None
        return status.current if not status.transmitting else None

    # ------------------------------------------------------------ Knöpfe
    def summary(self):
        """Eintrag der Empfangshistorie zu dieser Station (fürs Loggen)."""
        from carendmr.digifunk.ysf_history import base_callsign

        if self.logbook is None:
            return None
        for summary in self.logbook.stations():
            if self.partner.source_id and summary.source_id == self.partner.source_id:
                return summary
            if summary.callsign and summary.callsign.upper() == self.partner.callsign:
                return summary
            if summary.callsign and summary.callsign.upper() == base_callsign(self.partner.callsign):
                return summary                  # YSF: „DL1ABC/P“ steht als „DL1ABC“ im Logbuch
        return None

    def log_qso(self) -> None:
        from carendmr.digifunk.logbook import LogbookError
        from carendmr.digifunk.pages import ask_log_qso, log_result_text

        summary = self.summary()
        if summary is None:
            self.show_message(tr("qso.not_in_history", self.language))
            return
        choice = ask_log_qso(self, self.language, self.logbook, summary)
        if choice is None:
            return
        adif, qrz = choice
        try:
            result = self.logbook.log_qso(summary, adif=adif, qrz=qrz)
        except LogbookError as error:
            self.show_message(str(error))
            return
        self.show_message(log_result_text(result, self.language))

    def add_buddy(self) -> None:
        friend = self.window_ref.add_buddy(self.partner)
        if friend is not None:
            self.show_message(tr("buddy.added", self.language, station=friend.label()))

    def watch(self) -> None:
        watch = getattr(self.window_ref, "callwatch", None)
        if watch is None:
            return
        callsign = self.partner.callsign if not self.partner.callsign.isdigit() else ""
        entry = watch.watchlist.add(callsign, self.partner.source_id)
        try:
            watch.sync()
        except Exception as error:
            self.show_message(str(error))
            return
        self.show_message(tr("watch.added", self.language, station=entry.label()))

    def call_private(self) -> None:
        from carendmr.digifunk.dialogs import ConfirmDialog
        from carendmr.digifunk.pages import call_private_text

        partner = self.partner
        if partner.source_id <= 0:
            self.show_message(tr("cb.no_id", self.language))
            return
        station = f"{partner.label} {partner.name}".strip() + f" · ID {partner.source_id}"
        if not ConfirmDialog.ask(self, self.language, tr("cb.confirm", self.language, station=station)):
            return
        summary = self.summary()
        timeslot = int(getattr(summary, "last_timeslot", 0) or 2)
        radio = self.window_ref.radio
        channel = radio.call_private(partner.source_id, partner.callsign, timeslot)
        self.show_message(call_private_text(radio, channel, self.language))
