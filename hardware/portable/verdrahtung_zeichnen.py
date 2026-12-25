"""Erzeugt die Verdrahtungs-Zeichnungen des DigiFunkPortable (Pi Zero 2 W, Tisch-Prototyp).

Aufruf: python verdrahtung_zeichnen.py [--png] → schreibt die SVG-Dateien (mit --png zusätzlich
PNG über Playwright/Chromium) neben dieses Skript. Belegung in PINS anpassen, dann neu erzeugen.
Stand 0.2.1.417 (25.12.2026): Pinleiste von unten und von der Stiftseite, mit Tasten und RJ45-PTT.
"""
from __future__ import annotations

import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent

# Farben je Art (keine Kabelfarben!)
C = {
    "ptt": "#1f6fd1",
    "gnd": "#222222",
    "5v": "#d12a2a",
    "uart": "#1a9a4a",
    "audio": "#8a3fc7",
    "display": "#9db3d6",
    "frei": "#d5d5d5",
    "taste": "#e07b00",
}

# physischer Pin → (Signal, Funktion, Art). „display“ = vom Display belegt (oben gesteckt), nicht anlöten.
# Stand 0.2.1.417 (25.12.2026): 9 Tasten an 29–40, PTT über die RJ45-Mikrofonbuchse.
# „(nicht gemessen)“: 5 V/GND an der Display-Buchse – ob das Display sie nutzt, ist nicht geprüft.
# Gemessen 19.12.: Display-Buchsen 7, 8, 10 haben keine Verbindung.
PINS = {
    1: ("3,3 V", "Display", "display"),
    2: ("5 V", "Display? (nicht gemessen)", "frei"),
    3: ("GPIO2", "frei", "frei"),
    4: ("5 V", "Display? (nicht gemessen)", "frei"),
    5: ("GPIO3", "frei", "frei"),
    6: ("GND", "Display? (nicht gemessen)", "frei"),
    7: ("GPIO4", "PTT · RJ45 Stift 6 (lila)", "ptt"),
    8: ("GPIO14 TX", "LTE RX (Stiftleiste)", "uart"),
    9: ("GND", "PTT-Masse · RJ45 Stift 7 (gelb)", "gnd"),
    10: ("GPIO15 RX", "LTE TX (Stiftleiste)", "uart"),
    11: ("GPIO17", "Display Touch", "display"),
    12: ("GPIO18", "frei", "frei"),
    13: ("GPIO27", "frei", "frei"),
    14: ("GND", "Display? (nicht gemessen)", "frei"),
    15: ("GPIO22", "Display", "display"),
    16: ("GPIO23", "frei", "frei"),
    17: ("3,3 V", "Display", "display"),
    18: ("GPIO24", "Display DC", "display"),
    19: ("GPIO10", "Display SPI", "display"),
    20: ("GND", "Display? (nicht gemessen)", "frei"),
    21: ("GPIO9", "Display SPI", "display"),
    22: ("GPIO25", "Display Reset", "display"),
    23: ("GPIO11", "Display SPI", "display"),
    24: ("GPIO8", "Display CS", "display"),
    25: ("GND", "Display? (nicht gemessen)", "frei"),
    26: ("GPIO7", "Touch CS", "display"),
    27: ("ID_SD", "frei lassen (ID-EEPROM)", "frei"),
    28: ("ID_SC", "frei lassen (ID-EEPROM)", "frei"),
    29: ("GPIO5", "Taste F1", "taste"),
    30: ("GND", "frei (Tastenmasse am Masse-Verteiler)", "frei"),
    31: ("GPIO6", "Taste F2", "taste"),
    32: ("GPIO12", "Taste F3", "taste"),
    33: ("GPIO13", "Taste F4", "taste"),
    34: ("GND", "frei", "frei"),
    35: ("GPIO19", "Taste +", "taste"),
    36: ("GPIO16", "Taste −", "taste"),
    37: ("GPIO26", "Taste ◀", "taste"),
    38: ("GPIO20", "Taste OK", "taste"),
    39: ("GND", "frei", "frei"),
    40: ("GPIO21", "Taste ▶", "taste"),
}

STYLE = """
  <style>
    text { font-family: 'Segoe UI', Arial, sans-serif; fill: #111; }
    .t { font-size: 26px; font-weight: 700; }
    .s { font-size: 15px; fill: #444; }
    .f { font-size: 16px; font-weight: 600; }
    .g { font-size: 13px; fill: #555; }
    .n { font-size: 13px; font-weight: 700; fill: #fff; }
    .nd { font-size: 13px; font-weight: 700; fill: #333; }
    .free { fill: #999; font-weight: 400; }
    .box { font-size: 17px; font-weight: 700; }
    .sm { font-size: 14px; fill: #333; }
  </style>
"""


