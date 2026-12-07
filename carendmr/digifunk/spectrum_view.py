"""Spektrum-Anzeige der Hauptansicht (Qt, 0.2.1.278) – Logik in ``spectrum.py``.

Ein Balken je TG von links nach rechts, die Nummer hochkant (von unten nach oben zu
lesen). Antippen meldet die TG (``on_select``); das Fenster fragt dann nach.
"""
from __future__ import annotations

import math
import time
from typing import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from carendmr.digifunk.spectrum import SpectrumBar

BAR_GAP = 6
MAX_BAR_WIDTH = 56
QUIET = QColor("#3a4654")
QUIET_TEXT = QColor("#9aa7b4")
ACTIVE = QColor("#2e9e4f")
ACTIVE_BRIGHT = QColor("#5fdc7f")
DECAY = QColor("#c9a227")
OWN = QColor("#4fc3f7")            # Rahmen um den eigenen YSF-Raum
PULSE_SECONDS = 1.2


class SpectrumView(QWidget):
    def __init__(self, on_select: Callable[[int], None] | None = None, language: str = "de") -> None:
        super().__init__()
        self.setObjectName("spectrum")
        self.on_select = on_select
        self.language = language
        self.bars: list[SpectrumBar] = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(60)

    def set_bars(self, bars: list[SpectrumBar], language: str = "de") -> None:
        self.bars = list(bars)
        self.language = language
        text = "; ".join(bar.describe(language) for bar in self.bars)
        if self.accessibleDescription() != text:
            self.setAccessibleDescription(text)
        self.update()

    # ------------------------------------------------------------ Lage
    def bar_rects(self) -> list[QRectF]:
        count = len(self.bars)
        if not count:
            return []
        width = min(MAX_BAR_WIDTH, max(12.0, (self.width() - BAR_GAP * (count + 1)) / count))
        total = count * width + (count - 1) * BAR_GAP
        left = max(BAR_GAP, (self.width() - total) / 2)
        top, height = 4.0, self.height() - 8.0
        return [QRectF(left + i * (width + BAR_GAP), top, width, height) for i in range(count)]

    def talkgroup_at(self, x: float, y: float) -> int | None:
        for bar, rect in zip(self.bars, self.bar_rects()):
            if rect.adjusted(-BAR_GAP / 2, 0, BAR_GAP / 2, 0).contains(x, y):
                return bar.talkgroup
        return None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        point = event.position()
        talkgroup = self.talkgroup_at(point.x(), point.y())
        if talkgroup is not None and self.on_select is not None:
            self.on_select(talkgroup)
            return
        super().mousePressEvent(event)

    # ------------------------------------------------------------ Zeichnen
    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pulse = 0.5 + 0.5 * math.sin(time.monotonic() * 2 * math.pi / PULSE_SECONDS)
        font = QFont(self.font())
        for bar, rect in zip(self.bars, self.bar_rects()):
            filled = QRectF(rect.left(), rect.bottom() - rect.height() * bar.level, rect.width(),
                            rect.height() * bar.level)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#1f2833"))
            painter.drawRoundedRect(rect, 6, 6)                     # Schiene
            if bar.active:
                color = QColor(ACTIVE)
                color.setRgbF(ACTIVE.redF() + (ACTIVE_BRIGHT.redF() - ACTIVE.redF()) * pulse,
                              ACTIVE.greenF() + (ACTIVE_BRIGHT.greenF() - ACTIVE.greenF()) * pulse,
                              ACTIVE.blueF() + (ACTIVE_BRIGHT.blueF() - ACTIVE.blueF()) * pulse)
            elif bar.level > 0.2:
                color = DECAY
            else:
                color = QUIET
            painter.setBrush(color)
            painter.drawRoundedRect(filled, 6, 6)
            if bar.own:                                             # YSF: dein Raum (0.2.1.303)
                pen = QPen(OWN, 3)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), 6, 6)
            # Nummer hochkant, von unten nach oben lesbar
            text = str(bar.talkgroup)
            size = max(9, min(16, int(rect.width() * 0.45)))
            font.setPixelSize(size)
            font.setBold(bar.active)
            painter.setFont(font)
            painter.setPen(QColor("#ffffff") if bar.active or bar.level > 0.2 else QUIET_TEXT)
            painter.save()
            painter.translate(rect.center().x(), rect.bottom() - 6)
            painter.rotate(-90)
            painter.drawText(QRectF(0, -rect.width() / 2, rect.height() - 12, rect.width()),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
            painter.restore()
        if not self.bars:
            painter.setPen(QUIET_TEXT)
            painter.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter),
                             "Keine TGs fürs Spektrum" if self.language == "de" else "No TGs for the spectrum")
        painter.end()
