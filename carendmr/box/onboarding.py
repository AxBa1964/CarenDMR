"""WLAN-Onboarding Stufe 2a: automatischer Hotspot + Setup-Seite.

Beim Start wartet die Box kurz auf ein bekanntes WLAN. Kommt keins, öffnet sie den
Einrichtungs-Hotspot „CarenDMR-Setup" und serviert eine kleine, passwortfreie
Setup-Seite (Schutz = WPA-Passwort des Hotspots). Dort wählt man sein WLAN und gibt
das Passwort ein; die Box verbindet sich, sagt das Ergebnis an und beendet den
Hotspot. Schlägt es fehl, öffnet sie den Hotspot wieder.

Die Kernfunktionen (Warten, Formular, Seite, Verbinden-Entscheidung) sind ohne
Socket/WLAN testbar; der HTTP-Server ist nur die dünne Hülle darum.
"""
from __future__ import annotations

import threading
import time
import urllib.parse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .wifi import (
    HOTSPOT_ADDRESS, HOTSPOT_PASSWORD, HOTSPOT_PORT, HOTSPOT_SSID,
    WifiError, WifiManager, _speak_best_effort, hotspot_announcement,
)

WLAN_WAIT_SECONDS = 45.0
POLL_INTERVAL = 3.0
MAX_BODY_BYTES = 16 * 1024


def wait_for_connection(wifi, *, timeout: float = WLAN_WAIT_SECONDS,
                        interval: float = POLL_INTERVAL,
                        sleep=time.sleep, now=time.monotonic) -> bool:
    """Wartet bis ``timeout`` darauf, dass ein WLAN verbunden ist."""
    deadline = now() + timeout
    if wifi.is_connected():
        return True
    while now() < deadline:
        sleep(interval)
        if wifi.is_connected():
            return True
    return wifi.is_connected()


def should_start_hotspot(wifi, *, force: bool = False, wait: bool = True) -> bool:
    """Soll der Einrichtungs-Hotspot starten? ``force`` erzwingt es (nur zum Testen)."""
    if force:
        return True
    return not (wait_for_connection(wifi) if wait else wifi.is_connected())


def parse_setup_form(form: dict) -> tuple[str, str]:
    """Liest SSID + Passwort aus dem Setup-Formular (SSID Pflicht)."""
    ssid = str(form.get("ssid", "")).strip()
    password = str(form.get("password", "")).strip()
    if not ssid:
        raise ValueError("Bitte ein WLAN auswählen oder den Namen eintragen.")
    return ssid, password


def setup_page_html(ssids, *, error: str = "", message: str = "") -> str:
    """Barrierearme, eigenständige Setup-Seite (kein Menü, kein Login)."""
    datalist = "".join(f'<option value="{escape(s)}"></option>' for s in ssids)
    found = (", ".join(escape(s) for s in ssids) if ssids else "keine gefunden")
    err = f'<p role="alert" style="color:#b00020">{escape(error)}</p>' if error else ""
    msg = f'<p role="status">{escape(message)}</p>' if message else ""
    return (
        "<!doctype html>\n<html lang=\"de\">\n<head>\n<meta charset=\"utf-8\">\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>WLAN einrichten – CarenDMR-Box</title>\n"
        "<style>body{font-family:system-ui,sans-serif;max-width:34rem;margin:0 auto;"
        "padding:16px;line-height:1.5}label{display:block;margin:12px 0 4px;font-weight:600}"
        "input{width:100%;padding:10px;font-size:1rem;box-sizing:border-box}"
        "button{margin-top:16px;padding:12px 18px;font-size:1rem}</style>\n</head>\n<body>\n"
        "<h1>WLAN einrichten</h1>\n"
        f"{err}{msg}"
        "<p>Die Box ist noch mit keinem WLAN verbunden. Bitte Heim-WLAN auswählen "
        "und das WLAN-Passwort eingeben.</p>\n"
        '<form method="post" action="/">\n'
        '<label for="ssid">WLAN-Name (SSID)</label>\n'
        f'<input id="ssid" name="ssid" list="netze" autocomplete="off" required>\n'
        f'<datalist id="netze">{datalist}</datalist>\n'
        '<label for="password">WLAN-Passwort</label>\n'
        '<input id="password" name="password" type="password" autocomplete="off">\n'
        '<button type="submit">Verbinden</button>\n</form>\n'
        f"<p style=\"margin-top:20px;color:#555\">Gefundene Netze: {found}</p>\n"
        "</body>\n</html>\n"
    )