def pinleiste(view: str = "unten") -> str:
    """Pinleiste des Zero. ``unten`` = Lötseite (Drähte von unten anlöten), ``vorn`` = Stiftseite
    (Display-Seite, Drähte auf die Stifte 27–40 löten). SD-Karten-Ende jeweils oben, Pin 1 oben.

    Von der Stiftseite gesehen liegt die Kantenreihe (gerade Pins) rechts, von unten gespiegelt links."""
    W, H = 1000, 1300
    top, row = 214, 40
    front = view == "vorn"
    cx_left, cx_right = 470, 530
    cx_edge, cx_in = (cx_right, cx_left) if front else (cx_left, cx_right)
    title = ("Stiftseite (VORN, Display-Seite)" if front else "Lötseite (UNTEN)")
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         STYLE, f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="500" y="44" text-anchor="middle" class="t">DigiFunkPortable · Pi Zero 2 W · {title}</text>']
    if front:
        sub = ["Blick auf die Stifte, Display abgezogen. microSD-Ende oben, Pin 1 oben links (eckiges Lötauge).",
               "Kantenreihe (gerade Nummern) RECHTS an der Platinenkante, innere Reihe (ungerade) LINKS.",
               "Pin 1–26 steckt in der Display-Buchse. Die Tasten kommen auf die freien Stifte 29–40."]
    else:
        sub = ["Blick auf die Lötseite (Display steckt auf der anderen Seite). microSD-Ende oben, Pin 1 oben rechts.",
               "Spiegelbild der Stiftseite: Kantenreihe (gerade Nummern) LINKS, innere Reihe (ungerade) RECHTS.",
               "Pin 1 hat das eckige Lötauge. Kräftige Farbe = belegt."]
    for k, line in enumerate(sub):
        o.append(f'<text x="500" y="{72 + 22 * k}" text-anchor="middle" class="s">{escape(line)}</text>')
    head = "▲ microSD-Karte (Ende mit Pin 1)" + (" · blau gestrichelt = Display-Buchse (Pin 1–26)" if front else "")
    o.append(f'<text x="500" y="{top-52}" text-anchor="middle" class="g">{escape(head)}</text>')
    o.append(f'<rect x="{cx_left-30}" y="{top-28}" width="{cx_right-cx_left+60}" height="{20*row+16}" rx="8" fill="#2b2b2b"/>')
    if front:                           # Display-Buchse deckt Pin 1–26
        o.append(f'<rect x="{cx_left-36}" y="{top-32}" width="{cx_right-cx_left+72}" height="{13*row+4}" rx="6" '
                 'fill="none" stroke="#5b7fbf" stroke-width="3" stroke-dasharray="8 5"/>')
    o.append(f'<text x="{cx_edge}" y="{top-36}" text-anchor="middle" class="g">Kante</text>')
    o.append(f'<text x="{cx_in}" y="{top-36}" text-anchor="middle" class="g">innen</text>')
    for i in range(20):
        y = top + i * row
        for pin, cx in ((2 * i + 2, cx_edge), (2 * i + 1, cx_in)):
            side = "l" if cx == cx_left else "r"
            name, func, kind = PINS[pin]
            col = C[kind]
            shape = (f'<rect x="{cx-15}" y="{y-15}" width="30" height="30" fill="{col}" stroke="#fff" stroke-width="2"/>'
                     if pin == 1 else
                     f'<circle cx="{cx}" cy="{y}" r="15" fill="{col}" stroke="#fff" stroke-width="2"/>')
            o.append(shape)
            ncls = "nd" if kind in ("display", "frei") else "n"
            o.append(f'<text x="{cx}" y="{y+5}" text-anchor="middle" class="{ncls}">{pin}</text>')
            cls = "f free" if kind in ("frei", "display") else "f"
            label = func if not name else f"{name} · {func}"
            if side == "l":
                o.append(f'<line x1="{cx-17}" y1="{y}" x2="{cx-36}" y2="{y}" stroke="{col}" stroke-width="2"/>')
                o.append(f'<text x="{cx-40}" y="{y+5}" text-anchor="end" class="{cls}">{escape(label)}</text>')
            else:
                o.append(f'<line x1="{cx+17}" y1="{y}" x2="{cx+36}" y2="{y}" stroke="{col}" stroke-width="2"/>')
                o.append(f'<text x="{cx+40}" y="{y+5}" class="{cls}">{escape(label)}</text>')
    o.append(f'<text x="500" y="{top + 20*row + 12}" text-anchor="middle" class="g">▼ anderes Ende (Pin 39/40)</text>')
    ly = top + 20 * row + 50
    items = [("taste", "Taste"), ("gnd", "Masse GND"), ("ptt", "PTT"), ("uart", "LTE-UART"),
             ("display", "Display (nicht anlöten)"), ("frei", "frei")]
    x = 130
    for kind, label in items:
        o.append(f'<circle cx="{x+8}" cy="{ly}" r="8" fill="{C[kind]}"/>')
        o.append(f'<text x="{x+22}" y="{ly+5}" class="sm">{escape(label)}</text>')
        x += 24 + len(label) * 7.6 + 22
    notes = ["Tastenmasse: ein Ring über je einen Pin jeder Taste zum Masse-Verteiler (Pin 30, 34, 39 bleiben frei).",
             "Gemessen 19.12.: Display-Buchsen 7, 8, 10 ohne Verbindung. 5 V/GND an der Display-Buchse nicht gemessen.",
             "LTE über die 6-polige Stiftleiste der LTE-Platine (Dupont), RX/TX gekreuzt. Farben = Art, nicht Kabelfarbe."]
    for k, line in enumerate(notes):
        o.append(f'<text x="500" y="{ly + 34 + 22 * k}" text-anchor="middle" class="sm">{escape(line)}</text>')
    o.append("</svg>")
    return "\n".join(o)


