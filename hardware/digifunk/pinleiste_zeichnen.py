"""Zeichnet die 40-polige GPIO-Leiste des Raspberry Pi 5 für DigiFunk.

Aufruf: python pinleiste_zeichnen.py  → schreibt pinleiste_pi5.svg neben dieses
Skript. Belegung in BELEGT anpassen, dann neu erzeugen. Ansicht: Pi von oben,
USB-/Netzwerkbuchsen rechts, GPIO-Leiste oben. Nicht maßstäblich.
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent

# Physischer Pin → Bezeichnung (Standardbelegung der 40-poligen Leiste)
NAMEN = {
    1: "3,3 V", 2: "5 V", 3: "GPIO2 SDA", 4: "5 V", 5: "GPIO3 SCL", 6: "GND",
    7: "GPIO4", 8: "GPIO14 TXD", 9: "GND", 10: "GPIO15 RXD", 11: "GPIO17",
    12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22", 16: "GPIO23",
    17: "3,3 V", 18: "GPIO24", 19: "GPIO10 MOSI", 20: "GND", 21: "GPIO9 MISO",
    22: "GPIO25", 23: "GPIO11 SCLK", 24: "GPIO8 CE0", 25: "GND", 26: "GPIO7 CE1",
    27: "ID_SD", 28: "ID_SC", 29: "GPIO5", 30: "GND", 31: "GPIO6", 32: "GPIO12",
    33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16", 37: "GPIO26",
    38: "GPIO20", 39: "GND", 40: "GPIO21",
}

# Was bei DigiFunk angeschlossen ist: Pin → (Text, Farbe)
# GPIO-Belegung bestätigt 04.12.2026 (docs/digifunk/DIGIFUNK_KONZEPT.md, F2).
# „Labor“ = Schalter/LED/Drehgeber der Labor-Tastenplatte (hardware/labor/cad).
TASTE, PTT, MIC, DREH, STROM = "#3f6fc9", "#e07b00", "#8e44ad", "#2e9e8f", "#d12a2a"
BELEGT = {
    2: ("Verstärker PAM8302 Vin (+ SD)", STROM),
    4: ("5 V: RJ45-Mikrofon Pin 3 (Yaesu) und Relais +", STROM),
    6: ("Verstärker PAM8302 Gnd", "#222222"),
    7: ("PTT oben (Labor 9)", PTT),
    9: ("GND Tasten", "#222222"),
    11: ("Taste T1 (Labor 1)", TASTE),
    13: ("Taste T2 (Labor 2)", TASTE),
    15: ("Taste T3 (Labor 3)", TASTE),
    16: ("Taste T7 links (Labor 7)", TASTE),
    17: ("Drehgeber + (3,3 V, nicht 5 V)", STROM),
    18: ("Taste T8 links (Labor 8)", TASTE),
    19: ("Taste T4 (Labor 4)", TASTE),
    21: ("Taste T5 (Labor 5)", TASTE),
    22: ("PTT Mikrofon, Yaesu-RJ45 Pin 6 + 10 kΩ nach 3,3 V (Labor 10)", PTT),
    23: ("Taste T6 (Labor 6)", TASTE),
    24: ("Mikrofon UP, Yaesu-RJ45 Pin 2 – erst nach Pegelmessung! (Labor 11)", MIC),
    25: ("GND Tasten und Drehgeber", "#222222"),
    26: ("Mikrofon DOWN, Yaesu-RJ45 Pin 1 – erst nach Pegelmessung! (Labor 12)", MIC),
    29: ("Drehgeber CLK", DREH),
    31: ("Drehgeber DT", DREH),
    32: ("LED grün Empfang, über 330 Ω (Labor L1)", "#2fa84f"),
    33: ("Drehgeber SW", DREH),
    34: ("GND LEDs", "#222222"),
    36: ("LED rot Senden, über 330 Ω (Labor L2)", "#d12a2a"),
    37: ("Relais HW-482 S (Mikrofon umschalten) + 10 kΩ nach GND", MIC),
    39: ("GND Relais − und Yaesu-RJ45 Pin 7", "#222222"),
}


def art(name: str) -> str:
    if name == "5 V":
        return "#e57373"
    if name == "3,3 V":
        return "#f0a640"
    if name == "GND":
        return "#555555"
    if name.startswith("ID_"):
        return "#bbbbbb"
    return "#4f8fd8"


def zeichnen() -> str:
    W, H = 1240, 1420
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         "<style>text{font-family:'Segoe UI',Arial,sans-serif;fill:#111}"
         ".t{font-size:28px;font-weight:700}.s{font-size:16px;fill:#444}"
         ".n{font-size:11px;font-weight:700;fill:#fff}.l{font-size:13px}"
         ".b{font-size:17px;font-weight:700}.m{font-size:15px;fill:#333}</style>",
         f'<rect width="{W}" height="{H}" fill="#fff"/>',
         f'<text x="{W/2}" y="44" text-anchor="middle" class="t">DigiFunk · Raspberry Pi 5 · GPIO-Leiste (Pin 1–40)</text>',
         f'<text x="{W/2}" y="72" text-anchor="middle" class="s">Ansicht von oben · USB- und Netzwerkbuchsen rechts · nicht maßstäblich</text>']

    # Platine
    bx, by, bw, bh = 150, 270, 900, 560
    o.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="28" fill="#2e7d4f" stroke="#1d5234" stroke-width="3"/>')
    o.append(f'<text x="{bx+bw/2}" y="{by+bh/2}" text-anchor="middle" style="font-size:30px;font-weight:700;fill:#e8f5ec">Raspberry Pi 5</text>')
    # Buchsen rechts (USB und LAN; Reihenfolge nicht dargestellt)
    for i, (lab, h) in enumerate((("", 120), ("", 120), ("", 150))):
        y = by + 70 + i * 160
        o.append(f'<rect x="{bx+bw-60}" y="{y}" width="110" height="{h}" fill="#b9bec4" stroke="#777" stroke-width="2"/>')
        o.append(f'<text x="{bx+bw-5}" y="{y+h/2+6}" text-anchor="middle" class="b">{lab}</text>')
    o.append(f'<text x="{bx+bw+70}" y="{by+bh/2}" class="m" transform="rotate(90 {bx+bw+70} {by+bh/2})" text-anchor="middle">USB- und Netzwerkbuchsen</text>')
    # Unterkante: Strom + HDMI
    for x, lab, w in ((bx + 90, "USB-C Strom", 120), (bx + 260, "HDMI 0", 100), (bx + 400, "HDMI 1", 100)):
        o.append(f'<rect x="{x}" y="{by+bh-40}" width="{w}" height="60" fill="#b9bec4" stroke="#777" stroke-width="2"/>')
        o.append(f'<text x="{x+w/2}" y="{by+bh+48}" text-anchor="middle" class="m">{lab}</text>')
    # Links: microSD (Unterseite)
    o.append(f'<text x="{bx-30}" y="{by+bh/2}" class="m" transform="rotate(-90 {bx-30} {by+bh/2})" text-anchor="middle">microSD-Karte (Unterseite)</text>')

    # Leiste oben, Pin 1 links
    pitch = 38
    x0 = bx + 60
    y_kante, y_innen = by + 28, by + 28 + pitch
    o.append(f'<rect x="{x0-22}" y="{y_kante-22}" width="{19*pitch+44}" height="{pitch+44}" rx="6" fill="#1b1b1b"/>')
    for i in range(20):
        x = x0 + i * pitch
        for pin, y, oben in ((2 * i + 2, y_kante, True), (2 * i + 1, y_innen, False)):
            name = NAMEN[pin]
            belegt = BELEGT.get(pin)
            col = belegt[1] if belegt else art(name)
            r = 16 if belegt else 14
            ring = ' stroke="#ffd400" stroke-width="5"' if belegt else ' stroke="#fff" stroke-width="1.5"'
            o.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"{ring}/>')
            o.append(f'<text x="{x}" y="{y+4}" text-anchor="middle" class="n">{pin}</text>')
            if oben:  # gerade Pins: Beschriftung über der Platine
                ty = by - 14
                o.append(f'<line x1="{x}" y1="{y-16}" x2="{x}" y2="{ty+4}" stroke="#bbb" stroke-width="1"/>')
                st = "font-weight:700;fill:#c00" if belegt else ""
                o.append(f'<text x="{x+4}" y="{ty}" class="l" style="{st}" transform="rotate(-60 {x+4} {ty})">{pin} · {escape(name)}</text>')
            else:  # ungerade Pins: Beschriftung auf der Platine darunter
                ty = y + 30
                o.append(f'<text x="{x+4}" y="{ty}" class="l" style="fill:#fff" transform="rotate(60 {x+4} {ty})">{pin} · {escape(name)}</text>')
    o.append(f'<text x="{bx-14}" y="{y_kante+5}" text-anchor="end" class="m">Kante →</text>')
    o.append(f'<text x="{bx-14}" y="{y_innen+5}" text-anchor="end" class="m">innen →</text>')

    # Legende / Anschluss (zwei Spalten)
    ly = by + bh + 90
    o.append(f'<text x="{bx-100}" y="{ly}" class="b">Angeschlossen (gelber Ring):</text>')
    eintraege = sorted(BELEGT.items())
    halb = (len(eintraege) + 1) // 2
    for k, (pin, (txt, col)) in enumerate(eintraege):
        sx = bx - 100 + (k // halb) * 560
        y = ly + 30 + (k % halb) * 24
        o.append(f'<circle cx="{sx+12}" cy="{y-5}" r="9" fill="{col}" stroke="#ffd400" stroke-width="3"/>')
        o.append(f'<text x="{sx+30}" y="{y}" class="l"><tspan style="font-weight:700">Pin {pin} ({NAMEN[pin]})</tspan> → {escape(txt)}</text>')
    my = ly + 30 + halb * 24 + 20
    o.append(f'<text x="{bx-100}" y="{my}" class="b">Merkhilfe</text>')
    for k, t in enumerate(("Gerade Pins (2, 4, 6 …) liegen an der Platinenkante, ungerade (1, 3, 5 …) innen.",
                           "Pin 1/2 ist das Ende weg von USB/LAN. Tasten gegen GND (interner Pull-up, kein Widerstand).",
                           "GPIO vertragen nur 3,3 V: Mikrofon-UP/DOWN erst nach der Pegelmessung anschließen.")):
        o.append(f'<text x="{bx-100}" y="{my+24+k*22}" class="m">{t}</text>')
    o.append("</svg>")
    return "\n".join(o)


(OUT / "pinleiste_pi5.svg").write_text(zeichnen(), encoding="utf-8")
print("ok")
