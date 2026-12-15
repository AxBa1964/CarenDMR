"""Erzeugt docs/box/CarenDMR-Box_Kurzanleitung.pdf (2 Seiten A4, reportlab, DejaVu-Schriften).

Aufruf: python packaging/make_box_kurzanleitung.py [Zieldatei]
Bei Tastenänderungen zusammen mit dem Handbuch pflegen.
"""
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, PageBreak, KeepTogether
from reportlab.lib.styles import ParagraphStyle

F="/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("S",F+"DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("SB",F+"DejaVuSans-Bold.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("S",normal="S",bold="SB",italic="S",boldItalic="SB")

H1=ParagraphStyle("h1",fontName="SB",fontSize=16,leading=19,spaceAfter=2)
SUB=ParagraphStyle("sub",fontName="S",fontSize=8.5,textColor=colors.grey,spaceAfter=6)
H2=ParagraphStyle("h2",fontName="SB",fontSize=11.5,leading=14,spaceBefore=7,spaceAfter=3,textColor=colors.HexColor("#1f4e79"))
B=ParagraphStyle("b",fontName="S",fontSize=9.3,leading=12)
BL=ParagraphStyle("bl",parent=B,leftIndent=10,bulletIndent=0)
C=ParagraphStyle("c",parent=B,fontSize=9.3,leading=11.5)

def tbl(rows, w=(62*mm,118*mm)):
    data=[[Paragraph(f"<b>{a}</b>",C),Paragraph(b,C)] for a,b in rows]
    t=Table(data,colWidths=w)
    t.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.white,colors.HexColor("#eef3f8")]),
        ("LINEBELOW",(0,0),(-1,-1),0.25,colors.HexColor("#c8d3df")),
        ("TOPPADDING",(0,0),(-1,-1),2.2),("BOTTOMPADDING",(0,0),(-1,-1),2.2),
        ("LEFTPADDING",(0,0),(-1,-1),4)]))
    return t

s=[]
s.append(Paragraph("CarenDMR-Box – Kurzanleitung",H1))
s.append(Paragraph("Stand Version 0.2.1.311 · Quelle: Handbuch docs/box/CARENDMR_BOX_HANDBUCH.md · DK7EE",SUB))
s.append(Paragraph("Drückarten: <b>kurz</b> = antippen · <b>lang</b> = mind. 0,7 s halten (großer Kreis: 3 s) · "
  "<b>doppelt</b> = zweimal schnell (innerhalb 0,35 s). Jeder Tastendruck unterbricht eine Ansage, PTT wirkt sofort.",B))

s.append(Paragraph("Funkbetrieb und Talkgroups",H2))
s.append(tbl([
 ("PTT halten","Senden (loslassen = zurück auf Empfang)"),
 ("1 – 4 kurz","Hotlist-Platz wählen"),
 ("1 – 4 lang","angesagten Favoriten auf diesen Platz speichern"),
 ("◀ / ▶ kurz","in den Favoriten blättern (wählt noch nicht)"),
 ("◀ / ▶ doppelt","angesagten Favoriten wählen"),
 ("X halten","Talkgroup-Nummer eingeben (Ziffern siehe unten), X loslassen = wählen"),
 ("X doppelt","Netz wechseln DMR / FM-Funknetz"),
]))
s.append(Paragraph("Ton und Auskunft",H2))
s.append(tbl([
 ("+ / − kurz","lauter / leiser (Stufe 1 – 10)"),
 ("+ und − zusammen","AGC ein / aus"),
 ("Großer Kreis kurz","Empfang stumm / wieder an (jede andere Taste hebt stumm auf)"),
 ("Info kurz","Wo bin ich: Netz, Talkgroup, Lautstärke"),
 ("Info lang","voller Status: Version, WLAN-Name, IP, Web-Adresse"),
 ("Info doppelt","letzte Ansage wiederholen"),
 ("Info 3 × kurz","Tastenhilfe – Box liest alle Tasten vor; jeder Tastendruck beendet sie"),
 ("X kurz","Wer war das? (spricht gerade / zuletzt gehört)"),
 ("Großer Kreis 3 × kurz","Adresse der Web-Verwaltung und IP-Adresse ansagen"),
]))
s.append(Paragraph("System",H2))
s.append(tbl([
 ("Info + großer Kreis zusammen","WLAN-Einrichtung (Hotspot) öffnen / abbrechen"),
 ("Großer Kreis 3 s halten","Herunterfahren – erst nach dem Abschalt-Ton Stecker ziehen"),
 ("Platz 1 + Kreis halten, nach Ansage 3 s weiter","Neustart (vorher loslassen = nichts passiert)"),
 ("Platz 4 + Kreis halten, nach Ansage 3 s weiter","Fernwartung starten / beenden (Funk ist so lange aus)"),
 ("X + Info halten, nach Ansage 3 s weiter","angesagten Favoriten löschen"),
 ("◀ + ▶ zusammen halten","Sprachbefehl sprechen, loslassen = ausführen (sendet nie)"),
]))
s.append(Paragraph("Ziffern bei der Nummerneingabe (X gehalten)",H2))
d=[["Platz 1","Platz 2","Platz 3","Platz 4","Kreis","◀","▶","−","+","Info","PTT"],
   ["1","2","3","4","5","6","7","8","9","0","löschen"]]