def box(x, y, w, h, title, lines, col="#333", fill="#f6f6f6"):
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{col}" stroke-width="2.5"/>',
         f'<text x="{x+w/2}" y="{y+25}" text-anchor="middle" class="box">{escape(title)}</text>']
    for i, ln in enumerate(lines):
        o.append(f'<text x="{x+w/2}" y="{y+48+i*19}" text-anchor="middle" class="sm">{escape(ln)}</text>')
    return o


def wire(pts, col, label=None, lx=None, ly=None, anchor="middle", dash=False):
    d = "M " + " L ".join(f"{a} {b}" for a, b in pts)
    extra = ' stroke-dasharray="8 6"' if dash else ""
    o = [f'<path d="{d}" fill="none" stroke="{col}" stroke-width="3"{extra}/>']
    if label:
        o.append(f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" class="sm" style="fill:{col};font-weight:600">{escape(label)}</text>')
    return o


def uebersicht() -> str:
    W, H = 1300, 990
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         STYLE, f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         '<text x="650" y="42" text-anchor="middle" class="t">DigiFunkPortable · Tisch-Prototyp · Anschlussübersicht</text>',
         '<text x="650" y="68" text-anchor="middle" class="s">Stufen 1–4 nacheinander aufbauen und testen. Pin = Pin-Nummer am Zero (unten anlöten).</text>']
    # Zero + Display Mitte
    o += box(480, 330, 340, 210, "Pi Zero 2 W + Display",
             ["Display oben aufgesteckt", "Drähte unten an die Lötpunkte", "innere Micro-USB (USB): Soundkarte",
              "äußere Micro-USB (PWR): Strom", "bis Stufe 3 Netzteil,", "ab Stufe 4 Kabel vom Verteiler"], col="#0a6", fill="#eefaf2")
    # Stufe 1: PTT
    o += box(40, 110, 330, 120, "Stufe 1 · PTT-Taster", ["Mikroschalter: C – NO – NC", "C → Pin 9 (GND)", "NO → Pin 7 (GPIO4) · NC frei"],
             col=C["ptt"], fill="#eef4fd")
    o += wire([(370, 170), (560, 170), (560, 330)], C["ptt"], "Pin 7 + Pin 9", 465, 160)
    # Stufe 2: Ton
    o += box(40, 330, 330, 150, "Soundkarte Sabrent", ["USB über OTG an die innere Buchse", "rosa: Elektret-Mikrofon (schon dran)",
                                                      "grün: Kopfhörer-Ausgang", "→ Eingang PAM8302"], col=C["audio"], fill="#f7f0fc")
    o += wire([(370, 400), (480, 400)], C["audio"], "USB (OTG)", 425, 390)
    o += box(40, 560, 330, 150, "Stufe 2 · Verstärker PAM8302", ["A+ ← Kopfhörer Spitze (links)", "A− ← Kopfhörer Masse",
                                                                "VIN/GND ← 5-V-Verteiler", "+ weiß / − grau → Lautsprecher"], col=C["audio"], fill="#f7f0fc")
    o += wire([(205, 480), (205, 560)], C["audio"], "Klinke grün", 215, 525, "start")
    o += box(40, 790, 330, 80, "Lautsprecher 8 Ω / 3 W", ["an + und − des PAM8302", "nicht an Masse legen"], col=C["audio"], fill="#f7f0fc")
    o += wire([(205, 710), (205, 790)], C["audio"])
    # Stufe 3: LTE
    o += box(930, 110, 330, 200, "Stufe 3 · LTE A7670X (Waveshare)", ["6-pol. Stiftleiste, Dupont-Stecker:", "5V / GND → 5-V-Verteiler",
                                                                    "RX → Zero Pin 8 (TX)", "TX → Zero Pin 10 (RX)",
                                                                    "PWR und VBAT frei", "Elko 1000 µF an der LTE-Platine",
                                                                    "SIM + Antenne, Start mit PWRKEY"], col=C["uart"], fill="#effaf3")
    o += wire([(930, 220), (740, 220), (740, 330)], C["uart"], "Pin 8 · 10", 835, 210)
    # Stufe 4: Strom
    o += box(930, 560, 330, 150, "Stufe 4 · IP5328P + Akku", ["Akku 4000 mAh an B+ / B−", "USB-C = Laden (außen)",
                                                             "USB-A-Ausgang (nur + und −):", "+ → Ein/Aus, − → 5-V-Verteiler −"], col=C["5v"], fill="#fff3f3")
    o += box(930, 790, 330, 100, "Ein/Aus KCD11 (Stufe 4)", ["in die + Leitung zwischen", "IP5328P und 5-V-Verteiler"],
             col=C["5v"], fill="#fff3f3")
    o += wire([(1095, 710), (1095, 790)], C["5v"], "5 V +", 1105, 755, "start")
    o += box(480, 700, 340, 150, "5-V-Verteiler (Lötstützpunkt)", ["+ und − je ein Sammelpunkt", "→ Zero: Micro-USB-Kabel an PWR",
                                                                  "→ PAM8302 · → LTE 5V/GND · Reserve", "← Schalter + / IP5328P − (Stufe 4)"],
             col=C["5v"], fill="#fff3f3")
    o += wire([(650, 700), (650, 540)], C["5v"], "Micro-USB PWR", 660, 625, "start")
    o += wire([(370, 670), (420, 670), (420, 775), (480, 775)], C["5v"], "VIN/GND", 378, 700, "start")
    o += wire([(820, 760), (880, 760), (880, 290), (930, 290)], C["5v"], "LTE 5V/GND", 888, 520, "start")
    o += wire([(930, 840), (820, 840)], C["5v"], "+ (geschaltet)", 875, 830)
    o += wire([(1240, 710), (1240, 930), (650, 930), (650, 850)], C["gnd"], "− (GND) direkt von der IP5328P", 945, 922)
    o.append('<text x="650" y="972" text-anchor="middle" class="sm">Stufe 1–3: Netzteil an der PWR-Buchse. Ab Stufe 4 kommt PWR vom Verteiler, kein Netzteil mehr! Farben zeigen die Art des Anschlusses, nicht die Kabelfarbe.</text>')
    o.append("</svg>")
    return "\n".join(o)


