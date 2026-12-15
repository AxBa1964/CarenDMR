"""Erzeugt docs/box/CarenDMR-Box_Kurzanleitung.pdf – Kurzanleitung der Box-Tasten (3 Seiten A4).

Seite 1: Tastenbild (Draufsicht, gezeichnet nach der echten Box) und alle Einzeltasten.
Seite 2: Kombinationen und Sondermodi (Nummerneingabe, Fernwartung, WLAN, Sprachbefehle).
Seite 3: Einrichtung, WLAN und Web-Verwaltung.

reportlab, DejaVu-Schriften, im Stil der CarenFM-Anleitung. Zeiten, Ziffern und Grenzwerte kommen
direkt aus dem Code (``carendmr/box/keypad/controller.py`` u. a.), damit die Anleitung nicht veraltet.
``COVERED`` listet, welche Taste/Geste die Anleitung erklärt – der Test vergleicht das mit der
Tastenbelegung im Code (``tests/test_box_kurzanleitung_021374.py``).

Aufruf: python packaging/make_box_kurzanleitung.py [Zieldatei]
Bei Tastenänderungen zusammen mit dem Handbuch (docs/box/CARENDMR_BOX_HANDBUCH.md) pflegen.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from carendmr.box.keypad.controller import (  # noqa: E402
    DELETE_HOLD_SECONDS,
    DIGIT_KEYS,
    FAV,
    FAV1_POWER,
    FAV4_POWER,
    INFO,
    INFO_POWER,
    LOUDER,
    MAINTENANCE_HOLD_SECONDS,
    MAX_TG_DIGITS,
    NEXT,
    POWER,
    POWER_LONG_SECONDS,
    PREV,
    PTT,
    QUIETER,
    REBOOT_HOLD_SECONDS,
    VOICE,
    VOLUME_BOTH,
    X,
    X_INFO,
)
from carendmr.box.keypad.gestures import DEFAULT_DOUBLE_WINDOW, DEFAULT_LONG_SECONDS, Gesture  # noqa: E402
from carendmr.box.remote_maintenance import IDLE_TIMEOUT_SECONDS, WAIT_TIMEOUT_SECONDS  # noqa: E402
from carendmr.box.wifi import HOTSPOT_ADDRESS, HOTSPOT_PASSWORD, HOTSPOT_SSID  # noqa: E402
from carendmr.version import __version__  # noqa: E402

TOTAL_PAGES = 3


def _num(value: float) -> str:
    """0.7 → „0,7“, 3.0 → „3“."""
    text = f"{value:g}"
    return text.replace(".", ",")


# Welche (Taste, Geste) die Anleitung erklärt. Muss zur Tastenbelegung im Code passen.
COVERED: set[tuple[str, Gesture]] = {
    (PTT, Gesture.HOLD_START), (PTT, Gesture.HOLD_END),
    (PREV, Gesture.SHORT), (NEXT, Gesture.SHORT), (PREV, Gesture.DOUBLE), (NEXT, Gesture.DOUBLE),
    (LOUDER, Gesture.SHORT), (QUIETER, Gesture.SHORT),
    (INFO, Gesture.SHORT), (INFO, Gesture.LONG), (INFO, Gesture.DOUBLE), (INFO, Gesture.TRIPLE),
    (X, Gesture.SHORT), (X, Gesture.DOUBLE), (X, Gesture.LONG),
    (POWER, Gesture.SHORT), (POWER, Gesture.LONG), (POWER, Gesture.TRIPLE),
    (VOLUME_BOTH, Gesture.COMBO), (INFO_POWER, Gesture.COMBO),
    (FAV1_POWER, Gesture.COMBO), (FAV1_POWER, Gesture.LONG),
    (FAV4_POWER, Gesture.COMBO), (FAV4_POWER, Gesture.LONG),
    (X_INFO, Gesture.COMBO), (X_INFO, Gesture.LONG),
    (VOICE, Gesture.COMBO), (VOICE, Gesture.COMBO_END),
} | {(name, Gesture.SHORT) for name in FAV} | {(name, Gesture.LONG) for name in FAV}

# Anzeigenamen der Tasten (für Zifferntabelle und Test).
KEY_LABELS: dict[str, str] = {
    FAV[0]: "1", FAV[1]: "2", FAV[2]: "3", FAV[3]: "4",
    PREV: "◀", NEXT: "▶", QUIETER: "−", LOUDER: "+",
    INFO: "• Info", X: "X", POWER: "◯ Kreis", PTT: "PTT",
}

# Einzeltasten: Taste, kurz, lang/halten, doppelt / 3 × kurz
SINGLE_KEYS: list[tuple[str, str, str, str]] = [
    ("PTT (langer Balken)", "–", "<b>halten = senden</b>, loslassen = Empfang", "–"),
    ("1 · 2 · 3 · 4 (Braille)", "Favoriten-Platz wählen", "angesagten Favoriten auf diesen Platz speichern", "–"),
    ("◀ · ▶ (Dreiecke)", "in den Favoriten blättern (wählt noch nicht)", "–", "doppelt: angesagten Favoriten wählen"),
    ("− · + (Strich, Kreuz)", "leiser · lauter (Stufe 1 – 10)", "–", "–"),
    ("• Info (Punkt)", "Wo bin ich? Netz, Talkgroup, Lautstärke",
     "voller Status: Rufzeichen, Version, WLAN, IP, Web-Adresse",
     "doppelt: letzte Ansage wiederholen<br/>3 × kurz: Tastenhilfe"),
    ("X (Kreuz)", "Wer war das? (spricht gerade / zuletzt gehört)",
     "<b>halten:</b> Talkgroup-Nummer eingeben (Seite 2)", "doppelt: Netz wechseln DMR ↔ YSF"),
    ("◯ großer Kreis", "Empfang stumm / wieder an",
     f"{_num(POWER_LONG_SECONDS)} s: <b>Herunterfahren</b>", "3 × kurz: Web-Adresse und IP ansagen"),
]

# Kombinationen: Griff, Wirkung, Sicherheitsgriff?
COMBOS: list[tuple[str, str, bool]] = [
    ("+ und − zusammen", "AGC (automatische Lautstärke) ein / aus", False),
    ("Info + Kreis zusammen", "WLAN-Einrichtung (Hotspot) öffnen · noch einmal = abbrechen", False),
    ("◀ + ▶ zusammen halten", "Sprachbefehl sprechen · loslassen = ausführen (sendet nie)", False),
    ("Platz 1 + Kreis halten", f"<b>Neustart</b> – nach der Ansage noch {_num(REBOOT_HOLD_SECONDS)} s halten", True),
    ("Platz 4 + Kreis halten", f"<b>Fernwartung</b> starten / beenden – nach der Ansage noch "
                               f"{_num(MAINTENANCE_HOLD_SECONDS)} s halten", True),
    ("X + Info halten", f"angesagten <b>Favoriten löschen</b> – nach der Ansage noch "
                        f"{_num(DELETE_HOLD_SECONDS)} s halten", True),
]

VOICE_COMMANDS = ("„Talk Group zwei sechs zwei“ (Ziffern einzeln, „zwei“ statt „zwo“) · „Papagei“ · "
                  "Favoritenname, z. B. „Deutschland“ · „Platz eins“ … „Platz vier“ · „Lautstärke sieben“ · "
                  "„Lauter“ / „Leiser“ · „Wo bin ich“ · „Status“ · „Wer war das“ · „Wiederholen“ · "
                  "„Stumm“ / „Empfang an“ · „Automatik an / aus“ · „Funknetz wechseln“ · „Prüfe Update“ · "
                  "„Hilfe“ · „Abbrechen“")

# Tastenplatte (Draufsicht, vorne = unten), gemessen am Foto der Box. Raster in Tastenbreiten.
# (Name, Spalte, Zeile, Breite, Funktion unter der Taste)
PLATE: list[tuple[str, float, float, float, str]] = [
    (FAV[0], 0.0, 0.0, 1.0, "Platz 1"), (FAV[1], 1.1, 0.0, 1.0, "Platz 2"),
    (FAV[2], 2.6, 0.0, 1.0, "Platz 3"), (FAV[3], 3.7, 0.0, 1.0, "Platz 4"),
    (POWER, 5.2, 0.0, 1.0, "Stumm · Aus"),
    (PREV, 0.0, 1.15, 1.0, "zurück"), (NEXT, 1.1, 1.15, 1.0, "vor"),
    (QUIETER, 2.6, 1.15, 1.0, "leiser"), (LOUDER, 3.7, 1.15, 1.0, "lauter"),
    (INFO, 0.0, 2.3, 1.0, "Info"), (X, 2.6, 2.3, 1.0, "Wer · Netz"),
    (PTT, 0.0, 3.4, 2.1, "Senden (PTT)"),
]


def build(target: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        Flowable,
        Image,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    font_dir = "/usr/share/fonts/truetype/dejavu/"
    pdfmetrics.registerFont(TTFont("S", font_dir + "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("SB", font_dir + "DejaVuSans-Bold.ttf"))
    registerFontFamily("S", normal="S", bold="SB", italic="S", boldItalic="SB")

    blue = colors.HexColor("#1f4e79")
    teal = colors.HexColor("#0f7b6c")
    amber = colors.HexColor("#b45309")
    light = colors.HexColor("#eef3f8")
    line = colors.HexColor("#c8d3df")
    width = A4[0] - 30 * mm

    h1 = ParagraphStyle("h1", fontName="SB", fontSize=21, leading=25, textColor=blue, spaceAfter=1)
    lead = ParagraphStyle("lead", fontName="S", fontSize=10.5, leading=14, textColor=colors.HexColor("#333333"))
    sub = ParagraphStyle("sub", fontName="S", fontSize=8, textColor=colors.grey, spaceAfter=6)
    h2 = ParagraphStyle("h2", fontName="SB", fontSize=12.5, leading=15, spaceBefore=8, spaceAfter=4, textColor=blue)
    body = ParagraphStyle("b", fontName="S", fontSize=9.2, leading=12.2, spaceAfter=2)
    bullet = ParagraphStyle("bl", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=1.5)
    cell = ParagraphStyle("c", parent=body, fontSize=8.9, leading=11.4, spaceAfter=0)
    cap = ParagraphStyle("cap", fontName="S", fontSize=7.5, leading=9.5, textColor=colors.grey, spaceBefore=2)

    def table(rows, widths, header=None, highlight=()):
        data = []
        if header:
            data.append([Paragraph(f"<b>{h}</b>", cell) for h in header])
        data += [[Paragraph(str(c), cell) for c in row] for row in rows]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, -1), 0.25, line),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, light]),
        ]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe6f1")))
        offset = 1 if header else 0
        for index in highlight:
            style += [("BACKGROUND", (0, index + offset), (-1, index + offset), colors.HexColor("#fdf3e3")),
                      ("LINEBEFORE", (0, index + offset), (0, index + offset), 3, amber)]
        t.setStyle(TableStyle(style))
        return t

    def note(paragraphs, color=light, border=blue, w=width):
        t = Table([[paragraphs]], colWidths=[w])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), color),
            ("LINEBEFORE", (0, 0), (0, -1), 3, border),
            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        return t

    class KeyPlate(Flowable):
        """Draufsicht der Tastenplatte mit den fühlbaren Zeichen und der Hauptfunktion."""

        unit = 14.6 * mm
        pad = 5 * mm

        def __init__(self):
            super().__init__()
            self.width = 6.2 * self.unit + 2 * self.pad
            self.height = 4.55 * self.unit + 2 * self.pad

        def wrap(self, *_):
            return self.width, self.height

        def draw(self):
            c = self.canv
            u, p = self.unit, self.pad
            c.setFillColor(colors.HexColor("#2b2f36"))
            c.setStrokeColor(colors.HexColor("#111111"))
            c.roundRect(0, 0, self.width, self.height, 4 * mm, stroke=1, fill=1)
            key = 0.82 * u
            for name, col, row, span, label in PLATE:
                x = p + col * u
                w = key + (span - 1) * u
                top = self.height - p - row * u
                y = top - key * (0.72 if name == PTT else 1)
                h = top - y
                c.setFillColor(colors.HexColor("#0f1115"))
                c.setStrokeColor(colors.HexColor("#555b66"))
                c.setLineWidth(0.8)
                c.roundRect(x, y, w, h, 1.6 * mm, stroke=1, fill=1)
                self._symbol(name, x + w / 2, y + h / 2, h)
                c.setFillColor(colors.HexColor("#d7dde6"))
                c.setFont("S", 6.6)
                c.drawCentredString(x + w / 2, y - 2.9 * mm, label)
            c.setFillColor(colors.HexColor("#9aa3b0"))
            c.setFont("S", 6.3)
            c.drawRightString(self.width - p, p - 1.2 * mm, "vorne")

        def _symbol(self, name, cx, cy, h):
            c = self.canv
            c.setFillColor(colors.white)
            c.setStrokeColor(colors.white)
            s = h * 0.22
            if name in FAV:
                digit = FAV.index(name) + 1
                c.setFont("SB", 7)
                c.drawCentredString(cx, cy - h * 0.36, str(digit))
                # Braille: Zahlzeichen (3-4-5-6) + a/b/c/d
                letters = {1: (1,), 2: (1, 2), 3: (1, 4), 4: (1, 4, 5)}[digit]
                self._braille(cx - h * 0.2, cy + h * 0.1, (3, 4, 5, 6), h)
                self._braille(cx + h * 0.08, cy + h * 0.1, letters, h)
            elif name in (PREV, NEXT):
                d = -1 if name == PREV else 1
                path = c.beginPath()
                path.moveTo(cx + d * s, cy)
                path.lineTo(cx - d * s, cy + s)
                path.lineTo(cx - d * s, cy - s)
                path.close()
                c.drawPath(path, stroke=0, fill=1)
            elif name == INFO:
                c.circle(cx, cy, s * 0.45, stroke=0, fill=1)
            elif name in (QUIETER, LOUDER):
                c.setLineWidth(h * 0.08)
                c.line(cx - s, cy, cx + s, cy)
                if name == LOUDER:
                    c.line(cx, cy - s, cx, cy + s)
            elif name == X:
                c.setLineWidth(h * 0.08)
                c.line(cx - s, cy - s, cx + s, cy + s)
                c.line(cx - s, cy + s, cx + s, cy - s)
            elif name == POWER:
                c.setLineWidth(0.8)
                for r in (0.34, 0.24, 0.14):
                    c.circle(cx, cy, h * r, stroke=1, fill=0)
            elif name == PTT:
                c.setLineWidth(h * 0.1)
                c.setLineCap(1)
                c.line(cx - h * 0.95, cy, cx + h * 0.95, cy)

        def _braille(self, left, top, dots, h):
            c = self.canv
            step = h * 0.11
            for dot in dots:
                column = 0 if dot <= 3 else 1
                row = (dot - 1) % 3
                c.circle(left + column * step, top - row * step, h * 0.032, stroke=0, fill=1)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("S", 7.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 9 * mm, f"CarenDMR-Box – Kurzanleitung · Version {__version__} · DK7EE")
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Seite {doc.page} von {TOTAL_PAGES}")
        canvas.restoreState()

    s = []
    # ------------------------------------------------------------ Seite 1: Tasten
    s.append(Paragraph("CarenDMR-Box", h1))
    s.append(Paragraph("Kurzanleitung: zwölf Tasten, alles wird angesagt", lead))
    s.append(Paragraph(f"Stand Version {__version__} · ausführlich im Handbuch (docs/box/CARENDMR_BOX_HANDBUCH.md)", sub))

    plate = KeyPlate()
    kinds = [
        Paragraph("<b>So drückt man</b>", body),
        Paragraph(f"<b>kurz</b> = antippen", bullet, bulletText="•"),
        Paragraph(f"<b>lang</b> = mindestens {_num(DEFAULT_LONG_SECONDS)} s halten "
                  f"(großer Kreis: {_num(POWER_LONG_SECONDS)} s)", bullet, bulletText="•"),
        Paragraph(f"<b>doppelt</b> = zweimal schnell (innerhalb {_num(DEFAULT_DOUBLE_WINDOW)} s)",
                  bullet, bulletText="•"),
        Paragraph("<b>3 × kurz</b> = dreimal schnell", bullet, bulletText="•"),
        Paragraph("<b>zusammen</b> = beide Tasten gleichzeitig drücken", bullet, bulletText="•"),
        Spacer(1, 4),
        Paragraph("Jeder Tastendruck unterbricht eine Ansage. <b>PTT wirkt immer sofort.</b> "
                  "Nach dem Stummschalten mit dem Kreis hebt jede andere Taste die Stummschaltung wieder auf.",
                  body),
        Spacer(1, 4),
        Paragraph("<b>Zum Ertasten:</b> 1 – 4 tragen Braille-Ziffern, ◀ ▶ sind Dreiecke, Info ist ein Punkt, "
                  "der große Kreis liegt oben rechts allein, PTT ist der lange Balken vorne.", body),
    ]
    right_w = width - plate.width - 6 * mm
    head = Table([[plate, kinds]], colWidths=[plate.width + 6 * mm, right_w])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    s.append(head)
    s.append(Paragraph("Tastenbild: Draufsicht der Tastenplatte, vorne = unten (schematisch nach dem Prototyp).",
                       cap))

    s.append(Paragraph("Die Tasten einzeln", h2))
    s.append(table(SINGLE_KEYS, [36 * mm, 44 * mm, 52 * mm, width - 132 * mm],
                   header=["Taste", "kurz", "lang / halten", "doppelt / 3 × kurz"]))
    s.append(Spacer(1, 7))
    s.append(note([
        Paragraph("<b>Zwei Netze: DMR und YSF.</b> X doppelt wechselt zwischen DMR (BrandMeister) und YSF "
                  "(Reflektor 26200). In YSF wählen die Plätze 1 – 4 Räume, z. B. Platz 1 = Raum 63 Deutschland, "
                  "Platz 2 = Raum 99 Echo (eigene Stimme kommt zurück). Die Nummerneingabe mit X gibt es nur "
                  "in DMR. Was X doppelt wechselt, stellt der Betreuer in der Web-Verwaltung ein "
                  "(Seite Bedienung, Abschnitt Funknetze).", body),
    ]))

    s.append(PageBreak())
    # ------------------------------------------------------------ Seite 2: Kombinationen und Sondermodi
    s.append(Paragraph("Kombinationen und Sondermodi", h1))
    s.append(Paragraph("Mehrere Tasten zusammen – die farbig markierten Griffe brauchen eine Bestätigung", sub))
    s.append(table([(a, b) for a, b, _ in COMBOS], [50 * mm, width - 50 * mm],
                   header=["Griff", "Wirkung"],
                   highlight=[i for i, (_, _, safe) in enumerate(COMBOS) if safe]))
    s.append(Spacer(1, 3))
    s.append(Paragraph("<b>Sicherheitsgriffe:</b> Beim Drücken sagt die Box, was passieren würde. Erst wenn man "
                       "danach beide Tasten weiter hält, wird es ausgeführt. Vorher loslassen = nichts passiert.",
                       body))

    s.append(Paragraph("Talkgroup-Nummer eingeben (nur DMR)", h2))
    order = [FAV[0], FAV[1], FAV[2], FAV[3], POWER, PREV, NEXT, QUIETER, LOUDER, INFO]
    digits = Table([[KEY_LABELS[k] for k in order] + ["PTT"], [DIGIT_KEYS[k] for k in order] + ["löschen"]],
                   colWidths=[15.2 * mm] * 10 + [width - 152 * mm])
    digits.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "S", 8.5), ("FONT", (0, 1), (-1, 1), "SB", 12),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9fb3c8")),
        ("BACKGROUND", (0, 0), (-1, 0), light),
        ("TEXTCOLOR", (0, 1), (-1, 1), blue),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    s.append(Paragraph("<b>X halten</b> – die Box sagt „Talkgroup eingeben“. Mit der anderen Hand die Ziffern tippen "
                       "(jede wird angesagt), dann <b>X loslassen = verbinden</b>.", body))
    s.append(Spacer(1, 2))
    s.append(digits)
    s.append(Spacer(1, 3))
    s.append(Paragraph(f"Beispiel TG 262: X halten → 2 → ◀ → 2 → X loslassen. Höchstens {MAX_TG_DIGITS} Ziffern. "
                       "Neue Talkgroups landen hinten in den Favoriten.", body))

    maint = [
        Paragraph("<b>Fernwartung</b> – der Betreuer hilft aus der Ferne", body),
        Paragraph("<b>Platz 4 + Kreis</b> halten, nach der Ansage weiter halten. Die Box sagt "
                  "„Fernwartung bereit“. Der Funk ist so lange aus.", bullet, bulletText="1."),
        Paragraph("Der Betreuer verbindet sich über Tailscale und öffnet die Web-Verwaltung (Seite Diagnose).",
                  bullet, bulletText="2."),
        Paragraph("Beenden mit demselben Griff. Von selbst endet sie, wenn sich "
                  f"{int(WAIT_TIMEOUT_SECONDS // 60)} Min. niemand verbindet oder die Verbindung "
                  f"{int(IDLE_TIMEOUT_SECONDS // 60)} Min. ruht. Danach verbindet die Box den Funk wieder.",
                  bullet, bulletText="3."),
    ]
    wifi = [
        Paragraph("<b>WLAN-Einrichtung (Hotspot)</b>", body),
        Paragraph("<b>Info + Kreis</b> zusammen – oder von selbst, wenn die Box nach dem Einschalten ca. 45 s "
                  "kein bekanntes WLAN findet.", bullet, bulletText="1."),
        Paragraph(f"Handy ins WLAN <b>{HOTSPOT_SSID}</b>, Passwort <b>{HOTSPOT_PASSWORD}</b>, Browser "
                  f"<b>http://{HOTSPOT_ADDRESS}:8080</b>, WLAN auswählen, Kennwort eingeben.",
                  bullet, bulletText="2."),
        Paragraph("Abbrechen: Info + Kreis noch einmal. Während des Hotspots ist der Funk unterbrochen.",
                  bullet, bulletText="3."),
    ]
    half = (width - 5 * mm) / 2
    pair = Table([[note(maint, w=half, border=amber, color=colors.HexColor("#fdf3e3")),
                   note(wifi, w=half, border=teal, color=colors.HexColor("#e7f4f2"))]],
                 colWidths=[half + 5 * mm, half])
    pair.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    s.append(Paragraph("Fernwartung und WLAN", h2))
    s.append(pair)

    s.append(Paragraph("Sprachbefehle", h2))
    s.append(Paragraph("<b>◀ + ▶ zusammen halten</b>, sprechen, loslassen. Die Box sendet dabei nie.", body))
    s.append(Paragraph(VOICE_COMMANDS + ".", body))
    s.append(Paragraph("Nicht per Sprache (mit Absicht): Senden, Herunterfahren, Neustart, Favorit löschen, "
                       "WLAN-Einrichtung, Fernwartung.", body))

    s.append(Paragraph("Ein- und Ausschalten", h2))
    for text in [
        "Einschalten: Netzteil einstecken. Nach ca. 1 Minute sagt die Box „Box bereit. Tasten sind aktiv.“",
        f"Ausschalten: <b>großen Kreis {_num(POWER_LONG_SECONDS)} s halten</b>, erst nach dem Abschalt-Ton den "
        "Stecker ziehen. Der Kreis schaltet die Box nicht wieder ein: dafür Netzteil ziehen und neu stecken.",
        "Nie den Strom ohne Herunterfahren ziehen, sonst kann die SD-Karte Schaden nehmen.",
    ]:
        s.append(Paragraph(text, bullet, bulletText="•"))

    s.append(PageBreak())
    # ------------------------------------------------------------ Seite 3: Einrichtung
    s.append(Paragraph("Einrichtung und Web-Verwaltung", h1))
    s.append(Paragraph("Für Betreuer: einmalig WLAN, DMR-Station (BrandMeister-Zugang) und Sprach-Codec", sub))

    s.append(Paragraph("Web-Verwaltung öffnen", h2))
    for i, text in enumerate([
        "Im selben WLAN: <b>http://carendmr-box.local:8080</b>. Klappt der Name nicht (manche Android-Geräte), "
        "die IP-Adresse nehmen: <b>großen Kreis 3 × kurz</b> sagt sie an.",
        "Beim ersten Aufruf ein <b>Verwaltungskennwort</b> festlegen (mindestens 6 Zeichen).",
        "Die Seite <b>Einrichtung</b> führt Schritt für Schritt durch alles Weitere.",
    ], 1):
        s.append(Paragraph(text, bullet, bulletText=f"{i}."))

    s.append(Paragraph("Die Einrichtungsschritte", h2))
    s.append(table([
        ("1. Verwaltungskennwort", "beim ersten Aufruf erledigt"),
        ("2. DMR-Station", "Rufzeichen, DMR-ID (7-stellig), Hotspot-Passwort von BrandMeister, Locator; Server "
                           "master2.bm262.de, Port 62031. „Verbindung testen“."),
        ("3. Sprach-Codec", "„Herunterladen und einrichten“ – die Box lädt und prüft die Dateien selbst; warten "
                            "bis „bereit“."),
        ("4. Audio", "Lautsprecher und Mikrofon: Karte „sndrpigooglevoi“ (Soundkarte auf der Steckleiste); "
                     "Probeton. Gegenseite hört zu leise → „Mikrofon-Lautstärke (dB)“ anheben."),
        ("5. FM-Funknetz", "nur mit eigenem Zugang, sonst überspringen"),
        ("6. Talkgroups und Favoriten", "DMR-Plätze 1 – 4 belegen, z. B. 91 Weltweit, 9990 Papagei (automatisch "
                                        "Privatruf), 262 Deutschland, 2623 Nds./Bremen. YSF-Räume unter „Talkgroups → YSF“."),
    ], [48 * mm, width - 48 * mm]))

    s.append(Paragraph("Erster Test", h2))
    s.append(Paragraph("Talkgroup <b>9990 (Papagei)</b> wählen, PTT halten, kurzen Satz mit Rufzeichen sprechen, "
                       "loslassen – der Papagei spielt die Aufnahme zurück. In YSF geht das Gleiche mit "
                       "<b>Raum 99 (Echo)</b>.", body))

    s.append(Paragraph("WLAN ohne Hotspot: Notlösung mit SD-Karte", h2))
    s.append(Paragraph("Datei <b>carendmr-wlan.txt</b> auf das Laufwerk „bootfs“ legen, Inhalt <b>SSID=…</b> und "
                       "<b>PASSWORT=…</b> (je eine Zeile). Die Box liest sie beim Start ein und löscht sie danach.",
                       body))

    s.append(Paragraph("Tipps für unterwegs", h2))
    for text in [
        "Handy-Hotspot <b>vorher zu Hause</b> einmal über die WLAN-Einrichtung eintragen – dann verbindet "
        "die Box vor Ort von selbst.",
        "Bei Problemen zuerst <b>Info lang</b>: Die Box sagt WLAN-Name und IP. So hört man sofort, ob sie im "
        "Netz ist.",
        "Schweigt die Box nach einem Talkgroup-Wechsel: vielleicht stumm geschaltet – irgendeine Taste "
        "drücken hebt das auf. Lautstärke mit + prüfen.",
        "<b>Info 3 × kurz</b> liest alle Tasten vor – praktisch, wenn man etwas vergessen hat.",
    ]:
        s.append(Paragraph(text, bullet, bulletText="•"))

    photo = ROOT / "docs" / "bilder" / "carenfm" / "box_foto.jpg"
    if photo.is_file():
        import io

        from PIL import Image as PilImage
        from PIL import ImageOps

        # Handyfoto: Ausrichtung steht in den EXIF-Daten – vor dem Einbetten anwenden.
        upright = ImageOps.exif_transpose(PilImage.open(photo)).convert("RGB")
        data = io.BytesIO()
        upright.save(data, format="JPEG", quality=88)
        data.seek(0)
        w, h = upright.size
        img_w = 48 * mm
        img = Image(data, width=img_w, height=img_w * h / w)
        img.hAlign = "LEFT"
        s.append(Spacer(1, 6))
        s.append(KeepTogether([img, Paragraph("Die CarenDMR-Box (Prototyp)", cap)]))

    doc = SimpleDocTemplate(str(target), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=13 * mm, bottomMargin=15 * mm,
                            title="CarenDMR-Box – Kurzanleitung", author="DK7EE")
    doc.build(s, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "box" / "CarenDMR-Box_Kurzanleitung.pdf")
