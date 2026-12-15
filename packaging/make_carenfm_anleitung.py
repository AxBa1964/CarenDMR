"""Erzeugt docs/box/software/CarenFM-Simulator_Anleitung.pdf – Anleitung für Prüfer des FM-Funknetzes.

A4, reportlab, DejaVu-Schriften, im Stil der Box-Kurzanleitung. Bilder aus docs/bilder/carenfm/
(eigene Fotos von packaging/make_carenfm_screenshots.py, dazu Axels Bildschirmfotos).

Aufruf: python packaging/make_carenfm_anleitung.py [Zieldatei]
Das PDF liegt im Repo und kommt beim Bau des Simulator-ZIP (build_box_sim.ps1) mit hinein.
"""
from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
BILDER = ROOT / "docs" / "bilder" / "carenfm"
sys.path.insert(0, str(ROOT))
from carendmr.version import __version__  # noqa: E402

F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("S", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("SB", F + "DejaVuSans-Bold.ttf"))
registerFontFamily("S", normal="S", bold="SB", italic="S", boldItalic="SB")

BLUE = colors.HexColor("#1f4e79")
TEAL = colors.HexColor("#0f7b6c")
LIGHT = colors.HexColor("#eef3f8")
LINE = colors.HexColor("#c8d3df")

H1 = ParagraphStyle("h1", fontName="SB", fontSize=22, leading=26, textColor=BLUE, spaceAfter=3)
LEAD = ParagraphStyle("lead", fontName="S", fontSize=11.5, leading=15, textColor=colors.HexColor("#333333"),
                      spaceAfter=4)
SUB = ParagraphStyle("sub", fontName="S", fontSize=8.5, textColor=colors.grey, spaceAfter=8)
H2 = ParagraphStyle("h2", fontName="SB", fontSize=13, leading=16, spaceBefore=7, spaceAfter=3, textColor=BLUE)
B = ParagraphStyle("b", fontName="S", fontSize=9.4, leading=12.6, spaceAfter=3)
BL = ParagraphStyle("bl", parent=B, leftIndent=12, bulletIndent=2, spaceAfter=1.5)
C = ParagraphStyle("c", parent=B, fontSize=9.2, leading=12, spaceAfter=0)
CAP = ParagraphStyle("cap", fontName="S", fontSize=8, leading=10, textColor=colors.grey, spaceBefore=2,
                     spaceAfter=6)
CODE = ParagraphStyle("code", fontName="S", fontSize=9, leading=12, textColor=TEAL)

WIDTH = A4[0] - 36 * mm


def table(rows, widths, header=None):
    data = []
    if header:
        data.append([Paragraph(f"<b>{h}</b>", C) for h in header])
    data += [[Paragraph(str(cell), C) for cell in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, LIGHT]),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe6f1"))]
    t.setStyle(TableStyle(style))
    return t