t=Table(d,colWidths=[15.5*mm]*10+[25*mm])
t.setStyle(TableStyle([("FONT",(0,0),(-1,-1),"S",9),("FONT",(0,1),(-1,1),"SB",11),
 ("ALIGN",(0,0),(-1,-1),"CENTER"),("GRID",(0,0),(-1,-1),0.4,colors.HexColor("#9fb3c8")),
 ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#eef3f8"))]))
s.append(t); s.append(Spacer(1,3))
s.append(Paragraph("Beispiel TG 262: X halten → Platz 2, ◀, Platz 2 → X loslassen. Höchstens 7 Ziffern. "
  "Neue Talkgroups werden hinten in den Favoriten angelegt.",B))

s.append(PageBreak())
s.append(Paragraph("CarenDMR-Box – Einrichtung und WLAN",H1))
s.append(Paragraph("Die Box braucht einmalig: WLAN, DMR-Station (BrandMeister-Zugang) und den Sprach-Codec.",SUB))

def bl(items):
    for i,x in enumerate(items,1):
        s.append(Paragraph(x,BL,bulletText=f"{i}."))

s.append(Paragraph("WLAN einrichten oder wechseln – ohne SD-Karte",H2))
s.append(Paragraph("Der Hotspot startet <b>von selbst</b>, wenn die Box nach dem Einschalten ca. 45 s kein bekanntes WLAN findet – "
  "oder <b>von Hand</b> mit <b>Info + großer Kreis zusammen</b> (auch wenn schon ein WLAN verbunden ist).",B))
s.append(Spacer(1,2))
bl(["Handy/Laptop ins WLAN <b>CarenDMR-Setup</b>, Passwort <b>carendmr</b>.",
    "Browser: <b>http://10.42.0.1:8080</b>",
    "WLAN vor Ort auswählen, Kennwort eingeben, absenden.",
    "Box sagt „Mit WLAN … verbunden.“ – Hotspot verschwindet, Handy zurück ins normale WLAN.",
    "Abbrechen: Info + Kreis noch einmal zusammen – Box geht ins bekannte WLAN zurück. "
    "Während des Hotspots ist die Funkverbindung unterbrochen."])
s.append(Paragraph("Notlösung mit SD-Karte: Datei <b>carendmr-wlan.txt</b> auf Laufwerk „bootfs“ mit "
  "<b>SSID=…</b> und <b>PASSWORT=…</b>. Die Box löscht sie nach dem Einlesen.",B))

s.append(Paragraph("Web-Verwaltung",H2))
bl(["Im selben WLAN: <b>http://carendmr-box.local:8080</b> – klappt der Name nicht (manche Android-Geräte), "
    "IP-Adresse nehmen: <b>großen Kreis 3 × kurz</b> sagt sie an.",
    "Beim ersten Aufruf <b>Verwaltungskennwort</b> festlegen (mind. 6 Zeichen).",
    "Die Seite <b>Einrichtung</b> führt Schritt für Schritt durch alles Weitere."])

s.append(Paragraph("Die Einrichtungsschritte",H2))
s.append(tbl([
 ("1. Verwaltungskennwort","beim ersten Aufruf erledigt"),
 ("2. DMR-Station","Rufzeichen, DMR-ID, Hotspot-Passwort von BrandMeister, Locator; Server master2.bm262.de, Port 62031. „Verbindung testen“."),
 ("3. Sprach-Codec","„Herunterladen“ – Box lädt und prüft die Dateien selbst; warten bis „bereit“."),
 ("4. Audio","Lautsprecher und Mikrofon: Karte „sndrpigooglevoi“; Probeton. Gegenseite hört zu leise → „Mikrofon-Lautstärke (dB)“ anheben."),
 ("5. FM-Funknetz","nur mit eigenem Zugang, sonst überspringen"),
 ("6. Talkgroups/Favoriten","Plätze 1 – 4 belegen, z. B. 91 Weltweit, 9990 Papagei (automatisch Privatruf), 262 Deutschland, 2623 Nds./Bremen"),
], w=(50*mm,130*mm)))

s.append(Paragraph("Erster Test",H2))
s.append(Paragraph("Talkgroup <b>9990 (Papagei)</b> wählen, PTT halten, kurzen Satz mit Rufzeichen sprechen, loslassen – "
  "der Papagei spielt die Aufnahme zurück. Ansage „Box bereit. Tasten sind aktiv.“ = alles startklar.",B))

s.append(Paragraph("Für die Vorführung",H2))
for x in ["Handy-Hotspot <b>vorher zu Hause</b> einmal über den Einrichtungs-Hotspot eintragen – die Box merkt sich das Netz und verbindet vor Ort von selbst.",
          "Einschalten dauert ca. 1 Minute. Der große Kreis schaltet die Box <b>nicht</b> ein – nach dem Herunterfahren Netzteil einmal ziehen und wieder stecken.",
          "Nie den Strom ohne Herunterfahren ziehen (SD-Karte kann Schaden nehmen).",
          "Bei Problemen: <b>Info lang</b> sagt WLAN-Name und IP – so sieht man schnell, ob die Box im Netz ist.",
          "<b>Fernwartung:</b> Platz 4 + Kreis 3 s – Box sagt „Fernwartung bereit“, Betreuer öffnet über Tailscale "
          "die Web-Verwaltung (Seite <b>Diagnose</b>). Ende: derselbe Griff, sonst nach 15 Min. ohne Verbindung von selbst."]:
    s.append(Paragraph(x,BL,bulletText="•"))

s.append(Paragraph("Sprachbefehle (◀ + ▶ halten, sprechen, loslassen)",H2))
s.append(Paragraph("„Talk Group zwei sechs zwei“ (Ziffern einzeln, „zwei“ statt „zwo“) · „Papagei“ · Favoritenname, z. B. „Deutschland“ · "
  "„Platz eins“ … „Platz vier“ · „Lautstärke sieben“ · „Lauter“/„Leiser“ · „Wo bin ich“ · „Status“ · „Wer war das“ · "
  "„Wiederholen“ · „Stumm“/„Empfang an“ · „Automatik an/aus“ · „Umschalten“ · „Prüfe Update“ · „Hilfe“ · „Abbrechen“. "
  "Nicht per Sprache: Senden, Herunterfahren, Neustart, Favorit löschen, WLAN-Einrichtung, Fernwartung.",B))

def foot(c,doc):
    c.setFont("S",7.5); c.setFillColor(colors.grey)
    c.drawRightString(A4[0]-15*mm,9*mm,f"Seite {doc.page} von 2")
doc=SimpleDocTemplate(sys.argv[1] if len(sys.argv) > 1 else "docs/box/CarenDMR-Box_Kurzanleitung.pdf",pagesize=A4,leftMargin=15*mm,rightMargin=15*mm,topMargin=13*mm,bottomMargin=14*mm,
  title="CarenDMR-Box – Kurzanleitung",author="DK7EE")
doc.build(s,onFirstPage=foot,onLaterPages=foot)
