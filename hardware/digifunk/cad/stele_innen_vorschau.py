"""DigiFunk Vorschlag B „Stele“: passt das Innenleben? (Skizze, Maße teils geschätzt)

Ansicht von vorn durch die Blende (nicht gespiegelt) und Schnitt von der Seite, Platte 48 tief.
Gemessen: Display, Tasten/Träger, Lautsprecher 69,5 × 31 × 17,8, RJ45-Platine 34,2 × 27, Pi-Platine 85 × 56,
Pi 5 mit Active Cooler 24 hoch (Axel 09.12.), Soundkarte 22 × 39,6 + Klinkenstecker 36 = ca. 76 lang.
Geschätzt (*): Höhe Soundkarte 12, Expander 22 × 27 × 8, PAM8302, Drehgeber 20 tief.
Pi liegt mit der Platinenunterseite zum Display (Y 16), Kühler zur Rückwand (Y 40) – Lüfter saugt an den
Lüftungsschlitzen hinten (5,5 Luft), nicht am Display.
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

W, H, SLAB, WALL = 318.0, 140.0, 48.0, 2.5
# Name, x0, x1, z0, z1, y0, y1, Farbe
PARTS = [
    ("Display", 34, 199, 20, 120, 3, 13, "#4c6ef5"),
    ("Träger links", 7.5, 26.5, 60, 137, 3, 22, "#868e96"),
    ("Träger F1–F9", 211, 270, 3, 78, 3, 22, "#868e96"),
    ("Träger rechts", 270.5, 309.5, 3, 137, 3, 22, "#868e96"),
    ("Drehgeber*", 239, 251, 92, 104, 3, 23, "#495057"),
    ("RJ45", 2, 36.2, 5, 20, 3, 30, "#adb5bd"),
    ("Lautsprecher", 70, 139.5, 119.7, 137.5, 13, 44, "#e8590c"),
    ("Pi 5 (Kühler hinten)", 45, 130, 28, 84, 16, 40, "#fab005"),
    ("Soundkarte\n+ Stecker*", 174, 196, 24, 100, 15, 27, "#40c057"),
    ("Expander 1*", 276, 303, 22, 44, 24, 32, "#be4bdb"),
    ("Expander 2*", 276, 303, 92, 114, 24, 32, "#be4bdb"),
    ("PAM8302*", 174, 196, 102, 116, 15, 22, "#20c997"),
]

fig, (a, b) = plt.subplots(1, 2, figsize=(17, 6.2), gridspec_kw={"width_ratios": [3.3, 1.2]})
a.add_patch(Rectangle((0, 0), W, H, fc="#f1f3f5", ec="#212529", lw=1.5))
for n, x0, x1, z0, z1, y0, y1, c in PARTS:
    a.add_patch(Rectangle((x0, z0), x1 - x0, z1 - z0, fc=c, ec="#212529", alpha=0.55 if n == "Display" else 0.8))
    a.text((x0 + x1) / 2, (z0 + z1) / 2, n, ha="center", va="center", fontsize=8.5,
           rotation=90 if (x1 - x0) < 25 and (z1 - z0) > 40 else 0, linespacing=0.9)
a.annotate("USB-Stecker\nPi (gewinkelt)\nund Kabel", (152, 60), ha="center", fontsize=8.5, color="#495057")
a.annotate("Gitter oben\n(Schall nach oben)", (105, 141), (105, 152), ha="center", fontsize=8.5,
           arrowprops=dict(arrowstyle="->"))
a.annotate("USB-C und HDMI\nnach unten in den Fuß", (88, 27), (88, 6), ha="center", fontsize=8.5,
           arrowprops=dict(arrowstyle="->"))
a.set(xlim=(-8, W + 8), ylim=(-6, 162), aspect="equal",
      title="Von vorn durch die Blende gesehen (Platte 318 × 140)", xlabel="Breite (mm)", ylabel="Höhe in der Platte (mm)")

b.add_patch(Rectangle((0, 0), SLAB, H, fc="#f1f3f5", ec="#212529", lw=1.5))
b.add_patch(Rectangle((0, 0), 3, H, fc="#212529"))
b.add_patch(Rectangle((SLAB - WALL, 0), WALL, H, fc="#495057"))
for n, x0, x1, z0, z1, y0, y1, c in PARTS:
    if n.startswith(("Träger links", "Expander 2", "PAM", "Drehgeber")):
        continue
    b.add_patch(Rectangle((y0, z0), y1 - y0, z1 - z0, fc=c, ec="#212529", alpha=0.6, label=n))
b.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8.5, frameon=False)
b.set(xlim=(-4, SLAB + 6), ylim=(-6, 162), aspect="equal", title="Schnitt von der Seite\n(Tiefe 48, vorn = 0)",
      xlabel="Tiefe (mm)")
fig.suptitle("Vorschlag B „Stele“ – Innenleben (* = Maß geschätzt, nicht gemessen)", fontsize=13)
fig.tight_layout()
out = Path(__file__).with_name("vorschlag_B_innen.png")
fig.savefig(out, dpi=110)
print(out)