def box(paragraphs, color=LIGHT, border=BLUE):
    t = Table([[paragraphs]], colWidths=[WIDTH])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("LINEBEFORE", (0, 0), (0, -1), 3, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def picture(name: str, width: float, caption: str = ""):
    path = BILDER / name
    if not path.is_file():
        return [Paragraph(f"[Bild fehlt: {name}]", CAP)]
    from PIL import Image as PilImage

    w, h = PilImage.open(path).size
    img = Image(str(path), width=width, height=width * h / w)
    img.hAlign = "LEFT"
    parts = [img]
    if caption:
        parts.append(Paragraph(caption, CAP))
    return parts


def step(number: int, title: str):
    t = Table([[Paragraph(f"<font color='white'><b>{number}</b></font>",
                          ParagraphStyle("n", fontName="SB", fontSize=13, alignment=1, leading=16)),
                Paragraph(title, ParagraphStyle("st", parent=H2, spaceBefore=0, spaceAfter=0))]],
              colWidths=[9 * mm, WIDTH - 9 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), TEAL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (1, 0), (1, 0), 8), ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return [Spacer(1, 6), t, Spacer(1, 5)]


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("S", 7.5)
    canvas.setFillColor(colors.grey)
    canvas.drawString(18 * mm, 10 * mm, f"CarenFM – Simulator für das FM-Funknetz · Version {__version__} · DK7EE")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Seite {doc.page}")
    canvas.restoreState()


def build(target: Path) -> None:
    s = []
    # ------------------------------------------------------------ Seite 1
    s.append(Paragraph("CarenFM", H1))
    s.append(Paragraph("Das FM-Funknetz für blinde Funkamateure – mit zwölf Tasten und Sprachansagen", LEAD))
    s.append(Paragraph(f"Simulator zur Prüfung durch das FM-Funknetz · Version {__version__} · "
                       "Axel Baruschke, DK7EE", SUB))

    intro = [
        Paragraph("<b>Worum es geht</b>", B),
        Paragraph("Caren ist blinde Funkamateurin. Für sie gibt es die <b>CarenDMR-Box</b>: ein kleines Gerät "
                  "mit zwölf Tasten mit Braille- und Tastzeichen, Lautsprecher und Mikrofon. Die Box sagt jede "
                  "Einstellung an und kommt ganz ohne Bildschirm aus. Neben DMR soll sie auch das "
                  "<b>FM-Funknetz</b> erreichen. Dafür gibt es <b>CarenFM</b>, einen Zugang über das "
                  "SvxReflector-Protokoll, wie ihn SvxLink spricht.", B),
        Paragraph("Die Box ist ein <b>Prototyp</b> und existiert bisher nur einmal. Damit Sie CarenFM trotzdem "
                  "selbst ausprobieren können, gibt es diesen <b>Simulator</b>: Er startet am Windows-PC genau "
                  "die Software der Box. Ersetzt sind nur die Tasten (Bildschirm und PC-Tastatur) und der Ton "
                  "(Lautsprecher und Mikrofon des PCs).", B),
    ]
    photo = picture("box_foto.jpg", 62 * mm, "Die CarenDMR-Box (Prototyp)")
    head = Table([[intro, photo]], colWidths=[WIDTH - 66 * mm, 66 * mm])
    head.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (0, 0), LIGHT), ("LINEBEFORE", (0, 0), (0, 0), 3, BLUE),
        ("LEFTPADDING", (0, 0), (0, 0), 9), ("RIGHTPADDING", (0, 0), (0, 0), 9),
        ("TOPPADDING", (0, 0), (0, 0), 6), ("LEFTPADDING", (1, 0), (1, 0), 4),
        ("RIGHTPADDING", (1, 0), (1, 0), 0), ("TOPPADDING", (1, 0), (1, 0), 0),
    ]))
    s.append(head)

    s.append(Paragraph("Was CarenFM im FM-Funknetz einhält", H2))
    s.append(table([
        ("Senden", "nur solange PTT gedrückt ist; kein VOX, kein Selbstauftasten"),
        ("Sendezeit", "höchstens 120 Sekunden je Durchgang, danach endet die Sendung sauber"),
        ("Pegel", "einstellbar; Vorgabe 6 dB unter der Mikrofon-Verstärkung"),
        ("Kennung", f"Software <b>CarenFM</b> mit Versionsnummer, Knotenart <b>hotspot</b>, Protokoll 2.0"),
        ("Mithören", "höchstens 30 Talkgroups (mehr lehnt das Programm ab)"),
        ("Tests", "Start-Talkgroup 20 (Testarea)"),
        ("Schnittstellen", "nur das SvxReflector-Protokoll, keine weiteren Zugriffe auf das Netz"),
    ], (32 * mm, WIDTH - 32 * mm)))
    s.append(Spacer(1, 6))
    s.append(box([Paragraph(
        "<b>Diese Version empfängt im FM-Funknetz nur.</b> Gegen fm-funknetz.de bleibt PTT gesperrt, und die Box "
        "sagt den Grund an. Gesendet wird ausschließlich zu einem Reflektor im eigenen Heimnetz. Das Senden ins "
        "FM-Funknetz schalten wir erst nach der Freigabe durch den Netzbetreiber ein.", B)],
        color=colors.HexColor("#fff6e0"), border=colors.HexColor("#d99a00")))

    s.append(Paragraph("Vorab geprüft am eigenen Testreflektor", H2))
    s.append(Paragraph("Vor der Anfrage haben wir CarenFM gegen einen eigenen SvxReflector (Paket svxreflector "
                       "24.02, Protokoll 2.0) im Heimnetz getestet, mit einem Echo auf TG 9990. Ein Dashboard "
                       "misst dort jede ankommende Sendung (Opus dekodiert).", B))
    s.append(table([
        ("7,2 s", "370", "0", "−8,5 dBFS", "−22,5 dBFS", "sauber (FlushSamples)"),
        ("3,2 s", "170", "0", "−8,4 dBFS", "−23,7 dBFS", "sauber (FlushSamples)"),
    ], (18 * mm, 17 * mm, 21 * mm, 26 * mm, 26 * mm, WIDTH - 108 * mm),
        header=("Dauer", "Pakete", "verloren", "Spitze", "Mittel", "Ende")))
    s.append(Paragraph("50 Opus-Pakete pro Sekunde, kein Paketverlust, keine Übersteuerung, jedes Ende mit „Talker stop“ im "
                       "Reflektor-Log. Den Zielpegel für das FM-Funknetz nennen Sie uns bitte, wir stellen die "
                       "Vorgabe dann ein.", B))
    s += picture("dashboard_durchgaenge.png", WIDTH,
                 "Dashboard des Testreflektors: Sendungen von CarenFM und Echo auf TG 9990, Pegel je Durchgang")

    # ------------------------------------------------------------ Seite 2
    s.append(PageBreak())
    s.append(Paragraph("In drei Schritten ausprobieren", H1))
    s.append(Paragraph("Windows 10 oder 11, Lautsprecher und Mikrofon. Keine Installation, kein Python.", SUB))

    s += step(1, "Auspacken und starten")
    s.append(Paragraph("• ZIP in einen beliebigen Ordner entpacken, z. B. <font name='S' color='#0f7b6c'>C:\\CarenFM</font>.",
                       BL))
    s.append(Paragraph("• Im Ordner <b>CarenDMR-Box-Simulator</b> die Datei <b>„CarenFM-Simulator starten.bat“</b> "
                       "doppelklicken.", BL))
    s.append(Paragraph("• Das Programm ist nicht signiert. Meldet Windows „Der Computer wurde durch Windows "
                       "geschützt“, auf <b>„Weitere Informationen“</b> und <b>„Trotzdem ausführen“</b> klicken. "
                       "Fragt die Firewall nach, genügt „Private Netzwerke“.", BL))
    s.append(Paragraph("• Alle Daten bleiben im Unterordner <b>daten</b> neben dem Programm. Zum Entfernen löscht "
                       "man einfach den Ordner.", BL))

    s += step(2, "Zugang zum FM-Funknetz eintragen")
    s.append(Paragraph("Beim ersten Start fehlt der Zugang; die Box sagt das an und wartet. Die Einstellungen "
                       "macht man wie bei der echten Box im Browser:", B))
    s.append(Paragraph("• <b>http://localhost:8080</b> öffnen und beim ersten Aufruf ein Verwaltungskennwort "
                       "festlegen (gilt nur für diesen Simulator).", BL))
    s.append(Paragraph("• <b>„FM-Funknetz“</b> wählen, Rufzeichen und Key eintragen. Server, Port und "
                       "Start-Talkgroup 20 sind vorbelegt.", BL))
    s.append(Paragraph("• <b>„Verbindung testen“</b>, dann <b>„Speichern“</b>. Im Simulator zweimal kurz "
                       "<b>X</b> drücken: „Netz FM-Funknetz, Talkgroup 20. Nur Empfang.“", BL))
    left = picture("web_erststart.png", WIDTH * 0.47, "Erster Aufruf: Verwaltungskennwort festlegen")
    right = picture("web_fm_funknetz.png", WIDTH * 0.47, "Seite „FM-Funknetz“: Rufzeichen und Key")
    pics = Table([[left, right]], colWidths=[WIDTH * 0.5, WIDTH * 0.5])
    pics.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    s.append(Spacer(1, 4))
    s.append(pics)

    # ------------------------------------------------------------ Seite 3
    s.append(PageBreak())
    s += step(3, "Bedienen wie Caren")
    s += picture("simulator_fenster_windows.png", WIDTH * 0.85,
                 "Simulator: links die zwölf Box-Tasten, rechts die Statusanzeige und jede Ansage als Text")
    s.append(KeepTogether([table([
        ("Platz 1 – 4", "1 – 4", "Talkgroup auf dem Platz wählen (1 = TG 20 Test)"),
        ("◀ ▶", "← →", "kurz: Talkgroups blättern · doppelt: angesagte wählen"),
        ("+ −", "+ − oder ↑ ↓", "Lautstärke"),
        ("Info", "I", "Wo bin ich: Netz, Talkgroup, Lautstärke"),
        ("PTT", "Leertaste halten", "Senden, nur solange gedrückt (hier gegen fm-funknetz.de gesperrt)"),
        ("Großer Kreis", "K oder Enter", "kurz: Empfang stumm · lang (3 s): Box aus"),
        ("X doppelt", "X X", "Netz wechseln DMR ↔ FM (im Simulator gibt es nur FM)"),
    ], (30 * mm, 32 * mm, WIDTH - 62 * mm), header=("Box-Taste", "PC-Taste", "Wirkung"))]))
    s.append(Spacer(1, 3))
    s.append(Paragraph("Kurz, lang und doppelt ergeben sich wie an der Box aus der echten Drückzeit. "
                       "Caren hört jede Ansage; im Simulator steht sie zusätzlich als Text im Protokoll.", B))

    s.append(Paragraph("Offener Quellcode", H2))
    s.append(Paragraph("CarenDMR und CarenFM stehen unter der GPLv3: "
                       "<font color='#1f4e79'><b>github.com/AxBa1964/CarenDMR</b></font>. "
                       "Das Protokoll ist aus den Quellen von SvxLink abgeleitet, ohne fremden Client-Code.", B))
    s.append(table([
        ("carendmr/svxreflector/", "Anmeldung, Talkgroups, Opus-Ton, Senden mit PTT-Regeln (transmit.py)"),
        ("carendmr/box/fm_operation.py", "FM-Betrieb der Box"),
        ("carendmr/box/simulator/", "dieser Simulator; Hardware-Schicht in carendmr/box/hardware.py"),
    ], (58 * mm, WIDTH - 58 * mm)))

    s.append(Spacer(1, 8))
    s.append(box([
        Paragraph("<b>Unsere Bitte</b>", B),
        Paragraph("Wir möchten Caren das FM-Funknetz mit CarenFM öffnen. Wenn der Simulator Ihre Vorgaben erfüllt, "
                  "freuen wir uns über die Freigabe der Software-Kennung <b>CarenFM</b> und einen Zugang. Hinweise "
                  "und Wünsche setzen wir gern um.", B),
        Paragraph("73 de Axel Baruschke, DK7EE · dk7ee.de", B),
    ], color=colors.HexColor("#e8f5f2"), border=TEAL))

    doc = SimpleDocTemplate(str(target), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=15 * mm, bottomMargin=17 * mm,
                            title="CarenFM – Simulator für das FM-Funknetz", author="Axel Baruschke, DK7EE")
    doc.build(s, onFirstPage=footer, onLaterPages=footer)


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "box" / "software" / "CarenFM-Simulator_Anleitung.pdf"
    build(target)
    print(f"PDF: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