def write_png(svg: Path) -> Path:
    """PNG über Playwright/Chromium (Node), wie in der Cloud-Umgebung vorhanden."""
    import os
    import subprocess

    png = svg.with_suffix(".png")
    text = svg.read_text(encoding="utf-8")
    w = int(text.split('width="', 1)[1].split('"', 1)[0])
    h = int(text.split('height="', 1)[1].split('"', 1)[0])
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
          f"const p=await b.newPage({{viewport:{{width:{w},height:{h}}}}});"
          f"await p.goto({svg.resolve().as_uri()!r});await p.screenshot({{path:{str(png)!r}}});await b.close();}})()")
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["node", "-e", js], check=True, env={**os.environ, "NODE_PATH": root})
    return png


if __name__ == "__main__":
    files = [OUT / "verdrahtung_pinleiste.svg", OUT / "verdrahtung_uebersicht.svg",
             OUT / "verdrahtung_pinleiste_vorn.svg"]
    files[0].write_text(pinleiste("unten"), encoding="utf-8")
    files[1].write_text(uebersicht(), encoding="utf-8")
    files[2].write_text(pinleiste("vorn"), encoding="utf-8")
    if "--png" in sys.argv:
        files += [write_png(f) for f in files[:3]]
    for f in files:
        print(f)
