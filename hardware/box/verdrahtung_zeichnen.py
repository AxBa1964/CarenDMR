"""Erzeugt die Verdrahtungs-Zeichnungen der CarenDMR-Box (Pi 4B).

Aufruf: python verdrahtung_zeichnen.py  → schreibt die beiden SVG-Dateien
neben dieses Skript. Belegung in PINS anpassen, dann neu erzeugen.
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent

# Farben je Art (keine Kabelfarben!)
C = {
    "taste": "#1f6fd1",
    "gnd": "#222222",
    "5v": "#d12a2a",
    "3v3": "#e08a00",
    "vib": "#8a3fc7",
    "amp": "#1a9a4a",
    "fan": "#0f8f9a",
    "frei": "#b5b5b5",
    "reserve": "#999999",
}

PINS = {
    1: ("3,3 V", "frei", "3v3"),
    2: ("5 V", "Verstärker VIN", "5v"),
    3: ("GPIO2", "frei", "frei"),
    4: ("5 V", "Lüfter +", "5v"),
    5: ("GPIO3", "frei (Ein/Aus vorgesehen)", "reserve"),
    6: ("GND", "Lüfter −", "gnd"),
    7: ("GPIO4", "PTT", "taste"),
    8: ("GPIO14", "frei", "frei"),
    9: ("GND", "Masse (frei)", "gnd"),
    10: ("GPIO15", "frei", "frei"),
    11: ("GPIO17", "Taste 1", "taste"),
    12: ("GPIO18", "frei", "frei"),
    13: ("GPIO27", "Taste 2", "taste"),
    14: ("GND", "Masse (frei)", "gnd"),
    15: ("GPIO22", "Taste 3", "taste"),
    16: ("GPIO23", "Info •", "taste"),
    17: ("3,3 V", "frei", "3v3"),
    18: ("GPIO24", "Großer Kreis ◯", "taste"),
    19: ("GPIO10", "frei", "frei"),
    20: ("GND", "Verstärker GND", "gnd"),
    21: ("GPIO9", "frei", "frei"),
    22: ("GPIO25", "X", "taste"),
    23: ("GPIO11", "frei", "frei"),
    24: ("GPIO8", "frei", "frei"),
    25: ("GND", "Masse (frei)", "gnd"),
    26: ("GPIO7", "frei", "frei"),
    27: ("ID_SD", "nicht benutzen", "frei"),
    28: ("ID_SC", "nicht benutzen", "frei"),
    29: ("GPIO5", "Taste 4", "taste"),
    30: ("GND", "Masse (frei)", "gnd"),
    31: ("GPIO6", "◀ links", "taste"),
    32: ("GPIO12", "frei", "frei"),
    33: ("GPIO13", "▶ rechts", "taste"),
    34: ("GND", "Masse (frei)", "gnd"),
    35: ("GPIO19", "− leiser", "taste"),
    36: ("GPIO16", "Vibration IN", "vib"),
    37: ("GPIO26", "+ lauter", "taste"),
    38: ("GPIO20", "frei (später Verst. SD)", "reserve"),
    39: ("GND", "Masse (frei)", "gnd"),
    40: ("GPIO21", "frei", "frei"),
}

STYLE = """
  <style>
    text { font-family: 'Segoe UI', Arial, sans-serif; fill: #111; }
    .t { font-size: 26px; font-weight: 700; }
    .s { font-size: 15px; fill: #444; }
    .f { font-size: 16px; font-weight: 600; }
    .g { font-size: 13px; fill: #555; }
    .n { font-size: 13px; font-weight: 700; fill: #fff; }
    .free { fill: #888; font-weight: 400; }
    .box { font-size: 16px; font-weight: 700; }
    .sm { font-size: 13px; fill: #333; }
  </style>
"""


def pinleiste() -> str:
    W, H = 900, 1060
    top = 160
    row = 40
    cx1, cx2 = 420, 480  # Mitte ungerade / gerade Spalte
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         STYLE, f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         '<text x="450" y="44" text-anchor="middle" class="t">CarenDMR-Box · Raspberry Pi 4B · GPIO-Leiste</text>',
         '<text x="450" y="72" text-anchor="middle" class="s">Gebaute Belegung (Selbsttest 29.11.2026). Gelötet wird nach dem physischen Pin (Zahl im Kreis).</text>',
         '<text x="450" y="92" text-anchor="middle" class="s">Ungerade Pins: innere Reihe (zur Platinenmitte) · gerade Pins: äußere Reihe (Platinenkante)</text>']
    # Leiste
    o.append(f'<rect x="{cx1-30}" y="{top-28}" width="{cx2-cx1+60}" height="{20*row+16}" rx="8" fill="#2b2b2b"/>')
    o.append(f'<text x="{cx1}" y="{top-36}" text-anchor="middle" class="g">innen</text>')
    o.append(f'<text x="{cx2}" y="{top-36}" text-anchor="middle" class="g">Kante</text>')
    for i in range(20):
        y = top + i * row
        for pin, cx, side in ((2 * i + 1, cx1, "l"), (2 * i + 2, cx2, "r")):
            name, func, kind = PINS[pin]
            col = C[kind]
            shape = (f'<rect x="{cx-15}" y="{y-15}" width="30" height="30" fill="{col}" stroke="#fff" stroke-width="2"/>'
                     if pin == 1 else
                     f'<circle cx="{cx}" cy="{y}" r="15" fill="{col}" stroke="#fff" stroke-width="2"/>')
            o.append(shape)
            o.append(f'<text x="{cx}" y="{y+5}" text-anchor="middle" class="n">{pin}</text>')
            cls = "f free" if kind in ("frei",) else "f"
            if side == "l":
                lx = cx - 40
                o.append(f'<line x1="{cx-17}" y1="{y}" x2="{lx+4}" y2="{y}" stroke="{col}" stroke-width="2"/>')
                o.append(f'<text x="{lx-2}" y="{y+5}" text-anchor="end" class="{cls}">{escape(func)}</text>')
                o.append(f'<text x="{lx-2}" y="{y+5}" text-anchor="end" class="g" dx="0" dy="0" opacity="0"></text>')
                o.append(f'<text x="{lx-2-0}" y="{y-11}" text-anchor="end" class="g">{escape(name)}</text>' if False else "")
                o.append(f'<text x="{60}" y="{y+5}" class="g">{escape(name)}</text>')
            else:
                lx = cx + 40
                o.append(f'<line x1="{cx+17}" y1="{y}" x2="{lx-4}" y2="{y}" stroke="{col}" stroke-width="2"/>')
                o.append(f'<text x="{lx+2}" y="{y+5}" class="{cls}">{escape(func)}</text>')
                o.append(f'<text x="{W-60}" y="{y+5}" text-anchor="end" class="g">{escape(name)}</text>')
    # Legende
    ly = top + 20 * row + 40
    items = [("taste", "Taste (gegen Masse)"), ("gnd", "Masse GND"), ("5v", "5 V"), ("3v3", "3,3 V"),
             ("vib", "Vibration"), ("reserve", "frei, vorgesehen"), ("frei", "frei")]
    x = 60
    for kind, label in items:
        o.append(f'<circle cx="{x+8}" cy="{ly}" r="8" fill="{C[kind]}"/>')
        o.append(f'<text x="{x+22}" y="{ly+5}" class="sm">{escape(label)}</text>')
        x += 24 + len(label) * 7.2 + 18
    o.append(f'<text x="450" y="{ly+34}" text-anchor="middle" class="sm">Pin 1 hat das eckige Lötauge. In der Box liegt die Leiste vorne (zu den Tasten); von oben gesehen ist Pin 1 rechts, Pin 39/40 links.</text>')
    o.append(f'<text x="450" y="{ly+54}" text-anchor="middle" class="sm">Farben zeigen die Art des Anschlusses, nicht die Kabelfarbe. Kabelfarben: Tabelle in VERDRAHTUNG_PI4B.md.</text>')
    o.append("</svg>")
    return "\n".join(x for x in o if x)


def box(x, y, w, h, title, lines, col="#333", fill="#f6f6f6"):
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{col}" stroke-width="2.5"/>',
         f'<text x="{x+w/2}" y="{y+24}" text-anchor="middle" class="box">{escape(title)}</text>']
    for i, ln in enumerate(lines):
        o.append(f'<text x="{x+w/2}" y="{y+46+i*18}" text-anchor="middle" class="sm">{escape(ln)}</text>')
    return o


def wire(pts, col, label=None, lx=None, ly=None, anchor="middle", dash=False):
    d = "M " + " L ".join(f"{a} {b}" for a, b in pts)
    extra = ' stroke-dasharray="8 6"' if dash else ""
    o = [f'<path d="{d}" fill="none" stroke="{col}" stroke-width="3"{extra}/>']
    if label:
        o.append(f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" class="sm" style="fill:{col};font-weight:600">{escape(label)}</text>')
    return o


def uebersicht() -> str:
    W, H = 1200, 860
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         STYLE, f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         '<text x="600" y="42" text-anchor="middle" class="t">CarenDMR-Box · Raspberry Pi 4B · Anschlussübersicht</text>',
         '<text x="600" y="68" text-anchor="middle" class="s">Was wohin gesteckt wird. Pin-Nummern = physische Pins der 40-poligen Leiste.</text>']
    # Pi in der Mitte
    o += box(420, 300, 360, 230, "Raspberry Pi 4B (mit Lüfter)",
             ["hinten: USB-C (Strom)", "links: USB-A-Buchsen, LAN", "rechts: microSD-Karte",
              "vorne: GPIO-Leiste (zu den Tasten)", "", "WLAN eingebaut, kein LAN-Kabel"], col="#0a6", fill="#eefaf2")
    # Netzteil
    o += box(450, 100, 300, 80, "Netzteil 5,1 V / 3 A", ["USB-C, offizielles Netzteil", "einziges Kabel nach außen"], col=C["5v"], fill="#fff3f3")
    o += wire([(600, 180), (600, 300)], C["5v"], "USB-C-Buchse (hinten)", 612, 245, "start")
    # Lüfter
    o += box(860, 100, 280, 80, "Lüfter (auf dem Pi)", ["+ an Pin 4 (5 V)", "− an Pin 6 (GND)"], col=C["fan"], fill="#eefbfc")
    o += wire([(1000, 180), (1000, 330), (780, 330)], C["fan"], "Pin 4 + / Pin 6 −", 1012, 260, "start")
    # Soundkarte
    o += box(40, 300, 290, 160, "USB-Soundkarte UGREEN", ["(C-Media HS-100B)", "grün = Kopfhörer-Ausgang", "rot = Mikrofon-Eingang", "in der Rasthalterung", "USB-Kabel 140 mm zum Pi"], col="#555", fill="#f3f3f3")
    o += wire([(330, 340), (420, 340)], "#555", "USB-A", 375, 330)
    o += wire([(330, 360), (420, 360)], "#555")
    # Mikrofon
    o += box(40, 100, 290, 100, "Mikrofon (Schwanenhals)", ["Elektret-Kapsel 6 mm", "3,5-mm-Stecker, 3-polig (TRS)", "Kabel durch den Schwanenhals"], col="#7a5", fill="#f5fbef")
    o += wire([(185, 200), (185, 300)], "#7a5", "rote Buchse", 195, 255, "start")
    # Verstärker
    o += box(40, 560, 290, 140, "Verstärker PAM8302", ["A+ ← Spitze+Ring (grün)", "A− ← Schaft (grün)", "VIN → Pin 2 (5 V)", "GND → Pin 20 · SD → VIN"], col=C["amp"], fill="#effaf3")
    o += wire([(150, 450), (150, 560)], C["amp"], "grüne Buchse", 160, 510, "start")
    o += wire([(330, 620), (520, 620), (520, 530)], C["5v"], "Pin 2 (5 V) / Pin 20 (GND)", 430, 610)
    # Lautsprecher
    o += box(40, 750, 290, 80, "Lautsprecher 3 W / 8 Ω", ["an OUT+ und OUT−", "OUT− nie an Masse!"], col=C["amp"], fill="#effaf3")
    o += wire([(185, 700), (185, 750)], C["amp"])
    # Vibration
    o += box(860, 560, 280, 110, "Vibrationsmodul DAOKAI 5 V", ["IN → Pin 36 (GPIO16)", "GND → Masse", "VCC → ? (nachtragen)"], col=C["vib"], fill="#f7f0fc")
    o += wire([(860, 610), (700, 610), (700, 530)], C["vib"], "Pin 36", 780, 600)
    # Tasten
    o += box(420, 640, 360, 190, "Tastenfeld (12 Tasten)", ["jede Taste: ein Draht an ihren Pin,", "zweiter Kontakt an die gemeinsame Masse",
                                                          "PTT 7 · 1→11 · 2→13 · 3→15 · 4→29", "◀ 31 · ▶ 33 · − 35 · + 37",
                                                          "Info 16 · X 22 · ◯ 18", "Masse: freier GND-Pin (9, 14, 25, 30, 34, 39)"], col=C["taste"], fill="#eef4fd")
    o += wire([(600, 640), (600, 530)], C["taste"], "GPIO-Leiste (vorne)", 612, 590, "start")
    o.append('<text x="600" y="852" text-anchor="middle" class="sm">Farben zeigen die Art des Anschlusses, nicht die Kabelfarbe.</text>')
    o.append("</svg>")
    return "\n".join(o)


(OUT / "verdrahtung_pinleiste.svg").write_text(pinleiste(), encoding="utf-8")
(OUT / "verdrahtung_uebersicht.svg").write_text(uebersicht(), encoding="utf-8")
print("ok")