def handle_setup_submission(wifi, ssid: str, password: str, *, announce,
                            start_hotspot) -> bool:
    """Verbindet; bei Fehlschlag Hotspot erneut öffnen. Gibt Erfolg zurück."""
    try:
        wifi.connect(ssid, password)
    except WifiError as error:
        announce(f"Das WLAN {ssid} konnte nicht verbunden werden. Bitte das "
                 f"Passwort prüfen und erneut versuchen.")
        try:
            start_hotspot()
        except Exception:
            pass
        return False
    announce(f"Mit WLAN {ssid} verbunden. Die Einrichtung ist fertig.")
    return True


def _make_setup_server(wifi, announce, done: threading.Event,
                       *, host: str = "0.0.0.0", port: int = HOTSPOT_PORT) -> ThreadingHTTPServer:
    class _Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send(self, body: str, status: int = 200) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self._send(setup_page_html(wifi.scan_ssids()))

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(min(length, MAX_BODY_BYTES)).decode("utf-8", "replace")
            form = {k: v[-1] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}
            try:
                ssid, password = parse_setup_form(form)
            except ValueError as error:
                self._send(setup_page_html(wifi.scan_ssids(), error=str(error)))
                return
            # Erst antworten (bevor der Hotspot beim Verbinden wegfällt), dann verbinden.
            self._send(setup_page_html(
                [], message=(f"Verbinde mit {ssid} … Verbinde dein Gerät gleich wieder mit "
                             "deinem Heim-WLAN. Die Box meldet das Ergebnis per Ansage.")))

            def worker() -> None:
                if handle_setup_submission(wifi, ssid, password, announce=announce,
                                           start_hotspot=wifi.start_hotspot):
                    done.set()

            threading.Thread(target=worker, name="CarenDMR-WlanConnect", daemon=True).start()

        def log_message(self, *args) -> None:
            pass

    return ThreadingHTTPServer((host, port), _Handler)


def run_box_onboarding(project_root, *, wifi: WifiManager | None = None,
                       announce=_speak_best_effort, out=print, wait: bool = True,
                       force: bool = False, done: threading.Event | None = None) -> bool:
    """Startet bei fehlendem WLAN den Hotspot + die Setup-Seite und wartet, bis
    verbunden wurde. Gibt True zurück, wenn ein Onboarding lief; False, wenn gar
    keins nötig war (schon/rechtzeitig verbunden). ``force`` erzwingt den Hotspot
    (Test, Tastengriff Info + Kreis). Wer ``done`` von außen setzt, beendet das
    Warten (Abbruch, 0.2.1.189); den Hotspot schließt dann der Aufrufer."""
    wifi = wifi or WifiManager()
    if not should_start_hotspot(wifi, force=force, wait=wait):
        return False
    if force:
        out("Test-Modus (--force): Hotspot wird auch bei bestehendem WLAN gestartet.")
    out("Kein WLAN gefunden – starte Einrichtungs-Hotspot.")
    try:
        wifi.start_hotspot()
    except WifiError as error:
        out(f"Hotspot konnte nicht gestartet werden: {error}")
        return False
    announce(hotspot_announcement())
    out(f"Hotspot läuft: {HOTSPOT_SSID} / {HOTSPOT_PASSWORD} – "
        f"Einrichtungsseite http://{HOTSPOT_ADDRESS}:{HOTSPOT_PORT}")
    done = done if done is not None else threading.Event()
    server = _make_setup_server(wifi, announce, done)
    thread = threading.Thread(target=server.serve_forever, name="CarenDMR-WlanSetup", daemon=True)
    thread.start()
    try:
        done.wait()
    finally:
        server.shutdown()
        server.server_close()
    return True


def run_onboarding_command(project_root, *, wifi: WifiManager | None = None,
                           force: bool = False) -> int:
    did = run_box_onboarding(project_root, wifi=wifi, force=force)
    if not did:
        print("WLAN ist verbunden – kein Onboarding nötig.")
    return 0
