"""Bildschirmfotos für die CarenFM-Anleitung aus dem echten Programmcode.

Simulator-Fenster (Qt, offscreen) und Web-Seiten der Box (HTML aus
``carendmr.box.web.pages``, mit Chromium/Playwright fotografiert). Die Werte
sind Beispiele (Testreflektor, Rufzeichen-Platzhalter), keine echten Zugangsdaten.

Aufruf: QT_QPA_PLATFORM=offscreen python packaging/make_carenfm_screenshots.py [Zielordner]
Ergebnis: docs/bilder/carenfm/*.png
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def simulator_window(target: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from carendmr.box.display.render import render_image
    from carendmr.box.display.status import DisplayStatus, HotSlot
    from carendmr.box.simulator.hardware import SimBridge
    from carendmr.box.simulator.window import BoxSimulatorWindow

    app = QApplication.instance() or QApplication([])
    window = BoxSimulatorWindow(SimBridge(), title_extra="nur FM (fm_funknetz.local.json)")
    window.resize(1100, 720)
    window._set_enabled(True)
    window._state.setText("Netz FM, TG 20")
    status = DisplayStatus(
        network="FM", talkgroup=20, talkgroup_name="Test", ready=True, volume_level=6,
        clock="16:20", hotlist=(HotSlot(1, 20, "Test", True), HotSlot(2, 21, "Test 2"),
                                HotSlot(3, 9990, "Papagei"), HotSlot(4)))
    window._show_image(render_image(status))
    for line in ("Simulator startet die Box-Software (gleicher Code wie auf dem Pi) …",
                 "🔊 Box bereit. Tasten sind aktiv.",
                 "🔊 Netz FM-Funknetz, Talkgroup 20. Nur Empfang.",
                 "Box läuft – Tasten aktiv.",
                 "🔊 Netz FM-Funknetz. Talkgroup 20, Test. Lautstärke 6."):
        window._append_log(line)
    window.show()
    app.processEvents()
    window.grab().save(str(target / "simulator_fenster.png"))
    window.close()


def web_pages(target: Path) -> None:
    """Web-Seiten als HTML ablegen und mit Playwright (Node) fotografieren."""
    import json
    import subprocess
    import tempfile

    from carendmr.box.web import pages
    from carendmr.svxreflector.config import SOFTWARE_NAME

    shots = {
        "web_erststart.png": pages.login_page(csrf="", first_time=True),
        "web_fm_funknetz.png": pages.fm_page(
            {"callsign": "RUFZEICHEN-APP", "host": "fm-funknetz.de", "port": 5308, "talkgroup": 20,
             "software_name": SOFTWARE_NAME},
            csrf="", key_set=False),
    }
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for name, html in shots.items():
            source = Path(tmp) / (name + ".html")
            source.write_text(html, encoding="utf-8")
            jobs.append([source.as_uri(), str(target / name)])
        script = (
            "const {chromium} = require('playwright');(async () => {"
            "const b = await chromium.launch();"
            "const p = await b.newPage({viewport: {width: 900, height: 700}, deviceScaleFactor: 2});"
            f"for (const [u, f] of {json.dumps(jobs)}) {{ await p.goto(u); await p.screenshot({{path: f, fullPage: true}}); }}"
            "await b.close();})();")
        subprocess.run(["node", "-e", script], check=True)


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "bilder" / "carenfm"
    target.mkdir(parents=True, exist_ok=True)
    simulator_window(target)
    web_pages(target)
    print(f"Bilder in {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
